# -*- coding: utf-8 -*-
"""PAYAI REPORTS — a file made from a report follows the report.  Written by the orchestrator.

The document workshop (`biz_report_kit`) knows nothing about payroll: its files belong to the
person who asked. A payroll file needs one thing more: when the person's access changes after the
file was made (a company taken away, a role removed, a team moved out of reach), the file must
stop being served. The job is tied to its report here, and every read of the job — the status
call and the download, which checks the job behind the attachment — asks the report's own
`_allowed` with the caller's access NOW.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError


class ReportJobGuard(models.Model):
    _inherit = 'biz.report.job'

    payai_report_id = fields.Many2one('pb.payai.report', index=True, ondelete='cascade',
                                      groups='base.group_system', string='PayAI report')

    def _payai_blocked(self):
        """The jobs of `self` whose report the caller may no longer see."""
        Report = self.env['pb.payai.report']
        return self.sudo().filtered(
            lambda job: job.payai_report_id and not Report._allowed(job.payai_report_id)).sudo(False)

    def _check_access(self, operation):
        result = super()._check_access(operation)
        if self.env.su or not self:
            return result
        blocked = self._payai_blocked()
        if not blocked:
            return result
        if result:
            return result[0] | blocked, result[1]
        return blocked, lambda: AccessError(self.env._('This report is not available to you.'))

    @api.model
    def rpc_status(self, job_id):
        if type(job_id) is int and not self.env.su and self.browse(job_id).exists()._payai_blocked():
            raise AccessError(self.env._('This report is not available to you.'))
        return super().rpc_status(job_id)
