# -*- coding: utf-8 -*-
"""SETTINGSFLOW tidy (2026-12-09), item 5 — T4.

Remove demo people, pressed by somebody who may remove demo people (a platform
administrator) but is NOT a Time Off administrator, used to leave the demo
world's refused leave requests behind with the stock "Refused Time-Off
requests can only be deleted by Administrators". The demo world's OWN leave
requests now go; a leave request that is not on the world's register — the
same kind, the same state — is never touched; and on a database that is not a
demo one the button still files an approval request instead.
"""
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.pb_hr_payroll_formula.models.demo_approval import DEMO_WRITE


@tagged('post_install', '-at_install')
class TestTidyLeaveRemoval(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.remover = new_test_user(
            cls.env, login='sf_tidy_demo_remover', groups='base.group_user,base.group_system')
        company = cls.env.company
        cls.kind = cls.env['hr.leave.type'].sudo().create({
            'name': 'SF tidy leave kind', 'requires_allocation': False,
            'company_id': company.id})
        cls.demo_person = cls.env['hr.employee'].sudo().create(
            {'name': 'DEMO Tidy Person', 'company_id': company.id})
        cls.real_person = cls.env['hr.employee'].sudo().create(
            {'name': 'Tidy Real Person', 'company_id': company.id})
        cls.seed = cls.env['pb.demo.seed'].sudo().create({
            'name': 'DEMO tidy removal', 'profile': 'adopted',
            'state': 'loaded', 'company_id': company.id})

    def _refused_leave(self, person, days_ago):
        day = fields.Date.today() - timedelta(days=days_ago)
        leave = self.env['hr.leave'].sudo().create({
            'name': 'SF tidy', 'employee_id': person.id,
            'holiday_status_id': self.kind.id,
            'request_date_from': day, 'request_date_to': day})
        # refused the plain way: the approval engines a database may have in front of
        # action_refuse are not what this test is about
        self.env.cr.execute("UPDATE hr_leave SET state = 'refuse' WHERE id = %s", [leave.id])
        leave.invalidate_recordset(['state'])
        self.assertEqual(leave.state, 'refuse')
        return leave

    def test_t4_a_non_time_off_admin_removes_the_demo_worlds_refused_leave(self):
        user = self.remover
        self.assertFalse(user.has_group('hr_holidays.group_hr_holidays_user'))
        self.assertFalse(user.has_group('hr_holidays.group_hr_holidays_manager'))
        demo_leaves = self._refused_leave(self.demo_person, 20) | self._refused_leave(self.demo_person, 40) \
            | self._refused_leave(self.demo_person, 60)
        real_leave = self._refused_leave(self.real_person, 20)
        self.seed._register_records(self.demo_person, label='A demo person')
        self.seed._register_records(demo_leaves, label='Demo leave')

        # the stock rule this fixes, as it stands for this person
        with self.assertRaisesRegex(Exception, 'can only be deleted by Administrators'):
            with self.env.cr.savepoint():
                real_leave.with_user(user).sudo().unlink()

        seed = self.seed.with_user(user).with_context(**{DEMO_WRITE: True})
        answer = seed.action_remove()
        params = answer['params']
        self.assertEqual(params['title'], 'Demo data removed', params)
        self.assertNotIn('Administrators', params['message'])
        self.assertFalse(demo_leaves.exists(), 'a demo leave request was left behind')
        self.assertFalse(self.demo_person.exists())
        self.assertEqual(self.seed.state, 'empty')
        # never wider than the register: the same kind, the same state, not on it
        self.assertTrue(real_leave.exists())
        self.assertEqual(real_leave.state, 'refuse')

    def test_t4b_a_database_that_is_not_a_demo_one_still_asks_for_approval(self):
        leave = self._refused_leave(self.demo_person, 20)
        self.seed._register_records(leave, label='Demo leave')
        Seed = type(self.env['pb.demo.seed'])
        with patch('odoo.addons.pb_demo_seed.models.demo_seed.is_demo_db', return_value=False), \
                patch.object(Seed, '_demo_proposal', autospec=True, wraps=Seed._demo_proposal) as asked, \
                patch.object(type(self.env['pb.demo.proposal']), 'propose', autospec=True) as propose:
            propose.return_value.answer.return_value = {'applied': False, 'with_whom': 'the approver'}
            answer = self.seed.with_user(self.remover).action_remove()
        asked.assert_called_once()
        propose.assert_called_once()
        self.assertEqual(answer['params']['title'], 'Sent for approval')
        self.assertTrue(leave.exists(), 'nothing is removed before the approval')
        self.assertEqual(self.seed.state, 'loaded')
