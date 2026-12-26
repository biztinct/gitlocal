"""Employee-only subscriptions and bounded push delivery."""
import base64
import json
import logging
import re
import uuid
from datetime import timedelta
from urllib.parse import urlsplit

import requests

from odoo import Command, api, fields, models
from odoo.addons.mail.tools.web_push import DeviceUnreachableError, push_to_end_point

_logger = logging.getLogger(__name__)
PUBLIC_KEY = 'mail.web_push_vapid_public_key'
PRIVATE_KEY = 'mail.web_push_vapid_private_key'


def valid_subscription(endpoint, p256dh, auth):
    if not isinstance(endpoint, str) or len(endpoint) > 2000 or re.search(r'[\s\\\x00-\x1f]', endpoint):
        return False
    try:
        parsed = urlsplit(endpoint)
        host = parsed.netloc.lower()
        if (parsed.scheme != 'https' or not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)*', host)
                or not parsed.path.strip('/') or parsed.fragment
                or not (host in ('fcm.googleapis.com', 'web.push.apple.com', 'updates.push.services.mozilla.com')
                        or host.endswith(('.push.apple.com', '.push.services.mozilla.com', '.notify.windows.com')))):
            return False
        for value, length in ((p256dh, 65), (auth, 16)):
            if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{21,88}={0,2}', value):
                return False
            raw = base64.urlsafe_b64decode(value.rstrip('=') + '=' * (-len(value.rstrip('=')) % 4))
            if len(raw) != length or (length == 65 and raw[0] != 4):
                return False
    except ValueError:
        return False
    return True


class DeliverySession(requests.Session):
    def post(self, url, **kwargs):
        # Let an offline phone catch up within the same working day.
        kwargs['headers'] = {**kwargs.get('headers', {}), 'TTL': str(8 * 60 * 60)}
        response = super().post(url, allow_redirects=False, **kwargs)
        if response.status_code in (404, 410):
            raise DeviceUnreachableError('Subscription expired')
        if response.status_code != 201:
            raise requests.RequestException('Delivery failed')
        return response


class PushRate(models.Model):
    _name = 'pb.me.push.rate'
    _description = 'Employee alert request limit'

    user_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade')
    operation = fields.Char(required=True)
    times = fields.Json(default=list)
    _once = models.Constraint('UNIQUE(user_id, operation)', 'This limit already exists.')


class PushDevice(models.Model):
    _name = 'pb.me.push.device'
    _description = 'Employee phone subscription'

    user_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', required=True, ondelete='cascade')
    endpoint = fields.Char(required=True)
    p256dh = fields.Char(required=True)
    auth = fields.Char(required=True)
    agent = fields.Char()
    last_ok_at = fields.Datetime()
    _once = models.Constraint('UNIQUE(endpoint)', 'This device is already registered.')

    @api.model
    def _allowed(self, op):
        # Serialize requests by account. Store at most five timestamps per operation.
        self.env.cr.execute('SELECT id FROM res_users WHERE id = %s FOR UPDATE', (self.env.uid,))
        rates = self.env['pb.me.push.rate'].sudo()
        rate = rates.search([('user_id', '=', self.env.uid), ('operation', '=', op)], limit=1)
        now = fields.Datetime.now()
        cutoff = fields.Datetime.to_string(now - timedelta(minutes=1))
        recent = [t for t in rate.times or [] if t > cutoff]
        if len(recent) >= 5:
            return False
        recent.append(fields.Datetime.to_string(now))
        if rate:
            rate.times = recent
        else:
            rates.create({'user_id': self.env.uid, 'operation': op, 'times': recent})
        return True

    @api.model
    def _public_key(self):
        params = self.env['ir.config_parameter'].sudo()
        public, private = params.get_param(PUBLIC_KEY), params.get_param(PRIVATE_KEY)
        if not public and not private:
            return self.env['mail.push.device'].sudo().get_web_push_vapid_public_key()
        return public if private else False

    @api.model
    def _own(self, employee):
        return self.sudo().search([('user_id', '=', self.env.uid), ('company_id', '=', employee.company_id.id)])

    @api.model
    def _operation(self, op, endpoint=None, p256dh=None, auth=None, previous=None, agent=''):
        alerts = self.env['pb.me.alert']
        emp = alerts._owner()
        if not emp:
            return {'off': True}
        if op == 'key':
            return {'key': self._public_key()}
        if op in ('subscribe', 'test') and not self._allowed(op):
            return {'ok': False, 'limited': True}
        own = self._own(emp)
        if op == 'test' and own:
            now = fields.Datetime.now()
            alerts.sudo().create({'user_id': self.env.uid, 'company_id': emp.company_id.id, 'kind': 'test',
                                  'url': '/my/alerts', 'key': 'test:' + uuid.uuid4().hex,
                                  'read_at': now, 'push_state': 'queued'})
            return {'ok': True}
        if op == 'unsubscribe' and isinstance(endpoint, str):
            own.filtered(lambda device: device.endpoint == endpoint).unlink()
            return {'ok': True}
        if op != 'subscribe' or not valid_subscription(endpoint, p256dh, auth):
            return {'ok': False}
        old = own.filtered(lambda device: device.endpoint == previous)
        if previous and not old:
            return {'ok': False}
        device = self.sudo().search([('endpoint', '=', endpoint)], limit=1)
        if device and (device not in own or device.auth != auth or device.p256dh != p256dh):
            return {'ok': False}
        if not device:
            self.sudo().create({'user_id': self.env.uid, 'company_id': emp.company_id.id,
                                'endpoint': endpoint, 'p256dh': p256dh, 'auth': auth, 'agent': agent[:160]})
        if old and previous != endpoint:
            old.unlink()
        return {'ok': True}

    def _send(self, payload):
        params = self.env['ir.config_parameter'].sudo()
        private, public = params.get_param(PRIVATE_KEY), params.get_param(PUBLIC_KEY)
        if not (private and public and valid_subscription(self.endpoint, self.p256dh, self.auth)):
            raise ValueError('Delivery unavailable')
        device = {'id': self.id, 'endpoint': self.endpoint,
                  'keys': json.dumps({'p256dh': self.p256dh, 'auth': self.auth})}
        with DeliverySession() as session:
            push_to_end_point(self.get_base_url(), device, json.dumps(payload, ensure_ascii=False),
                              private, public, session)


