# -*- coding: utf-8 -*-
"""SETTINGSFLOW P7a — Settings › Pay bands, the list edited row by row.

`band_list` reads under the reader's own rights and narrows to the bands this
reader's companies use; `set_band_active` archives (asked first) or brings a
band back, through the same approval route as every other band change.
"""
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.pb_pay.models.bands_approval import BANDS_WRITE


@tagged('post_install', '-at_install')
class TestSettingsBands(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.family = cls.env['pb.pay.family'].create({'name': 'SF P7a family'})
        cls.other = cls.env['res.company'].create({'name': 'SF P7a other co'})
        cls.band = cls.env['pb.pay.band'].create({
            'family_id': cls.family.id, 'level': 3, 'country_code': 'VN', 'min_amount': 10,
            'mid_amount': 20, 'max_amount': 30, 'date_from': '2026-01-01'})
        cls.theirs = cls.env['pb.pay.band'].create({
            'family_id': cls.family.id, 'level': 4, 'country_code': 'VN', 'min_amount': 10,
            'mid_amount': 20, 'max_amount': 30, 'date_from': '2026-01-01',
            'company_ids': [(6, 0, cls.other.ids)]})
        cls.manager = new_test_user(cls.env, login='sf_p7a_pay_mgr', groups='base.group_user,pb_pay.group_pay_manager')
        cls.viewer = new_test_user(cls.env, login='sf_p7a_pay_view', groups='base.group_user,pb_pay.group_pay_viewer')
        cls.basic = new_test_user(cls.env, login='sf_p7a_pay_basic', groups='base.group_user')
        for user in (cls.manager, cls.viewer):
            user.write({'company_ids': [(6, 0, cls.env.company.ids)], 'company_id': cls.env.company.id})

    def test_band_list_rights_and_companies(self):
        answer = self.env['pb.pay.bands'].with_user(self.manager).band_list(0, 50)
        self.assertTrue(answer['allowed'])
        self.assertTrue(answer['can_write'])
        ids = [r['id'] for r in answer['rows']]
        self.assertIn(self.band.id, ids)
        self.assertNotIn(self.theirs.id, ids, "another company's band never shows")
        row = next(r for r in answer['rows'] if r['id'] == self.band.id)
        self.assertEqual((row['family'], row['level'], row['country'], row['max'], row['date_from'], row['date_to']),
                         ('SF P7a family', 3, 'VN', 30, '2026-01-01', ''))
        self.assertTrue(any(f['id'] == self.family.id for f in answer['families']))
        self.assertEqual(len(answer['countries']), 8)
        # one row read back after a change
        again = self.env['pb.pay.bands'].with_user(self.manager).band_list(0, 1, [self.band.id])
        self.assertEqual([r['id'] for r in again['rows']], [self.band.id])
        # a viewer reads, never writes; a plain user is told nothing
        viewer = self.env['pb.pay.bands'].with_user(self.viewer).band_list(0, 50)
        self.assertTrue(viewer['allowed'])
        self.assertFalse(viewer['can_write'])
        with self.assertRaises(AccessError):
            self.env['pb.pay.bands'].with_user(self.viewer).save_band({'id': self.band.id, 'max_amount': 40})
        with self.assertRaises(AccessError):
            self.env['pb.pay.bands'].with_user(self.viewer).set_band_active(self.band.id, False, True)
        basic = self.env['pb.pay.bands'].with_user(self.basic).band_list(0, 50)
        self.assertEqual((basic['allowed'], basic['rows']), (False, []))

    def test_archive_asks_first_and_never_deletes(self):
        Bands = self.env['pb.pay.bands'].with_user(self.manager).with_context(**{BANDS_WRITE: True})
        for flag in (False, None, 'yes', 1):
            with self.assertRaises(UserError):
                Bands.set_band_active(self.band.id, False, flag)
        self.assertTrue(self.band.active)
        self.assertTrue(Bands.set_band_active(self.band.id, False, True)['ok'])
        self.assertTrue(self.band.exists())
        self.assertFalse(self.band.active)
        self.assertNotIn(self.band.id, [r['id'] for r in Bands.band_list(0, 50)['rows']])
        # Undo: bringing back needs no confirm
        Bands.set_band_active(self.band.id, True)
        self.assertTrue(self.band.active)

    def test_without_the_approved_flag_a_change_goes_to_the_route(self):
        """The same route as the Pay Bands screen: either carried out now (a fast lane) or held, and a held
        archive changes nothing until somebody says yes."""
        answer = self.env['pb.pay.bands'].with_user(self.manager).set_band_active(self.band.id, False, True)
        if answer.get('pending'):
            self.assertTrue(self.band.active)
            self.assertTrue(answer.get('message'))
            proposal = self.env['pb.bands.proposal'].search([('kind', '=', 'band_active')], order='id desc', limit=1)
            self.assertEqual(proposal.payload(), {'active': False, 'band_id': self.band.id})
        else:
            self.assertFalse(self.band.active)

    def test_band_active_kind_label_has_a_translation_path(self):
        """Review fix (2026-12-08): the "Archive or bring back a band" request kind is read in the reader's
        language — on the request (no title) and in the Approval Matrix's kind list — and its Vietnamese
        reaches the server's catalogue (odoo-python, with an occurrence)."""
        import os
        from odoo.modules.module import get_module_path
        from odoo.tools.translate import LazyGettext, PoFileReader
        from odoo.addons.pb_pay.models.bands_approval import KIND_WORDS
        Proposal = self.env['pb.bands.proposal']
        self.assertIsInstance(KIND_WORDS['band_active'], LazyGettext)
        self.assertEqual(Proposal._proposal_kind_label('band_active'), 'Archive or bring back a band')
        kinds = {k['key']: k['label'] for k in Proposal._approval_capabilities()['kinds']}
        self.assertEqual(kinds['band_active'], 'Archive or bring back a band')
        self.assertIsInstance(kinds['band_active'], str)
        self.assertEqual(kinds['save_band'], 'Save a band')          # the others unchanged
        python = {}
        with open(os.path.join(get_module_path('pb_pay'), 'i18n', 'vi_VN.po'), 'rb') as fh:
            for row in PoFileReader(fh):
                if row.get('type') == 'code' and row.get('value') and 'odoo-python' in row['comments']:
                    python[row['src']] = row['value']
        self.assertTrue(python.get('Archive or bring back a band'))
