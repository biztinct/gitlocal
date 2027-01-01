"""Employee inbox. Neither this model nor the device table has user ACLs."""
import re
from urllib.parse import unquote, urlsplit

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import format_date
from odoo.tools.misc import hmac


ICONS = {
    'payslip': 'banknote', 'leave_ok': 'umbrella', 'leave_no': 'umbrella', 'leave_back': 'umbrella',
    'leave_cancel': 'umbrella', 'leave_trim': 'umbrella',
    'request_ok': 'check-circle', 'request_no': 'file-text', 'approval': 'users',
    'shift': 'clock', 'notice': 'bell', 'test': 'bell',
}


class ResCompany(models.Model):
    _inherit = 'res.company'

    pbme_alerts_on = fields.Boolean(
        string='Alerts for employees', default=True, groups='base.group_system',
        help='Show a bell on the employee pages and let employees get alerts on their phone.')

    pbme_alerts_since = fields.Datetime(
        string='Alerts turned on', readonly=True, copy=False, groups='base.group_system')

    def write(self, vals):
        # Re-saving an enabled switch must not move the cutoff for pending decisions.
        if vals.get('pbme_alerts_on'):
            enabled = self.filtered('pbme_alerts_on')
            reopened = self - enabled
            if reopened:
                super(ResCompany, reopened).write(dict(vals, pbme_alerts_since=self.env.cr.now()))
                return super(ResCompany, enabled).write(vals) if enabled else True
        return super().write(vals)


