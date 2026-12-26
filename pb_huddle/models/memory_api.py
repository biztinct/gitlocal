import re
from uuid import uuid4
from datetime import date, timedelta

from odoo import _, Command, fields, models
from odoo.exceptions import UserError

from .api import HuddleAPI
from .similar import similar

ITEM_FIELDS = {
    'task': ('milestone','progress_state','wait_for','depends_on','obstacle','accepted','name', 'owner_id', 'helper_ids', 'day', 'time', 'goal_id', 'state', 'done_at', 'done_by', 'assigned_at', 'late', 'active'),
    'event': ('name', 'day', 'time', 'attendee_ids', 'note', 'changed_at', 'active'),
    'decision': ('text', 'state', 'kept_at', 'agree_ids', 'replaced_by_id', 'replaces_id', 'replaced_at', 'change_author_name'),
    'goal': ('name', 'target_day', 'sequence', 'active', 'owner_id', 'helper_ids', 'measure', 'target', 'current',
             'money', 'number_at', 'number_by', 'strategy_key', 'touched_at'),
    'idea': ('text', 'said_by', 'state', 'task_id'),
    'brief': ('owner_id', 'helper_ids', 'key', 'kind', 'title', 'text', 'sequence', 'version', 'current', 'author_id', 'written_at'),
}


