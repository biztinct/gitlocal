from odoo import http
from odoo.http import request
from odoo.exceptions import AccessError, UserError


class CandidateFile(http.Controller):
    @http.route('/hiring/my-feedback/<int:feedback_id>', type='http', auth='user', methods=['GET'])
    def my_feedback(self, feedback_id):
        # sudo: resolve only the logged-in panellist's own pending invitation.
        feedback = request.env['pb.hiring.feedback'].sudo().search([
            ('id', '=', feedback_id), ('state', '=', 'pending'),
            ('panel_user_id', '=', request.env.uid), ('company_id', 'in', request.env.companies.ids),
            ('interview_id.state', 'not in', ('cancelled', 'rescheduled'))], limit=1)
        if (not feedback or request.env.user.share or not feedback.applicant_id.pb_merged_elsewhere
                or feedback.applicant_id.pb_anonymised_on or not feedback.token):
            return request.not_found()
        return request.redirect('/hiring/f/%s' % feedback.token)

    @http.route('/hiring/candidate-file/<int:attachment_id>', type='http', auth='user', methods=['GET'])
    def file(self, attachment_id, application=None):
        attachment = request.env['ir.attachment'].sudo().browse(attachment_id).exists()
        if not attachment or attachment.res_model != 'hr.applicant':
            return request.not_found()
        facade = request.env['pb.hiring']
        try:
            if application:
                if not str(application).isdecimal():
                    return request.not_found()
                app = facade._applicant(int(application))
                if not facade._person_panel_reader(app) or app.pb_merged_into_id.id != attachment.res_id:
                    return request.not_found()
            else:
                app = facade._applicant(attachment.res_id)
            permitted = facade._doc_rows(app, facade._parts(app), tokenised=False)
            if attachment_id not in [r['id'] for r in permitted]:
                return request.not_found()
        except (AccessError, UserError):
            return request.not_found()
        return request.make_response(attachment.raw, headers=[
            ('Content-Type', attachment.mimetype or 'application/octet-stream'),
            ('Content-Disposition', "attachment; filename=\"candidate-document\""),
            ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff')])
