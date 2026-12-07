# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P5 §4.6 — owner rulings of 2026-12-07 (ledger SF-R17).

1. Insurance & Tax: a company whose country has NO published tax tables on this
   database can confirm the step with "This is right" (it handles tax itself);
   where the country has tables, the company's own published table still decides
   and the step cannot be confirmed.
2. Set up Workforce: done when the set-up studio published the roster OR one
   shift exists (shifts made by hand count).

Every reading call is made as a real user (SF-R8): the reader holds the payroll
manager role, which reads tax tables, and the administrator permission, which
may press "This is right".
"""
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

STAT = 'statutory/statutory'
WFS = 'workforce_workspace/setup'


@tagged('post_install', '-at_install')
class TestSfR17(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ['base.group_system']
        # payroll manager reads tax tables; attendance manager reads shifts
        for xmlid in ('pb_hr_payroll_base.group_payroll_base_manager',
                      'hr_attendance.group_hr_attendance_manager'):
            if cls.env.ref(xmlid, raise_if_not_found=False):
                groups.append(xmlid)
        cls.reader = new_test_user(cls.env, login='sf_p5_r17', groups=','.join(groups))
        cls.Param = cls.env['ir.config_parameter'].sudo()
        cls.Param.search(['|', ('key', '=like', 'pb_settings.live%'),
                          ('key', '=like', 'pb_settings.confirmed.%')]).unlink()

    def _settings(self):
        return self.env['pb.settings'].with_user(self.reader)

    def _pay(self):
        return self._settings().setup_progress(visible={'pay': [STAT]})['pages']['pay']

    def _need_tables(self):
        if 'hr.payroll.tax.table' not in self.env:
            self.skipTest('no tax tables on this database')

    def _set_country(self, xmlid):
        self.env.company.country_id = self.env.ref(xmlid)

    def _publish(self, table):
        self.env.cr.execute("UPDATE hr_payroll_tax_table SET state = 'published' WHERE id = %s", [table.id])
        table.invalidate_recordset(['state'])

    def _table(self, company, code):
        return self.env['hr.payroll.tax.table'].sudo().create({
            'name': 'SF P5 %s' % code, 'code': 'SFPFIVE%s%d' % (code, company.id),
            'company_id': company.id, 'country_code': code})

    # ------------------------------------------------------------ Insurance & Tax
    def test_r17_1_a_country_with_no_tables_is_confirmable(self):
        self._need_tables()
        # Laos: not a country the tax tables can name, so nothing can be checked.
        self._set_country('base.la')
        pay = self._pay()
        self.assertIn(STAT, pay['needed'])
        self.assertIn(STAT, pay['confirmable'])
        self.assertNotIn(STAT, pay['done'])
        self.assertEqual(self._settings()._rule_state(STAT), 'confirm')
        # This is right -> done; Undo -> needed again
        self._settings().confirm_step(STAT)
        self.assertIn(STAT, self._pay()['done'])
        self._settings().confirm_step(STAT, on=False)
        pay = self._pay()
        self.assertNotIn(STAT, pay['done'])
        self.assertIn(STAT, pay['needed'])
        self.assertFalse(self.Param.get_param('pb_settings.confirmed.' + STAT))

    def test_r17_1b_a_known_country_with_no_published_table_is_confirmable(self):
        self._need_tables()
        self._set_country('base.ph')
        self.env.cr.execute("UPDATE hr_payroll_tax_table SET state = 'draft' WHERE country_code = 'PH'")
        self.env['hr.payroll.tax.table'].invalidate_model(['state'])
        self.assertIn(STAT, self._pay()['confirmable'])
        # The fact says so, in plain words.
        facts = self._settings().step_facts([STAT])['facts'].get(STAT) or []
        self.assertTrue(any('This is right' in (row.get('value') or '') for row in facts), facts)
        self.assertFalse(any('odoo' in str(row).lower() for row in facts))

    def test_r17_2_tables_for_the_country_but_not_this_company(self):
        self._need_tables()
        self._set_country('base.vn')
        mine = self.env.company
        self.env.cr.execute("UPDATE hr_payroll_tax_table SET state = 'draft' WHERE country_code = 'VN' "
                            "AND company_id = %s", [mine.id])
        other = self.env['res.company'].create({'name': 'SF P5 other company'})
        self._publish(self._table(other, 'VN'))
        self.env['hr.payroll.tax.table'].invalidate_model(['state'])
        pay = self._pay()
        self.assertIn(STAT, pay['needed'])
        self.assertNotIn(STAT, pay['confirmable'])
        self.assertNotIn(STAT, pay['done'])
        with self.assertRaises(UserError):
            self._settings().confirm_step(STAT)
        # No "no tables" line where the country has tables.
        facts = self._settings().step_facts([STAT])['facts'].get(STAT) or []
        self.assertFalse(any('This is right' in (row.get('value') or '') for row in facts), facts)
        # This company's own published table: done.
        self._publish(self._table(mine, 'VN'))
        self.assertIn(STAT, self._pay()['done'])

    def test_r17_2c_vietnam_older_tables_count_and_wording(self):
        """Vietnam's rates may live in the older Vietnam tax table (payobook has
        three): this company's active one is done; with none anywhere the step is
        confirmable but never says "none built in" (pay schemes work out tax)."""
        self._need_tables()
        if 'vietnam.tax.table' not in self.env:
            self.skipTest('no Vietnam tax tables on this database')
        self._set_country('base.vn')
        self.env.cr.execute("UPDATE hr_payroll_tax_table SET state = 'draft' WHERE country_code = 'VN'")
        self.env['hr.payroll.tax.table'].invalidate_model(['state'])
        Legacy = self.env['vietnam.tax.table'].sudo()
        Legacy.search([]).write({'active': False})
        pay = self._pay()
        self.assertIn(STAT, pay['confirmable'])
        facts = self._settings().step_facts([STAT])['facts'].get(STAT) or []
        values = ' '.join(str(row.get('value') or '') for row in facts)
        self.assertIn('pay schemes already work out tax', values)
        self.assertNotIn('None built in', values)
        Legacy.create({'name': 'SF P5 VN', 'code': 'SFPFIVEVN', 'company_id': self.env.company.id})
        pay = self._pay()
        self.assertIn(STAT, pay['done'])
        self.assertNotIn(STAT, pay['confirmable'])

    def test_r17_2b_an_old_mark_does_not_outlive_the_tables(self):
        """A "This is right" mark counts only while the step is confirmable."""
        self._need_tables()
        self._set_country('base.vn')
        mine = self.env.company
        self.env.cr.execute("UPDATE hr_payroll_tax_table SET state = 'draft' WHERE country_code = 'VN' "
                            "AND company_id = %s", [mine.id])
        other = self.env['res.company'].create({'name': 'SF P5 other company 2'})
        self._publish(self._table(other, 'VN'))
        self.env['hr.payroll.tax.table'].invalidate_model(['state'])
        self.Param.set_param('pb_settings.confirmed.' + STAT, '1|2026-12-07')
        self.assertNotIn(STAT, self._pay()['done'])

    # ------------------------------------------------------------ Set up Workforce
    @staticmethod
    def _no_shifts(Shift):
        if 'active' in Shift._fields:
            Shift.search([]).write({'active': False})
        else:
            Shift.search([]).unlink()

    def test_r17_3_a_hand_made_shift_sets_workforce_up(self):
        if 'hr.shift.template' not in self.env:
            self.skipTest('no shifts on this database')
        company = self.env.company
        if 'pb_wfs_live_on' in company._fields:
            company.pb_wfs_live_on = False
        Shift = self.env['hr.shift.template']
        self._no_shifts(Shift)
        self.assertFalse(self._settings()._done_workforce_setup())
        Shift.create({'name': 'SF P5 morning', 'code': 'SFP5M', 'start_hour': 8.0, 'end_hour': 17.0})
        self.assertTrue(self._settings()._done_workforce_setup())
        if 'pb_wfs_live_on' in company._fields:
            # the studio's own finish still counts on its own
            self._no_shifts(Shift)
            company.pb_wfs_live_on = '2026-12-07'
            self.assertTrue(self._settings()._done_workforce_setup())
