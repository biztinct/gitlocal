from datetime import datetime, timedelta
from uuid import uuid4
from unittest.mock import patch

from ..models.api import HuddleAPI
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'huddle')
class TestRoom(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.api = cls.env['pb.huddle.api']
        users = cls.env['res.users'].sudo().with_context(no_reset_password=True)
        def user(label, group):
            return users.create({'name': 'DEMO '+label, 'login': 'demo-huddle-'+label.lower()+'@example.invalid',
                                 'group_ids': [Command.set([cls.env.ref(group).id])]})
        cls.admin = user('Creator', 'base.group_system')
        cls.other = user('Colleague', 'base.group_user')
        cls.stranger = user('Guest', 'base.group_user')
        cls.sysadmin = user('Administrator', 'base.group_system')
        cls.room = cls.api.with_user(cls.admin)._dispatch('room_create', {'name': 'DEMO Chat'})['id']
        cls.api.with_user(cls.admin)._dispatch('member_add', {'room_id': cls.room, 'user_id': cls.other.id})
        cls.me = cls.api._rows('member').search([('room_id', '=', cls.room), ('user_id', '=', cls.admin.id)])
        cls.member = cls.api._rows('member').search([('room_id', '=', cls.room), ('user_id', '=', cls.other.id)])

    def do(self, operation, user=None, **args):
        return self.api.with_user(user or self.admin)._dispatch(operation, dict(room_id=self.room, **args))

    def test_reusable_room_qr_lifecycle(self):
        from urllib.parse import urlsplit

        self.assertFalse(self.do('room_qr')['enabled'])
        url = self.do('room_qr', action='enable')['url']
        token = urlsplit(url).fragment
        links = self.env['pb.huddle.join.link']
        self.assertEqual(links._resolve(token).room_id.id, self.room)
        self.assertEqual(url, self.do('room_qr', action='enable')['url'])
        for person in (self.other, self.stranger, self.sysadmin):
            with self.assertRaises(AccessError):
                self.do('room_qr', user=person)
            self.assertFalse(links.with_user(person).has_access('read'))
        self.assertFalse(self.do('room_qr', action='off')['enabled'])
        self.assertFalse(links._resolve(token))
        self.assertNotEqual(url, self.do('room_qr', action='enable')['url'])

    def test_join_verifies_email_before_signup(self):
        from unittest.mock import patch
        from urllib.parse import urlsplit

        token = urlsplit(self.do('room_qr', action='enable')['url']).fragment
        link = self.env['pb.huddle.join.link']._locked(token)
        checks = self.env['pb.huddle.join.check'].sudo()
        email = 'demo-room-qr@example.invalid'
        with patch('secrets.randbelow', return_value=12345678):
            check = checks._issue(link, email, 'Demo', 'River', 'demo')
        self.assertFalse(self.env['res.users'].search([('login', '=', email)]))
        mail = self.env['mail.mail'].search([('model', '=', check._name), ('res_id', '=', check.id)], limit=1)
        self.assertIn('12345678', mail.body_html)
        self.assertFalse(check._consume(link, '00000000'))
        self.assertTrue(check._consume(link, '12345678'))
        self.assertFalse(check._consume(link, '12345678'))
        self.assertEqual(urlsplit(check._signup_url()).path, '/web/signup')
        user = self.env['res.users'].search([('login', '=', email)])
        self.assertTrue(user.share)
        self.assertFalse(user.has_group('base.group_user'))
        self.assertNotIn(user, link.room_id.active_user_ids)
        self.assertEqual(self.api._own_profile_values(user)['last_name'], 'River')
        existing = checks._issue(link, self.other.login, 'Other', '', 'demo')
        self.assertEqual(urlsplit(existing._signup_url()).path, '/web/login')

    def test_personal_profile_fields_and_privacy(self):
        profile = self.do('profile_get', user=self.other)
        self.assertEqual((profile['first_name'], profile['last_name']), ('DEMO', 'Colleague'))
        values = dict(first_name='Demo', last_name='Family Name', skills=['Data analysis', 'data analysis'],
                      domains=['technical', 'hr'])
        saved = self.do('profile_save', user=self.other, **values)
        self.assertEqual(saved['skills'], ['Data analysis'])
        self.assertEqual(saved['domains'], ['technical','hr'])
        self.assertEqual(saved['email'], profile['email'])
        self.assertEqual(self.other.name, 'Demo Family Name')
        self.assertEqual(self.do('profile_get', user=self.other), saved)
        self.assertEqual(self.do('profile_get')['skills'], [])
        with self.assertRaises(AccessError):
            self.do('profile_get', user=self.stranger)
        with self.assertRaises(AccessError):
            self.do('profile_save', user=self.stranger, **values)
        with self.assertRaises(TypeError):
            self.do('profile_save', user=self.other, email='demo-else@example.invalid', **values)
        with self.assertRaises(TypeError):
            self.do('profile_save', user=self.other, user_id=self.admin.id, **values)
        with self.assertRaises(UserError):
            self.do('profile_save', user=self.other, **dict(values, domains=['invalid']))
        self.assertFalse(self.env['pb.huddle.profile'].with_user(self.other).has_access('read'))
        self.assertEqual(self.do('profile_save', user=self.other, **dict(values, skills=[], domains=[]))['domains'], [])

    def test_profile_qr_in_new_and_existing_invites(self):
        import ast
        import io
        from urllib.parse import urlsplit, parse_qs
        import qrcode

        new = self.do('member_invite', name='DEMO Invite', email='demo-qr@example.invalid')
        added = self.do('member_add', user_id=self.stranger.id, notify=True)
        for user in (self.api._rows('member').browse(new['id']).user_id, self.stranger):
            mail = self.env['mail.mail'].sudo().search([('model','=','res.users'),('res_id','=',user.id)],limit=1)
            self.assertTrue(mail)
            header = ast.literal_eval(mail.headers)
            link = header['X-Payobook-Huddle-Invite']
            if user == self.stranger:
                self.assertEqual(urlsplit(link).path, '/huddle')
                self.assertEqual(parse_qs(urlsplit(link).query), {'profile':['1']})
            else:
                self.assertEqual(parse_qs(urlsplit(link).query)['redirect'], ['/huddle?profile=1'])
            message = self.env['ir.mail_server']._build_email__(
                email_from='demo@example.invalid', email_to=['demo-qr@example.invalid'], subject=mail.subject,
                body=mail._prepare_outgoing_body(), subtype='html', headers=header)
            self.assertNotIn('X-Payobook-Huddle-Invite', message)
            html = message.get_body(preferencelist=('html',)).get_content()
            self.assertIn('cid:huddle-profile@payobook', html)
            parts = [part for part in message.walk() if part.get('Content-ID')=='<huddle-profile@payobook>']
            self.assertEqual(len(parts), 1)
            self.assertEqual(parts[0].get_content_disposition(), 'inline')
            expected = qrcode.QRCode(box_size=5, border=4)
            expected.add_data(link)
            png = io.BytesIO()
            expected.make_image().save(png, format='PNG')
            self.assertEqual(parts[0].get_payload(decode=True), png.getvalue())
        self.assertTrue(added['id'])

    def post(self, body='DEMO message', **kw):
        uid=kw.pop('client_uid', str(uuid4()))
        return self.do('post', client_uid=uid, body=body, **kw)

    def test_01_03_04_10_private_until_joined(self):
        # The membership check must precede validation of content arguments.
        from inspect import signature
        for who in (self.stranger, self.sysadmin):
            for operation in self.api._PUBLIC:
                if operation in {'boot','room_create','admin_join'}:
                    continue
                with self.subTest(operation=operation, user=who.id):
                    args={n: 1 for n,p in signature(getattr(self.api,'_op_'+operation)).parameters.items()
                          if n!='room_id' and p.default==p.empty}
                    with self.assertRaises(AccessError):
                        self.do(operation, who, **args)
        for method in ('sudo','write','_op_boot','unlink','__class__'):
            with self.assertRaises(AccessError):
                self.api.with_user(self.other)._dispatch(method,{})
        boot=self.api.with_user(self.sysadmin)._dispatch('boot',{})
        self.assertIn({'id': self.room, 'name':'DEMO Chat'},boot['joinable'])
        self.assertFalse(boot['rooms'])
        with self.assertRaises(AccessError):
            self.do('admin_join',self.stranger)
        self.do('admin_join',self.sysadmin)
        state=self.do('state',self.sysadmin)
        self.assertEqual(state['me']['role'],'admin')
        self.assertIn('joined as a Payobook administrator',state['messages'][0]['body'])
        self.do('admin_join',self.sysadmin)
        self.do('leave',self.sysadmin)
        with self.assertRaises(AccessError):
            self.do('state',self.sysadmin)

    def test_02_model_rights(self):
        for name in self.env.registry.models:
            if not name.startswith('pb.huddle.') or self.env[name]._abstract:
                continue
            model=self.env[name]
            with self.subTest(name=name):
                for who in (self.stranger,self.sysadmin):
                    rows=model.with_user(who)
                    if rows.has_access('read'):
                        self.assertFalse(rows.search([]))
                    else:
                        with self.assertRaises(AccessError):
                            rows.search_read([])
                for mode in ('write','create','unlink'):
                    self.assertFalse(model.with_user(self.other).has_access(mode))

    def test_07_08_poke_and_members(self):
        with patch.object(type(self.env['bus.bus']), '_sendone', autospec=True) as notify:
            self.post()
            recipients=[]
            for args,kw in notify.call_args_list:
                if args[2]=='pb_huddle/poke':
                    self.assertEqual(set(args[3]), {'room','cursor'})
                    recipients.append(args[1].id)
            self.assertEqual(set(recipients), {self.admin.partner_id.id,self.other.partner_id.id})
        for member in self.do('state')['members']:
            self.assertFalse({'login','email'} & member.keys())

    def test_11_create(self):
        with self.assertRaises(AccessError):
            self.api.with_user(self.stranger)._dispatch('room_create',{'name':'DEMO closed'})
        self.stranger.group_ids=[Command.link(self.env.ref('pb_hr_payroll_base.group_payroll_super_admin').id)]
        self.assertTrue(self.api.with_user(self.stranger)._dispatch('room_create',{'name':'DEMO payroll'})['id'])

    def test_12_13_invites(self):
        email='demo-invited@example.invalid'
        result=self.do('member_invite',name='DEMO Invited',email=email)
        self.assertIn('/web/signup?',result['link'])
        invited=self.api._rows('member').browse(result['id']).user_id
        self.assertTrue(invited.share)
        self.assertEqual(set(invited.group_ids.ids),{self.env.ref('base.group_portal').id,self.env.ref('pb_huddle.group_huddle_member').id})
        mail=self.env['mail.mail'].sudo().search([('model','=','res.users'),('res_id','=',invited.id)],limit=1)
        self.assertTrue(mail)
        self.assertNotIn('odoo',(mail.subject+mail.body_html).lower())
        count=self.api._rows('member').search_count([])
        self.assertTrue(self.do('member_invite',name='DEMO Invited',email=email)['exists'])
        self.assertEqual(self.api._rows('member').search_count([]),count)
        self.assertIn('link',self.do('invite_link',member_id=result['id'],resend=True))
        invited.partner_id.signup_cancel()
        with self.assertRaises(UserError):
            self.do('invite_link',member_id=result['id'],resend=True)

    def test_14_15_16_members(self):
        for operation,args in [('member_invite',{'name':'DEMO','email':'demo@example.invalid'}),
                               ('member_remove',{'member_id':self.me.id}),
                               ('member_role',{'member_id':self.member.id,'role':'admin'}),
                               ('room_save',{'name':'DEMO','tz':'UTC','ai_on':False})]:
            with self.assertRaises(AccessError):
                self.do(operation,self.other,**args)
        with self.assertRaises(UserError): self.do('leave')
        with self.assertRaises(UserError): self.do('member_role',member_id=self.me.id,role='member')
        self.do('member_remove', member_id=self.member.id)
        self.assertTrue(self.other.active)
        self.assertNotIn(self.env.ref('pb_huddle.group_huddle_member'), self.other.group_ids)
        with self.assertRaises(AccessError): self.do('state',self.other)
        self.do('member_add',user_id=self.other.id)
        self.assertTrue(self.member.active)

    def test_19_20_21_27_post(self):
        uid=str(uuid4()); text='<b>DEMO literal text</b>'
        first=self.post(text,client_uid=uid)
        self.assertEqual(first['body'],text)
        self.assertEqual(first['id'],self.post(text,client_uid=uid)['id'])
        for body in ('',' ','x'*4001):
            with self.assertRaises(UserError): self.post(body)
        self.do('room_save',name='DEMO Chat',tz='UTC',ai_on=False)
        private=self.post()
        self.do('room_save',name='DEMO Chat',tz='UTC',ai_on=True)
        self.assertTrue(self.api._rows('message').browse(private['id']).ai_excluded)

    def test_22_23_edits(self):
        row=self.post()
        with self.assertRaises(AccessError): self.do('edit',self.other,message_id=row['id'],body='DEMO')
        with self.assertRaises(AccessError): self.do('remove',self.other,message_id=row['id'])
        self.assertTrue(self.do('edit',message_id=row['id'],body='DEMO edit')['edited'])
        self.env.cr.execute('UPDATE pb_huddle_message SET create_date=%s WHERE id=%s',
                            [fields.Datetime.now()-timedelta(minutes=16),row['id']])
        self.api._rows('message').invalidate_model(['create_date'])
        with self.assertRaises(UserError): self.do('edit',message_id=row['id'],body='DEMO late')
        removed=self.do('remove',message_id=row['id'])
        self.assertTrue(removed['removed']);self.assertEqual(removed['body'],'')

    def test_24_31_room_boundaries(self):
        foreign=self.api.with_user(self.admin)._op_room_create('DEMO Other')['id']
        msg=self.api.with_user(self.admin)._op_post(foreign,str(uuid4()),'DEMO second')
        with self.assertRaises(AccessError): self.post(reply_to_id=msg['id'])
        feed=self.do('sync',cursor=0)
        self.assertNotIn(msg['id'],[m['id'] for m in feed['changed']['message']])

    def test_25_file_ownership(self):
        pending=self.api._rows('upload').create({'room_id':self.room,'member_id':self.me.id})
        file=self.env['ir.attachment'].sudo().create({'name':'DEMO.txt','raw':b'DEMO',
                  'res_model':pending._name,'res_id':pending.id})
        pending.attachment_id=file
        with self.assertRaises(AccessError):
            self.do('post',self.other,client_uid=str(uuid4()),attachment_ids=[file.id])
        msg=self.post('',attachment_ids=[file.id])
        self.assertEqual(msg['files'][0]['id'],file.id)
        with self.assertRaises(AccessError): self.post('',attachment_ids=[file.id])
        self.do('remove',message_id=msg['id'])
        self.assertFalse(file.exists())

    def test_26_28_29_30_32_feed(self):
        initial=self.do('state')['cursor']
        ids=[self.post()['id'] for _ in range(52)]
        latest=self.do('messages',limit=500)
        self.assertEqual([m['id'] for m in latest],ids[-1:1:-1])
        self.post()
        previous=self.do('messages',before_id=latest[-1]['id'])
        self.assertEqual([m['id'] for m in previous[:2]],ids[1::-1])
        self.do('edit',message_id=ids[-1],body='DEMO edited')
        sync=self.do('sync',cursor=initial)
        self.assertEqual(len(sync['changed']['message']),53)
        self.assertIn('DEMO edited',[r['body'] for r in sync['changed']['message']])
        self.do('seen',message_id=ids[-1]);self.do('seen',message_id=ids[0])
        self.assertEqual(self.me.last_seen_message_id.id,ids[-1])
        self.api._rows('change').search([('room_id','=',self.room),('id','<=',initial)]).unlink()
        self.assertTrue(self.do('sync',cursor=initial)['reload'])

    def test_28_each_room_mutation_advances_the_feed(self):
        changes = self.api._rows('change')
        operations = set()

        def check(operation, user=None, **args):
            before = changes.search([], order='id desc', limit=1).id or 0
            result = self.do(operation, user, **args)
            room = result['id'] if operation == 'room_create' else self.room
            self.assertTrue(changes.search_count([('room_id', '=', room), ('id', '>', before)]), operation)
            operations.add(operation)
            return result

        check('admin_join', self.sysadmin)
        check('room_save', name='DEMO Updated', tz='UTC', ai_on=True)
        invite = check('member_invite', name='DEMO New', email='demo-feed@example.invalid')
        check('invite_link', member_id=invite['id'], resend=True)
        check('prefs_save', alert_mode='none', voice_lang='spoken')
        check('member_role', member_id=self.member.id, role='admin')
        check('member_remove', member_id=self.member.id)
        check('member_add', user_id=self.other.id)
        post = check('post', client_uid=str(uuid4()), body='DEMO posted')
        check('edit', message_id=post['id'], body='DEMO edited')
        check('seen', self.other, message_id=post['id'])
        check('remove', message_id=post['id'])
        check('leave', self.other)
        room = self.api.with_user(self.admin)._op_room_create('DEMO Additional')
        self.assertTrue(changes.search_count([('room_id', '=', room['id']), ('model', '=', 'room')]))
        operations.add('room_create')
        self.assertEqual(operations, set(HuddleAPI._PUBLIC) - {'boot', 'state', 'messages', 'sync'})

    def test_38_39_40_task_owner_and_completion(self):
        with self.assertRaises(UserError):
            self.do('task_save',name='',owner_id=self.me.id)
        with self.assertRaises(AccessError):
            self.do('task_save',name='DEMO task',owner_id=False)
        self.do('room_save',name='DEMO Sydney',tz='Australia/Sydney',ai_on=False)
        actual_day = fields.Date.context_today
        for hour, expected_late in [(12, False), (13, True)]:
            # Midnight in Sydney on 4 December is 13:00 UTC on 3 December.
            instant = datetime(2026, 12, 3, hour)
            with patch.object(fields.Date, 'context_today', lambda record: actual_day(record, instant)):
                task = self.do('task_save', name='DEMO task', owner_id=self.me.id, day='2026-12-03')
                self.assertEqual(task['late'], expected_late)
        done=self.do('task_done',task_id=task['id'],done=True)
        self.assertEqual(done['done_by'],self.me.id)
        self.assertTrue(done['done_at'])
        self.assertIn('finished',self.do('messages')[0]['body'])
        reopened=self.do('task_done',task_id=task['id'],done=False)
        self.assertFalse(reopened['done_at'])
        self.assertFalse(reopened['done_by'])
        self.do('member_remove',member_id=self.member.id)
        with self.assertRaises(UserError):
            self.do('task_save',name='DEMO former member',owner_id=self.member.id)

    def test_41_dates(self):
        for invalid in ('', '2026-15-03'):
            with self.assertRaises(UserError):
                self.do('event_save',name='DEMO date',day=invalid)
        event=self.do('event_save',name='DEMO date',day='2026-12-14',time='10:30')
        self.assertEqual(set(event['attendee_ids']),{self.me.id,self.member.id})
        self.do('event_remove',event_id=event['id'])
        self.assertFalse(self.do('state')['records']['event'])

    def test_42_43_44_decision_record(self):
        source=self.post()
        row=self.do('decision_add',self.other,text='DEMO January',source_message_id=source['id'])
        self.assertEqual(set(row['agree_ids']),{self.me.id,self.member.id})
        record=self.api._rows('decision').browse(row['id'])
        with self.assertRaises(ValidationError):
            record.write({'text':'DEMO overwrite'})
        before=self.do('state')['cursor']
        self.do('decision_agree',decision_id=row['id'])
        self.assertEqual(self.do('state')['cursor'],before)
        with self.assertRaises(UserError):
            self.do('decision_replace', self.other, decision_id=row['id'], new_text=record.text)
        updated = self.do('decision_replace', self.other, decision_id=row['id'], new_text='DEMO February')
        self.assertEqual(updated['added_by'], self.member.id)
        self.assertEqual(updated['change_author_name'], self.other.name)
        self.assertEqual(updated['agree_ids'], [self.member.id])
        line = self.do('messages')[0]
        self.assertEqual(line['author'], self.member.id)
        self.assertIn(self.other.name, line['body'])
        self.assertIn('DEMO January', line['body'])
        self.assertIn('DEMO February', line['body'])
        self.assertEqual(record.replaced_at, updated['kept_at'])
        with self.assertRaises(UserError):
            self.do('decision_replace', decision_id=row['id'], new_text='DEMO stale change')
        self.assertEqual(updated['replaces_id'],row['id'])
        self.assertEqual(record.replaced_by_id.id,updated['id'])
        self.assertEqual(record.text,'DEMO January')
        self.assertEqual(record.state,'replaced')

    def test_45_46_brief_history(self):
        for value in ['DEMO first vision','DEMO revised vision']:
            self.do('brief_save',kind='vision',rows=[{'text':value}])
        current=self.do('state')['records']['brief']
        self.assertEqual([r['text'] for r in current],['DEMO revised vision'])
        history=self.do('brief_history',kind='vision')
        self.assertEqual([r['version'] for r in history],[2,1])
        with self.assertRaises(UserError):
            self.do('brief_save',kind='strategy',rows=[{'title':'DEMO','text':'DEMO'}]*8)
        self.assertEqual(len(self.do('brief_save',kind='strategy',rows=[{'title':'DEMO','text':'DEMO'}]*7)),7)
        self.do('brief_save', kind='strategy', rows=[])
        self.assertIn('strategy', self.do('state')['brief_kinds'])
        self.assertEqual(len(self.do('brief_history', kind='strategy')), 7)

    def test_47_48_49_goal_and_idea(self):
        goal=self.do('goal_save',name='DEMO Goal')
        idea=self.do('idea_save',text='DEMO Idea')
        task=self.do('idea_to_task',idea_id=idea['id'],name='DEMO Task',owner_id=self.me.id,goal_id=goal['id'])
        retry=self.do('idea_to_task',idea_id=idea['id'],name='DEMO Task',owner_id=self.me.id,goal_id=goal['id'])
        self.assertEqual(retry['id'],task['id'])
        self.assertEqual(self.api._rows('idea').browse(idea['id']).state,'task')
        self.do('goal_remove',goal_id=goal['id'])
        self.assertFalse(self.api._rows('task').browse(task['id']).goal_id)
        self.assertIn('removed',self.do('messages')[0]['body'])

    def test_52_catch_up_gap_and_dismiss(self):
        now=fields.Datetime.now()
        old=self.do('task_save',name='DEMO old',owner_id=self.me.id)
        self.api._rows('task').browse(old['id']).assigned_at=now-timedelta(days=3)
        self.me.last_seen_at=now-timedelta(hours=1)
        self.do('task_save',name='DEMO new',owner_id=self.me.id)
        self.assertFalse(self.do('catch_up'))
        self.me.last_seen_at=now-timedelta(hours=3)
        catch=self.do('catch_up')
        self.assertEqual(len(catch['task']),1)
        self.assertNotIn(old['id'],catch['task'])
        self.do('seen')
        self.assertEqual(self.do('catch_up')['since'],catch['since'])
        self.do('catch_up',dismiss=True)
        self.assertFalse(self.do('catch_up'))
