import re

from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError


# Only these fields can be committed from each focused settings form. Optional
# modules still own the fields, defaults, storage and runtime interpretation.
SECTIONS = {
    'attendance_approvals': ('pb_timesheet_payroll', 'pb_timesheet_block_run'),
    'pay_run_review': ('pb_review_change_pct',),
    'employee_self_service': ('pb_ess_portal_clock', 'pb_me_project_time_enabled'),
    'ask_hr': ('pb_ask_hr_owner_id',),
    # SETTINGSFLOW P3: answered right on the Settings step. Company fields
    # (`related='company_id.…'` on the settings model), saved like
    # attendance_approvals with ONE company.write — never a second store.
    'payai_can_act': ('payai_tier_look', 'payai_tier_prepare', 'payai_tier_decide',
                      'payai_voice_go_ahead'),
    'zoho_sso': ('pb_zoho_sso_enabled', 'pb_zoho_sso_client_id',
                 'pb_zoho_sso_client_secret', 'pb_zoho_sso_accounts_url',
                 'pb_zoho_sso_auto_link_email', 'pb_zoho_sso_allowed_domains',
                 'pb_zoho_sso_default_target'),
    'branding': ('biz_debrand_brand_name', 'biz_debrand_brand_website',
                 'biz_debrand_theme_color', 'biz_debrand_product_name',
                 'biz_debrand_loader_logo', 'biz_debrand_loader_logo_url'),
}

#: SETTINGSFLOW P3 — the sections the guided Settings page answers in place.
#: Only these may be READ back by `pb_read_section`. P6 (ledger SF-R18, which
#: withdraws SF-R11) adds Zoho single sign-on and Branding: their values are
#: read back too, but never a WRITE_ONLY field and never a picture's bytes.
INLINE_SECTIONS = ('attendance_approvals', 'pay_run_review', 'employee_self_service',
                   'ask_hr', 'payai_can_act', 'zoho_sso', 'branding')

#: SETTINGSFLOW P6 — fields that are written but NEVER read back to the
#: browser ("Set · Replace"). The read answers `<field>__set` (is a value
#: saved?) in their place; an empty value sent to the save keeps the saved one.
WRITE_ONLY = ('pb_zoho_sso_client_secret',)

#: Never read: an upload whose bytes would travel as base64. Branding's
#: preview is its address (`biz_debrand_loader_logo_url`), read like any field.
NOT_READ = ('biz_debrand_loader_logo',)

#: Read-only values shown beside a section (computed by the settings model).
READ_EXTRA = {'zoho_sso': ('pb_zoho_sso_callback_url',)}

#: A colour the product can use: `#rgb` or `#rrggbb`.
_HEX = re.compile(r'^#(?:[0-9a-fA-F]{3}){1,2}$')

