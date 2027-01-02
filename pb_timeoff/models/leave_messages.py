# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""Time off tells the employee their request was sent back (WORKFLOW-2 P5a,
owner decision D28, 11 Nov).

WHAT WAS TRUE BEFORE. A time-off request sent back by an approver became a
refusal with a note "Sent back: …" (hr_holidays has no "back to draft" while
a request is under approval). The employee heard the standard "has been
refused" message from time off and, from the approval engine, "Sent back to
you" — which never reaches an employee-home login.

WHAT IS TRUE NOW. Time off owns the one "sent back" message to the person it
is about: an email with the reason and a button to their requests, sent once
(only when the send-back really turned the request round). The engine then
leaves its own "Sent back to you" out for the person who sent it in (the same
ownership rule as approved / refused, P2b D6). No address on the employee →
the engine keeps its copy; switch `biz_approval.single_notice` at 0 → the
engine's copy is back (this email still goes, it is the area's own).
"""

import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)

RETURNED_TEMPLATE = 'pb_timeoff.mail_template_leave_returned'


class HrLeaveMessages(models.Model):
    _inherit = 'hr.leave'

    #: approved / refused: hr_holidays' own messages (P2b). Sent back: the
    #: email below (P5a, D28).
    _approval_requester_notice = ('approved', 'rejected', 'returned')

    def _approval_area_tells_requester(self, request, result):
        self.ensure_one()
        if result == 'returned':
            return bool(self._pb_employee_address())
        return True

    def _approval_return(self, request, reason):
        self.ensure_one()
        turning = self.state not in ('refuse', 'cancel')
        res = super()._approval_return(request, reason)
        if turning and self.state == 'refuse':
            self._pb_tell_sent_back(reason)
        return res

    # ------------------------------------------------------------ the email
    def _pb_employee_address(self):
        self.ensure_one()
        employee = self.sudo().employee_id
        return (employee.work_email or employee.user_id.email
                or employee.work_contact_id.email or '').strip()

    def _pb_sent_back_note(self):
        """The reason the approver gave, as written on the request."""
        self.ensure_one()
        request = self.env['biz.approval.request'].sudo().search([
            ('res_model', '=', 'hr.leave'), ('res_id', '=', self.id),
            ('state', '=', 'returned')], order='attempt desc, id desc',
            limit=1)
        return (request.return_note or '').strip()

    def _pb_sent_back_url(self):
        """Their own requests page for an employee-home login; the request
        itself (the standard redirect) for a staff login."""
        self.ensure_one()
        user = self.sudo().employee_id.user_id
        base = self.get_base_url()
        if user and user.share:
            return '%s/my/requests' % base
        return '%s/mail/view?model=hr.leave&res_id=%s' % (base, self.id)

    def _pb_mail_lang(self):
        self.ensure_one()
        employee = self.sudo().employee_id
        return (employee.user_id.lang or employee.work_contact_id.lang
                or self.sudo().company_id.partner_id.lang or 'en_US')

    def _pb_tell_sent_back(self, reason=''):
        """Queue the one email. Never raises: a decision never fails over
        mail."""
        return bool(self._pb_queue_leave_mail(RETURNED_TEMPLATE))

    def _pb_queue_leave_mail(self, template_id, **context):
        """Return the verified outgoing row ID, or False. Never send synchronously."""
        self.ensure_one()
        leave = self.sudo()
        address = leave._pb_employee_address()
        if not address:
            _logger.info('pb_timeoff: no recipient for %s on %s', template_id, leave.id)
            return False
        try:
            with self.env.cr.savepoint():
                template = self.env.ref(template_id,
                                        raise_if_not_found=False)
                if not template:
                    _logger.warning('pb_timeoff: %s is missing',
                                    template_id)
                    return False
                values = {'email_to': address, 'auto_delete': False}
                company = leave.company_id or self.env.company
                if company.email:
                    values['email_from'] = company.email_formatted
                mail_id = template.sudo().with_context(**context).send_mail(
                    leave.id, force_send=False, email_values=values)
                mail = (leave.env['mail.mail'].browse(mail_id).exists()
                        if type(mail_id) is int and mail_id else None)
                if (mail and mail.mail_message_id and mail.model == leave._name
                        and mail.res_id == leave.id and mail.email_to == address
                        and mail.state in ('outgoing', 'sent')):
                    return mail.id
                _logger.warning('pb_timeoff: no verified employee mail for %s on %s', template_id, leave.id)
                return False
        except Exception:  # noqa: BLE001
            _logger.exception('pb_timeoff: could not queue %s for %s', template_id, leave.id)
            return False

    def _pb_tell_leave_change(self, log):
        """One private alert and one queued email. No reason on a lock screen."""
        self.ensure_one()
        # Use a clean mail context, independent of tracking flags on the
        # leave write and any defaults supplied by the officer's screen.
        emp = self.sudo().employee_id
        user, company = emp.user_id, emp.company_id
        lv = self.sudo().with_context({}, lang=self._pb_mail_lang(),
                                      tz=user.tz or company.partner_id.tz or 'UTC',
                                      allowed_company_ids=[company.id], mail_notify_force_send=False)
        when = log.create_date or fields.Datetime.now()
        alert = None
        if (emp.active and user.active and company.pbme_alerts_on
                and (not company.pbme_alerts_since or when > company.pbme_alerts_since)
                and (not user.create_date or when >= user.create_date)):
            alert = dict(user_id=user.id, company_id=company.id, res_model=lv._name, res_id=lv.id,
                         kind='leave_trim' if log.after else 'leave_cancel', key='leave-change:%s' % log.id,
                         happened_at=when, url='/my/work/leave',
                         date_from=lv.request_date_from, date_to=lv.request_date_to)
        try:
            with self.env.cr.savepoint():
                # Save the usual signature, so the scan cannot announce a
                # shortened request as a fresh approval.
                Alert = lv.env['pb.me.alert']
                Alert._queue_alerts('leave', [(lv.id, lv.state, alert)])
                if alert:
                    # The shared scanner tolerates failures on individual
                    # rows. A successful call alone does not prove delivery.
                    saved = Alert.search([('key', '=', alert['key']), ('user_id', '=', user.id),
                                          ('company_id', '=', company.id), ('kind', '=', alert['kind']),
                                          ('res_model', '=', lv._name), ('res_id', '=', lv.id)], limit=1)
                    if saved:
                        log.alert_id = saved.id
                    else:
                        _logger.warning('pb_timeoff: no employee alert for change %s', log.id)
        except Exception:  # noqa: BLE001
            _logger.exception('pb_timeoff: could not record alert for %s', lv.id)
        title = (lv.env._('Your leave was shortened') if log.after
                 else lv.env._('Your leave was cancelled'))
        mail_id = lv._pb_queue_leave_mail(
            'pb_timeoff.mail_template_leave_changed', change_title=title,
            change_summary=lv.env['pb.timeoff']._change_summary(log),
            change_reason=lv.env._('Reason: %s', log.reason))
        if mail_id:
            log.mail_id = mail_id
