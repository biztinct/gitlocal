# -*- coding: utf-8 -*-
"""`hr.job` — the one answer to "can somebody apply for this role here?".

The application form refuses a role that is not public, belongs to another
company or website, or whose request is not open (or is a sensitive
replacement). The careers page must ask the SAME question before it offers an
"Apply" button, otherwise a signed-in person — who is shown unpublished roles —
presses Apply and lands on "page not found". Both ask here.

No leading underscore on purpose: page templates cannot call private names.
It only reads, so being callable from outside costs nothing.
"""
from odoo import models


class HrJob(models.Model):
    _inherit = 'hr.job'

    def _pb_public_roles(self, website):
        """Check the website, publication and latest request in one batch."""
        # Only public job data for this website leaves this method's callers.
        jobs = self.sudo().filtered(
            lambda j: j.active and j.is_published and j.company_id == website.company_id
            and (not j.website_id or j.website_id == website))
        # Read the latest request for each eligible job, including closed and
        # confidential ones so an earlier open request cannot expose them.
        requests = self.env['pb.hiring.requisition'].sudo().search_fetch(
            [('job_id', 'in', jobs.ids)], ['job_id', 'state', 'role_type', 'company_id',
                                         'country_id', 'pb_reach', 'location', 'jd_current_id'],
            order='id desc')
        latest = {}
        for role in requests:
            latest.setdefault(role.job_id.id, role)

        def accepts(job):
            role = latest.get(job.id)
            return not role or (role.company_id == website.company_id and role.state == 'open'
                                and role.role_type != 'sensitive_replacement')

        accepted = jobs.filtered(accepts)
        return accepted, {j.id: latest[j.id] for j in accepted if j.id in latest}

    def pb_hiring_accepts_applications(self, website):
        job = self.sudo().exists()
        return len(job) == 1 and bool(job._pb_public_roles(website)[0])
