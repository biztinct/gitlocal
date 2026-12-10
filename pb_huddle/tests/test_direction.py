import json
import runpy
from pathlib import Path
from datetime import date, timedelta
from unittest.mock import patch
from uuid import uuid4

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models.doc_validation import validated_rows


@tagged('post_install', '-at_install')
class TestDirection(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        users=cls.env['res.users'].sudo().with_context(no_reset_password=True)
        cls.users=users.create([dict(name='DEMO '+name,login='demo-direction-'+name.lower()+'@example.invalid',
            group_ids=[Command.set([cls.env.ref('base.group_system' if i in (0,4) else 'base.group_user').id])])
            for i,name in enumerate(['River','Sky','Rain','Bay','Guest'])])
        cls.api=cls.env['pb.huddle.api'].with_user(cls.users[0])
        cls.room=cls.api._op_room_create('DEMO Direction')['id']
        for u in cls.users[1:4]:
            cls.api._op_member_add(cls.room,u.id)
        cls.actor=cls.api._member(cls.room)
        cls.ai=cls.env['pb.huddle.ai']
        cls.people=cls.actor.room_id.member_ids.sorted('id')

    def goal(self, name='DEMO pilot', **kw):
        return self.api._op_goal_save(self.room,name,**kw)

    def message(self, body, **kw):
        return self.api._post(self.actor,str(uuid4()),body=body,**kw)

    def test_141_142_143_144_148_goal(self):
        basic=self.goal()
        self.assertEqual((basic['coach'],basic['progress']),('no_number',None))
        self.assertEqual(self.goal(owner_id=self.actor.id)['owner_id'],self.actor.id)
        self.assertEqual(self.goal(target=5)['coach'],'no_owner')
        full=self.goal(target=5,owner_id=self.actor.id,measure='pilots',current=2)
        self.assertEqual((full['coach'],full['progress']),('no_day',40))
        for value in (0,-4,True):
            with self.assertRaises(UserError):
                self.goal(target=value)
        api=self.api.with_user(self.users[1])
        updated=api._op_goal_number(self.room,full['id'],8)
        self.assertEqual((updated['number_by'],updated['progress'],updated['health']),(self.people[1].id,100,'done'))
        self.assertTrue(updated['number_at'])
        self.assertEqual(self.goal(goal_id=full['id'])['current'],8)
        with self.assertRaises(AccessError):
            self.api.with_user(self.users[4])._op_goal_number(self.room,full['id'],10)

    def test_145_strategy_link(self):
        def save(rows):return self.api._op_brief_save(self.room,'strategy',rows)
        a,b=save([dict(title=t,text=t) for t in ('First','Second')])
        self.assertNotEqual(a['key'],b['key'])
        self.goal(strategy_key=a['key'])
        again=save([b,a,dict(title='Third',text='Third',key='not-current')])
        self.assertEqual([p['key'] for p in again[:2]],[b['key'],a['key']])
        self.assertNotEqual(again[-1]['key'],'not-current')
        save([b])
        self.assertEqual(self.api._op_state(self.room)['records']['goal'][0]['strategy_key'],a['key'])
        self.env.cr.execute("UPDATE pb_huddle_brief SET key=NULL WHERE id=%s",[self.api._rows('brief').search([('room_id','=',self.room),('current','=',True)]).id])
        script=Path(__file__).resolve().parents[1]/'migrations/19.0.8.0.0/post-migrate.py'
        runpy.run_path(str(script))['migrate'](self.env.cr,'19.0.7.0.0')
        self.env.invalidate_all()
        active=self.api._rows('brief').search([('room_id','=',self.room),('current','=',True)])
        self.assertEqual(len(active.key),32)

    def test_146_147_health_and_touch(self):
        now=fields.Datetime.now()
        g=self.api._rows('goal').browse(self.goal()['id'])
        g.touched_at=now-timedelta(days=15)
        self.assertEqual(self.api._serialize(g)['health'],'quiet')
        overdue=str(self.ai._today(g.room_id)-timedelta(days=2))
        self.assertEqual(self.goal(target_day=overdue,goal_id=g.id)['health'],'slipping')
        self.goal(goal_id=g.id)
        g.touched_at=now-timedelta(days=15)
        t=self.api._op_task_save(self.room,'DEMO work',self.actor.id,overdue,g.id)
        self.assertGreater(g.touched_at,now-timedelta(days=1))
        self.assertEqual(self.api._serialize(g)['health'],'slipping')
        self.api._op_task_save(self.room,t['name'],self.actor.id,False,g.id,task_id=t['id'])
        self.assertEqual(self.api._serialize(g)['health'],'on_track')
        self.api._op_task_done(self.room,t['id'])
        self.assertEqual(self.api._serialize(g)['progress'],100)

    def test_149_159_suggest_number(self):
        g=self.goal()
        for measure,target,valid in [('pilots',5,True),('x'*61,6,False),('pilots',1e9,False)]:
            with patch.object(type(self.ai),'_call_chat',return_value=json.dumps(dict(measure=measure,target=target))) as door:
                result=self.api._op_goal_suggest(self.room,g['id'])
                self.assertEqual(bool(result),valid)
                self.assertEqual(door.call_args.args[1],'plan')
        with patch.object(type(self.ai),'_call_chat',return_value='plain words'):
            self.assertFalse(self.api._op_goal_suggest(self.room,g['id']))
        self.assertFalse(self.api._rows('goal').browse(g['id']).target)
        self.env['pb.huddle.ai.budget'].sudo().create(dict(room_id=self.room,day=self.ai._today(self.actor.room_id),kind='plan',used=20))
        with patch.object(type(self.ai),'_call_chat') as door:
            self.assertFalse(self.api._op_goal_suggest(self.room,g['id']))
            self.assertTrue(self.api._ser_room(self.actor.room_id)['plan_resting'])
            door.assert_not_called()

    def test_150_151_152_153_chat_goal(self):
        saved=self.goal('Already on the plan')
        msg=self.message('DEMO Sky owns our aim to reach 10 clinics')
        material=self.ai._read_material(msg)
        self.assertIn('g%s'%saved['id'],material['goals'])
        def capture(kind,text,owner=None):return dict(evidence=msg.body,kind=kind,text=text,owner=owner,target=10,measure='clinics')
        self.assertFalse(self.ai._validated(capture('goal','Already on the plan'),msg,material))
        self.assertFalse(self.ai._validated(capture('goal','New goal','m%s'%self.actor.id),msg,material)['owner_id'])
        self.assertEqual(self.ai._validated(capture('task','Call clinic'),msg,material)['owner_id'],self.actor.id)
        for idx,chosen in enumerate((self.people[1].id,False,self.people[2].id)):
            msg=self.message('DEMO Sky owns a new team aim %s'%idx)
            spec=capture('goal','Grow clinics %s'%idx,'m%s'%self.people[1].id)
            with patch.object(type(self.ai),'_call_tools',return_value=dict(tool_name='huddle_captures',arguments=dict(captures=[spec,capture('goal','Second goal')]))):
                cards=self.api._op_read(self.room,msg.id)
            self.assertEqual(len(cards),1)
            self.assertEqual(cards[0]['owner_id'],self.people[1].id)
            kept=self.api._op_capture_answer(self.room,cards[0]['id'],'change' if idx==2 else 'keep',dict(owner_id=chosen))
            goal=self.api._rows('goal').browse(kept['result_id'])
            self.assertEqual(goal.source_message_id,msg)
            self.assertEqual(goal.owner_id.id,chosen)

    def test_154_155_file(self):
        text='Our goal is 50 paying customers by December 2027'
        vision='Every small team can run payroll in one place.'
        file=self.env['ir.attachment'].sudo().create(dict(name='DEMO plan.txt',raw=(text+'\n'+vision).encode(),mimetype='text/plain'))
        self.api._rows('upload').create(dict(room_id=self.room,member_id=self.actor.id,attachment_id=file.id))
        msg=self.api._post(self.actor,str(uuid4()),attachment_ids=[file.id])
        row=dict(kind='goal',text=text,quote=text,place='part 1',target=50,measure='paying customers',day='2027-12-31')
        checklist = dict(kind='goal', text='List of 10 pilot customers', place='photo',
                         quote='DEMO River: list of 10 pilot customers by 20 Dec', target=10)
        _, finding = next(validated_rows([checklist], {}, {}, set(), date(2026,12,9), photo=True))
        self.assertEqual(finding['kind'], 'task')
        self.assertTrue(finding['ticked'])
        slide = 'Goals\n10 paying customers by 31 March 2027\n50 paying customers by December 2027'
        deck = [r for _, r in validated_rows([], {'slide 9':slide}, {}, set(), date(2026,12,9))]
        self.assertEqual([(r['target'],r['day'],r['ticked']) for r in deck],
                         [(10,date(2027,3,31),True),(50,False,True)])
        missing = dict(row, target=None, measure=None)
        _, parsed = next(validated_rows([missing], {'part 1':text}, {}, set(), date(2026,12,9)))
        self.assertEqual((parsed['target'], parsed['measure']), (50, 'paying customers'))
        quotes = ['Open the clinic pilot', 'Launch the new billing plan', 'Get the second clinic running']
        rows = [dict(row, text=q, quote=q) for q in quotes]
        self.assertEqual(len(list(validated_rows(rows, {'part 1':'\n'.join(quotes)}, {}, set(), date(2026,12,9)))), 2)
        wrong_place = dict(kind='goal', text='10 paying customers', quote=slide.splitlines()[1], place='Slide 9')
        self.assertEqual(len(list(validated_rows([wrong_place], {'slide 9':slide}, {}, set(), date(2026,12,9)))), 2)
        with patch.object(type(self.ai),'_call_doc',return_value=json.dumps(dict(rows=[row],vision=vision,vision_place='part 1'))):
            self.api._read_doc(msg.doc_ids)
        f=msg.doc_ids.find_ids
        self.assertFalse(f.day or f.owner_id)
        self.assertTrue(f.ticked)
        self.assertEqual(msg.doc_ids.vision,vision)
        self.api._op_doc_tick(self.room,f.id,True,owner_id=self.people[1].id)
        self.api._op_doc_keep(self.room,msg.doc_ids.id)
        self.assertEqual(self.api._rows('goal').browse(f.result_id).source_message_id,msg)
        self.api._op_doc_forget(self.room,msg.doc_ids.id)
        self.assertFalse(msg.doc_ids.vision or msg.doc_ids.vision_place)
        hidden=self.ai._records(self.actor.room_id,'goal',[],20)
        self.assertNotIn(f.result_id,hidden.ids)
        with patch.object(type(self.ai),'_call_doc',return_value=json.dumps(dict(rows=[],vision='Invented sentence with no source.',vision_place='part 1'))):
            self.api._op_doc_read(self.room,msg.doc_ids.id)
        self.assertFalse(msg.doc_ids.vision)


    def test_156_157_158_material(self):
        self.message('DEMO secret conversation')
        private=self.message('DEMO private source',off_record=True)
        self.goal('Hidden goal',source_message_id=private.id)
        self.api._op_brief_save(self.room,'vision',[dict(text='Help every team do payroll well.')])
        d=self.api._op_decision_add(self.room,'We serve small teams.')
        key='d%s'%d['id']
        ideas=[dict(text=t,used=[key,'unknown']) for t in ('Help small teams pay people on time.','Give every small team a simpler payday.','Make paying people simple for small teams.')]
        with patch.object(type(self.ai),'_call_chat',return_value=json.dumps(dict(wordings=ideas))) as door:
            options=self.api._op_vision_suggest(self.room)
            prompt=door.call_args.args[-1][-1]['content']
            for hidden in ('secret conversation','private source','Hidden goal'):
                self.assertNotIn(hidden,prompt)
        self.assertEqual([r['used'] for r in options],[[key]]*3)
        with patch.object(type(self.ai),'_call_chat',return_value=json.dumps(dict(wordings=[ideas[0],ideas[0],dict(text='x'*201,used=['unknown'])]))):
            self.assertFalse(self.api._op_vision_suggest(self.room))
        self.api._op_brief_save(self.room,'vision',[dict(text=options[0]['text'])])
        self.assertEqual(len(self.api._op_brief_history(self.room,'vision')),2)

    def test_160_165_doors_and_membership(self):
        self.assertEqual(self.ai._limit('plan'),20)
        g=self.goal()
        outsider=self.api.with_user(self.users[4])
        for op,args in [('goal_number',(g['id'],3)),('goal_suggest',(g['id'],)),('vision_suggest',()),('plan_source',(1,)),('pulse_answer',(g['id'],'yes'))]:
            with self.assertRaises(AccessError):getattr(outsider,'_op_'+op)(self.room,*args)

    def test_161_163_164_own_vote_only(self):
        g=self.goal()
        for choice in ('no','yes'):
            self.api._op_pulse_answer(self.room,g['id'],choice)
        pulse=self.api._rows('pulse')
        self.assertEqual(pulse.search_count([('goal_id','=',g['id'])]),1)
        with patch.object(type(self.ai),'_today',return_value=date(2026,12,13)):
            self.assertEqual(self.api._pulse_week(self.actor.room_id),date(2026,12,7))
        with patch.object(type(self.ai),'_today',return_value=date(2026,12,14)):
            self.assertEqual(self.api._pulse_week(self.actor.room_id),date(2026,12,14))
        peer=self.api.with_user(self.users[1])
        self.assertEqual(self.api._op_state(self.room)['pulse'][g['id']]['mine'],'yes')
        state=peer._op_state(self.room)
        self.assertFalse(state['pulse'][g['id']]['mine'])
        self.assertNotIn('pulse',state['records'])
        delta=peer._op_sync(self.room,0)
        self.assertNotIn('pulse',delta.get('changed',{}))
        self.assertFalse(delta['pulse'][g['id']]['mine'])
        with self.assertRaises(AccessError):
            self.env['pb.huddle.pulse'].with_user(self.users[1]).search([])
        peer._op_pulse_answer(self.room,g['id'],'no')
        self.api._op_member_remove(self.room,self.people[1].id)
        self.assertEqual(pulse.search_count([('goal_id','=',g['id'])]),1)
        self.api._op_goal_remove(self.room,g['id'])
        self.assertFalse(pulse.search_count([('goal_id','=',g['id'])]))

    def test_166_pulse_queries_for_a_large_plan(self):
        goals=self.api._rows('goal').create([dict(name=f'DEMO goal {i}',room_id=self.room,added_by=self.actor.id) for i in range(200)])
        monday=self.api._pulse_week(self.actor.room_id)
        self.api._rows('pulse').create([dict(room_id=self.room,goal_id=g.id,member_id=self.actor.id,
                                            week=monday-timedelta(weeks=i),answer='unsure')
                                        for g in goals for i in range(10)])
        self.env.flush_all()
        self.env.invalidate_all()
        statements=[]
        cursor_class=type(self.env.cr)
        execute=cursor_class.execute

        def count(cr, query, *args, **kwargs):
            sql=getattr(query,'code',query)
            if isinstance(sql,str) and sql.lstrip().upper().startswith('SELECT') and '"pb_huddle_pulse"' in sql:
                statements.append(sql)
            return execute(cr,query,*args,**kwargs)

        with patch.object(cursor_class,'execute',count):
            state=self.api._op_state(self.room)
        self.assertEqual(len(state['pulse']),200)
        self.assertEqual(len(statements),1)

    def test_156_protected_files_do_not_enter_wordings(self):
        room=self.actor.room_id
        decision=self.api._op_decision_add(self.room,'DEMO start with small teams')
        for state,locked in [('read',False),('private',True),('forgotten',False)]:
            file=self.env['ir.attachment'].sudo().create(dict(name='DEMO '+state,raw=b'DEMO file',mimetype='text/plain'))
            self.api._rows('upload').create(dict(member_id=self.actor.id,room_id=self.room,attachment_id=file.id))
            doc=self.api._post(self.actor,str(uuid4()),attachment_ids=[file.id]).doc_ids
            doc.write(dict(state=state,sender_locked=locked,summary='DEMO-'+state+'-summary'))
        key='d%s'%decision['id']
        options=[dict(text='A simple way for small teams to pay everyone.',used=[key]),dict(text='Help small teams get payday right every time.',used=[key])]
        with patch.object(type(self.ai),'_call_chat',return_value=json.dumps(dict(wordings=options))) as door:
            self.api._op_vision_suggest(self.room)
            content=door.call_args.args[-1][-1]['content']
            self.assertIn('DEMO-read-summary',content)
            self.assertNotIn('DEMO-private-summary',content)
            self.assertNotIn('DEMO-forgotten-summary',content)
            room.ai_on=False
            self.assertEqual(self.api._op_vision_suggest(self.room),[])
            self.assertEqual(door.call_count,1)

    def test_162_single_vote_stays_private_after_changes(self):
        goal = self.goal()['id']
        for user, answer in zip(self.users[:4], ('no', 'yes', 'yes', 'yes')):
            self.api.with_user(user)._op_pulse_answer(self.room, goal, answer)
        for user in self.users[:4]:
            view = self.api.with_user(user)._op_state(self.room)['pulse'][goal]
            self.assertEqual(view['room'], 'private')
            self.assertNotIn('counts', view)
        self.api.with_user(self.users[1])._op_pulse_answer(self.room, goal, 'no')
        self.assertNotIn('counts', self.api._pulse_map(self.actor)[goal])
        with self.assertRaises(AccessError):
            self.env['pb.huddle.pulse.spread'].with_user(self.users[1]).search([])

    def test_162_protected_weekly_result(self):
        def answer(i, goal, choice):
            self.api.with_user(self.users[i])._op_pulse_answer(self.room,goal,choice)
        def spread(goal):
            return self.api._pulse_map(self.actor)[goal]
        g=self.goal()['id']
        for i,v in enumerate(('yes','no','yes','no')):
            answer(i,g,v)
            if i<3:self.assertNotIn('counts',spread(g))
        self.assertEqual(spread(g)['counts'],{'yes':2,'no':2})
        answer(1,g,'yes')
        self.assertEqual(spread(g)['counts'],{'yes':2,'no':2})
        other=self.goal()['id']
        for i in range(4):answer(i,other,'yes')
        self.assertNotIn('counts',spread(other))
        for i in (0,1):answer(i,other,'no')
        self.assertNotIn('counts',spread(other))
        self.api._op_member_remove(self.room,self.people[3].id)
        self.assertNotIn('counts',spread(g))
        small=self.goal()['id']
        for i in range(3):answer(i,small,'yes')
        self.assertEqual(spread(small)['room'],'private')
        self.assertNotIn('counts',spread(small))
