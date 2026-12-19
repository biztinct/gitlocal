from pathlib import Path
import secrets
from urllib.parse import urlsplit
from lxml import html

from odoo import Command
from odoo.tests import HttpCase, tagged

from ..controllers.app import FILE_BYTES


@tagged('post_install','-at_install','huddle')
class TestHuddleRoutes(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.password = secrets.token_urlsafe(24)
        users = cls.env['res.users'].sudo().with_context(no_reset_password=True)
        cls.owner = users.create({'name':'DEMO Owner','login':'demo-huddle-owner@example.invalid',
            'password':cls.password,'group_ids':[Command.set([cls.env.ref('base.group_system').id])]})
        cls.outsider = users.create({'name':'DEMO Outside','login':'demo-huddle-outside@example.invalid',
            'password':cls.password,'group_ids':[Command.set([cls.env.ref('base.group_user').id])]})
        cls.portal = users.create({'name':'DEMO Portal','login':'demo-huddle-portal@example.invalid',
            'password':cls.password,'group_ids':[Command.set([cls.env.ref('base.group_portal').id])]})
        cls.api = cls.env['pb.huddle.api'].with_user(cls.owner)
        cls.room = cls.api._op_room_create('DEMO Private Room')['id']
        cls.api._op_member_add(cls.room,cls.portal.id)

    def test_profile_avatar_upload_visibility_and_reset(self):
        import base64
        import io
        from PIL import Image
        from odoo.exceptions import UserError

        api = self.api.with_user(self.portal)
        member = api._member(self.room)
        values = dict(room_id=self.room, first_name='DEMO', last_name='Portal', skills=[], domains=[])
        source = io.BytesIO()
        Image.new('RGB', (60, 40), '#5a4bb0').save(source, format='PNG')
        raw = source.getvalue()
        result = api._op_profile_save(**values, avatar=base64.b64encode(raw).decode())
        self.assertTrue(result['custom_photo'])
        profile = api._profile_for(self.portal)
        before = profile.avatar_key
        self.assertEqual(api._ser_member(member)['avatar_key'], before)
        # Saving an older profile form preserves an existing photo.
        api._op_profile_save(**values)
        self.assertEqual(profile.avatar_key, before)
        with self.assertRaises(UserError):
            api._op_profile_save(**values, avatar='not a photo')
        self.assertEqual(profile.avatar_key, before)
        url = f'/huddle/avatar/{member.id}?v={before}'
        self.authenticate(self.owner.login, self.password)
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response.headers['Cache-Control'])
        with Image.open(io.BytesIO(response.content)) as image:
            self.assertEqual((image.format, image.size), ('PNG', (256, 256)))
        self.authenticate(self.outsider.login, self.password)
        self.assertEqual(self.url_open(url).status_code, 404)
        self.assertFalse(api._op_profile_save(**values, avatar=False)['custom_photo'])
        self.assertFalse(profile.avatar)

    def test_05_files(self):
        row=self.api._op_messages(self.room)[0]['id']
        file=self.env['ir.attachment'].sudo().create({
            'name':'DEMO.txt','raw':b'DEMO file','res_model':'pb.huddle.message','res_id':row})
        self.api._rows('message').browse(row).attachment_ids=[Command.link(file.id)]
        self.authenticate(self.outsider.login,self.password)
        self.assertEqual(self.url_open('/huddle/file/%s'%file.id).status_code,404)
        self.authenticate(self.portal.login,self.password)
        self.assertEqual(self.url_open('/huddle/file/%s'%file.id).content,b'DEMO file')
        download=self.url_open('/huddle/file/%s?download=1'%file.id)
        self.assertEqual(download.content,b'DEMO file')
        self.assertIn('no-store',download.headers['Cache-Control'])
        self.assertIn('attachment',download.headers['Content-Disposition'])
        file2=self.env['ir.attachment'].sudo().create({'name':'DEMO unattached','raw':b'DEMO'})
        self.assertEqual(self.url_open('/huddle/file/%s'%file2.id).status_code,404)

    def csrf(self):
        res=self.url_open('/huddle')
        import re
        return re.search(r'csrf_token:\s*"([^"]+)"',res.text)[1]

    def test_06_upload(self):
        for user,allowed in ((self.outsider,False),(self.portal,True)):
            self.authenticate(user.login,self.password)
            token=self.csrf()
            for path,part in [('upload','file'),('voice','audio')]:
                target='/huddle/'+path
                args={'room_id':str(self.room),'duration':'2','client_uid':'00000000-0000-4000-a000-000000000001'}
                def send(body,name,csrf):
                    data=dict(args)
                    if csrf:data['csrf_token']=token
                    return self.url_open(target,data=data,files={part:(name,body)},timeout=60)
                self.assertEqual(send(b'DEMO','DEMO.txt',False).status_code,400)
                self.assertEqual(send(b'<html>DEMO</html>','DEMO.html',True).status_code,400 if allowed else 403)
                if allowed:
                    self.assertEqual(send(b'x'*(FILE_BYTES+1),'DEMO.txt',True).status_code,400)

    def test_09_33_34_public_assets(self):
        result=self.url_open('/huddle/manifest.webmanifest')
        self.assertEqual(result.status_code,200)
        manifest=result.json()
        self.assertEqual(manifest['start_url'],'/huddle')
        self.assertEqual(manifest['scope'],'/huddle')
        self.assertEqual(manifest['display'],'standalone')
        self.assertEqual(len(manifest['icons']),4)
        for icon in manifest['icons']:
            self.assertEqual(self.url_open(icon['src']).content[:8],b'\x89PNG\r\n\x1a\n')
        sw=self.url_open('/huddle/service-worker.js')
        self.assertEqual(sw.status_code,200)
        self.assertEqual(sw.headers['Service-Worker-Allowed'],'/huddle')
        self.assertNotIn('DEMO Private Room',sw.text+result.text)

    def test_17_18_landing(self):
        self.authenticate(self.portal.login,self.password)
        res=self.url_open('/my',allow_redirects=False)
        self.assertIn(res.status_code,(302,303))
        self.assertEqual(urlsplit(res.headers['location']).path,'/huddle')
        from ..controllers.landing import HuddleLanding
        from odoo.addons.http_routing.tests.common import MockRequest
        with MockRequest(self.env) as mock_request:
            mock_request.session = self.session
            controller=HuddleLanding()
            self.assertEqual(controller._login_redirect(self.portal.id,'/bizapp'),'/huddle')
            self.assertEqual(controller._login_redirect(self.portal.id,'/huddle#task/5'),'/huddle#task/5')

    def test_35_36_page(self):
        self.authenticate(self.outsider.login,self.password)
        response=self.url_open('/huddle')
        self.assertEqual(response.status_code,200)
        self.assertNotIn('DEMO Private Room',response.text)
        for link in html.fromstring(response.content).xpath('//@src|//@href'):
            self.assertFalse(urlsplit(link).netloc,link)
        self.assertFalse(self.api.with_user(self.outsider)._op_boot()['rooms'])

    def test_37_white_label(self):
        import ast, re
        root=Path(__file__).resolve().parents[1]
        manifest=ast.literal_eval((root/'__manifest__.py').read_text())
        words=[manifest['name'],manifest['summary']]
        for folder in ('views','static/src','models','controllers','data'):
            for path in (root/folder).rglob('*'):
                if path.suffix not in ('.js','.py','.xml'):continue
                data=path.read_text()
                words.extend(re.findall(r'''(?:_t|_|\bt)\(\s*["']([^"'\n]*)''',data))
                if path.suffix=='.xml':
                    words.extend(re.findall(r'>([^<>]+)<',data))
        self.assertFalse([s for s in words if 'odoo' in s.lower() and 'window.odoo' not in s])

    def test_chat_hold_actions_and_multiline_draft(self):
        from uuid import uuid4

        self.owner.login = self.password
        self.api._op_room_save(self.room, 'DEMO Private Room', 'Australia/Sydney', False)
        self.api._op_post(self.room, str(uuid4()), 'DEMO hello')
        self.browser_js('/huddle', r"""
            (async () => {
                const q = s => document.querySelector(s);
                const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
                const check = (ok, name) => { if (!ok) throw new Error(name); };
                const box = q('.hud-compose-row textarea');
                const height = box.offsetHeight;
                const draft = async value => {
                    box.value = value;
                    box.dispatchEvent(new Event('input', {bubbles: true}));
                    await wait(120);
                    return box.offsetHeight;
                };
                check(await draft('first\nsecond') > height && box.scrollHeight <= box.clientHeight, 'two visible lines');
                check(await draft('DEMO '.repeat(180)) > height && box.scrollHeight > box.clientHeight, 'wrap and cap');
                check(await draft('') === height, 'shrink after clearing');
                const button = q('.mine .hud-more');
                check(button.offsetWidth && getComputedStyle(button).visibility === 'visible', 'visible before tap');
                const target = q('.mine .hud-bubble');
                const finger = new Touch({identifier: 1, target, clientX: 100, clientY: 200});
                const touch = type => target.dispatchEvent(new TouchEvent(type, {
                    touches: type === 'touchend' ? [] : [finger], changedTouches: [finger],
                    bubbles: true, cancelable: true,
                }));
                touch('touchstart');
                await wait(700);
                check(!touch('touchend'), 'release must not tap through');
                await wait(120);
                check(q('.hud-message-sheet .hud-react-grid button'), 'picker on hold');
                const actions = [...document.querySelectorAll('.hud-message-sheet .hud-line')];
                check(actions.slice(0, 3).map(b => b.textContent).join() === 'Reply,Edit,Remove', 'own actions');
                console.log('test successful');
            })().catch(error => console.error(error.message));
        """, ready="!!document.querySelector('.mine .hud-more')", login=self.password, timeout=100)

    def test_50_51_53_today_progress_order_and_members(self):
        from datetime import timedelta
        from odoo import fields
        # browser_js signs in using the login as the password. This identifier is
        # generated for a disposable test transaction and is never reused.
        self.owner.login = self.password
        me = self.api._member(self.room)
        other = me.room_id.member_ids - me
        today = fields.Date.context_today(me.with_context(tz=me.room_id.tz))
        empty = self.api._op_state(self.room)['records']['task']
        self.assertEqual(empty, [])
        for name, owner, day in (
            ('DEMO undated',me,False), ('DEMO future',me,str(today+timedelta(days=2))),
            ('DEMO late',me,str(today-timedelta(days=1))), ('DEMO complete',other,False),
        ):
            task = self.api._op_task_save(self.room,name,owner.id,day)
        self.api._op_task_done(self.room,task['id'])
        self.browser_js('/huddle', """
            const find = name => [...document.querySelectorAll('button')].find(b => b.innerText === name);
            find('Today').click();
            setTimeout(() => {
                const page = document.querySelector('.hud-scroll');
                const names = [...page.querySelectorAll('.hud-record-row .hud-row-label strong')].map(el => el.textContent);
                if (JSON.stringify(names) !== JSON.stringify(['DEMO late','DEMO future','DEMO undated'])) {
                    throw new Error('Yours did not sort by late, dated and undated');
                }
                // Since P10 the ring counts the current member’s tasks as lead or helper.
                if (!page.querySelector('.hud-hero').textContent.includes('0 of 3 tasks done') ||
                    page.querySelector('.hud-progress b').textContent !== '0%') throw new Error('Wrong personal ring');
                const people = [...page.querySelectorAll('.hud-bar-link')];
                if (!people.some(p => p.textContent.includes('0 of 3 done') && p.querySelector('.late')) ||
                    !people.some(p => p.textContent.includes('1 of 1 done'))) throw new Error('Wrong member totals');
                console.log('test successful');
            }, 150);
        """, ready="!!document.querySelector('.hud-room-head')", login=self.password, timeout=100)

    def test_81_to_87_voice_files_and_write_up(self):
        from datetime import timedelta
        from uuid import uuid4
        from unittest.mock import patch
        from odoo import fields

        self.authenticate(self.owner.login, self.password)
        token = self.csrf()
        webm = b'\x1aE\xdf\xa3\x9fB\x82\x84webm' + bytes(50)
        mp4 = b'\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42' + bytes(50)

        def upload(raw=webm, name='DEMO.webm', duration=2, private=False):
            data = dict(room_id=self.room, client_uid=str(uuid4()), duration=str(duration),
                        off_record=str(private).lower(), csrf_token=token)
            return self.url_open('/huddle/voice', data=data, files={'audio': (name, raw)})

        ai = type(self.env['pb.huddle.ai'])
        with patch.object(ai, '_call_audio') as audio, patch.object(ai, '_call_chat') as chat, \
                patch.object(ai, '_call_tools') as read:
            def write(note):
                return self.api._dispatch('write_up', {'room_id': self.room, 'message_id': note['id']})
            def player(note, **opts):
                return self.url_open('/huddle/file/%s' % note['sound'], **opts)

            for raw, name, seconds in [(b'DEMO text', 'DEMO.mp4', 2), (webm, 'DEMO.webm', 0.5),
                                       (webm, 'DEMO.webm', 186)]:
                self.assertEqual(upload(raw, name, seconds).status_code, 400)
            english = upload().json()
            self.assertEqual(english['voice_state'], 'waiting')
            ranged = player(english, headers={'Range': 'bytes=0-3'})
            self.assertEqual(ranged.status_code, 206)
            self.assertEqual(ranged.content, webm[:4])
            audio.return_value = 'DEMO hello'
            chat.return_value = '{"language":"English","code":"en","english":"ignored"}'
            done = write(english)
            self.assertEqual((done['spoken'], done['english'], done['body']), ('DEMO hello',) * 3)
            self.assertEqual((done['voice_state'], done['ai_state'], done['duration']), ('done', 'waiting', 2))
            self.assertFalse(done['sound'])
            self.assertEqual((audio.call_count, chat.call_count), (1, 1))
            self.assertEqual(player(english).status_code, 404)

            other = upload(mp4, 'DEMO.mp4').json()
            audio.return_value = 'DEMO नमस्ते'
            chat.return_value = '{"language":"Hindi","code":"hi","english":"DEMO hello"}'
            result = write(other)
            self.assertEqual((result['lang_code'], result['spoken'], result['body']),
                             ('hi', 'DEMO नमस्ते', 'DEMO hello'))
            self.assertEqual(audio.call_args.args[-1], 'voice.mp4')

            failed = upload().json()
            audio.return_value = None
            self.assertEqual(write(failed)['voice_state'], 'failed')
            self.assertEqual(player(failed).content, webm)
            self.assertFalse(self.api._rows('message').browse(failed['id']).voice_empty_until)
            audio.return_value = ''
            empty = write(failed)
            self.assertEqual(empty['voice_state'], 'empty')
            expires = fields.Datetime.to_datetime(empty['expires_at'])
            self.assertLess(abs(expires - fields.Datetime.now() - timedelta(days=3)), timedelta(seconds=10))
            self.assertEqual(write(failed)['expires_at'], empty['expires_at'])
            self.assertEqual(player(failed).content, webm)
            row = self.api._rows('message').browse(failed['id'])
            row.voice_empty_until = fields.Datetime.now() - timedelta(seconds=1)
            self.assertEqual(player(failed).status_code, 404)
            self.assertIn(self.url_open('/web/content/%s' % failed['sound']).status_code, (403, 404))
            from odoo.exceptions import AccessError
            with self.assertRaises(AccessError):
                row.audio_attachment_id.with_user(self.owner).read(['raw'])
            previous = audio.call_count
            self.assertEqual(write(failed)['voice_state'], 'expired')
            self.assertEqual(audio.call_count, previous)
            self.assertFalse(row.audio_attachment_id)

            pending = upload().json()
            self.assertEqual(write(pending)['voice_state'], 'empty')
            audio.return_value = 'DEMO nonempty'
            attachment_cls = type(self.env['ir.attachment'])
            with self.assertRaises(RuntimeError), self.env.cr.savepoint(), \
                    patch.object(attachment_cls, 'unlink', side_effect=RuntimeError('DEMO rollback')):
                write(pending)
            self.assertEqual(player(pending).status_code, 200)
            self.assertEqual(write(pending)['voice_state'], 'done')
            self.assertEqual(player(pending).status_code, 404)

            swept = upload().json()
            audio.return_value = ' '
            self.assertEqual(write(swept)['voice_state'], 'empty')
            sweep_row = self.api._rows('message').browse(swept['id'])
            sweep_row.voice_empty_until = fields.Datetime.now() - timedelta(seconds=2)
            self.api._cron_sweep()
            self.assertFalse(sweep_row.audio_attachment_id)
            self.assertEqual(sweep_row.voice_state, 'expired')
            private = upload(private=True).json()
            audio.reset_mock()
            chat.reset_mock()
            self.assertEqual(write(private)['voice_state'], 'skipped')
            self.assertEqual(player(private).status_code, 200)
            self.api._op_room_save(self.room, 'DEMO Private Room', 'Australia/Sydney', False)
            switched_off = upload().json()
            self.assertEqual(write(switched_off)['voice_state'], 'skipped')
            self.assertEqual(player(switched_off).status_code, 200)
            self.api._op_room_save(self.room, 'DEMO Private Room', 'Australia/Sydney', True)
            self.assertEqual(write(switched_off)['voice_state'], 'skipped')
            for text, hidden in [('DEMO private text', True), ('DEMO public text', False)]:
                note = self.api._op_post(self.room, str(uuid4()), text, off_record=hidden)
                translated = self.api._op_translate(self.room, note['id'])
                if hidden:
                    chat.assert_not_called()
                else:
                    self.assertTrue(translated['body_en'])
            audio.assert_not_called()
            read.assert_not_called()

    def test_phone_start_and_version_are_consistent(self):
        self.authenticate(self.owner.login,self.password)
        page = self.url_open('/huddle')
        doc = html.fromstring(page.content)
        version = self.url_open('/huddle/version')
        build = doc.get_element_by_id('huddle-root').get('data-build')
        self.assertTrue(build)
        self.assertEqual(page.headers['X-Huddle-Version'],build)
        self.assertEqual(page.headers['X-Huddle-User'],str(self.owner.id))
        self.assertEqual(version.json(),{'version':build,'uid':self.owner.id})
        self.assertIn('no-store',version.headers['Cache-Control'])
        self.assertLess(page.text.index('id="hud-start"'),page.text.index('pb_huddle.assets_app'))
        self.assertIn(build,self.url_open('/huddle/service-worker.js').text)
        self.assertIn('Try again',doc.get_element_by_id('hud-again').text_content())

    def test_public_recovery_is_anonymous_and_self_contained(self):
        page = self.url_open('/huddle/reconnect')
        self.assertEqual(page.status_code,200)
        self.assertNotIn('DEMO Private Room',page.text)
        self.assertNotIn('session_info',page.text)
        self.assertNotIn('data-member-uid',page.text)
        doc = html.fromstring(page.content)
        self.assertFalse(doc.xpath('//@src|//@href'))
        self.assertEqual(doc.find('body').get('data-reconnect'),'1')
        self.assertIn('hud-again',page.text)

    def test_startup_paints_before_bundles(self):
        self.authenticate(self.owner.login,self.password)
        page = self.url_open('/huddle')
        doc = html.fromstring(page.content)
        self.assertTrue(doc.xpath('//template[@id="hud-bundles"]//script[@src]'))
        self.assertTrue(doc.xpath('//template[@id="hud-bundles"]//link[@rel="stylesheet"]'))
        self.assertFalse(doc.xpath('//head/script[@src]|//head/link[@rel="stylesheet"]'))
        self.assertIn('requestAnimationFrame(start)',page.text)
        self.assertIn('failed("empty")',page.text)
