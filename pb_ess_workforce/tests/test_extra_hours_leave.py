# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""ATTREVIEW V6: a kind of leave paid for with extra hours worked has no
allowance, but it is limited. The card, the panel and every refusal on My
Leave say so, in hours, and HR's "Apply for" drawer shows the same numbers."""

from datetime import date, timedelta

from odoo.exceptions import UserError
from odoo.tests.common import tagged

from .common import EssWorkforceCase


@tagged('post_install', '-at_install', 'attreview6')
class TestExtraHoursLeave(EssWorkforceCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Type = cls.env['hr.leave.type'].sudo()
        anchor = date.today() + timedelta(days=21)
        cls.mon = anchor - timedelta(days=anchor.weekday())

    def _kind(self, unit='hour', extra=True, **vals):
        if 'overtime_deductible' not in self.Type._fields:
            self.skipTest('Extra hours as time off need hr_holidays_attendance.')
        kind = self.Type.create(dict({
            'name': 'V6 extra ' + unit, 'requires_allocation': False, 'request_unit': unit,
            'leave_validation_type': 'hr', 'company_id': self.company.id, 'overtime_deductible': extra}, **vals))
        kind.write({'country_id': False, 'pb_policy_country_id': False})
        return kind

    def _worked(self, hours):
        self.env['hr.attendance.overtime.line'].sudo().create({
            'employee_id': self.emp_a.id, 'date': date.today() - timedelta(days=3), 'duration': hours,
            'manual_duration': hours, 'status': 'approved', 'compensable_as_leave': True})

    def _ess(self, lang='en_US'):
        return self._as(self.user_a).with_context(lang=lang)

    def _card(self, kind, lang='en_US'):
        return next(t for t in self._ess(lang).get_my_leave()['types'] if t['id'] == kind.id)

    def _preview(self, kind, start='13:00', end='15:00', day=None, last=None):
        day = day or self.mon
        hours = {'hour_from': start, 'hour_to': end} if kind.request_unit == 'hour' else {}
        return self._ess().preview_leave(kind.id, day.isoformat(), (last or day).isoformat(), **hours)

    def _refused(self, kind, start='13:00', end='15:00'):
        hours = {'hour_from': start, 'hour_to': end} if kind.request_unit == 'hour' else {}
        before = self.env['hr.leave'].sudo().search_count([('employee_id', '=', self.emp_a.id)])
        with self.assertRaises(UserError) as caught:
            self._ess().apply_leave(kind.id, self.mon.isoformat(), self.mon.isoformat(), **hours)
        self.assertEqual(self.env['hr.leave'].sudo().search_count([('employee_id', '=', self.emp_a.id)]), before)
        return caught.exception.args[0]

    def test_nothing_left(self):
        kind = self._kind()
        card = self._card(kind)
        self.assertEqual((card['counted'], card['left'], card['left_label'], card['sub'], card['low']),
                         (True, 0, '0', 'hours left', True))
        seen = self._preview(kind)
        self.assertEqual((seen['counted'], seen['blocked'], seen['unit'], seen['amount'], seen['left_after']),
                         (True, True, 'hour', 2, -2))
        self.assertIn('no extra hours left', seen['short_label'])
        self.assertEqual(self._refused(kind), seen['short_label'])

    def test_some_left(self):
        kind = self._kind()
        self._worked(3)
        card = self._card(kind)
        self.assertEqual((card['counted'], card['left_label'], card['sub'], card['low']), (True, '3', 'hours left', False))
        seen = self._preview(kind)
        self.assertEqual((seen['blocked'], seen['short_label'], seen['amount'], seen['after'], seen['left_after']),
                         (False, '', 2, 1, 1))
        self.assertEqual({k: seen['ledger'][k] for k in ('given', 'taken', 'booked', 'waiting', 'left')},
                         {'given': 3, 'taken': 0, 'booked': 0, 'waiting': 0, 'left': 3})
        long = self._preview(kind, '08:00', '12:00')
        self.assertTrue(long['blocked'])
        self.assertIn('3 hours left', long['short_label'])
        self.assertEqual(self._refused(kind, '08:00', '12:00'), long['short_label'])
        self._ess().apply_leave(kind.id, self.mon.isoformat(), self.mon.isoformat(), hour_from='13:00', hour_to='15:00')
        self.assertEqual(self._card(kind)['left_label'], '1', 'a waiting request is already taken out')
        after = self._preview(kind, day=self.mon + timedelta(days=1))
        self.assertEqual((after['ledger']['given'], after['ledger']['booked'], after['ledger']['left'],
                          after['blocked']), (3, 2, 1, True))

    def test_kind_taken_in_days_speaks_in_hours(self):
        kind = self._kind('day')
        self._worked(9)
        self.assertEqual((self._card(kind)['left_label'], self._card(kind)['sub']), ('9', 'hours left'))
        seen = self._preview(kind)
        day = seen['amount']
        self.assertGreater(day, 1)
        self.assertEqual((seen['unit'], seen['left_after'], seen['after'], seen['blocked']),
                         ('hour', 9 - day, 9 - day, False))
        two = self._preview(kind, last=self.mon + timedelta(days=1))
        self.assertEqual((two['amount'], two['blocked']), (2 * day, True))
        self.assertIn('9 hours left', two['short_label'])

    def test_hr_drawer_shows_the_same(self):
        for unit in ('hour', 'day'):
            kind = self._kind(unit)
            if unit == 'hour':
                self._worked(3)
            TO = self.env['pb.timeoff'].sudo().with_context(lang='en_US')
            row = next(k for k in TO._pb_apply_kinds_for(self.emp_a.sudo())['kinds'] if k['id'] == kind.id)
            self.assertEqual((row['counted'], row['left'], row['unit'], row['sub'], row['low']),
                             (True, 3, 'hour', 'hours left', False))
            mine = self._preview(kind)
            hours = {'hour_from': '13:00', 'hour_to': '15:00'} if unit == 'hour' else {}
            theirs = TO._pb_preview_request(self.emp_a.id, kind.id, self.mon, self.mon, **hours)
            for key in ('unit', 'amount', 'ledger', 'left_after'):
                self.assertEqual(theirs[key], mine[key], key)
            self.assertEqual(theirs['blocked'], mine['blocked'])

    def test_other_kinds_stay_as_they_were(self):
        free = self._kind('hour', extra=False, name='V6 free')
        card = self._card(free)
        self.assertEqual((card['counted'], card['left'], card['left_label']), (False, None, '–'))
        seen = self._preview(free)
        self.assertEqual((seen['counted'], seen['ledger'], seen['blocked'], seen['amount']), (False, None, False, 2))

    def test_hour_allowance_never_says_days(self):
        kind = self._kind('hour', extra=False, name='V6 counted hours', requires_allocation=True)
        seen = self._preview(kind)
        self.assertTrue(seen['blocked'])
        for text in (seen['warning'], seen['short_label']):
            self.assertNotIn('day', text)
            self.assertNotIn('date', text)

    def test_words_in_three_languages(self):
        kind = self._kind()
        said = set()
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            if lang not in dict(self.env['res.lang'].get_installed()):
                self.skipTest('Languages are not loaded.')
            self.assertTrue(self._card(kind, lang)['sub'])
            out = self._ess(lang).preview_leave(kind.id, self.mon.isoformat(), self.mon.isoformat(),
                                                hour_from='13:00', hour_to='15:00')
            said.add(out['short_label'])
        self.assertEqual(len(said), 3)

    def test_page_labels_are_translated_one_by_one(self):
        """Two labels side by side in inline tags become one term, and then
        neither is translated."""
        view = self.env.ref('pb_ess_workforce.portal_my_work_leave')
        terms = view._fields['arch_db'].get_trans_terms(view.with_context(lang='en_US').arch_db)
        for term in ('Days given', 'Hours given'):
            self.assertIn(term, terms)
