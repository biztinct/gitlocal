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

    def test_05_files(self):
        row=self.api._op_messages(self.room)[0]['id']
        file=self.env['ir.attachment'].sudo().create({
            'name':'DEMO.txt','raw':b'DEMO file','res_model':'pb.huddle.message','res_id':row})
        self.api._rows('message').browse(row).attachment_ids=[Command.link(file.id)]
        self.authenticate(self.outsider.login,self.password)
        self.assertEqual(self.url_open('/huddle/file/%s'%file.id).status_code,404)
        self.authenticate(self.portal.login,self.password)
        self.assertEqual(self.url_open('/huddle/file/%s'%file.id).content,b'DEMO file')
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
                if (!page.querySelector('.hud-hero').textContent.includes('1 of 4 tasks done') ||
                    page.querySelector('.hud-progress b').textContent !== '25%') throw new Error('Wrong overall ring');
                const people = [...page.querySelectorAll('.hud-bar-link')];
                if (!people.some(p => p.textContent.includes('0 of 3 done') && p.querySelector('.late')) ||
                    !people.some(p => p.textContent.includes('1 of 1 done'))) throw new Error('Wrong member totals');
                console.log('test successful');
            }, 150);
        """, ready="!!document.querySelector('.hud-room-head')", login=self.password, timeout=100)