class AlertDelivery(models.Model):
    _inherit = 'pb.me.alert'

    def _payload(self, employee):
        company = self.company_id
        lang = self.user_id.lang or employee.work_contact_id.lang or company.partner_id.lang or 'en_US'
        row = self.with_context(lang=lang)
        title = 'pbme_app_name' in company._fields and (company.pbme_app_name or '').strip()
        unread = self.search_count([('user_id', '=', self.user_id.id), ('company_id', '=', company.id),
                                    ('read_at', '=', False), ('kind', '!=', 'test')])
        # The phone can be locked or signed out. Details belong in the inbox.
        body = row._sentence({}) if row.kind == 'test' else row.env._("You have a new alert.")
        return {'title': (title or company.name)[:120], 'body': body,
                'url': self.url, 'tag': f'employee-{self.id}', 'unread': unread}

    def _deliver(self):
        self.ensure_one()
        employee = self.env['hr.employee'].sudo().search([
            ('company_id', '=', self.company_id.id), ('user_id', '=', self.user_id.id)], limit=1)
        if (not employee or not self.company_id.pbme_alerts_on or not self.user_id.active
                or (self.kind != 'test' and self.company_id.pbme_alerts_since
                    and self.happened_at <= self.company_id.pbme_alerts_since)):
            self.push_state = 'none'
            return
        if self.kind == 'payslip':
            if 'hr.payslip' not in self.env:
                self.push_state = 'none'
                return
            slip = self.env['hr.payslip'].sudo().browse(self.res_id).exists()
            if not slip or slip.employee_id != employee or slip.state != 'done' or not slip._ess_visible():
                self.push_state = 'none'
                return
        payload = self._payload(employee)
        devices = self.env['pb.me.push.device'].sudo().search([
            ('user_id', '=', self.user_id.id), ('company_id', '=', self.company_id.id),
            ('create_date', '<=', self.create_date)])
        retry = False
        for device in devices - self.delivered_device_ids:
            try:
                device._send(dict(payload, device=device.id,
                                  recipient=self._recipient_tag(self.user_id.id, device.id)))
            except DeviceUnreachableError:
                device.unlink()
            except Exception:
                retry = True
            else:
                device.last_ok_at = fields.Datetime.now()
                self.write({'delivered_device_ids': [Command.link(device.id)]})
        tries = self.attempts + 1
        state = ('queued' if tries < 3 else 'failed') if retry else ('sent' if self.delivered_device_ids else 'none')
        self.write({'push_state': state, 'attempts': tries})

    @api.model
    def _cron_send_push(self, limit=100):
        try:
            with self.env.cr.savepoint():
                batch = self.sudo().search([('push_state', '=', 'queued')], order='id', limit=limit)
            for index, row in enumerate(batch, 1):
                with self.env.cr.savepoint():
                    # Progress commits release locks. Claim only the current item.
                    self.env.cr.execute("""SELECT id FROM pb_me_alert WHERE id=%s
                        AND push_state='queued' FOR UPDATE SKIP LOCKED""", (row.id,))
                    if not self.env.cr.fetchone():
                        continue
                    row = row.with_prefetch([row.id])
                    try:
                        with self.env.cr.savepoint():
                            row._deliver()
                    except Exception:
                        _logger.warning('Employee alert %s could not be sent', row.id)
                        tries = row.attempts + 1
                        row.write({'attempts': tries, 'push_state': 'failed' if tries >= 3 else 'queued'})
                if self.env.context.get('ir_cron_progress_id'):
                    if not self.env['ir.cron']._commit_progress(1, remaining=len(batch) - index):
                        break
        except Exception:
            _logger.warning('Employee push job could not finish')
