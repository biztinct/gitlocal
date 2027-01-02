from odoo import _, fields, models
from odoo.exceptions import AccessError, MissingError


class IrBinary(models.AbstractModel):
    _inherit = 'ir.binary'

    def _find_record(self, xmlid=None, res_model='ir.attachment', res_id=None, access_token=None, field=None):
        record = super()._find_record(xmlid, res_model, res_id, access_token, field)
        if record._name == 'pb.huddle.profile' and field == 'avatar':
            raise MissingError(_('This file is unavailable.'))
        if record._name != 'ir.attachment':
            return record
        attachment = record.sudo()
        if attachment.res_model == 'pb.huddle.upload':
            raise MissingError(_('This file is unavailable.'))
        if attachment.res_model == 'pb.huddle.message':
            message = self.env['pb.huddle.message'].sudo().browse(attachment.res_id).exists()
            if not message or message.removed or not message._has_file(attachment):
                raise MissingError(_('This file is unavailable.'))
            # A generic file link, including a previously issued link, must use
            # the current reader's room membership at the moment of download.
            self.env['pb.huddle.api']._member(message.room_id.id)
        return record


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    def _check_access(self, operation):
        result = super()._check_access(operation)
        if operation != 'read' or self.env.su or not self:
            return result
        # The ordinary attachment read API also serves binary fields. Keep its
        # deadline identical to the player and generic download URLs.
        candidates = self.sudo().filtered(lambda a: a.res_model == 'pb.huddle.message')
        if not candidates:
            return result
        expired = self.env['pb.huddle.message'].sudo().search([
            ('audio_attachment_id', 'in', candidates.ids),
            ('voice_empty_until', '<=', fields.Datetime.now()),
        ]).audio_attachment_id
        if not expired:
            return result
        denied = self.browse(expired.ids)
        if result:
            denied |= result[0]
        return denied, lambda: AccessError(_('This file is unavailable.'))
