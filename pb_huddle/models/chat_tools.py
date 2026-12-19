from datetime import datetime, timezone, timedelta
from uuid import uuid4

from odoo import _, fields, models
from odoo.exceptions import UserError

from .planning import Planning


class ScheduledPost(models.Model):
    _name = 'pb.huddle.scheduled'
    _description = 'Scheduled room message'
    _order = 'send_at,id'

    member_id = fields.Many2one('pb.huddle.member',required=True,ondelete='cascade',index=True)
    body = fields.Text(required=True)
    send_at = fields.Datetime(required=True,index=True)
    private = fields.Boolean()
    excluded = fields.Boolean()
    uid = fields.Char(required=True)


class ChatChoices(models.Model):
    _inherit = 'pb.huddle.message'
    poll_options = fields.Json()
    closes_at = fields.Datetime()
    poll_answers = fields.Json(groups='base.group_no_one')


class QuietHours(models.Model):
    _inherit = 'pb.huddle.member'
    quiet_start = fields.Char(groups='base.group_no_one')
    quiet_end = fields.Char(groups='base.group_no_one')


class ChatTools(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*Planning._PUBLIC,'poll','choose','scheduled','quiet','receipts')

    def _op_quiet(self, room_id, start='', end=''):
        member=self._member(room_id,lock=True)
        if start or end:
            try:
                for value in (start,end):
                    if datetime.strptime(value,'%H:%M').strftime('%H:%M')!=value or start==end:
                        raise ValueError()
            except (ValueError,TypeError):
                raise UserError(_('Choose two different times.'))
        member.write(dict(quiet_start=start or False,quiet_end=end or False))
        self._change(member)
        return self._ser_member(member)

    def _is_quiet(self,member,now):
        start,end=member.quiet_start,member.quiet_end
        if not start or not end:
            return False
        clock=now.replace(tzinfo=timezone.utc).astimezone(self._clock(member)).strftime('%H:%M')
        return start<=clock<end if start<end else clock>=start or clock<end

    def _op_receipts(self,room_id,message_id):
        actor=self._member(room_id)
        msg=self._own_message(actor,message_id)
        return [m.id for m in actor.room_id.member_ids if m!=actor and
                m.last_seen_message_id and m.last_seen_message_id.id>=msg.id]

    def _ser_message(self,row):
        values=super()._ser_message(row)
        if row.poll_options and not row.removed:
            votes=row.poll_answers or {}
            values['poll']=dict(options=row.poll_options,counts=[list(votes.values()).count(i)
                for i in range(len(row.poll_options))],mine=votes.get(str(self.env.uid),-1),
                until=fields.Datetime.to_string(row.closes_at),closed=row.closes_at<=fields.Datetime.now())
        return values

    def _op_poll(self,room_id,question,options,hours):
        member=self._member(room_id,lock=True)
        if not isinstance(options,list) or not 2<=len(options)<=6 or hours not in (1,24,48,168):
            raise UserError(_('Choose two to six answers and a closing time.'))
        labels=[self._text(option,80) for option in options]
        if len(set(s.casefold() for s in labels))!=len(labels):
            raise UserError(_('Make each answer different.'))
        row=self._post(member,str(uuid4()),body=self._text(question,180),no_read=True,mentions=[],
                       poll_options=labels,closes_at=fields.Datetime.now()+timedelta(hours=hours))
        return self._ser_message(row)

    def _op_choose(self,room_id,message_id,choice):
        member=self._member(room_id,lock=True)
        row=self._in_room('message',message_id,member)
        if row.removed or not row.poll_options or row.closes_at<=fields.Datetime.now():
            raise UserError(_('This poll is closed.'))
        if type(choice) is not int or not 0<=choice<len(row.poll_options):
            raise UserError(_('Choose an answer.'))
        row.poll_answers={**(row.poll_answers or {}),str(self.env.uid):choice}
        self._change(row)
        return self._ser_message(row)

    def _op_scheduled(self,room_id,body=None,send_at=None,private=False,cancel=None):
        member=self._member(room_id,lock=body is not None or cancel is not None)
        queue=self._rows('scheduled')
        domain=[('member_id','=',member.id)]
        if cancel is not None:
            if type(cancel) is not int:
                raise UserError(_('Choose a message.'))
            queue.search(domain+[('id','=',cancel)]).unlink()
        elif body is not None:
            now=fields.Datetime.now()
            try:
                at=datetime.strptime(send_at,'%Y-%m-%d %H:%M:%S')
            except (ValueError,TypeError):
                raise UserError(_('Choose a day and time.'))
            if not now<at<=now+timedelta(days=365) or queue.search_count(domain)>=50:
                raise UserError(_('Schedule up to 50 messages within the next year.'))
            queue.create(dict(member_id=member.id,body=self._text(body,4000),send_at=at,
                              private=private is True,excluded=not member.room_id.ai_on,uid=str(uuid4())))
        return queue.search(domain).read(['body','send_at','private'],load=None)

    def _cron_sweep(self):
        super()._cron_sweep()
        now=fields.Datetime.now()
        for item in self._rows('scheduled').search([('send_at','<=',now)],limit=50):
            m=item.member_id
            if m.active and m.user_id.active and m.room_id.active:
                self._lock_room(m.room_id)
                self.with_user(m.user_id)._post(m,item.uid,body=item.body,off_record=item.private,
                                                no_read=item.excluded,mentions=[])
            item.unlink()
