import base64
import binascii
import json
import logging
import re
from datetime import timedelta
from urllib.parse import urlsplit

import requests

from odoo import Command, _, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.mail.tools.web_push import DeviceUnreachableError, push_to_end_point

from .ask import AskAPI

_logger = logging.getLogger(__name__)


class PushDevice(models.Model):
    _name = 'pb.huddle.push.device'
    _description = 'Huddle phone subscription'

    user_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade')
    endpoint = fields.Char(required=True)
    p256dh = fields.Char(required=True)
    auth = fields.Char(required=True)
    agent = fields.Char()
    last_ok_at = fields.Datetime()
    _endpoint_unique = models.Constraint('UNIQUE(endpoint)', 'This phone is already registered.')


class Alert(models.Model):
    _name = 'pb.huddle.alert'
    _description = 'Huddle alert'
    _order = 'id'

    member_id = fields.Many2one('pb.huddle.member', required=True, ondelete='cascade', index=True)
    kind = fields.Selection([(k, k.title()) for k in ('message','mention','task','vote','decision','date','due','late','minutes')], required=True)
    title = fields.Char(required=True)
    body = fields.Char(required=True)
    url = fields.Char(required=True)
    tag = fields.Char(required=True)
    send_after = fields.Datetime(required=True, index=True)
    state = fields.Selection([('queued','Queued'),('sent','Sent'),('skipped','Skipped')], default='queued', required=True, index=True)
    attempts = fields.Integer()
    delivered_device_ids = fields.Many2many('pb.huddle.push.device')


class DeliverySession(requests.Session):
    """The shared helper returns normally for transient HTTP errors. Let our queue retry."""
    def post(self, url, **kwargs):
        response = super().post(url, allow_redirects=False, **kwargs)
        if response.status_code in (404, 410):
            raise DeviceUnreachableError('Subscription expired')
        if response.status_code != 201:
            raise requests.RequestException('Delivery failed')
        return response


