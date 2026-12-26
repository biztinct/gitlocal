from odoo import models
from odoo.http import request

_PUBLIC_ASSETS = frozenset({'/huddle/manifest.webmanifest', '/huddle/service-worker.js'})


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _pb_first_password_door(cls, rule):
        if request.httprequest.path not in _PUBLIC_ASSETS:
            parent = getattr(super(), '_pb_first_password_door', None)
            if parent:
                return parent(rule)

    @classmethod
    def _pb_two_step_door(cls, rule):
        if request.httprequest.path not in _PUBLIC_ASSETS:
            parent = getattr(super(), '_pb_two_step_door', None)
            if parent:
                return parent(rule)

    def session_info(self):
        info = super().session_info()
        info['huddle_profile_available'] = bool(self.env['pb.huddle.member'].sudo().search_count([
            ('user_id', '=', self.env.uid), ('active', '=', True), ('room_id.active', '=', True)], limit=1))
        return info

    @classmethod
    def _get_translation_frontend_modules_name(cls):
        return [*super()._get_translation_frontend_modules_name(), 'pb_huddle']
