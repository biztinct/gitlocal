from datetime import timedelta
from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError
from .library import Library


class FollowUpMessage(models.Model):
    _inherit = 'pb.huddle.message'
    resolved = fields.Boolean()
    last_prompt = fields.Datetime()


class TaskProgress(models.Model):
    _inherit = 'pb.huddle.task'
    progress_state = fields.Selection([('working','Working on it'),('waiting','Waiting'),('blocked','Blocked')])
    wait_for = fields.Many2one('pb.huddle.member',ondelete='set null')
    depends_on = fields.Many2one('pb.huddle.task',ondelete='set null')
    obstacle = fields.Char(size=180)
    accepted = fields.Json()


class FollowUp(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*Library._PUBLIC,'follow_up','task_progress','accept_task','agenda')

    def _op_task_progress(self,room_id,task_id,status,person=False,dependency=False,note=''):
        actor=self._member(room_id,lock=True)
        row=self._in_room('task',task_id,actor)
        if actor.role!='admin' and actor not in (row.owner_id | row.helper_ids):
            raise AccessError(_('Ask the lead or a helper to change the status.'))
        if not row.active or row.state!='open' or status not in ('working','waiting','blocked'):
            raise UserError(_('Choose a status for an open task.'))
        wait=self._person(person,actor) if person and status!='working' else self._rows('member')
        other=self._in_room('task',dependency,actor) if dependency and status!='working' else self._rows('task')
        if other and (not other.active or other.state!='open'):
            raise UserError(_('Choose an open task.'))
        check=other
        visited={row.id}
        while check:
            if check.id in visited:
                raise UserError(_('These tasks would wait for each other.'))
            visited.add(check.id)
            check=check.depends_on
        notify=wait and wait!=row.wait_for
        row.write(dict(progress_state=status,wait_for=wait.id,depends_on=other.id,
                       obstacle=self._text(note,180) if note and status!='working' else False))
        if notify:
            self._alert(wait,'task',_('Help requested on %s',row.name),row,actor)
        self._change(row)
        return self._serialize(row)

    def _op_accept_task(self,room_id,task_id):
        actor=self._member(room_id,lock=True)
        task=self._in_room('task',task_id,actor)
        if actor not in (task.owner_id|task.helper_ids) or not task.active or task.state!='open':
            raise AccessError(_('Only someone on this task can confirm it.'))
        task.accepted=sorted(set(task.accepted or [])|{actor.id})
        self._change(task)
        return self._serialize(task)

    def _questions(self,member):
        rows=self._rows('message').search([('room_id','=',member.room_id.id),('body','ilike','?'),
            ('removed','=',False),('resolved','=',False),('off_record','=',False),('mentions','!=',False)],
            order='id desc',limit=200)
        if not rows:
            return []
        replies=self._rows('message').search([('room_id','=',member.room_id.id),('reply_to_id','in',rows.ids),
                                              ('removed','=',False),('off_record','=',False)])
        answered={(r.reply_to_id.id,r.author_id.id) for r in replies}
        result=[]
        for row in rows:
            ids={i for tag in row.mentions or [] if tag['kind'] in ('member','pillar') for i in tag['people']}
            pending=[i for i in member.room_id.member_ids.ids if i in ids and i!=row.author_id.id and (row.id,i) not in answered]
            if pending and (row.author_id==member or member.id in pending):
                result.append(dict(id=row.id,author=row.author_id.id,text=row.body[:180],waiting=pending))
        return result

    def _with_activity(self,data,room_id):
        result=super()._with_activity(data,room_id)
        result['questions']=self._questions(self._member(room_id))
        return result

    def _op_follow_up(self,room_id,message_id,action):
        actor=self._member(room_id,lock=True)
        msg=self._own_message(actor,message_id)
        question=next((q for q in self._questions(actor) if q['id']==msg.id),None)
        if not question:
            raise UserError(_('This question is already closed.'))
        if action=='resolve':
            msg.resolved=True
        elif action=='remind':
            now=fields.Datetime.now()
            if msg.last_prompt and now-msg.last_prompt<timedelta(days=1):
                raise UserError(_('You can remind them again tomorrow.'))
            msg.last_prompt=now
            self._alert(self._rows('member').browse(question['waiting']),'mention',_('A question is waiting for you.'),msg,actor)
        else:
            raise UserError(_('Choose a follow-up action.'))
        self._change(msg)
        return True
