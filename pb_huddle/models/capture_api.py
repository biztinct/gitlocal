import json
import re
from datetime import timedelta

from odoo import Command, SUPERUSER_ID, _, api, fields, models
from odoo.service.model import retrying
from odoo.exceptions import UserError

from ..consts import CAPTURE_DAYS, VOTE_HOURS
from .ai import READ_PROMPT, TOOL
from .memory_api import MemoryAPI
from .similar import similar


class CaptureAPI(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = MemoryAPI._PUBLIC + ('read', 'capture_answer', 'vote_start', 'vote_answer')

    def _ser_capture(self, row):
        return row.read(['message_id','kind','text','measure','target','owner_id','helper_ids','day','time','day_unclear','task_id',
            'decision_id','question','new_text','state','answered_by','answered_at','result_model','result_id','matched_existing','auto','auto_pending'], load=None)[0]

    def _ser_ballot(self, row):
        return row.read(['vote_id','member_id','answer'],load=None)[0]

    def _ser_vote(self, row):
        people = row.room_id.member_ids
        ballots = row.ballot_ids.filtered(lambda b: b.member_id in people)
        data = row.read(['decision_id','question','new_text','state','opened_by','opened_at',
                         'closes_at','message_id'], load=None)[0]
        return dict(data, ballots={b.member_id.id:b.answer for b in ballots}, total=len(people))

    def _ser_message(self, row):
        return dict(super()._ser_message(row), ai_state=row.ai_state, vote_id=row.vote_id.id)

    def _ser_room(self, row):
        ai=self.env['pb.huddle.ai']
        return dict(super()._ser_room(row), ai_resting=ai._resting(row), budget_day=ai._today(row))

    def _op_state(self, room_id):
        data = super()._op_state(room_id)
        for kind in ('capture','vote'):
            rows = self._rows(kind).search([('room_id','=',room_id)])
            data['records'][kind] = [self._serialize(row) for row in rows]
        return data

    def _op_read(self, room_id, message_id):
        actor = self._member(room_id)
        row = self._in_room('message', message_id, actor)
        self._read_message(row)
        return [self._ser_capture(c) for c in self._rows('capture').search([('message_id','=',row.id)])]

    def _read_message(self, row, retry=False):
        ai = self.env['pb.huddle.ai']
        self.env.cr.execute("""
            UPDATE pb_huddle_message SET ai_state='reading'
            WHERE id=%s AND (ai_state='waiting' OR (%s AND ai_state='failed' AND ai_attempts<3))
            RETURNING id
        """, [row.id, retry])
        if not self.env.cr.fetchone():
            return
        row.invalidate_recordset(['ai_state'])
        material = ai._read_material(row)
        if not material or not row.author_id.active:
            row.ai_state = 'skip'
            self._change(row)
            return
        messages = [{'role':'system','content':READ_PROMPT},
                    {'role':'user','content':json.dumps(material,ensure_ascii=False)}]
        response = ai._call_tools(row.room_id, messages, [TOOL])
        if not isinstance(response,dict):
            row.write({'ai_state':'failed','ai_attempts':row.ai_attempts+1})
        else:
            arguments = response.get('arguments')
            entries = arguments.get('captures') if response.get('tool_name')=='huddle_captures' and isinstance(arguments,dict) else []
            if row.kind == 'text' and response.get('tool_name') == 'huddle_captures' and isinstance(arguments, dict):
                if arguments.get('file_request') is True and self._read_requested_file(row):
                    entries = []
                language = arguments.get('language_code')
                if isinstance(language, str) and re.fullmatch(r'[a-z]{2,3}(?:-[a-zA-Z]{2,4})?', language):
                    row.lang_code = language
            candidates = [ai._validated(raw,row,material) for raw in entries[:4]] if isinstance(entries,list) else []
            dates = [v['text'] for v in candidates if v and v['kind']=='date']
            seen = []
            for values in filter(None, candidates):
                kind, text = values['kind'], values['text']
                if kind=='task' and any(similar(text, d) for d in dates):
                    continue
                if any(k==kind and (kind in ('goal','done') or t.casefold()==text.casefold() or similar(t,text)) for k,t in seen):
                    continue
                seen.append((kind,text))
                capture = self._rows('capture').create(values)
                task = capture.task_id
                if capture.kind=='done' and task.active and task.state=='open' and row.author_id in task.owner_id | task.helper_ids:
                    capture.auto_pending = True
                    self._after_read(capture.id)
                self._change(capture)
            row.ai_state = 'done'
        self._change(row)
        if ai._resting(row.room_id):
            self._change(row.room_id)

    def _after_read(self, capture_id):
        # Only derived writes are retried. The read and its usage record have already committed.
        registry = self.env.registry
        @self.env.cr.postcommit.add
        def finish():
            with registry.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                retrying(lambda: env['pb.huddle.api']._finish_auto(capture_id), env)

    def _finish_auto(self, capture_id):
        card = self._rows('capture').browse(capture_id).exists()
        if not card or not card.auto_pending:
            return
        self._lock_room(card.room_id)
        actor = card.message_id.author_id
        task = card.task_id
        if (card.state=='new' and not card.message_id.removed and actor.active and task.active
                and task.state=='open' and actor in task.owner_id | task.helper_ids):
            self.with_user(actor.user_id).with_context(huddle_from_card=True)._op_task_done(card.room_id.id,task.id)
            card.write({'auto_pending':False,'state':'kept','auto':True,'answered_by':actor.id,
                        'answered_at':task.done_at,'result_model':'task','result_id':task.id})
        else:
            card.auto_pending = False
        self._change(card)

    def _void_new(self, row):
        for card in self._rows('capture').search([('message_id','=',row['id']),('state','=','new')]):
            card.state = 'void'
            self._change(card)
        return row

    def _op_edit(self, room_id, message_id, body):
        return self._void_new(super()._op_edit(room_id,message_id,body))

    def _op_remove(self, room_id, message_id):
        return self._void_new(super()._op_remove(room_id,message_id))

    def _op_capture_answer(self, room_id, capture_id, action, values=None):
        actor = self._member(room_id, lock=True)
        card = self._in_room('capture',capture_id,actor)
        if not isinstance(values or {},dict) or action not in ('keep','change','drop','dismiss','restore','undo_done','vote'):
            raise UserError(_('Choose an answer.'))
        self.env.cr.execute('SELECT id FROM pb_huddle_capture WHERE id=%s FOR UPDATE',[card.id])
        if card.auto_pending:
            self._finish_auto(card.id)
            return dict(self._ser_capture(card), already=True)
        state = card.state
        extra = state=='kept' and card.matched_existing and values and values.get('anyway') is True and card.answered_by==actor and action=='keep'
        if action=='undo_done':
            if not card.auto or card.answered_by!=actor or state!='kept':
                raise UserError(_('Only the task owner can undo this change.'))
            tz_actor = actor.with_context(tz=actor.room_id.tz)
            today = fields.Date.context_today(tz_actor)
            if fields.Datetime.context_timestamp(tz_actor,card.answered_at).date()!=today:
                raise UserError(_('Undo is available on the day the task was finished.'))
            task = card.task_id
            if task.state=='done' and task.done_by==actor and task.done_at==card.answered_at:
                self._op_task_done(room_id,task.id,False)
            card.write({'state':'dropped','auto':False})
        elif (action=='restore' and state not in ('dropped','lapsed')) or (action!='restore' and state!='new' and not extra):
            return dict(self._ser_capture(card),already=True)
        elif action in ('drop','dismiss'):
            card.write({'state':'dropped','answered_by':actor.id,'answered_at':fields.Datetime.now()})
        elif action=='restore':
            if card.message_id.removed:
                raise UserError(_('Message removed'))
            card.write({'state':'new','answered_by':False,'answered_at':False})
        else:
            kind, record_id = self.with_context(huddle_from_card=True)._keep_capture(actor,card,action,values or {})
            card.write({'state':'kept','answered_by':actor.id,'answered_at':fields.Datetime.now(),
                        'result_model':kind,'result_id':record_id})
        self._change(card)
        return self._ser_capture(card)

    def _keep_capture(self, actor, card, action, values):
        room = actor.room_id.id
        kind = card.kind
        source = card.message_id.id
        text = values.get('text',card.text)
        day = values.get('day',fields.Date.to_string(card.day))
        owner = values.get('owner_id',card.owner_id.id)
        if card.message_id.removed:
            raise UserError(_('Message removed'))
        if kind=='conflict':
            if action!='vote':
                raise UserError(_('Put the change to a vote.'))
            vote=self._start_vote(actor,card.decision_id,values.get('question',card.question),values.get('new_text',card.new_text))
            return 'vote',vote.id
        if action=='vote':
            raise UserError(_('Choose an answer.'))
        if kind=='task':
            if card.day_unclear and not day and values.get('no_date') is not True:
                raise UserError(_('Pick a day or choose No date.'))
            result = self._op_task_save(room,text,owner,day,values.get('goal_id'),source_message_id=source,
                                        time=values.get('time',card.time), helper_ids=values.get('helper_ids',card.helper_ids.ids), anyway=values.get('anyway') is True)
            card.matched_existing = bool(result.get('matched_existing'))
            if card.matched_existing:
                card.write(dict(text=text,owner_id=owner,day=day,time=values.get('time',card.time)))
        elif kind=='date':
            kind='event'
            result = self._op_event_save(room,text,day,values.get('time',card.time),values.get('attendee_ids'),
                                         values.get('note'),source_message_id=source)
        elif kind=='done':
            kind='task'
            result=self._op_task_done(room,card.task_id.id)
        elif kind=='decision':
            result=self._op_decision_add(room,text,source)
        elif kind=='goal':
            extra = {k:values[k] for k in ('money','current','strategy_key') if k in values}
            result = self._op_goal_save(room, text, day, owner_id=owner, source_message_id=source,
                                        measure=values.get('measure', card.measure),
                                        target=values.get('target',card.target or False), helper_ids=values.get('helper_ids',card.helper_ids.ids), **extra)
        elif kind=='idea':
            result=self._op_idea_save(room,text,source_message_id=source)
        elif kind in ('vision','strategy'):
            rows = [{'text':text, 'title':values.get('title',text)}]
            if kind == 'strategy':
                rows[0].update(owner_id=owner, helper_ids=values.get('helper_ids', card.helper_ids.ids))
                current = self._rows('brief').search([('room_id','=',room),('kind','=','strategy'),('current','=',True)])
                rows = [{'text':r.text, 'title':r.title, 'key':r.key} for r in current] + rows
            result = self._op_brief_save(room,kind,rows,source)[-1]
            kind='brief'
        else:
            raise UserError(_('This suggestion is unavailable.'))
        return kind,result['id']

    def _op_vote_start(self, room_id, decision_id, question, new_text):
        actor = self._member(room_id,lock=True)
        decision = self._in_room('decision',decision_id,actor)
        return self._ser_vote(self._start_vote(actor,decision,question,new_text))

    def _start_vote(self, actor, decision, question, new_text):
        if decision.state!='agreed' or self._rows('vote').search_count([('decision_id','=',decision.id),('state','=','open')]):
            raise UserError(_('This decision has changed or already has an open vote.'))
        question = self._text(question,200)
        new_text = self._text(new_text,400)
        if new_text==decision.text:
            raise UserError(_('Enter the new wording.'))
        vote = self._rows('vote').create({'room_id':actor.room_id.id,'decision_id':decision.id,
            'question':question,'new_text':new_text,'opened_by':actor.id,
            'closes_at':fields.Datetime.now()+timedelta(hours=VOTE_HOURS)})
        message = self._rows('message').create({'room_id':actor.room_id.id,'author_id':actor.id,
            'kind':'card','body':question,'vote_id':vote.id,'ai_excluded':True})
        vote.message_id=message
        self._change(vote)
        self._change(message)
        self._alert(actor.room_id.member_ids, 'vote', _('Vote: %s', question), message, actor)
        return vote

    def _op_vote_answer(self, room_id, vote_id, answer):
        actor = self._member(room_id,lock=True)
        vote = self._in_room('vote',vote_id,actor)
        if vote.state!='open' or fields.Datetime.now()>=vote.closes_at or answer not in ('yes','no'):
            raise UserError(_('This vote is closed or the answer is unavailable.'))
        ballot = vote.ballot_ids.filtered(lambda b:b.member_id==actor)
        if ballot:
            ballot.answer=answer
        else:
            ballot=self._rows('ballot').create({'room_id':room_id,'vote_id':vote.id,'member_id':actor.id,'answer':answer})
        self._change(ballot)
        self._finish_vote(vote, actor)
        return self._ser_vote(vote)

    def _finish_vote(self, vote, actor=None):
        if vote.state!='open':
            return
        voters=vote.room_id.member_ids
        ballots=vote.ballot_ids.filtered(lambda b:b.member_id in voters)
        old=vote.decision_id
        if old.state=='agreed' and len(ballots)<len(voters) and fields.Datetime.now()<vote.closes_at:
            self._change(vote)
            return
        yes=ballots.filtered(lambda b:b.answer=='yes').member_id
        if old.state=='agreed' and len(yes)*2>len(voters):
            new=self._rows('decision').create({'room_id':vote.room_id.id,'added_by':vote.opened_by.id,
                'text':vote.new_text,'agree_ids':[Command.set(yes.ids)],'replaces_id':old.id})
            old.write({'state':'replaced','replaced_at':new.kept_at,'replaced_by_id':new.id})
            self._change(old)
            self._change(new)
            self._alert(voters, 'decision', _('Decided: %s', new.text), new, actor)
            self._system(vote.opened_by,_('Decided: %s (%s of %s)',new.text,len(yes),len(voters)), sys_kind='decision').decision_update_id=new.id
            vote.state='passed'
        else:
            self._system(vote.opened_by,_('No change: %s',old.replaced_by_id.text or old.text), sys_kind='decision')
            vote.state='failed'
        self._change(vote)

    def _op_decision_replace(self, room_id, decision_id, new_text):
        result=super()._op_decision_replace(room_id,decision_id,new_text)
        for vote in self._rows('vote').search([('decision_id','=',decision_id),('state','=','open')]):
            self._finish_vote(vote)
        return result

    def _op_catch_up(self, room_id, dismiss=False):
        data=super()._op_catch_up(room_id,dismiss)
        if dismiss:
            return data
        actor=self._member(room_id)
        since=actor.catch_up_since or actor.last_seen_at
        if not since or fields.Datetime.now()-since<timedelta(hours=2):
            return data
        votes=self._rows('vote').search([('room_id','=',room_id),('state','=','open')])
        waiting=votes.filtered(lambda v:actor not in v.ballot_ids.member_id)
        if waiting:
            data=data or {'since':fields.Datetime.to_string(since)}
            data['vote']=waiting.ids
        return data

    def _cron_sweep(self):
        super()._cron_sweep()
        now=fields.Datetime.now()
        for pending in self._rows('capture').search([('auto_pending','=',True)],limit=100):
            self._finish_auto(pending.id)
        for vote in self._rows('vote').search([('state','=','open'),('closes_at','<=',now)],limit=100):
            self._lock_room(vote.room_id)
            self._finish_vote(vote)
        for card in self._rows('capture').search([('state','=','new'),('create_date','<',now-timedelta(days=CAPTURE_DAYS))],limit=100):
            card.state='lapsed'
            self._change(card)
        rows=self._rows('message').search([('room_id.active','=',True),('room_id.ai_on','=',True),
            ('kind','in',['text','voice']), ('ai_excluded','=',False), ('removed','=',False),
            ('create_date','<',now-timedelta(seconds=60)),('ai_state','in',['waiting','failed']),('ai_attempts','<',3)],
            order='id',limit=8)
        cron = self.env['ir.cron'] if self.env.context.get('ir_cron_progress_id') else None
        if cron and not cron._commit_progress(remaining=len(rows)):
            return
        for row in rows:
            self._read_message(row,retry=True)
            if cron and not cron._commit_progress(1):
                break
