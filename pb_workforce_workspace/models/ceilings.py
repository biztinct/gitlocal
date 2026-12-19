"""Company-scoped editor for the existing overtime engine's configuration."""
import hashlib
import json
import math

from odoo import api, models, _
from odoo.exceptions import AccessError, ValidationError

CAPS = ('daily_cap', 'weekly_cap', 'biweekly_cap', 'monthly_cap', 'annual_cap', 'annual_cap_special')


class WorkspaceCeilings(models.AbstractModel):
    _inherit = 'pb.workforce.workspace'

    @api.model
    def ceiling_settings(self):
        self._gate()
        model = self.env['pb.ot.ceiling']
        model.check_access('read')
        record = model._for_company(self.env.company)
        values = {key: record[key] for key in CAPS}
        values['name'] = record.name or _('Overtime ceilings')
        revision = hashlib.sha256(json.dumps([self.env.company.id, record.id or False,
            str(record.write_date or ''), values], sort_keys=True, default=str).encode()).hexdigest()
        return {'company_id': self.env.company.id, 'company': self.env.company.name,
                'values': values, 'revision': revision,
                'source': 'company' if record.company_id else 'shared' if record.id else 'default',
                'can_edit': model.has_access('write') and model.has_access('create'),
                'active_company_rules': model.search_count([
                    ('company_id', '=', self.env.company.id), ('active', '=', True)])}

    @api.model
    def save_ceiling_settings(self, company_id, revision, values):
        self._gate()
        model = self.env['pb.ot.ceiling']
        model.check_access('write')
        if company_id != self.env.company.id:
            raise AccessError(_('Your company has changed. Reload the screen before saving.'))
        if not isinstance(values, dict) or set(values) != set(CAPS) | {'name'}:
            raise ValidationError(_('Send the name and all six overtime limits.'))
        clean = {'name': str(values['name'] or '').strip()[:160]}
        if not clean['name']:
            raise ValidationError(_('Give these overtime limits a name.'))
        for key in CAPS:
            value = values[key]
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
                raise ValidationError(_('Each limit must be a number of hours greater than or equal to zero.'))
            clean[key] = value
        # Serialize first-save creation for the current company, then check for
        # stale edits. All configuration reads/writes retain model ACLs; no sudo.
        self.env.cr.execute('SELECT id FROM res_company WHERE id = %s FOR UPDATE', [company_id])
        model.invalidate_model()
        current = self.ceiling_settings()
        if revision != current['revision']:
            raise ValidationError(_('These limits changed while you were editing. Close the drawer and refresh before trying again.'))
        if current['active_company_rules'] > 1:
            raise ValidationError(_('More than one active ceiling configuration exists for this company. Resolve the conflicting configurations before changing limits.'))
        record = model._for_company(self.env.company)
        if record.company_id:
            record.write(clean)
        else:
            model.create(dict(clean, company_id=company_id))
        return self.ceiling_settings()
