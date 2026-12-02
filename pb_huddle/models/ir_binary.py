from odoo import _, models
from odoo.exceptions import MissingError


class IrBinary(models.AbstractModel):
    _inherit = 'ir.binary'

    def _find_record(self, xmlid=None, res_model='ir.attachment', res_id=None, access_token=None, field=None):
        record = super()._find_record(xmlid, res_model, res_id, access_token, field)
        if record._name != 'ir.attachment':
            return record
        attachment = record.sudo()
        if attachment.res_model == 'pb.huddle.upload':
            raise MissingError(_('This file is unavailable.'))
        if attachment.res_model == 'pb.huddle.message':
            message = self.env['pb.huddle.message'].sudo().browse(attachment.res_id).exists()
            if not message or message.removed or attachment not in (message.attachment_ids | message.audio_attachment_id):
                raise MissingError(_('This file is unavailable.'))
            # A generic file link, including a previously issued link, must use
            # the current reader's room membership at the moment of download.
            self.env['pb.huddle.api']._member(message.room_id.id)
        return record
