from datetime import timedelta
from uuid import uuid4
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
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
        self.assertEqual(operations, set(self.api._PUBLIC) - {'boot', 'state', 'messages', 'sync'})
