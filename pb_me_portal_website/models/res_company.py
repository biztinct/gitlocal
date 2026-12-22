from odoo import api, fields, models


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
        return data

    @api.model
    def save_phone_app(self, field, value):
        if field != 'alerts' or not isinstance(value, bool):
            return super().save_phone_app(field, value)
        self._require_system()
        self._phone_site().company_id.sudo().write({'pbme_alerts_on': value})
        return self._phone_app()
