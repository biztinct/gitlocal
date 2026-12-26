from odoo import api, fields, models
from odoo.exceptions import UserError

#: Core reads this on every request (`odoo.http.get_session_max_inactivity`); unset means 7 days.
SIGNIN_PARAM = 'sessions.max_inactivity_seconds'
LONG_SIGNIN = 30 * 24 * 60 * 60


class ResCompany(models.Model):
    _inherit = 'res.company'

    pbme_app_name = fields.Char(
        string='Name under the icon', groups='base.group_system',
        help="Shown under the icon on the employee's phone. Leave empty to use the company name. "
             "Keep it short, about 12 letters.")
    pbme_app_icon = fields.Image(
        string='Icon picture', groups='base.group_system', max_width=1024, max_height=1024,
        help='A square picture, at least 512 by 512. Leave empty to use the company logo.')


class PhoneSettings(models.AbstractModel):
    _inherit = 'pb.settings'

    def _phone_app(self):
        data = super()._phone_app()
        if data:
            data['alerts'] = self._phone_site().company_id.pbme_alerts_on
            data['long_signin'] = self._pbme_signin_seconds() == LONG_SIGNIN
        return data

    def _pbme_signin_seconds(self):
        value = self.env['ir.config_parameter'].sudo().get_param(SIGNIN_PARAM)
        return int(value) if value and value.isdigit() else False

    @api.model
    def save_phone_app(self, field, value):
        if field == 'long_signin' and isinstance(value, bool):
            # One value for the whole database: phones and computers, staff and employees.
            # Off removes the value, which gives back the standard 7 days.
            self._require_system()
            if not self._phone_site():
                raise UserError(self.env._("The employee website is not available."))
            self.env['ir.config_parameter'].sudo().set_param(SIGNIN_PARAM, LONG_SIGNIN if value else False)
            return self._phone_app()
        if field != 'alerts' or not isinstance(value, bool):
            return super().save_phone_app(field, value)
        self._require_system()
        self._phone_site().company_id.sudo().write({'pbme_alerts_on': value})
        return self._phone_app()
