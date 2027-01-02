import json
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged, TransactionCase


@tagged('post_install','-at_install','huddle')
class TestHuddleHistory(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user, cls.peer = cls.env['res.users'].sudo().with_context(no_reset_password=True).create([
            {'name':'DEMO Founder', 'login':'demo-history@example.invalid',
             'group_ids':[Command.set([cls.env.ref('base.group_system').id])]},
            {'name':'DEMO Peer', 'login':'demo-participant@example.invalid',
             'group_ids':[Command.set([cls.env.ref('base.group_user').id])]}])
        cls.api = cls.env['pb.huddle.api'].with_user(cls.user)
        cls.room = cls.api._op_room_create('DEMO history')['id']
        cls.api._op_member_add(cls.room,cls.peer.id)
        cls.actor = cls.api._member(cls.room)
        ai = type(cls.env['pb.huddle.ai'])
        for name in ('_call_chat','_call_tools','_call_audio'):
            guard = patch.object(ai,name,return_value=None)
            setattr(cls,name,guard.start())
            cls.addClassCleanup(guard.stop)

    def setUp(self):
        super().setUp()
        for door in (self._call_chat,self._call_audio,self._call_tools):
            door.reset_mock()
            door.return_value = None

    def post(self, text, private=False, peer=False):
        api = self.api.with_user(self.peer) if peer else self.api
        return api._op_post(self.room,str(uuid4()),text,off_record=private)['id']

    def test_88_record_answers(self):
        today=self.env['pb.huddle.ai']._today(self.actor.room_id)
        self.api._op_task_save(self.room,'DEMO finish review',self.actor.id)
        self.api._op_event_save(self.room,'DEMO review day',str(today+timedelta(days=1)))
        self.api._op_event_save(self.room,'DEMO later',str(today+timedelta(days=15)))
        self.actor.room_id.ai_on=False
        answer = self.api._op_ask(self.room,'What is still open for me?')
        self.assertIn('DEMO finish review',answer['answer'])
        self.assertEqual(answer['chips'][0]['kind'],'task')
        answer = self.api._op_ask(self.room,'What is coming up in the next two weeks?')
        self.assertIn('DEMO review day',answer['answer'])
        self.assertNotIn('DEMO later',answer['answer'])
        self.assertFalse(self.api._op_ask(self.room,'DEMO other question')['chips'])
        self._call_chat.assert_not_called()

    def test_89_90_91_ask_sources_and_privacy(self):
        message = self.post('DEMO quartz wording')
        private = self.post('DEMO protected-quartz',True)
        self.actor.room_id.ai_on=False
        excluded = self.post('DEMO hidden-quartz')
        self.actor.room_id.ai_on=True
        removed = self.post('DEMO removed-quartz')
        self.api._op_remove(self.room,removed)
        hidden_decision=self.api._op_decision_add(self.room,'DEMO private decision',private)
        self.assertFalse(hidden_decision['ask_subject'])
        self.assertTrue(self.api._op_ask(self.room,'DEMO stale starter',hidden_decision['id'])['missing'])
        self._call_chat.assert_not_called()
        self.api._op_idea_save(self.room,'DEMO hidden idea',source_message_id=excluded)
        token='m'+str(message)
        self._call_chat.return_value=json.dumps({'answer':'DEMO sourced response','used':[token,'m9999999',{},token]})
        answer=self.api._op_ask(self.room,'quartz')
        self.assertEqual([(c['kind'],c['id']) for c in answer['chips']],[('message',message)])
        material=json.loads(self._call_chat.call_args.args[2][1]['content'])['material']
        visible=json.dumps(material)
        for word in ('protected-quartz','hidden-quartz','removed-quartz','DEMO private decision','DEMO hidden idea'):
            self.assertNotIn(word,visible)
        self.assertIn(token,material)
        for invalid in ('NO_ANSWER','bad json','{"answer":"unsupported","used":["bad"]}'):
            self._call_chat.return_value=invalid
            self.assertTrue(self.api._op_ask(self.room,'quartz')['missing'])

    def test_92_93_95_week_boundaries_and_frozen_minutes(self):
        room=self.actor.room_id
        today=self.env['pb.huddle.ai']._today(room)
        monday=today-timedelta(days=today.weekday())
        note=self.api._week(room,monday)
        start,end=self.api._bounds(note)
        self.assertEqual(self.api._local_time(room,start).weekday(),0)
        self.assertEqual(self.api._local_time(room,end).hour,0)
        old=self.api._op_decision_add(self.room,'DEMO before')
        self.api._rows('decision').browse(old['id']).kept_at=start-timedelta(seconds=1)
        kept=self.api._op_decision_add(self.room,'DEMO at midnight')
        self.api._rows('decision').browse(kept['id']).kept_at=start
        self.post('DEMO safe minute')
        private=self.post('DEMO private minute',True)
        self.api._op_decision_add(self.room,'DEMO manual private',private)
        self._call_chat.return_value='DEMO summary.'
        result=self.api._op_minutes_get(self.room,note.id)
        self.assertIn('DEMO at midnight',str(result['sections']['decided']))
        self.assertNotIn('DEMO before',str(result['sections']))
        prompt=self._call_chat.call_args.args[2][1]['content']
        self.assertIn('DEMO safe minute',prompt)
        self.assertNotIn('DEMO private minute',prompt)
        self.assertNotIn('DEMO manual private',prompt)
        self.api._op_task_save(self.room,'DEMO extra task',self.actor.id)
        self.assertIn('DEMO extra task',str(self.api._op_minutes_get(self.room,note.id)['sections']['new']))
        self.api._snapshot(note,final=True)
        self.api._op_decision_add(self.room,'DEMO after final')
        frozen=self.api._op_minutes_get(self.room,note.id)
        self.assertNotIn('DEMO after final',str(frozen['sections']))
        room.ai_on=False
        self._call_chat.reset_mock()
        manual=self.api._op_minutes_write(self.room,str(monday),str(today))
        off=self.api._op_minutes_get(self.room,manual['id'])
        self.assertFalse(off['summary'])
        self.assertTrue(off['sections']['decided'])
        self._call_chat.assert_not_called()

    def test_95_question_audio_never_posts_chat(self):
        self._call_audio.return_value = 'DEMO private question'
        self.assertEqual(self.api._question_audio(self.room,b'DEMO','audio/webm',False),'DEMO private question')
        self.assertFalse(self.api._rows('message').search([('body','=','DEMO private question')]))
        self._call_audio.reset_mock()
        self.assertFalse(self.api._question_audio(self.room,b'DEMO','audio/webm',True))
        self.actor.room_id.ai_on=False
        self.assertFalse(self.api._question_audio(self.room,b'DEMO','audio/webm',False))
        self._call_audio.assert_not_called()

    def test_task_states_at_the_period_end(self):
        task_id=self.api._op_task_save(self.room,'DEMO lifecycle',self.actor.id)['id']
        task=self.api._rows('task').browse(task_id)
        self.api._op_task_done(self.room,task_id)
        self.api._op_task_done(self.room,task_id,False)
        self.assertEqual([entry[1] for entry in task.state_history],['open','done','open'])
        now=fields.Datetime.now()
        task.state_history=[[fields.Datetime.to_string(now+timedelta(hours=i)),state]
                            for i,state in enumerate(('open','done','open'))]
        done,opened=self.api._period_tasks(self.actor.room_id,now-timedelta(hours=1),now+timedelta(minutes=90))
        self.assertIn(task_id,[e['id'] for e in done])
        self.assertNotIn(task_id,[e['id'] for e in opened])

    def test_94_meeting_members_end_and_timeout(self):
        started=self.api._op_meeting_start(self.room)
        with self.assertRaises(UserError):
            self.api._op_meeting_start(self.room)
        msg=self.post('DEMO peer spoke',peer=True)
        self.assertEqual(self.api._rows('message').browse(msg).meeting_id.id,started['id'])
        ended=self.api._op_meeting_end(self.room,started['id'])
        self.assertEqual(ended['id'],self.api._op_meeting_end(self.room,started['id'])['id'])
        self.assertEqual(len(self.api._op_minutes_get(self.room,ended['id'])['participants']),2)
        self.assertTrue(self.api._rows('message').search([('minutes_id','=',ended['id'])]))
        next_meeting=self.api._rows('meeting').browse(self.api._op_meeting_start(self.room)['id'])
        next_meeting.started_at=fields.Datetime.now()-timedelta(hours=5)
        self.api._cron_sweep()
        self.assertEqual(next_meeting.ended_at,next_meeting.started_at+timedelta(hours=4))
        self.assertEqual(next_meeting.minutes_id.state,'final')
