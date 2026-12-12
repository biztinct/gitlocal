# -*- coding: utf-8 -*-
"""APPROVALS P8 — every HR lead may make a late change, and the default
person who looks after announcements is the first-named one."""

from odoo.tests import tagged

from .test_hr_comm import CommCase


@tagged('post_install', '-at_install')
class TestP8HrLeads(CommCase):

    def test_p8_any_hr_lead_counts_and_one_is_the_default(self):
        role = self.env['biz.approval.role'].sudo().search(
            [('key', '=', 'hr_lead')], limit=1)
        Resp = self.env['biz.approval.responsibility'].sudo()
        Resp.search([('company_id', '=', self.company.id),
                     ('role_id', '=', role.id)]).write({'active': False})
        Resp.create({'company_id': self.company.id, 'role_id': role.id,
                     'scope_key': '', 'scope_label': self.company.name,
                     'user_id': self.resp_user.id,
                     'pool_user_ids': [(6, 0, (self.resp_user
                                               | self.stranger_user).ids)]})
        self.assertEqual(self.Default._hr_lead_for(self.company),
                         self.resp_user)
        self.assertEqual(self.Default._hr_leads_for(self.company),
                         self.resp_user | self.stranger_user)
        post = self._post()
        self.assertTrue(self.Post.browse(post.id).with_user(
            self.stranger_user)._hc_is_hr_lead(),
            'the second HR lead is an HR lead too')
        self.assertFalse(self.Post.browse(post.id).with_user(
            self.officer_user)._hc_is_hr_lead())