class AlertsAPI(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*AskAPI._PUBLIC, 'push_key', 'push_subscribe', 'push_unsubscribe', 'push_check')

    def _push_member(self, room_id=None):
        if room_id:
            return self._member(room_id)
        member = self._rows('member').search([('user_id','=',self.env.uid),('room_id.active','=',True)], limit=1)
        if not member:
            raise AccessError(_('Ask an admin to add you.'))
        return member

    def _op_push_key(self, room_id=None):
        self._push_member(room_id)
        return self.env['mail.push.device'].sudo().get_web_push_vapid_public_key()

    def _op_push_check(self, room_id, member_id, alert_id=None):
        member = self._member(room_id)
        if member.id != member_id or member.alert_mode == 'none':
            return False
        if not alert_id:
            return True
        row = self._rows('alert').search([('id','=',alert_id),('member_id','=',member.id)],limit=1)
        return bool(row and row.state != 'skipped' and row.create_date >= member.joined_at
                    and self._receives(member,row.kind,fields.Datetime.now()))

    def _op_push_subscribe(self, endpoint, p256dh, auth, agent='', room_id=None, previous=None):
        member = self._push_member(room_id)
        try:
            parsed = urlsplit(endpoint) if isinstance(endpoint, str) and len(endpoint) <= 2000 else None
        except ValueError:
            parsed = None
        host = parsed.netloc.lower() if parsed else ''
        if (not parsed or parsed.scheme != 'https' or not re.fullmatch(r'[a-z0-9.-]+',host)
                or not parsed.path.strip('/') or parsed.fragment
                or not (host in ('fcm.googleapis.com','web.push.apple.com','updates.push.services.mozilla.com')
                        or any(host.endswith('.'+suffix) for suffix in ('push.apple.com','push.services.mozilla.com','notify.windows.com')))):
            raise UserError(_('This phone could not register for alerts.'))
        for value, length in ((p256dh,65),(auth,16)):
            if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_-]{21,88}={0,2}',value):
                raise UserError(_('This phone could not register for alerts.'))
            try:
                encoded = value.rstrip('=')
                raw = base64.urlsafe_b64decode(encoded + '='*(-len(encoded)%4))
            except (ValueError, binascii.Error):
                raise UserError(_('This phone could not register for alerts.')) from None
            if len(raw) != length or (length == 65 and raw[0] != 4):
                raise UserError(_('This phone could not register for alerts.'))
        devices = self._rows('push.device')
        if previous and not devices.search_count([('endpoint','=',previous),('user_id','=',member.user_id.id)]):
            raise AccessError(_('This phone could not register for alerts.'))
        current = devices.search([('endpoint','=',endpoint)],limit=1)
        if current and (current.user_id != member.user_id or current.auth != auth or current.p256dh != p256dh):
            raise UserError(_('Turn alerts off and on again on this phone.'))
        if not current:
            devices.create({'user_id':member.user_id.id,'endpoint':endpoint,'p256dh':p256dh,'auth':auth,'agent':str(agent)[:160]})
        if previous and previous != endpoint:
            self._op_push_unsubscribe(previous,room_id)
        return True

    def _op_push_unsubscribe(self, endpoint, room_id=None):
        self._push_member(room_id)
        self._rows('push.device').search([('user_id','=',self.env.uid),('endpoint','=',endpoint)]).unlink()
        return True

    def _alert(self, members, kind, body, target, actor=None):
        now = fields.Datetime.now()
        titles = {'message':_('New message'), 'mention':_('You were mentioned'), 'task':_('New task'),
                  'vote':_('New vote'), 'decision':_('Decision recorded'), 'date':_('Upcoming date'),
                  'due':_('Task due today'), 'late':_('Overdue task'), 'minutes':_('Meeting notes')}
        values = []
        for member in members:
            if not self._receives(member, kind, now) or member == actor:
                continue
            url = '/huddle#%d/%s/%d' % (member.room_id.id,target._name.removeprefix('pb.huddle.'),target.id)
            values.append({'member_id':member.id,'kind':kind,'title':titles[kind],'body':body[:140],
                           'url':url,'tag':'huddle-%s-%s-%s' % (member.id,kind,target.id),
                           'send_after':now+timedelta(seconds=60 if kind=='message' else 0)})
        if values:
            self._rows('alert').create(values)
            self.env.ref('pb_huddle.cron_send_alerts')._trigger(at=values[0]['send_after'])

    def _receives(self, member, kind, now):
        return (member.active and member.room_id.active and member.user_id.active and member.alert_mode != 'none'
                and (kind != 'message' or member.alert_mode == 'all')
                and (not member.present_until or member.present_until <= now))

    def _message_alerts(self, row):
        others = row.room_id.member_ids - row.author_id
        for member in others:
            name = member.user_id.name.strip()
            words = [name, name.split()[0]] if name else []
            mentioned = any(re.search(r'(?<!\w)' + re.escape(word) + r'(?!\w)', row.body or '', re.I) for word in words)
            self._alert(member, 'mention' if mentioned else 'message', row._alert_body(mentioned), row, row.author_id)

    def _send_push(self, device, payload):
        params = self.env['ir.config_parameter'].sudo()
        with DeliverySession() as session:
            push_to_end_point(device.get_base_url(), {'id':device.id,'endpoint':device.endpoint,
                'keys':json.dumps({'p256dh':device.p256dh,'auth':device.auth})}, json.dumps(payload,ensure_ascii=False),
                params.get_param('mail.web_push_vapid_private_key'),params.get_param('mail.web_push_vapid_public_key'),session)

    def _deliver(self, batch, now):
        first, last = batch[0], batch[-1]
        member = first.member_id
        if not self._receives(member,first.kind,now):
            batch.write({'state':'skipped'})
            return
        payload = {'title':first.title if len(batch)==1 else _('New messages'),'body':last.body[:140] if len(batch)==1 else _('%s new messages',len(batch)),
                   'tag':first.tag,'url':last.url,'member':member.id,'alert':last.id}
        devices = self._rows('push.device').search([('user_id','=',member.user_id.id),('create_date','<=',last.create_date)])
        retry = False
        for device in devices - first.delivered_device_ids:
            try:
                self._send_push(device,payload)
            except DeviceUnreachableError:
                device.unlink()
            except Exception:
                retry = True
                _logger.info('Huddle alert delivery will be retried (queue row %d)', first.id)
            else:
                device.last_ok_at = now
                batch.write({'delivered_device_ids':[Command.link(device.id)]})
        tries = first.attempts+1
        state = 'queued' if retry and tries < 3 else ('skipped' if retry or not first.delivered_device_ids else 'sent')
        batch.write({'state':state,'attempts':tries,'send_after':now+timedelta(minutes=1)})

    def _cron_send_alerts(self):
        now = fields.Datetime.now()
        alerts = self._rows('alert')
        for first in alerts.search([('state','=','queued'),('send_after','<=',now)],limit=300):
            if first.state != 'queued' or first.send_after > now:
                continue
            batch = first
            if first.kind == 'message':
                batch |= alerts.search([('member_id','=',first.member_id.id),('kind','=','message'),('state','=','queued'),
                                        ('attempts','=',first.attempts),('id','>',first.id),
                                        ('create_date','<=',first.create_date+timedelta(seconds=60))])
            self._deliver(batch,now)

    def _cron_hourly(self):
        super()._cron_hourly()
        now = fields.Datetime.now()
        for room in self._rows('room').search([]):
            local = self._local_time(room,now)
            today = local.date()
            if local.hour < 9 or room.last_morning_date == today or not room.member_ids:
                continue
            self._lock_room(room)
            room.last_morning_date = today
            for event in self._rows('event').search([('room_id','=',room.id),('day','=',today+timedelta(days=1)),('reminded','=',False)]):
                body = _('Tomorrow %s: %s',event.time,event.name) if event.time else _('Tomorrow: %s',event.name)
                self._alert(event.attendee_ids,'date',body,event)
                event.reminded = True
            for task in self._rows('task').search([('room_id','=',room.id),('state','=','open'),('day','in',[today,today-timedelta(days=1)])]):
                due = task.day == today
                self._alert(task.owner_id,'due' if due else 'late',_('Due today: %s',task.name) if due else _('Late: %s',task.name),task)
        self._rows('alert').search([('create_date','<',now-timedelta(days=7))],limit=2000).unlink()
        self._rows('ai.log').search([('at','<',now-timedelta(days=180))],limit=2000).unlink()