class EmployeeAlert(models.Model):
    _name = 'pb.me.alert'
    _description = 'Employee alert'
    _order = 'happened_at desc, id desc'

    user_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', required=True, index=True, ondelete='cascade')
    kind = fields.Selection([(k, k.replace('_', ' ').title()) for k in ICONS], required=True)
    res_model = fields.Char()
    res_id = fields.Integer()
    url = fields.Char(required=True)
    key = fields.Char(required=True)
    happened_at = fields.Datetime(required=True, index=True, default=fields.Datetime.now)
    read_at = fields.Datetime(index=True)
    label = fields.Char()
    request_model = fields.Char()
    date_from = fields.Date()
    date_to = fields.Date()
    new_shift = fields.Boolean()
    push_state = fields.Selection([('none', 'Off'), ('queued', 'Waiting'), ('sent', 'Sent'),
                                   ('failed', 'Failed')], required=True, default='none', index=True)
    attempts = fields.Integer(default=0)
    delivered_device_ids = fields.Many2many('pb.me.push.device')
    _once = models.Constraint('UNIQUE(user_id, key)', 'This alert already exists.')

    @api.constrains('url')
    def _check_url(self):
        for row in self:
            path = unquote(urlsplit(row.url).path)
            if (not re.match(r'^/my(?:/|$|\?)', row.url) or '..' in path.split('/')
                    or '\\' in path or re.search(r'[\x00-\x1f]', row.url)):
                raise ValidationError(self.env._("This page is unavailable."))

    @api.model
    def _owner(self):
        user = self.env.user
        if user._is_public() or not user.active:
            return False
        employees = self.env['hr.employee'].sudo()
        own = [('user_id', '=', user.id)]
        employee = (employees.search(own + [('company_id', '=', self.env.company.id)], limit=1)
                    or employees.search(own, limit=1))
        return employee if employee and employee.company_id.pbme_alerts_on else False

    @api.model
    def _inbox(self, employee):
        return [('user_id', '=', self.env.uid), ('company_id', '=', employee.company_id.id),
                ('kind', '!=', 'test')]

    @api.model
    def _recipient_tag(self, uid, device):
        # Compare accounts even if the old subscription has expired or rotated.
        # This tag grants no access and discloses neither account nor employee id.
        return hmac(self.sudo().env, 'pb.me.alert.recipient', (uid, device))

    @api.model
    def _state(self, endpoint=None, device=None):
        employee = self._owner()
        state = {}
        if type(device) is int:
            state['recipient'] = self._recipient_tag(self.env.uid, device)
        if not employee:
            return dict(state, off=True, unread=0)
        state['unread'] = self.sudo().search_count(self._inbox(employee) + [('read_at', '=', False)])
        if isinstance(endpoint, str) and len(endpoint) <= 2000 and '\x00' not in endpoint:
            domain = [('user_id', '=', self.env.uid), ('company_id', '=', employee.company_id.id),
                      ('endpoint', '=', endpoint)]
            if device is not None:
                domain.append(('id', '=', device if type(device) is int else 0))
            state['subscribed'] = bool(self.env['pb.me.push.device'].sudo().search_count(domain, limit=1))
        return state

    def _sentence(self, types, change=None):
        self.ensure_one()
        _ = self.env._
        if self.kind == 'test':
            return _("Alerts are on. This is how they will look.")
        label = self.label
        if (self.kind in ('leave_cancel', 'leave_trim') and self.date_from
                and 'pb.timeoff' in self.env):
            # Render when read, in the recipient's current language.
            label = change['dates'] if change else self.env['pb.timeoff']._range(self.date_from, self.date_to)
        elif self.date_from:
            fmt = self.env['pb.me.home'].fmt_date
            label = (format_date(self.env, self.date_from, date_format='MMMM')
                     if self.kind == 'payslip' else fmt(self.date_from))
            if self.date_to and self.date_to != self.date_from:
                label += ' – ' + fmt(self.date_to)
        if self.kind == 'payslip':
            return _("Your payslip for %s is ready", label)
        if self.kind == 'leave_cancel':
            return _("Your leave was cancelled (%s)", label)
        if self.kind == 'leave_trim':
            return _("Your leave was shortened. Your new dates are %s.", label)
        if self.kind == 'leave_ok':
            return _("Your leave was approved (%s)", label)
        if self.kind == 'leave_back':
            return _("Your leave request was sent back (%s)", label)
        if self.kind == 'leave_no':
            return _("Your leave was not approved (%s)", label)
        if self.kind == 'request_ok':
            return _("Your request was approved: %s", types.get(self.res_model) or label)
        if self.kind == 'request_no':
            return _("Your request was not approved: %s", types.get(self.res_model) or label)
        if self.kind == 'approval':
            if self.request_model:
                label = ', '.join(filter(None, (label, types.get(self.request_model) or _("Request"))))
            return _("%s is waiting for your OK", label)
        if self.kind == 'shift':
            if not self.date_from:
                return _("Your shift changed")
            return _("You have a new shift on %s", label) if self.new_shift else _("Your shift on %s changed", label)
        # Only the subject is copied from a delivered notice, never its body.
        return _("Notice: %s", label or _("Company announcement"))

    @api.model
    def _types(self):
        home = self.env['pb.me.home']
        sources = home.optional('pb.me.home', lambda model: model._my_requests_sources()) or []
        return {s['model']: s['label'] for s in sources}

    def _ago(self, now):
        seconds = int((now - self.happened_at).total_seconds())
        if seconds < 60:
            return self.env._("Just now")
        if seconds < 3600:
            return self.env._("%s min ago", seconds // 60)
        if seconds < 86400:
            return self.env._("%s h ago", seconds // 3600)
        return self.env['pb.me.home'].fmt_date(
            fields.Datetime.context_timestamp(self, self.happened_at).date())

    @api.model
    def _open_inbox(self):
        employee = self._owner()
        if not employee:
            return False
        now = fields.Datetime.now()
        types = self._types()
        tz = self.env['pb.me.home']._pbme_tz_name(employee)
        rows = self.sudo().with_context(tz=tz).search(self._inbox(employee))
        groups = {'new': [], 'earlier': []}
        changes = {}
        if 'pb.timeoff' in self.env:
            edited = rows.filtered(lambda a: a.kind in ('leave_cancel', 'leave_trim'))
            changes = self.env['pb.timeoff']._employee_changes(employee, alerts=edited)
        for row in rows:
            change = changes.get(row.id)
            groups['earlier' if row.read_at else 'new'].append({
                'icon': ICONS[row.kind], 'text': row._sentence(types, change), 'url': row.url,
                'reason': change['reason'] if change else '',
                'ago': row._ago(now),
            })
        rows.filtered(lambda row: not row.read_at).write({'read_at': now})
        return groups
