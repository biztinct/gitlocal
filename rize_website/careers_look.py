"""Keep this site's own starting palette and copy in its tenant module."""
from odoo import models


class HiringCareers(models.AbstractModel):
    _inherit = 'pb.hiring'

    def _careers_defaults(self):
        values = super()._careers_defaults()
        values.update(main='#192d06', button='#cc9900', background='#f6efdf',
                      heading={'en': "Modernizing the world's most essential crop."},
                      line={'en': "We're building the infrastructure for future-proof farming — affordable finance, AI-driven agronomy and market access that boost farmer incomes while preserving our planet's water and soil."})
        return values

    def _careers_images(self):
        return {'logo': '/rize_website/static/src/img/rize_logo.png',
                'banner': '/rize_website/static/src/img/rize_terraces.jpg'}