class MemoryAPI(models.AbstractModel):
    _inherit = 'pb.huddle.api'

    _PUBLIC = HuddleAPI._PUBLIC + (
        'task_groups', 'task_merge', 'task_save', 'task_done', 'task_remove', 'event_save', 'event_remove',
        'decision_add', 'decision_agree', 'decision_replace', 'goal_save', 'goal_remove',
        'idea_save', 'idea_to_task', 'idea_drop', 'brief_save', 'brief_history', 'catch_up',
    )

    def _serialize(self, row):
        kind = row._name.removeprefix('pb.huddle.')
        if kind not in ITEM_FIELDS:
            return super()._serialize(row)
        result = row.read(['added_by', 'source_message_id', 'create_date', *ITEM_FIELDS[kind]], load=None)[0]
        if kind=='task':
            result['accepted'] = row.accepted or []
        source = row.source_message_id
        result['source'] = {'id': source.id, 'body': (source.body or '').split('\n', 1)[0],
                            'removed': source.removed, 'author': source.author_id.id,
                            'at': fields.Datetime.to_string(source.create_date)} if source else False
        return result

    def _op_state(self, room_id):
        state = super()._op_state(room_id)
        state['records'] = {kind: [self._serialize(row) for row in self._rows(kind).search(
            [('room_id', '=', room_id)] + ([('current', '=', True)] if kind == 'brief' else []))]
            for kind in ITEM_FIELDS}
        state['task_groups'] = self._op_task_groups(room_id)
        state['brief_kinds'] = [kind for (kind,) in self._rows('brief')._read_group(
            [('room_id', '=', room_id)], ['kind'])]
        state['catch_up'] = self._op_catch_up(room_id)
        return state

    def _op_sync(self, room_id, cursor):
        data = super()._op_sync(room_id, cursor)
        if 'task' in data.get('changed',{}) or 'task' in data.get('gone',{}):
            data['task_groups'] = self._op_task_groups(room_id)
        return data

    def _day(self, value, required=False):
        if not value and not required:
            return False
        try:
            if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                raise ValueError()
            return date.fromisoformat(value)
        except ValueError:
            raise UserError(_('Choose a day.')) from None

    def _person(self, member_id, actor):
        member = self._in_room('member', member_id, actor)
        if not member.active:
            raise UserError(_('Choose a current room member.'))
        return member

    def _helpers(self, actor, lead, ids):
        if not isinstance(ids, list) or len(ids) > 8 or any(type(i) is not int for i in ids):
            raise UserError(_('Choose up to eight helpers from this room.'))
        return [Command.set(list(dict.fromkeys(self._person(i, actor).id for i in ids if i != lead)))]

    def _mine_domain(self, member):
        return ['|', ('owner_id', '=', member.id), ('helper_ids', 'in', member.ids)]

    def _origin(self, actor, message_id):
        values = {'room_id': actor.room_id.id, 'added_by': actor.id}
        if message_id:
            source = self._in_room('message', message_id, actor)
            if source.removed:
                raise UserError(_('Message removed'))
            values['source_message_id'] = source.id
        return values

    def _save_item(self, kind, actor, record_id, source_message_id, values):
        if record_id:
            row = self._in_room(kind, record_id, actor)
            if 'active' in row._fields and not row.active:
                raise UserError(_('This item is unavailable.'))
            row.write(values)
        else:
            row = self._rows(kind).create(dict(self._origin(actor, source_message_id), **values))
        self._change(row)
        return row

    def _open_tasks(self, room_id):
        return self._rows('task').search([('room_id','=',room_id), ('state','=','open')], order='create_date, id')

    def _op_task_groups(self, room_id):
        self._member(room_id)
        groups = []
        for task in self._open_tasks(room_id):
            for group in groups:
                if all(similar(task.name, other.name) for other in group):
                    group.append(task)
                    break
            else:
                groups.append([task])
        return [[t.id for t in group] for group in groups if len(group)>1]

    def _op_task_merge(self, room_id, keep_id, other_ids):
        actor = self._member(room_id, lock=True)
        if type(keep_id) is not int or not isinstance(other_ids,list) or not other_ids or any(type(i) is not int for i in other_ids):
            raise UserError(_('Choose tasks to merge.'))
        ids = [keep_id, *other_ids]
        if len(set(ids)) != len(ids):
            raise UserError(_('Choose different tasks.'))
        tasks = [self._in_room('task', i, actor) for i in ids]
        if any(not t.active or t.state!='open' or (actor.role!='admin' and t.owner_id!=actor) for t in tasks):
            raise UserError(_('Only a room admin or the lead of every open task can merge them.'))
        tasks.sort(key=lambda t:(t.create_date,t.id))
        keep, *others = tasks
        if any(not similar(t.name,u.name) for i,t in enumerate(tasks) for u in tasks[i+1:]):
            raise UserError(_('These tasks no longer look alike.'))
        for other in others:
            if not keep.goal_id and other.goal_id:
                keep.goal_id = other.goal_id
            other.write(dict(active=False,state_history=other._transition('removed',fields.Datetime.now())))
            self._change(other,'gone')
        self._change(keep)
        self._system(actor, _('%s merged similar tasks',actor.user_id.name), sys_kind='task_change')
        return self._serialize(keep)

    def _op_task_save(self, room_id, name, owner_id, day=False, goal_id=False, task_id=False, source_message_id=False, time=None, anyway=False, helper_ids=None, milestone=None):
        actor = self._member(room_id, lock=True)
        owner = self._person(owner_id, actor)
        goal = self._in_room('goal', goal_id, actor) if goal_id else self._rows('goal')
        if goal and not goal.active:
            raise UserError(_('Choose a current goal.'))
        old = self._in_room('task', task_id, actor) if task_id else self._rows('task')
        prior_day = old.day
        values = {'name': self._text(name, 120), 'owner_id': owner.id, 'day': self._day(day), 'goal_id': goal.id}
        values['helper_ids'] = self._helpers(actor, owner.id, old.helper_ids.ids if helper_ids is None else helper_ids)
        if milestone is not None or not goal:
            values['milestone']=bool(goal and milestone is True)
        if time is not None:
            if time and (not isinstance(time,str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', time)):
                raise UserError(_('Choose a time.'))
            values['time'] = time or False
        if not old and anyway is not True:
            match = next((t for t in self._open_tasks(room_id) if similar(t.name,values['name'])), None)
            if match:
                return dict(self._serialize(match), matched_existing=True)
        if not old or old.owner_id != owner:
            values['assigned_at'] = fields.Datetime.now()
        previous_people = old.owner_id | old.helper_ids
        if old and (old.name != values['name'] or old.day != values['day'] or old.owner_id != owner):
            values['accepted'] = False
        row = self._save_item('task', actor, task_id, source_message_id, values)
        added = (row.owner_id | row.helper_ids) - previous_people
        if added:
            body = _('New task for you: %s · %s', row.name, row.day.strftime('%a %-d %b')) if row.day else _('New task for you: %s', row.name)
            self._alert(added, 'task', body, row, actor)
        if task_id and prior_day != row.day and row.day:
            line = _('%s moved “%s” to %s', actor.user_id.name, row.name, row.day.strftime('%a %d %b'))
        else:
            line = (_('%s changed “%s”', actor.user_id.name, row.name) if task_id
                    else _('%s added a task: %s', actor.user_id.name, row.name))
        self._system(actor, line, sys_kind='task_change' if task_id else 'task_add')
        return self._serialize(row)

    def _op_task_done(self, room_id, task_id, done=True):
        actor = self._member(room_id, lock=True)
        row = self._in_room('task', task_id, actor)
        if not row.active or not isinstance(done, bool):
            raise UserError(_('This item is unavailable.'))
        state = 'done' if done else 'open'
        if row.state != state:
            now = fields.Datetime.now()
            row.write({'state': state, 'state_history': row._transition(state, now), 'done_at': now if done else False,
                       'done_by': actor.id if done else False})
            self._change(row)
            self._system(actor, _('%s finished “%s”', actor.user_id.name, row.name) if done
                         else _('%s reopened “%s”', actor.user_id.name, row.name), sys_kind='task_done' if done else 'task_change')
        return self._serialize(row)

    def _archive_item(self, kind, actor, record_id):
        row = self._in_room(kind, record_id, actor)
        if row.active:
            if kind == 'task':
                row.state_history = row._transition('removed', fields.Datetime.now())
            row.active = False
            self._change(row, 'gone')
            self._system(actor, _('%s removed “%s”', actor.user_id.name, row.name), sys_kind='task_remove' if kind=='task' else ('date' if kind=='event' else kind))
        return {'id': row.id}

    def _op_task_remove(self, room_id, task_id):
        return self._archive_item('task', self._member(room_id, lock=True), task_id)

    def _op_event_save(self, room_id, name, day, time=False, attendee_ids=None, note=False, event_id=False, source_message_id=False):
        actor = self._member(room_id, lock=True)
        if time and (not isinstance(time, str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', time)):
            raise UserError(_('Choose a time.'))
        if attendee_ids is not None and (not isinstance(attendee_ids, list) or any(type(i) is not int for i in attendee_ids)):
            raise UserError(_('Choose current room members.'))
        attendees = actor.room_id.member_ids.ids if attendee_ids is None else [self._person(i, actor).id for i in attendee_ids]
        values = {'name': self._text(name,120), 'day': self._day(day, True), 'time': time or False,
                  'attendee_ids': [Command.set(attendees)], 'note': self._text(note,400) if note else False,
                  'changed_at': fields.Datetime.now(), 'reminded': False}
        row = self._save_item('event', actor, event_id, source_message_id, values)
        self._system(actor, _('%s changed the date: %s', actor.user_id.name, row.name) if event_id
                     else _('%s set a date: %s', actor.user_id.name, row.name), sys_kind='date')
        return self._serialize(row)

    def _op_event_remove(self, room_id, event_id):
        return self._archive_item('event', self._member(room_id, lock=True), event_id)

    def _op_decision_add(self, room_id, text, source_message_id=False):
        actor = self._member(room_id, lock=True)
        origin = self._origin(actor, source_message_id)
        people = actor
        if source_message_id:
            speaker = self._in_room('message', source_message_id, actor).author_id
            if speaker.active:
                people |= speaker
        row = self._rows('decision').create(dict(origin, text=self._text(text, 400), agree_ids=[Command.set(people.ids)]))
        self._change(row)
        self._alert(actor.room_id.member_ids, 'decision', _('Decided: %s', row.text), row, actor)
        self._system(actor, _('Decided: %s', row.text), sys_kind='decision').decision_update_id = row.id
        return self._serialize(row)

    def _op_decision_agree(self, room_id, decision_id):
        actor = self._member(room_id, lock=True)
        row = self._in_room('decision', decision_id, actor)
        if row.state != 'agreed':
            raise UserError(_('This decision has been replaced.'))
        if actor not in row.agree_ids:
            row.agree_ids = [Command.link(actor.id)]
            self._change(row)
            self._system(actor, _('%s agreed: %s', actor.user_id.name, row.text), sys_kind='decision')
        return self._serialize(row)

    def _op_decision_replace(self, room_id, decision_id, new_text):
        actor = self._member(room_id, lock=True)
        old = self._in_room('decision', decision_id, actor)
        if old.state != 'agreed':
            raise UserError(_('This decision has been replaced.'))
        text = self._text(new_text, 400)
        if text == old.text:
            raise UserError(_('Enter the new wording.'))
        name = actor.user_id.name
        new = self._rows('decision').create({
            'room_id': actor.room_id.id,
            'added_by': actor.id,
            'change_author_name': name,
            'text': text,
            'agree_ids': [Command.set(actor.ids)],
            'replaces_id': old.id,
        })
        old.write({'state': 'replaced', 'replaced_by_id': new.id, 'replaced_at': new.kept_at})
        self._change(old)
        self._change(new)
        self._alert(actor.room_id.member_ids, 'decision', _('Decided: %s', new.text), new, actor)
        line = _('%s changed the decision from “%s” to “%s”.', name, old.text, new.text)
        self._system(actor, line, sys_kind='decision').decision_update_id = new.id
        return self._serialize(new)

    def _op_goal_save(self, room_id, name, target_day=False, goal_id=False):
        actor = self._member(room_id, lock=True)
        row = self._save_item('goal', actor, goal_id, False, {'name':self._text(name,120), 'target_day':self._day(target_day)})
        self._system(actor, _('%s updated the goal “%s”', actor.user_id.name, row.name) if goal_id
                     else _('%s added a goal: %s', actor.user_id.name, row.name), sys_kind='goal')
        return self._serialize(row)

    def _op_goal_remove(self, room_id, goal_id):
        actor = self._member(room_id, lock=True)
        goal = self._in_room('goal', goal_id, actor)
        tasks = self._rows('task').with_context(active_test=False).search([('goal_id','=',goal.id)])
        tasks.write({'goal_id':False})
        for task in tasks:
            self._change(task, 'save' if task.active else 'gone')
        return self._archive_item('goal', actor, goal.id)

    def _op_idea_save(self, room_id, text, idea_id=False, source_message_id=False):
        actor = self._member(room_id, lock=True)
        values = {'text':self._text(text,400)}
        if not idea_id:
            values['said_by'] = self._in_room('message', source_message_id, actor).author_id.id if source_message_id else actor.id
        elif self._in_room('idea', idea_id, actor).state != 'parked':
            raise UserError(_('This idea is no longer parked.'))
        row = self._save_item('idea',actor,idea_id,source_message_id,values)
        self._system(actor, _('%s parked an idea: %s', actor.user_id.name,row.text), sys_kind='idea')
        return self._serialize(row)

    def _op_idea_to_task(self, room_id, idea_id, name, owner_id, day=False, goal_id=False, time=None, anyway=False, helper_ids=None):
        actor = self._member(room_id, lock=True)
        idea = self._in_room('idea',idea_id,actor)
        if idea.state == 'task':
            return self._serialize(idea.task_id)
        if idea.state != 'parked':
            raise UserError(_('This idea is no longer parked.'))
        task = self._op_task_save(room_id,name,owner_id,day,goal_id,source_message_id=idea.source_message_id.id, time=time, anyway=anyway, helper_ids=helper_ids)
        if task.get('matched_existing'):
            return task
        idea.write({'state':'task','task_id':task['id']})
        self._change(idea)
        return task

    def _op_idea_drop(self, room_id, idea_id):
        actor = self._member(room_id, lock=True)
        idea = self._in_room('idea',idea_id,actor)
        if idea.state == 'parked':
            idea.state = 'dropped'
            self._change(idea)
            self._system(actor, _('%s dropped the idea “%s”',actor.user_id.name,idea.text), sys_kind='idea')
        return self._serialize(idea)

    def _op_brief_save(self, room_id, kind, rows, source_message_id=False):
        actor = self._member(room_id, lock=True)
        if kind not in ('vision','strategy') or not isinstance(rows,list):
            raise UserError(_('Choose vision or strategy.'))
        if kind=='vision' and len(rows)!=1:
            raise UserError(_('Enter one vision statement.'))
        model = self._rows('brief')
        domain = [('room_id','=',room_id), ('kind','=',kind)]
        last = model.search(domain, order='version desc', limit=1)
        version = (last.version or 0) + 1
        origin = self._origin(actor,source_message_id)
        previous = model.search(domain+[('current','=',True)])
        if kind == 'strategy' and not self.env.context.get('huddle_keep_file_batch') and len(rows) > max(7, len(previous)):
            raise UserError(_('Keep up to seven manual strategy points.'))
        available = {point.key for point in previous if point.key}
        values = []
        for index, row in enumerate(rows):
            if not isinstance(row,dict):
                raise UserError(_('Enter the wording.'))
            values.append(dict(origin, kind=kind, author_id=actor.id, version=version, sequence=index,
                               title=self._text(row.get('title'),120) if kind=='strategy' else False,
                               text=self._text(row.get('text'),200)))
            if kind == 'strategy':
                key = row.get('key')
                if isinstance(key, str) and key in available:
                    available.remove(key)
                else:
                    key = uuid4().hex
                prior = previous.filtered(lambda p: p.key == key)
                owner = row.get('owner_id', prior.owner_id.id)
                values[-1].update(key=key, owner_id=self._person(owner, actor).id if owner else False,
                                  helper_ids=self._helpers(actor, owner, row.get('helper_ids', prior.helper_ids.ids)))
        previous.write({'current':False})
        for row in previous:
            self._change(row,'gone')
        current = model.create(values)
        for row in current:
            self._change(row)
            if kind == 'strategy':
                prior = previous.filtered(lambda p: p.key == row.key)
                self._alert((row.owner_id | row.helper_ids) - (prior.owner_id | prior.helper_ids),
                            'strategy', row.title, row, actor)
        self._system(actor, _('%s updated the vision',actor.user_id.name) if kind=='vision'
                     else _('%s updated the strategy',actor.user_id.name), sys_kind='brief')
        return [self._serialize(row) for row in current]

    def _op_brief_history(self, room_id, kind):
        self._member(room_id)
        if kind not in ('vision','strategy'):
            raise UserError(_('Choose vision or strategy.'))
        rows = self._rows('brief').search([('room_id','=',room_id),('kind','=',kind)],order='version desc, sequence, id')
        return [self._serialize(row) for row in rows]

    def _op_seen(self, room_id, message_id=None, visible=True):
        actor = self._member(room_id)
        if (not actor.catch_up_since and actor.last_seen_at
                and fields.Datetime.now() - actor.last_seen_at >= timedelta(hours=2)
                and self._op_catch_up(room_id)):
            self._lock_room(actor.room_id)
            actor.catch_up_since = actor.last_seen_at
        return super()._op_seen(room_id, message_id, visible)

    def _op_catch_up(self, room_id, dismiss=False):
        actor = self._member(room_id, lock=bool(dismiss))
        if dismiss:
            actor.write({'catch_up_since': False, 'last_seen_at': fields.Datetime.now()})
            self._change(actor)
            return False
        now = fields.Datetime.now()
        since = actor.catch_up_since or actor.last_seen_at
        if not since or now-since < timedelta(hours=2):
            return False
        domain = [('room_id','=',room_id)]
        today = fields.Date.context_today(actor.with_context(tz=actor.room_id.tz))
        groups = [
            ('decision', ['|',('kept_at','>',since),('replaced_at','>',since)]),
            ('task',[*self._mine_domain(actor),('assigned_at','>',since)]),
            ('event',[('changed_at','>',since)]),
            ('late',[('state','=','open'),('day','<',today),('day','>=',fields.Datetime.context_timestamp(actor.with_context(tz=actor.room_id.tz),since).date())]),
        ]
        result = {label:[row.id for row in self._rows('task' if label=='late' else label).search(domain+extra)]
                  for label,extra in groups}
        if not any(result.values()):
            return False
        return dict(result, since=fields.Datetime.to_string(since))
