from odoo import _, fields, models


class Message(models.Model):
    _name = 'pb.huddle.message'
    _description = 'Huddle message'
    _order = 'id desc'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    author_id = fields.Many2one('pb.huddle.member', required=True, index=True)
    kind = fields.Selection([(k, k.title()) for k in ('text', 'voice', 'system', 'card')], default='text', required=True)
    body = fields.Text()
    client_uid = fields.Char()
    vote_id = fields.Many2one('pb.huddle.vote', ondelete='set null')
    decision_update_id = fields.Many2one('pb.huddle.decision', ondelete='set null')
    reply_to_id = fields.Many2one('pb.huddle.message', ondelete='set null')
    off_record = fields.Boolean()
    # Written at post time. Turning reading back on never releases earlier private material.
    ai_excluded = fields.Boolean()
    attachment_ids = fields.Many2many('ir.attachment', 'pb_huddle_message_attachment_rel')
    edited_at = fields.Datetime()
    removed = fields.Boolean()
    audio_attachment_id = fields.Many2one('ir.attachment', ondelete='set null')
    duration_s = fields.Float()
    voice_state = fields.Selection([(k, k.title()) for k in ('none', 'waiting', 'writing', 'done', 'failed', 'skipped')], default='none')
    ai_state = fields.Selection([(k, k.title()) for k in ('skip', 'waiting', 'reading', 'done', 'failed')], default='skip')
    ai_attempts = fields.Integer()
    text_spoken = fields.Text()
    text_en = fields.Text()
    body_en = fields.Text()
    lang_name = fields.Char()
    lang_code = fields.Char()

    def _alert_body(self, mentioned=False):
        self.ensure_one()
        name = self.author_id.user_id.name
        if self.off_record or self.ai_excluded or self.removed:
            return _('%s sent a message', name)
        snippet = (self.body or '').strip().split('\n', 1)[0][:120]
        return _('%s mentioned you: %s', name, snippet) if mentioned else _('%s: %s', name, snippet)

    _one_send = models.Constraint('UNIQUE(room_id,author_id,client_uid)', 'This message was already sent.')


class PendingUpload(models.Model):
    _name = 'pb.huddle.upload'
    _description = 'Pending Huddle upload'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    member_id = fields.Many2one('pb.huddle.member', required=True)
    attachment_id = fields.Many2one('ir.attachment', ondelete='set null')