#: Sections whose fields are company fields, written in one `company.write`.
COMPANY_SECTIONS = ('attendance_approvals', 'payai_can_act')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    def _pb_section_guard(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(_("Only platform administrators can change these settings."))

    @api.model
    def pb_read_section(self, section):
        """SETTINGSFLOW P3 — `{field: value}` of one inline section, for the
        current company, exactly as the settings form would show it.

        Read through the settings model's own `default_get` (which runs every
        module's `get_values`), so the place a value is stored — a company
        field, a per-company parameter, a system parameter — is never second-
        guessed here. A many2one comes back as `{id, display_name}` (or False),
        a boolean as a boolean, anything else as the field's own value.
        """
        self._pb_section_guard()
        if not isinstance(section, str) or section not in INLINE_SECTIONS:
            raise ValidationError(_("This field does not belong to the selected settings section."))
        names = [name for name in SECTIONS[section]
                 if name in self._fields and name not in WRITE_ONLY and name not in NOT_READ]
        defaults = self.default_get(names + ['company_id'])
        wizard = self.new({key: value for key, value in defaults.items()
                           if key in names or key == 'company_id'})
        out = {}
        params = self.env['ir.config_parameter'].sudo()
        for name in SECTIONS[section]:
            # P6: a secret is never read back — only whether one is saved.
            if name in WRITE_ONLY and name in self._fields:
                out[name + '__set'] = bool(params.get_param(self._fields[name].config_parameter))
        names += [name for name in READ_EXTRA.get(section, ()) if name in self._fields]
        for name in names:
            field, value = self._fields[name], wizard[name]
            if field.type == 'many2one':
                out[name] = {'id': value.id, 'display_name': value.display_name} if value else False
            elif field.type == 'boolean':
                out[name] = bool(value)
            else:
                out[name] = value
        return out

    @api.model
    def _pb_section_clean(self, section, changes):
        """SETTINGSFLOW P6 — the checks a field answered on the Settings page
        needs before it is stored (the native form had its own widgets)."""
        changes = dict(changes)
        for name in WRITE_ONLY:
            # an empty secret keeps the saved one: it is never cleared by a blank box
            if name in changes and not (isinstance(changes[name], str) and changes[name].strip()):
                del changes[name]
        if 'pb_zoho_sso_accounts_url' in changes and changes['pb_zoho_sso_accounts_url']:
            from odoo.addons.pb_zoho_sso.models.res_config_settings import normalise_accounts_url
            url = normalise_accounts_url(changes['pb_zoho_sso_accounts_url'])
            if not url:
                raise ValidationError(_("Choose one of the Zoho regions in the list."))
            changes['pb_zoho_sso_accounts_url'] = url
        color = changes.get('biz_debrand_theme_color')
        if color and not _HEX.match(str(color).strip()):
            raise ValidationError(_("Type a colour like #5A4BB0."))
        if 'biz_debrand_brand_name' in changes and not (changes['biz_debrand_brand_name'] or '').strip():
            raise ValidationError(_("The product needs a name."))
        return changes

    @api.model
    def pb_save_section(self, section, changes, in_place=False):
        """Apply only edited controls, without running unrelated module setup hooks.

        `in_place`: the change comes from a field drawn on the Settings page
        itself (P6), whose checks (`_pb_section_clean`) apply — an empty secret
        box keeps the saved secret, a Zoho region and a colour are checked, the
        product keeps a name. The full native form (`native_settings.js`) does
        not send it and saves exactly as before: clearing the Zoho client
        secret there removes it."""
        self._pb_section_guard()
        if (not isinstance(section, str) or section not in SECTIONS or not isinstance(changes, dict)
                or not changes.keys() <= set(SECTIONS[section]) & self._fields.keys()):
            raise ValidationError(_("This field does not belong to the selected settings section."))
        if not changes:
            return True
        if in_place:
            changes = self._pb_section_clean(section, changes)
            if not changes:
                return True
        company = self.env.company
        params = self.env['ir.config_parameter']
        if section in COMPANY_SECTIONS:
            company.write({name: bool(value) for name, value in changes.items()})
            return True
        wizard = self.new(changes)
        for name in changes:
            value = wizard[name]
            if name == 'pb_ess_portal_clock':
                from odoo.addons.pb_ess_workforce.models.ess_workforce import CLOCK_PARAM
                params.set_param(CLOCK_PARAM % company.id, '1' if value else '0')
            elif name == 'pb_me_project_time_enabled':
                from odoo.addons.pb_me_project_time.models.project_time import PARAM
                params.set_param(PARAM % company.id, '1' if value else '0')
            elif name == 'pb_ask_hr_owner_id':
                from odoo.addons.pb_ask_hr.models.ticket import OWNER_PARAM
                if value and (not value.exists() or value.share or not value.active or company not in value.company_ids):
                    raise ValidationError(_("Choose an active internal user in this company."))
                params.set_param(OWNER_PARAM % company.id, str(value.id) if value else '')
            elif name != 'biz_debrand_loader_logo':
                field = self._fields[name]
                if name == 'pb_review_change_pct' and value < 0:
                    raise ValidationError(_("The review threshold must be zero or greater."))
                if field.type == 'integer':
                    value = str(value)  # zero explicitly disables the review flag
                elif field.type == 'char':
                    value = (value or '').strip() or False
                params.set_param(field.config_parameter, value)
        if section == 'branding':
            wizard._biz_debrand_store_loader_logo()
            wizard._biz_debrand_apply_brand()
        return True
