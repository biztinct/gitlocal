from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _get_translation_frontend_modules_name(cls):
        # The employee wall is an Owl component in the website bundle.
        return [*super()._get_translation_frontend_modules_name(), "pb_me_portal_comm"]
