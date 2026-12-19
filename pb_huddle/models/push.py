import base64
import binascii
import json
import logging
from html import escape
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from datetime import datetime, timezone
from odoo.tools import email_normalize
import re
from datetime import timedelta
from urllib.parse import urlsplit

import requests

from odoo import Command, _, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.mail.tools.web_push import DeviceUnreachableError, push_to_end_point

from .ask import AskAPI

_logger = logging.getLogger(__name__)

# Maintenance updates stay silent. For an announced feature release, set a
# (release version, first UTC day) pair. The announcement expires in 48 hours.
FEATURE_RELEASE = None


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
    kind = fields.Selection([(k, k.title()) for k in ('message','mention','task','vote','decision','date','due','late','minutes','goal','strategy','soon','morning','nudge','reply','reminder','news')], required=True)
    title = fields.Char(required=True)
    body = fields.Char(required=True)
    url = fields.Char(required=True)
    tag = fields.Char(required=True)
    send_after = fields.Datetime(required=True, index=True)
    state = fields.Selection([('queued','Queued'),('sent','Sent'),('skipped','Skipped')], default='queued', required=True, index=True)
    queued_at = fields.Datetime(default=fields.Datetime.now, index=True)
    soon_key = fields.Char(index=True)
    _once = models.Constraint('UNIQUE(soon_key)', 'This reminder was already queued.')
    mail_pending = fields.Boolean(index=True)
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
    _PUBLIC = (*AskAPI._PUBLIC, 'push_key', 'push_subscribe', 'push_unsubscribe', 'push_check', 'nudge', 'startup_health')

    def _op_startup_health(self, room_id, code):
        self._member(room_id)
        if code not in ('connection', 'startup', 'download', 'version', 'fallback', 'asset', 'mount', 'empty', 'timeout'):
            raise UserError(_('Check the update and try again.'))
        # Fixed vocabulary only. Never accept exception text, URLs or message data.
        _logger.info("Huddle startup event: %s", code)
        return True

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
        return bool(row and row.state != 'skipped' and (row.queued_at or row.create_date) >= member.joined_at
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
        titles = {'news':_('What’s new'), 'reply':_('New reply'), 'message':_('New message'), 'mention':_('You were mentioned'), 'task':_('New task'),
                  'vote':_('New vote'), 'decision':_('Decision recorded'), 'date':_('Upcoming date'),
                  'goal':_('You were added to a goal'), 'strategy':_('You were added to a strategy point'),
                  'soon':_('Starting soon'), 'morning':_('Your day'), 'nudge':_('Turn on Huddle alerts'),
                  'due':_('Task due today'), 'late':_('Overdue task'), 'minutes':_('Meeting notes')}
        values = []
        for member in members:
            if member == actor or not self._eligible(member, kind):
                continue
            present = kind in ('task','goal','strategy','mention','reply') and member.present_until and member.present_until > now
            if present and not self._is_quiet(member,now):
                self.env['bus.bus']._sendone(member.user_id.partner_id, 'pb_huddle/notice',
                    dict(room=member.room_id.id, member=member.id, title=titles[kind],
                         kind=target._name.removeprefix('pb.huddle.'), id=target.id))
            if not present and kind != 'nudge' and not self._receives(member, kind, now):
                continue
            route = 'news' if kind == 'news' else target._name.removeprefix('pb.huddle.')
            url = '/huddle#%d/%s/%d' % (member.room_id.id,route,target.id)
            values.append({'member_id':member.id,'state':'skipped' if present else 'queued','soon_key':self.env.context.get('huddle_soon'),'mail_pending':not present and kind in ('task','goal','strategy','mention','morning','nudge'),'kind':kind,'title':titles[kind],'body':body[:140],
                           'url':url,'tag':'huddle-%s-%s-%s' % (member.id,kind,target.id),
                           'send_after':now+timedelta(seconds=60 if kind=='message' else 0)})
        if values:
            self._rows('alert').create(values)
            self.env.ref('pb_huddle.cron_send_alerts')._trigger(at=values[0]['send_after'])

    def _eligible(self, member, kind):
        return (member.active and member.room_id.active and member.user_id.active and member.alert_mode != 'none'
                and (kind not in ('message','news') or member.alert_mode == 'all'))

    def _receives(self, member, kind, now):
        return self._eligible(member, kind) and (not member.present_until or member.present_until <= now)

    def _message_alerts(self, row, explicit=False):
        if any(t['kind']=='me' for t in row.mentions or []) and row.author_id.alert_mode != 'none':
            self._op_remind_me(row.room_id.id,row.id,60)
        others = row.room_id.member_ids - row.author_id
        for member in others:
            name = member.user_id.name.strip()
            words = [name, name.split()[0]] if name else []
            # Legacy clients omit mentions. New clients always send the selected IDs.
            mentioned = any(member.id in tag['people'] for tag in (row.mentions or [])) if explicit else any(re.search(r'(?<!\w)' + re.escape(word) + r'(?!\w)', row.body or '', re.I) for word in words)
            self._alert(member, 'mention' if mentioned else 'reply' if row.reply_to_id.author_id == member else 'message', row._alert_body(mentioned), row, row.author_id)

    def _send_push(self, device, payload):
        params = self.env['ir.config_parameter'].sudo()
        with DeliverySession() as session:
            push_to_end_point(device.get_base_url(), {'id':device.id,'endpoint':device.endpoint,
                'keys':json.dumps({'p256dh':device.p256dh,'auth':device.auth})}, json.dumps(payload,ensure_ascii=False),
                params.get_param('mail.web_push_vapid_private_key'),params.get_param('mail.web_push_vapid_public_key'),session)

    def _deliver(self, batch, now):
        first, last = batch[0], batch[-1]
        member = first.member_id
        if self._is_quiet(member,now) or (first.queued_at or first.create_date)<member.joined_at:
            batch.write({'state':'skipped','mail_pending':False})
            return
        if first.kind == 'nudge':
            batch.write({'state':'skipped'})
            return
        if not self._receives(member,first.kind,now) or (first.queued_at or first.create_date)<member.joined_at:
            batch.write({'state':'skipped','mail_pending':False})
            return
        payload = {'title':first.title if len(batch)==1 else _('New messages'),'body':last.body[:140] if len(batch)==1 else _('%s new messages',len(batch)),
                   'tag':first.tag,'url':last.url,'member':member.id,'alert':last.id}
        devices = self._rows('push.device').search([('user_id','=',member.user_id.id),('create_date','<=',(last.queued_at or last.create_date)+timedelta(seconds=1))])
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

        self._mail_alerts(now)

    def _channel(self, member, phone):
        if member.alert_mode != 'none':
            if phone:
                return _('Phone alerts on')
            if member.alert_email != 'never' and email_normalize(member.user_id.email):
                return _('Email only')
        return _('Nothing yet')

    def _op_nudge(self, room_id, member_id):
        actor = self._member(room_id, lock=True, admin=True)
        member = self._person(member_id, actor)
        now = fields.Datetime.now()
        if member == actor or member.alert_mode == 'none' or member.alert_email == 'never' or not email_normalize(member.user_id.email):
            raise UserError(_('Email alerts are unavailable for this person.'))
        if member.last_nudge and member.last_nudge > now - timedelta(days=1):
            raise UserError(_('You already sent a reminder. Try again tomorrow.'))
        self._alert(member, 'nudge', _('Turn on Huddle alerts'), actor.room_id, actor)
        member.last_nudge = now
        return True

    def _mail_alerts(self, now):
        pending = self._rows('alert').search([('mail_pending','=',True),('state','!=','queued')],limit=1000)
        for member in pending.member_id:
            batch = pending.filtered(lambda a: a.member_id == member)
            address = email_normalize(member.user_id.email)
            send = batch.filtered(lambda a: address and member.alert_email != 'never'
                and self._eligible(member,a.kind) and (a.queued_at or a.create_date) >= member.joined_at
                and (member.alert_email == 'always' or a.kind == 'nudge' or not a.delivered_device_ids))
            (batch - send).write({'mail_pending':False})
            if member.last_mail and member.last_mail > now - timedelta(minutes=10):
                send = send.filtered(lambda a: a.kind == 'morning')
            if not send:
                continue
            labels = {'task':_('Tasks'), 'goal':_('Goals'), 'strategy':_('Strategy points'),
                      'mention':_('Mentions'), 'morning':_('Morning notes'), 'nudge':_('Reminders')}
            lines = [_('%s: %s',labels[k],send.mapped('kind').count(k)) for k in sorted(set(send.mapped('kind')))]
            if 'nudge' in send.mapped('kind'):
                lines.append(_('Open Room and turn on Alerts on this phone.'))
            # No room, person, message or task text in mail, even for unverified addresses.
            body = ''.join('<p>%s</p>' % escape(str(line)) for line in lines)
            link = 'https://payobook.com/huddle#%s/room/%s' % (member.room_id.id, member.room_id.id)
            self.env['mail.mail'].sudo().create(dict(
                subject=_('Huddle: %s new for you',len(send)), email_to=address, auto_delete=True,
                body_html=body + '<p><a href="%s">%s</a></p>' % (link, escape(str(_('Open Huddle'))))))
            send.write({'mail_pending':False})
            member.last_mail = now

    def _clock(self, member):
        try:
            return ZoneInfo(member.tz or member.room_id.tz)
        except (ZoneInfoNotFoundError, ValueError):
            return ZoneInfo(member.room_id.tz)

    def _morning(self, member, today):
        room = member.room_id
        tomorrow = today + timedelta(days=1)
        tasks = self._rows('task').search([('room_id','=',room.id),('state','=','open'),
            ('day','<=',today), *self._mine_domain(member)], order='day desc,id')
        due = tasks.filtered(lambda t: t.day == today)
        late = (tasks - due).filtered(lambda t: today.weekday()==0 or (today-t.day).days <= 3)
        dates = self._rows('event').search([('room_id','=',room.id),('day','in',[today,tomorrow]),
                                            ('attendee_ids','in',member.ids)])
        for event in dates.filtered(lambda e:e.day==tomorrow):
            self._alert(member,'date',_('Tomorrow: %s',event.name),event)
        dates = dates.filtered(lambda e:e.day==today)
        goals = self._rows('goal')
        if today.weekday()==0:
            goals = goals.search([('room_id','=',room.id),('owner_id','=',member.id)]).filtered(
                lambda g: (g.target_day and today <= g.target_day <= today+timedelta(days=7)) or
                (g.measure and (g.number_at or g.create_date).date() <= today-timedelta(days=7)))
        first = due[:1] or late[:1] or dates[:1] or goals[:1]
        if first:
            line = _('Today: %s due · %s late · %s dates',len(due),len(late),len(dates))
            if goals:
                line += _(' · %s goals',len(goals))
            self._alert(member,'morning',line+' · '+first.name,room)

    def _cron_sweep(self):
        super()._cron_sweep()
        now = fields.Datetime.now()
        for kind in ('task','event'):
            domain = [('time','!=',False),('day','>=',now.date()-timedelta(days=1)),
                      ('day','<=',now.date()+timedelta(days=2))]
            if kind == 'task':
                domain.append(('state','=','open'))
            for item in self._rows(kind).search(domain):
                if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',item.time):
                    continue
                people = item.owner_id | item.helper_ids if kind == 'task' else item.attendee_ids
                for member in people:
                    local = datetime.combine(item.day,datetime.strptime(item.time,'%H:%M').time(),self._clock(member))
                    remaining = local.astimezone(timezone.utc).replace(tzinfo=None)-now
                    if not timedelta() < remaining <= timedelta(minutes=30):
                        continue
                    # A single flag would silence later time zones and new helpers.
                    key = '%s/%s/%s/%s/%s' % (kind,item.id,item.day,item.time,member.id)
                    if not self._rows('alert').search_count([('soon_key','=',key)]):
                        self.with_context(huddle_soon=key)._alert(member,'soon',item.time+' · '+item.name,item)

    def _feature_news(self, now):
        if not FEATURE_RELEASE:
            return
        version, day = FEATURE_RELEASE
        start = fields.Datetime.to_datetime(day)
        if not start <= now < start + timedelta(days=2):
            return
        alerted = set()
        for member in self._rows('member').search([
                ('room_id.active','=',True), ('alert_mode','=','all'), ('user_id.active','=',True)]):
            user = member.user_id.id
            if user in alerted or self._is_quiet(member,now) or not self._receives(member,'news',now):
                continue
            if not self._rows('push.device').search_count([('user_id','=',user)]):
                continue
            alerted.add(user)
            key = 'news-%s-%d' % (version,user)
            if not self._rows('alert').search_count([('soon_key','=',key)]):
                self.with_context(huddle_soon=key)._alert(member,'news',
                    _('New features are ready. Tap to see what’s changed.'),member.room_id)

    def _cron_hourly(self):
        super()._cron_hourly()
        now = fields.Datetime.now()
        self._feature_news(now)
        for member in self._rows('member').search([('room_id.active','=',True),('alert_mode','!=','none')]):
            local = now.replace(tzinfo=timezone.utc).astimezone(self._clock(member))
            if local.hour == 8 and member.last_morning_date != local.date():
                self._lock_room(member.room_id)
                self._morning(member,local.date())
                member.last_morning_date = local.date()
        self._rows('alert').search([('create_date','<',now-timedelta(days=30))],limit=2000).unlink()
        self._rows('ai.log').search([('at','<',now-timedelta(days=180))],limit=2000).unlink()
