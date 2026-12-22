from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    pbme_app_name = fields.Char(
        string='Name under the icon', groups='base.group_system',
        help="Shown under the icon on the employee's phone. Leave empty to use the company name. "
             "Keep it short, about 12 letters.")
    pbme_app_icon = fields.Image(
        string='Icon picture', groups='base.group_system', max_width=1024, max_height=1024,
        help='A square picture, at least 512 by 512. Leave empty to use the company logo.')
