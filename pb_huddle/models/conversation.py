from datetime import timedelta

from odoo import _, fields, models
from odoo.exceptions import UserError, AccessError

from .join import JoinAPI


# Keep the four original keys so existing reactions remain reversible.
REACTIONS = ('agree', 'love', 'laugh', 'thanks', 'celebrate', 'wow',
             'clap', 'smile', 'thinking', 'concern', 'sad', 'seen')


class ConversationMessage(models.Model):
    _inherit = 'pb.huddle.message'
    mentions = fields.Json()
    pinned = fields.Boolean()
    reactions = fields.Json()


class ConversationAlert(models.Model):
    _inherit = 'pb.huddle.alert'
    opened = fields.Boolean()
    hidden = fields.Boolean()


class ConversationMember(models.Model):
    _inherit = 'pb.huddle.member'
    starred = fields.Json(groups='base.group_no_one')


class Conversation(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*JoinAPI._PUBLIC, 'inbox', 'message_mark', 'find_messages', 'remind_me')

    def _mention_targets(self, actor, body, selected):
        if not isinstance(selected, list) or len(selected)>40:
            raise UserError(_('Choose people in this room.'))
        tags = []
        for token in selected:
            if not isinstance(token,dict):
                raise UserError(_('Choose a mention.'))
            kind, key = token.get('kind'), token.get('id')
            if kind == 'all':
                people, label = actor.room_id.member_ids, 'everyone'
            elif kind == 'me':
                people, label = actor, 'me'
            elif kind == 'member':
                people = self._person(key,actor)
                label = people.user_id.name
            elif kind == 'pillar':
                point = self._in_room('brief',key,actor)
                if not point.current or point.kind != 'strategy':
                    raise UserError(_('Choose a current strategy point.'))
                people, label = point.owner_id | point.helper_ids, point.title
                if not people:
                    raise UserError(_('Choose a strategy point with a lead or helper.'))
            else:
                raise UserError(_('Choose a mention.'))
            if '@'+label not in body:
                raise UserError(_('Choose the mention again.'))
            tags.append(dict(kind=kind,id=key if kind in ('member','pillar') else 0,
                             text='@'+label, people=people.ids))
        return tags

    def _op_state(self,room_id):
        return self._with_activity(super()._op_state(room_id),room_id)

    def _op_sync(self,room_id,cursor):
        return self._with_activity(super()._op_sync(room_id,cursor),room_id)

    def _with_activity(self, data, room_id):
        member=self._member(room_id)
        pinned=self._rows('message').search([('room_id','=',member.room_id.id),('pinned','=',True),('removed','=',False)],limit=3)
        return dict(data, alerts=self._inbox(member),stars=member.starred or [],
                    pinned=[dict(id=m.id,body=(m.body or '')[:100]) for m in pinned])

    def _ser_message(self, row):
        value = super()._ser_message(row)
        if not row.removed:
            value.update(mentions=row.mentions or [], pinned=row.pinned, reactions=row.reactions or {})
        return value

    def _inbox(self, member):
        rows = self._rows('alert').search([('member_id','=',member.id),('queued_at','>=',member.joined_at),
            ('kind','!=','nudge'),('hidden','=',False),'|',('kind','!=','reminder'),'|',('state','!=','queued'),('send_after','<=',fields.Datetime.now())],
            order='id desc',limit=100)
        return [dict(id=a.id,title=a.title,body=a.body,route=a.url.partition('#')[2],
                     kind=a.kind,at=fields.Datetime.to_string(a.create_date),opened=a.opened) for a in rows]

    def _op_inbox(self, room_id, alert_id=None, opened=True):
        member = self._member(room_id)
        domain = [('member_id','=',member.id),('queued_at','>=',member.joined_at)]
        if alert_id is not None:
            if type(opened) is not bool or (type(alert_id) is not int and alert_id != 'all'):
                raise UserError(_('Choose a notification.'))
            if alert_id != 'all':
                domain.append(('id','=',alert_id))
            self._rows('alert').search(domain).write({'opened':opened})
        return self._inbox(member)

    def _op_message_mark(self, room_id, message_id, action):
        member = self._member(room_id,lock=True)
        row = self._in_room('message', message_id, member)
        if row.removed or row.kind not in ('text','voice'):
            raise UserError(_('This message is unavailable.'))
        if action == 'pin':
            row.pinned = not row.pinned
        elif action == 'star':
            member.starred = sorted(set(member.starred or []) ^ {row.id})
            return row.id in member.starred
        elif action in REACTIONS:
            reactions = dict(row.reactions or {})
            people = set(reactions.get(action,[])) ^ {member.id}
            if people:
                reactions[action] = sorted(people)
            else:
                reactions.pop(action, None)
            row.reactions = reactions
        else:
            raise UserError(_('Choose an action.'))
        self._change(row)
        return self._ser_message(row)

    def _op_find_messages(self, room_id, query='', mode='all', message_id=None, person=None, day=None):
        member = self._member(room_id)
        domain = [('room_id','=',member.room_id.id),('removed','=',False),('kind','in',('text','voice'))]
        if person:
            domain.append(('author_id','=',self._person(person,member).id))
        if day:
            start = self._day(day)
            domain += [('create_date','>=',self._midnight(start,member.room_id)),
                       ('create_date','<',self._midnight(start+timedelta(days=1),member.room_id))]
        if mode == 'star':
            domain.append(('id','in',member.starred or []))
        elif mode == 'pin':
            domain.append(('pinned','=',True))
        elif mode == 'files':
            domain.append(('attachment_ids','!=',False))
        elif mode == 'voice':
            domain.append(('kind','=','voice'))
        elif mode == 'thread':
            row = self._in_room('message',message_id,member)
            root = row.reply_to_id or row
            domain += ['|',('id','=',root.id),('reply_to_id','=',root.id)]
        if query:
            domain.append(('body','ilike',self._text(query,100)))
        rows = self._rows('message').search(domain,order='id desc',limit=100)
        return [self._ser_message(row) for row in rows]

    def _op_remind_me(self, room_id, message_id, minutes):
        member = self._member(room_id, lock=True)
        row = self._in_room('message',message_id,member)
        if row.removed or minutes not in (30,60,180,1440) or member.alert_mode == 'none':
            raise UserError(_('Choose a reminder time and turn on alerts first.'))
        url = '/huddle#%s/message/%s' % (member.room_id.id,row.id)
        self._rows('alert').create(dict(member_id=member.id,kind='reminder',title=_('Your reminder'),
            body=_('Open your saved message'),url=url,tag='huddle-remind-%s-%s'%(member.id,row.id),
            send_after=fields.Datetime.now()+timedelta(minutes=minutes)))
        return True
