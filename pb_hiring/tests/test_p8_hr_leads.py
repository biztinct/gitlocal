# -*- coding: utf-8 -*-
"""APPROVALS P8 — the Head of HR seat may hold several people.

The hiring readers that named "the HR lead" from the seat read its first
holder only; with a group they name, and tell, every one of them."""

from odoo.tests import tagged

from .test_rfit_f1 import RfitOfferCase


@tagged('post_install', '-at_install')
class TestP8HrLeads(RfitOfferCase):

    def setUp(self):
        super().setUp()
        role = self.env['biz.approval.role'].sudo().search(
            [('key', '=', 'hr_lead')], limit=1)
        held = self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', self.co.id), ('role_id', '=', role.id),
            ('scope_key', '=', '')], limit=1)
        held.write({'pool_user_ids': [(6, 0, (self.hr | self.outsider).ids)]})
        self.both = self.hr | self.outsider

    def test_p8_every_hr_lead_is_named_and_told(self):
        self.assertTrue(self.env['biz.approval.role'].sudo().search(
            [('key', '=', 'hr_lead')], limit=1).is_pool)
        bgv = self.env['pb.hiring.bgv'].open_for(self.req.id)
        self.assertEqual(bgv.sudo()._hr_lead_users(), self.both)
        offer = self._offer()
        self.assertEqual(offer.sudo()._hr_lead_users(), self.both)
        words = self.req.sudo()._agree_holders_names()
        self.assertIn(self.hr.name, words)
        self.assertIn(self.outsider.name, words)
