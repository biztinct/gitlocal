from urllib.parse import urlencode

from markupsafe import Markup

from odoo import models


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    def _payobook_recipient_url(self):
        self.ensure_one()
        base = self.get_base_url().rstrip('/')
        if not self.user_id.share:
            return base + '/mail/view?' + urlencode({'model': self.res_model, 'res_id': self.res_id})
        if self.res_model == 'biz.approval.request':
            return base + '/my/team/approvals/%s' % self.res_id
        if self.res_model in ('hr.leave', 'hr.overtime.request', 'pb.business.trip'):
            approval = self.env['biz.approval.request'].sudo().search([
                ('res_model', '=', self.res_model), ('res_id', '=', self.res_id),
                ('state', '=', 'pending'), ('step_ids', 'any', [
                    ('status', '=', 'active'), ('seat_ids', 'any', [
                        ('acting_user_id', '=', self.user_id.id), ('status', '=', 'open')])])],
                order='id desc', limit=1)
            if approval:
                return base + '/my/team/approvals/%s' % approval.id
            return base + '/my/team/approvals'
        return base + '/my'


class ApprovalNotification(models.Model):
    _inherit = 'biz.approval.outbox'

    def _can_notify_portal(self, kind, user, request):
        return bool(request and kind in ('your_turn', 'reminder', 'covering')
                    and user._can_hold_approval_seat(request.company_id))

    def _deliver(self):
        self.ensure_one()
        if not self.user_id.share:
            return super()._deliver()
        req = self.request_id
        if not self._can_notify_portal(self.kind, self.user_id, req):
            return
        seat = req.step_ids.filtered(lambda s: s.status == 'active').seat_ids.filtered(
            lambda s: s.status == 'open' and s.acting_user_id == self.user_id)
        if not seat:
            return
        url = '%s/my/team/approvals/%s' % (req.get_base_url().rstrip('/'), req.id)
        self = self.with_context(lang=self.user_id.lang or 'en_US')
        subject = self.env._('Your approval is needed: %s', req.title)
        self.env['mail.mail'].sudo().create({
            'subject': subject,
            'body_html': Markup('<p>%s</p><p><a href="%s">%s</a></p>') % (
                subject, url, self.env._('Open this request in Payobook')),
            'recipient_ids': [(6, 0, self.user_id.partner_id.ids)],
            'email_from': req.company_id.partner_id.email_formatted or self.env.company.email_formatted,
            'auto_delete': True,
        })
