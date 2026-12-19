import base64
import json
from datetime import timedelta
from unittest.mock import Mock, patch
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged, TransactionCase
from odoo.addons.mail.tools.web_push import DeviceUnreachableError
from ..models.push import AlertsAPI, DeliverySession


@tagged('post_install', '-at_install', 'huddle')
class TestHuddleAlerts(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.author, cls.reader = cls.env['res.users'].with_context(no_reset_password=True).create([
            {'name':'DEMO Writer','login':'demo-alert-writer@example.invalid',
             'group_ids':[Command.set([cls.env.ref('base.group_system').id])]},
            {'name':'DEMO Reader','login':'demo-alert-reader@example.invalid',
             'group_ids':[Command.set([cls.env.ref('base.group_user').id])]}])
        cls.api = cls.env['pb.huddle.api'].with_user(cls.author)
        cls.room = cls.api._op_room_create('DEMO Alerts')['id']
        cls.api._op_member_add(cls.room,cls.reader.id)
        cls.reader_api = cls.api.with_user(cls.reader)
        cls.member = cls.reader_api._member(cls.room)
        cls.actor = cls.api._member(cls.room)
        for name in ('_call_chat','_call_tools','_call_audio'):
            guard = patch.object(type(cls.env['pb.huddle.ai']),name,return_value=None)
            guard.start()
            cls.addClassCleanup(guard.stop)

    def setUp(self):
        super().setUp()
        self.send_via_transport = AlertsAPI._send_push.__get__(self.api)
        sender = patch.object(type(self.api),'_send_push',autospec=True)
        self.sender = sender.start()
        self.addCleanup(sender.stop)

    def device(self, suffix='one'):
        encode = lambda b: base64.urlsafe_b64encode(b).decode().rstrip('=')
        return {'endpoint':'https://fcm.googleapis.com/fcm/send/demo-'+suffix,
                'p256dh':encode(bytes([4])+b'x'*64),'auth':encode(b'x'*16)}

    def alerts(self):
        return self.api._rows('alert').search([('member_id','=',self.member.id)])

    def post(self, body, private=False):
        return self.api._op_post(self.room,str(uuid4()),body,off_record=private)

    def test_96_table_and_97_actor_presence(self):
        for mode in ('mine','all','none'):
            self.member.alert_mode = mode
            self.post('Ordinary note')
            self.post('DEMO Reader, please check',True)
            task = self.api._op_task_save(self.room,'DEMO plan',self.member.id,anyway=True)
            dec = self.api._op_decision_add(self.room,'DEMO agreed')
            self.api._op_vote_start(self.room,dec['id'],'DEMO change?','DEMO changed')
            self.api._op_meeting_start(self.room)
            self.api._op_meeting_end(self.room)
            rows = self.alerts()
            expected = {'mention','task','decision','vote','minutes'}
            self.assertEqual(set(rows.mapped('kind')),set() if mode=='none' else expected | ({'message'} if mode=='all' else set()))
            if mode!='none':
                self.assertNotIn('Huddle', rows.mapped('title'))
                self.assertEqual(rows.filtered(lambda r:r.kind=='task').title,'New task')
                self.assertNotIn('please check',rows.filtered(lambda r:r.kind=='mention').body)
                self.assertTrue(rows.filtered(lambda r:r.kind=='task').url.endswith('/task/%d'%task['id']))
            rows.unlink()
        self.member.alert_mode='all'
        self.member.present_until=fields.Datetime.now()+timedelta(minutes=1)
        self.post('Not while reading')
        self.assertFalse(self.alerts())
        self.assertFalse(self.api._rows('alert').search_count([('member_id','=',self.actor.id)]))

    def test_98_99_batch_retry_and_dead_device(self):
        for suffix in ('one','two'):
            self.reader_api._op_push_subscribe(**self.device(suffix))
        self.member.alert_mode='all'
        self.post('First')
        self.post('Second')
        rows=self.alerts()
        rows.write({'send_after':fields.Datetime.now()})
        self.sender.side_effect=[None,RuntimeError()]
        self.api._cron_send_alerts()
        self.assertEqual(set(rows.mapped('state')),{'queued'})
        payload=self.sender.call_args.args[-1]
        self.assertEqual(payload['body'],'2 new messages')
        self.assertLessEqual(len(json.dumps(payload).encode()),4096)
        rows.write({'send_after':fields.Datetime.now()})
        self.sender.side_effect=[DeviceUnreachableError('expired')]
        self.api._cron_send_alerts()
        self.assertEqual(self.sender.call_count,3)
        self.assertEqual(set(rows.mapped('state')),{'sent'})
        self.assertEqual(self.api._rows('push.device').search_count([('user_id','=',self.reader.id)]),1)

    def test_99_three_attempts_and_revocation(self):
        self.reader_api._op_push_subscribe(**self.device())
        self.post('DEMO Reader please check')
        rows=self.alerts()
        self.sender.side_effect=RuntimeError()
        for _i in range(3):
            rows.send_after=fields.Datetime.now()
            self.api._cron_send_alerts()
        self.assertEqual(rows.state,'skipped')
        self.assertEqual(self.sender.call_count,3)
        self.post('DEMO Reader new message')
        self.api._op_member_remove(self.room,self.member.id)
        self.api._cron_send_alerts()
        self.assertEqual(self.sender.call_count,3)
        with self.assertRaises(AccessError):
            self.reader_api._op_push_check(self.room,self.member.id)

    def test_100_261_264_morning_in_person_timezone(self):
        now=fields.Datetime.to_datetime('2026-12-03 21:00:00')
        self.member.room_id.tz='Australia/Sydney'
        self.reader_api._op_boot('Australia/Sydney')
        self.reader_api._op_boot('bad clock')
        self.assertEqual(self.member.tz,'Australia/Sydney')
        today=self.api._local_time(self.member.room_id,now).date()
        self.api._op_task_save(self.room,'DEMO due',self.member.id,str(today))
        self.api._op_task_save(self.room,'DEMO late',self.member.id,str(today-timedelta(days=1)))
        self.api._op_event_save(self.room,'DEMO tomorrow',str(today+timedelta(days=1)),time='10:00',attendee_ids=[self.member.id])
        self.alerts().unlink()
        with patch.object(fields.Datetime,'now',return_value=now-timedelta(minutes=1)):
            self.api._cron_hourly()
        self.assertFalse(self.alerts())
        with patch.object(fields.Datetime,'now',return_value=now):
            self.api._cron_hourly()
            self.api._cron_hourly()
        self.assertCountEqual(self.alerts().mapped('kind'),['date','morning'])

    def test_99_withdrawn_message_and_retention(self):
        self.member.alert_mode = 'all'
        message = self.post('DEMO Reader draft')
        row = self.alerts()
        self.api._op_edit(self.room,message['id'],'Updated note')
        self.assertNotIn('draft',row.body)
        self.api._op_remove(self.room,message['id'])
        self.assertEqual(row.state,'skipped')
        self.assertFalse(self.reader_api._op_push_check(self.room,self.member.id,row.id))
        now = fields.Datetime.now()
        self.api._rows('ai.log').create({'room_id':self.room,'kind':'read','at':now-timedelta(days=181)})
        self.api._cron_hourly()
        self.assertFalse(self.api._rows('ai.log').search_count([('room_id','=',self.room),('at','<',now-timedelta(days=180))]))

    def test_99_encrypted_payload_uses_shared_keys(self):
        data = self.device()
        public = ec.generate_private_key(ec.SECP256R1()).public_key()
        data['p256dh'] = base64.urlsafe_b64encode(public.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)).decode().rstrip('=')
        self.reader_api._op_push_key(self.room)
        self.reader_api._op_push_subscribe(**data)
        phone = self.api._rows('push.device').search([('endpoint','=',data['endpoint'])])
        payload = {'title':'Huddle','body':'語'*140,'url':f'/huddle#{self.room}/task/1','member':self.member.id,'alert':1}
        with patch.object(DeliverySession,'post',return_value=Mock(status_code=201)) as transport:
            self.send_via_transport(phone,payload)
        packet = transport.call_args.kwargs
        self.assertEqual(packet['headers']['Content-Encoding'],'aes128gcm')
        self.assertLessEqual(len(packet['data']),4096)
        self.assertNotIn(payload['body'].encode(),packet['data'])

    def test_101_subscription_session_only(self):
        for model in ('push.device','alert'):
            for user in (self.author,self.reader):
                self.assertFalse(self.env['pb.huddle.'+model].with_user(user).has_access('read'))
        data=self.device()
        self.reader_api._op_push_subscribe(**data)
        self.reader_api._op_push_subscribe(**data)
        with self.assertRaises(UserError):
            self.api._op_push_subscribe(**data)
        self.api._op_push_unsubscribe(data['endpoint'])
        self.assertEqual(self.api._rows('push.device').search([('endpoint','=',data['endpoint'])]).user_id,self.reader)
        self.assertFalse(self.api._op_push_check(self.room,self.member.id))
        with self.assertRaises(UserError):
            self.reader_api._op_push_subscribe(**dict(data,endpoint='https://example.invalid/test'))
        self.reader_api._op_push_unsubscribe(data['endpoint'])
        self.assertFalse(self.api._rows('push.device').search_count([('endpoint','=',data['endpoint'])]))

    def test_262_263_265_266_morning_boundaries(self):
        now=fields.Datetime.to_datetime('2026-12-07 08:00:00')
        self.member.tz='UTC'
        self.actor.tz='Asia/Tokyo'
        self.api._op_task_save(self.room,'DEMO earlier',self.member.id,'2026-12-01')
        self.api._op_goal_save(self.room,'DEMO launch','2026-12-09',owner_id=self.member.id)
        self.alerts().unlink()
        with patch.object(fields.Datetime,'now',return_value=now):
            self.api._cron_hourly()
            self.assertFalse(self.actor.last_morning_date)
            self.assertIn('1 late',self.alerts().body)
            self.assertIn('1 goals',self.alerts().body)
        self.alerts().unlink()
        self.api._morning(self.member,now.date()+timedelta(days=1))
        self.assertFalse(self.alerts())

    def test_267_269_helper_reminder(self):
        now=fields.Datetime.to_datetime('2026-12-07 08:00:00')
        self.member.tz=self.actor.tz='UTC'
        task=self.api._op_task_save(self.room,'DEMO early',self.actor.id,'2026-12-07',time='08:30')
        self.api._op_task_save(self.room,'DEMO early',self.actor.id,'2026-12-07',task_id=task['id'],helper_ids=self.member.ids)
        self.assertEqual(self.alerts().kind,'task')
        self.assertFalse(self.api._rows('alert').search_count([('member_id','=',self.actor.id)]))
        with patch.object(fields.Datetime,'now',return_value=now):
            self.api._cron_sweep()
            self.api._cron_sweep()
        self.assertCountEqual(self.alerts().mapped('kind'),['task','soon'])
        self.assertEqual(self.api._rows('alert').search_count([('member_id','=',self.actor.id),('kind','=','soon')]),1)

    def test_270_273_279_280_mail_fallback(self):
        self.reader.email=self.reader.login
        mail=self.env['mail.mail'].sudo()
        domain=[('email_to','=',self.reader.login)]
        self.post('DEMO Reader private text')
        self.api._cron_send_alerts()
        row=mail.search(domain)
        self.assertEqual(row.state,'outgoing')
        for word in ('private text','DEMO','Odoo'):
            self.assertNotIn(word,str(row.body_html)+row.subject)
        self.post('DEMO Reader second')
        self.api._cron_send_alerts()
        self.assertEqual(mail.search_count(domain),1)
        self.member.last_mail=False
        self.api._cron_send_alerts()
        self.assertEqual(mail.search_count(domain),2)
        self.reader_api._op_push_subscribe(**self.device())
        for mode,expected in [('auto',2),('never',2),('always',3)]:
            self.member.write(dict(alert_email=mode,last_mail=False))
            self.post('DEMO Reader device')
            self.api._cron_send_alerts()
            self.assertEqual(mail.search_count(domain),expected)

    def test_274_277_channel_and_presence(self):
        self.reader.email=self.reader.login
        self.assertEqual(self.api._ser_member(self.member)['channel'],'Email only')
        self.assertNotIn('channel',self.reader_api._ser_member(self.actor))
        with self.assertRaises(AccessError):
            self.reader_api._op_nudge(self.room,self.actor.id)
        self.api._op_nudge(self.room,self.member.id)
        with self.assertRaises(UserError):
            self.api._op_nudge(self.room,self.member.id)
        self.member.present_until=fields.Datetime.now()+timedelta(minutes=1)
        with patch.object(type(self.env['bus.bus']),'_sendone') as send:
            self.post('DEMO Reader here')
            self.assertTrue(any(a.args[1]=='pb_huddle/notice' for a in send.call_args_list))
            send.reset_mock()
            self.member.alert_mode='none'
            self.post('DEMO Reader quiet')
            self.assertFalse(any(a.args[1]=='pb_huddle/notice' for a in send.call_args_list))

    def test_explicit_tags_and_reply(self):
        row=self.api._op_post(self.room,str(uuid4()),'DEMO Reader by name',mentions=[])
        self.assertFalse(self.alerts())
        tag={'kind':'member','id':self.member.id}
        msg=self.api._op_post(self.room,str(uuid4()),'@DEMO Reader can you help?',mentions=[tag])
        self.assertEqual(self.alerts().kind,'mention')
        self.assertEqual(len(self.reader_api._op_inbox(self.room)),1)
        self.assertFalse(self.api._op_inbox(self.room))
        self.reader_api._op_inbox(self.room,self.alerts().id)
        self.assertTrue(self.alerts().opened)
        self.reader_api._op_post(self.room,str(uuid4()),'Yes',reply_to_id=msg['id'],mentions=[])
        self.assertEqual(self.api._op_inbox(self.room)[0]['kind'],'reply')
        self.api._op_remove(self.room,msg['id'])
        self.assertFalse(self.reader_api._op_inbox(self.room))
        with self.assertRaises(UserError):
            self.api._op_post(self.room,str(uuid4()),'plain',mentions=[tag])
        self.api._op_post(self.room,str(uuid4()),'@everyone hello',mentions=[{'kind':'all'}])
        self.assertEqual(len(self.reader_api._op_inbox(self.room)),1)

    def test_private_stars_and_pins(self):
        msg=self.post('DEMO update')
        for action in ('agree','pin','star'):
            self.reader_api._op_message_mark(self.room,msg['id'],action)
        self.assertFalse(self.api._op_find_messages(self.room,mode='star'))
        self.assertEqual(self.reader_api._op_find_messages(self.room,mode='star')[0]['id'],msg['id'])
        self.assertEqual(self.api._op_find_messages(self.room,mode='pin')[0]['reactions']['agree'],self.member.ids)
        self.reader_api._op_remind_me(self.room,msg['id'],60)
        self.assertNotIn('reminder',[i['kind'] for i in self.reader_api._op_inbox(self.room)])

    def test_question_waits_for_the_person_asked(self):
        msg=self.api._op_post(self.room,str(uuid4()),'@DEMO Reader ready?',mentions=[dict(kind='member',id=self.member.id)])
        self.assertEqual(self.api._questions(self.actor)[0]['waiting'],self.member.ids)
        self.assertTrue(self.api._op_follow_up(self.room,msg['id'],'remind'))
        with self.assertRaises(UserError):
            self.api._op_follow_up(self.room,msg['id'],'remind')
        self.reader_api._op_post(self.room,str(uuid4()),'Yes',reply_to_id=msg['id'])
        self.assertFalse(self.api._questions(self.actor))

    def test_progress_dependencies_and_confirmation(self):
        a,b=[self.api._op_task_save(self.room,name,self.member.id,anyway=True)['id'] for name in ('DEMO order','DEMO launch')]
        self.assertEqual(self.reader_api._op_accept_task(self.room,a)['accepted'],self.member.ids)
        row=self.reader_api._op_task_progress(self.room,a,'blocked',dependency=b,person=self.actor.id)
        self.assertEqual(row['depends_on'],b)
        with self.assertRaises(UserError):
            self.api._op_task_progress(self.room,b,'waiting',dependency=a)
        self.assertFalse(self.reader_api._op_task_progress(self.room,a,'working')['wait_for'])

    def test_agenda_carries_only_open_topics(self):
        topic=self.api._op_agenda(self.room,'add','DEMO launch')[0]
        self.reader_api._op_agenda(self.room,'add','DEMO next')
        with self.assertRaises(UserError):
            self.reader_api._op_agenda(self.room,'remove',key=topic['key'])
        self.api._op_meeting_start(self.room)
        self.api._op_agenda(self.room,'toggle',key=topic['key'])
        note=self.api._op_meeting_end(self.room)
        self.assertEqual(len(self.api._op_minutes_get(self.room,note['id'])['agenda']),2)
        self.assertEqual([t['text'] for t in self.api._op_agenda(self.room)],['DEMO next'])

    def test_forecasts_progress_and_plan_history(self):
        goal=self.api._op_goal_save(self.room,'DEMO signups',owner_id=self.member.id,target=10,current=2)
        with self.assertRaises(AccessError):
            self.api._op_confidence(self.room,goal['id'],'high')
        self.reader_api._op_confidence(self.room,goal['id'],'medium')
        task=self.api._op_task_save(self.room,'DEMO checkpoint',self.member.id,goal_id=goal['id'],milestone=True)
        self.assertTrue(task['milestone'])
        copy=self.reader_api._op_snapshots(self.room,label='DEMO start')[0]
        updated=self.api._op_goal_number(self.room,goal['id'],3)
        self.assertEqual([n['current'] for n in updated['progress_log']],[2,3])
        self.assertEqual(updated['confidence'],'medium')
        saved=self.api._op_snapshots(self.room,snapshot_id=copy['id'])
        self.assertEqual(saved['goals'][0]['current'],2)
        self.assertNotIn('pulse',str(saved))
        self.assertFalse(self.env['pb.huddle.snapshot'].with_user(self.reader).has_access('read'))
        self.assertNotIn('email',self.api._op_teammate(self.room,self.member.id))

    def test_poll_privacy_and_quiet_hours(self):
        poll=self.api._op_poll(self.room,'DEMO which day?',['Monday','Tuesday'],24)
        choice=self.reader_api._op_choose(self.room,poll['id'],0)
        self.assertEqual(choice['poll']['counts'],[1,0])
        self.assertEqual(choice['poll']['mine'],0)
        self.assertNotIn('poll_answers',choice)
        self.assertEqual(self.reader_api._op_choose(self.room,poll['id'],1)['poll']['counts'],[0,1])
        with self.assertRaises(UserError):
            self.reader_api._op_choose(self.room,poll['id'],2)
        self.member.tz='UTC'
        self.reader_api._op_quiet(self.room,'21:30','07:30')
        for time,quiet in [('22:00',True),('07:29',True),('07:30',False),('12:00',False)]:
            self.assertEqual(self.api._is_quiet(self.member,fields.Datetime.to_datetime('2026-12-18 '+time+':00')),quiet)
        self.reader_api._op_seen(self.room,poll['id'])
        self.assertEqual(self.api._op_receipts(self.room,poll['id']),self.member.ids)
        with self.assertRaises(AccessError):
            self.reader_api._op_receipts(self.room,poll['id'])

    def test_schedule_is_private_cancelable_and_once(self):
        now=fields.Datetime.now()
        later=fields.Datetime.to_string(now+timedelta(minutes=5))
        row=self.reader_api._op_scheduled(self.room,'DEMO wait',later,True)[0]
        self.assertFalse(self.api._op_scheduled(self.room,cancel=row['id']))
        self.assertEqual(len(self.reader_api._op_scheduled(self.room)),1)
        self.reader_api._op_scheduled(self.room,'DEMO cancel',later)
        cancel=self.reader_api._op_scheduled(self.room)[-1]
        self.reader_api._op_scheduled(self.room,cancel=cancel['id'])
        with patch.object(fields.Datetime,'now',return_value=now+timedelta(minutes=6)):
            self.api._cron_sweep()
            self.api._cron_sweep()
        self.assertFalse(self.reader_api._op_scheduled(self.room))
        posts=self.api._op_find_messages(self.room,query='DEMO wait')
        self.assertEqual(len(posts),1)
        self.assertTrue(posts[0]['off_record'])
        self.assertEqual(posts[0]['author'],self.member.id)
        self.assertFalse(self.api._op_find_messages(self.room,query='DEMO cancel'))

    def test_startup_health_accepts_only_fixed_events(self):
        from ..models import push
        with patch.object(push._logger,'info') as log:
            self.assertTrue(self.reader_api._dispatch('startup_health',dict(room_id=self.room,code='startup')))
            log.assert_called_once_with('Huddle startup event: %s','startup')
            with self.assertRaises(UserError):
                self.reader_api._op_startup_health(self.room,'DEMO confidential text')
            with self.assertRaises(AccessError):
                self.reader_api._op_startup_health(-1,'fallback')
            self.assertEqual(log.call_count,1)

    def test_only_announced_features_notify_once(self):
        from ..models import push
        self.reader_api._op_push_subscribe(**self.device())
        self.member.alert_mode='all'
        now = fields.Datetime.now()
        news = lambda: self.alerts().filtered(lambda a: a.kind=='news')
        self.api._feature_news(now)
        self.assertFalse(news())
        with patch.object(push,'FEATURE_RELEASE',('DEMO',now.date())):
            self.member.alert_mode='mine'
            self.api._feature_news(now)
            self.member.alert_mode='all'
            self.api._feature_news(now+timedelta(days=3))
            self.assertFalse(news())
            self.api._feature_news(now)
            self.api._feature_news(now)
            self.assertEqual(len(news()),1)
            self.assertIn('/news/',news().url)
            self.assertFalse(news().mail_pending)
            self.assertNotIn(self.member.room_id.name,news().body)
            self.api._cron_send_alerts()
            self.assertEqual(self.sender.call_count,1)

    def test_reactions_are_counted_and_reversible(self):
        from ..models.conversation import REACTIONS
        msg = self.post('DEMO reaction choices')
        before = len(self.alerts())
        mark = lambda api, key: api._op_message_mark(self.room, msg['id'], key)['reactions']
        for key in REACTIONS:
            self.assertEqual(mark(self.reader_api, key)[key], [self.member.id])
            self.assertEqual(sorted(mark(self.api, key)[key]), sorted([self.actor.id, self.member.id]))
            self.assertEqual(mark(self.reader_api, key)[key], [self.actor.id])
            self.assertNotIn(key, mark(self.api, key))
        self.assertEqual(len(self.alerts()), before)
        self.assertEqual(len(REACTIONS),12)

    def test_reaction_visibility_and_room_boundary(self):
        msg = self.post('DEMO private reaction')
        self.reader_api._op_message_mark(self.room, msg['id'], 'love')
        self.reader_api._op_message_mark(self.room, msg['id'], 'agree')
        found = self.api._op_find_messages(self.room,query='DEMO private reaction')
        self.assertEqual(found[0]['reactions'],dict(love=self.member.ids,agree=self.member.ids))
        with self.assertRaises(UserError):
            self.reader_api._op_message_mark(self.room,msg['id'],'unrecognised')
        other = self.api._op_room_create('DEMO other room')['id']
        with self.assertRaises(AccessError):
            self.api._op_message_mark(other,msg['id'],'laugh')
        with self.assertRaises(AccessError):
            self.reader_api._op_message_mark(other,msg['id'],'laugh')
        removed = self.api._op_remove(self.room,msg['id'])
        self.assertNotIn('reactions',removed)
        with self.assertRaises(UserError):
            self.reader_api._op_message_mark(self.room,msg['id'],'thanks')
