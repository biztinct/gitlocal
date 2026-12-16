# -*- coding: utf-8 -*-
"""PORTAL3 P4 — the third check:

1. Who reads why, phone and address is worked out from the seats and the
   decisions as they are NOW: the person, HR, whoever holds an open seat, a
   cover while the hand-over runs, and whoever actually decided a step.
   Somebody a step was moved away from before they decided loses it, on the
   screens and in a direct read; the stored list is rebuilt, never only added
   to.
2. Start and stop send the edit number the screen loaded.
3. Save checks the edit number properly: 0 is a real number, a missing one
   is refused.
4. The company and the country of rules never change once they exist.
5. The approvals drawer gives our step names, title, dates and status in the
   reader's language.
6. Office days skip a day the person does not work; the rules screen's
   example agrees; the cycle stays put."""

from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_remote_work.models.remote_work import feature_writes

from .test_review import ReviewFixtures


@tagged('post_install', '-at_install')
class TestRemoteThirdReview(ReviewFixtures, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._review_setup('rv3')

    def setUp(self):
        super().setUp()
        self._rw_today()

    # ------------------------------------------------------------ helpers
    def handover(self, principal, delegate, start=None, end=None):
        today = fields.Date.context_today(self.env['res.users'])
        return self.env['biz.approval.delegation'].sudo().create({
            'company_id': self.company.id, 'principal_user_id': principal.id,
            'delegate_user_id': delegate.id, 'reason': 'DEMO away',
            'date_from': start or today, 'date_to': end or today + timedelta(days=5)})

    def reads(self, user, rec):
        """(may see the private answers on screens, may read the row directly)."""
        rec.invalidate_recordset()
        screen = bool(rec.with_user(user)._rw_private_ok())
        try:
            rec.with_user(user).read(['purpose', 'contact_phone', 'contact_address'])
            direct = True
        except AccessError:
            direct = False
        return screen, direct

    def seat_of(self, rec, user):
        return self.request_of(rec).seat_ids.filtered(
            lambda s: s.status == 'open' and s.user_id == user)[:1]

    def move(self, rec, user, to_user):
        seat = self.seat_of(rec, user)
        self.assertTrue(seat, 'no open seat for %s' % user.name)
        self.env['biz.approval.engine'].with_user(self.admin_user).reassign(
            self.request_of(rec), seat.key, to_user.id, 'DEMO moved')

    # ------------------------------------------------- 1. private answers
    def test_t00_a_request_that_stopped_waits_for_nobody(self):
        """Sent back or withdrawn: the approver of a later step, who never
        decided, stops reading the private answers."""
        sent_back = self.abroad_request()
        self.assertEqual(self.reads(self.head_user, sent_back), (True, True))
        self.decide(sent_back, self.mgr_user, 'return', reason='DEMO dates')
        self.assertEqual(self.reads(self.head_user, sent_back), (False, False))
        self.assertEqual(self.reads(self.mgr_user, sent_back), (True, True), 'decided it')

    def test_t01_a_moved_step_takes_the_private_answers_with_it(self):
        rec = self.abroad_request()
        self.assertEqual(self.reads(self.mgr_user, rec), (True, True))
        self.assertEqual(self.reads(self.ceo_user, rec), (False, False))
        self.move(rec, self.mgr_user, self.ceo_user)
        # the manager never decided: no longer on screens, no longer directly
        self.assertEqual(self.reads(self.mgr_user, rec), (False, False))
        self.assertNotIn(self.mgr_user, rec.seat_user_ids)
        self.assertEqual(self.reads(self.ceo_user, rec), (True, True))
        # the equipment rows follow the request
        with self.assertRaises(AccessError):
            rec.item_ids.with_user(self.mgr_user).read(['name'])
        rec.item_ids.with_user(self.ceo_user).read(['name'])
        # the person and HR are untouched
        self.assertTrue(rec.with_user(self.emp_user)._rw_private_ok())
        self.assertTrue(rec.with_user(self.hr_user)._rw_private_ok())

    def test_t02_whoever_decided_keeps_reading(self):
        rec = self.abroad_request()
        self.decide(rec, self.mgr_user)
        # the country head is seated next; their step is moved before they decide
        self.assertEqual(self.reads(self.head_user, rec), (True, True))
        self.move(rec, self.head_user, self.ceo_user)
        self.assertEqual(self.reads(self.head_user, rec), (False, False))
        self.assertEqual(self.reads(self.mgr_user, rec), (True, True))
        self.assertEqual(self.reads(self.ceo_user, rec), (True, True))
        # finished: only who decided (and the person, HR)
        self.decide(rec, self.ceo_user, abroad_ok=True, equipment_ok=True)
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'approved')
        self.assertEqual(set(rec.seat_user_ids.ids), {self.mgr_user.id, self.ceo_user.id})
        self.assertEqual(self.reads(self.head_user, rec), (False, False))

    def test_t03_a_cover_reads_while_the_hand_over_runs(self):
        handover = self.handover(self.mgr_user, self.standin_user)
        rec = self.abroad_request()
        seat = self.seat_of(rec, self.mgr_user)
        self.assertEqual(seat.acting_user_id, self.standin_user)
        self.assertEqual(self.reads(self.standin_user, rec), (True, True))
        self.assertEqual(self.reads(self.mgr_user, rec), (True, True))     # still holds the seat
        # the hand-over ends (its last day was yesterday): the cover is out the same day
        today = fields.Date.context_today(self.env['res.users'])
        handover.write({'date_from': today - timedelta(days=3), 'date_to': today - timedelta(days=1)})
        self.assertEqual(self.reads(self.standin_user, rec), (False, False))
        self.assertEqual(self.reads(self.mgr_user, rec), (True, True))
        # a new hand-over starts while the step waits: not seated, so no read
        # (the cover is resolved when a step opens, as the engine decides it)
        self.handover(self.mgr_user, self.ceo_user)
        self.assertEqual(self.reads(self.ceo_user, rec), (False, False))

    def test_t04_a_cover_who_sent_it_back_keeps_reading_after_the_resend(self):
        handover = self.handover(self.mgr_user, self.standin_user)
        rec = self.abroad_request()
        self.decide(rec, self.standin_user, 'return')
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'draft')
        self.env['pb.me.remote'].with_user(self.emp_user).send(
            self.emp, self.abroad(self.env.ref('base.th'), other_item='DEMO screen'), draft=rec)
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'submitted')
        # the new attempt: the cover is seated again while the hand-over runs
        self.assertEqual(self.seat_of(rec, self.mgr_user).acting_user_id, self.standin_user)
        handover.action_revoke()
        # stopped early: they decided on the first attempt, so they still read
        self.assertEqual(self.reads(self.standin_user, rec), (True, True))
        self.assertEqual(self.reads(self.mgr_user, rec), (True, True))

    def test_t05_a_stray_reader_never_stays(self):
        rec = self.abroad_request()
        with feature_writes():
            rec.sudo().write({'seat_user_ids': [(4, self.ceo_user.id)]})
        self.assertEqual(self.reads(self.ceo_user, rec)[0], False)   # the screens never trusted it
        self.decide(rec, self.mgr_user)
        rec.invalidate_recordset()
        self.assertNotIn(self.ceo_user, rec.seat_user_ids)
        self.assertEqual(self.reads(self.ceo_user, rec), (False, False))

    # ------------------------------------------- 2 and 3. the edit number
    def test_t06_start_and_stop_need_the_screen_s_edit_number(self):
        hr = self.env['pb.remote.hr'].with_user(self.hr_mgr_user)
        rev = hr.rules_load(self.policy.id)['values']['revision']
        for missing in (None, '', False):
            with self.assertRaisesRegex(UserError, 'Reload the page'):
                hr.rules_stop(self.policy.id, missing)
            with self.assertRaisesRegex(UserError, 'Reload the page'):
                hr.rules_start(self.policy.id, missing)
        stopped = hr.rules_stop(self.policy.id, rev)
        self.assertFalse(stopped['values']['in_use'])
        # a screen still holding the old number is told to reload
        with self.assertRaisesRegex(UserError, 'Someone else changed these rules'):
            hr.rules_start(self.policy.id, rev)
        self.assertFalse(self.policy.in_use)
        started = hr.rules_start(self.policy.id, stopped['values']['revision'])
        self.assertTrue(started['values']['in_use'])
        with self.assertRaisesRegex(UserError, 'Someone else changed these rules'):
            hr.rules_stop(self.policy.id, stopped['values']['revision'])
        self.assertTrue(self.policy.in_use)

    def test_t07_save_checks_edit_number_zero_and_refuses_none(self):
        hr = self.env['pb.remote.hr'].with_user(self.hr_mgr_user)
        self.assertEqual(self.policy.edit_version, 0)
        for missing in (None, '', False, True):
            with self.assertRaisesRegex(UserError, 'Reload the page'):
                hr.rules_save(self.policy.id, {'days_per_year': 21}, missing)
        self.assertEqual(self.policy.days_per_year, 20)
        hr.rules_save(self.policy.id, {'days_per_year': 21}, 0)
        self.assertEqual((self.policy.days_per_year, self.policy.edit_version), (21, 1))
        # 0 is checked like any number: once the rules moved on, it is stale
        for stale in (0, '0'):
            with self.assertRaisesRegex(UserError, 'Someone else changed these rules'):
                hr.rules_save(self.policy.id, {'days_per_year': 22}, stale)
        hr.rules_save(self.policy.id, {'days_per_year': 22}, '1')
        self.assertEqual(self.policy.days_per_year, 22)

    # ------------------------------------------- 4. company and country stay
    def test_t08_company_and_country_never_change(self):
        other_co = self.env['res.company'].create({'name': 'DEMO rv3 other co'})
        self.hr_mgr_user.sudo().company_ids = [(4, other_co.id)]
        Policy = self.env['pb.remote.policy']
        for env_user in (self.hr_mgr_user, self.admin_user):
            pol = Policy.with_user(env_user).browse(self.policy.id)
            with self.assertRaisesRegex(UserError, 'cannot change'):
                pol.write({'company_id': other_co.id})
            with self.assertRaisesRegex(UserError, 'cannot change'):
                pol.write({'country_id': self.env.ref('base.sg').id})
        with self.assertRaisesRegex(UserError, 'cannot change'):
            self.policy.sudo().write({'country_id': False})
        # writing the same values (as a form does) is fine
        self.policy.with_user(self.hr_mgr_user).write({
            'company_id': self.company.id, 'country_id': self.vn.id, 'home_city': 'DEMO City'})
        self.assertEqual((self.policy.company_id, self.policy.country_id), (self.company, self.vn))

    # ------------------------------------------- 5. the reader's language
    def test_t09_the_drawer_speaks_the_reader_s_language(self):
        if not self.env['res.lang']._lang_get('vi_VN'):
            self.skipTest('Vietnamese is not installed')
        rec = self.abroad_request()
        Inbox = self.env['pb.approval.inbox'].with_user(self.mgr_user).with_context(lang='vi_VN')
        data = Inbox.get_request(self.request_of(rec).id, scope='me')
        titles = [s['title'] for s in data['steps']]
        self.assertIn('Quản lý của họ', titles, titles)
        self.assertNotIn('Their manager', titles)
        self.assertTrue(data['title'].startswith('Làm việc từ xa'), data['title'])
        self.assertEqual(data['state_label'], 'Đang chờ quyết định')
        due = [s['due_label'] for s in data['steps'] if s['due_at']]
        self.assertTrue(due and all('thg' in d for d in due), due)
        # English readers keep English; another kind of request is untouched
        en = self.env['pb.approval.inbox'].with_user(self.mgr_user).with_context(lang='en_US')
        self.assertIn('Their manager', [s['title'] for s in en.get_request(
            self.request_of(rec).id, scope='me')['steps']])

    # ------------------------------------------------------ 6. office days
    def test_t10_office_days_skip_a_day_the_person_does_not_work(self):
        if 'payroll_country' not in self.env['hr.employee']._fields:
            self.skipTest('no country of work on this database')
        part = self.calendar.copy({'name': 'DEMO rv3 Monday to Thursday'})
        part.attendance_ids.filtered(lambda a: a.dayofweek == '4').unlink()
        self.other.resource_calendar_id = part
        self.policy.write({'office_days_on': True, 'office_first_date': date(2027, 1, 8),
                           'office_every_weeks': 1})        # Fridays
        Rules = self.env['pb.remote.rules']
        first, last = date(2027, 1, 4), date(2027, 1, 31)
        fridays = [date(2027, 1, 8), date(2027, 1, 15), date(2027, 1, 22), date(2027, 1, 29)]
        self.assertEqual(Rules.office_dates(self.policy, first, last), fridays)   # cycle unchanged
        days = Rules.office_days(self.emp | self.other, first, last)
        self.assertEqual(sorted(days.get(self.emp.id, {})), fridays)
        self.assertNotIn(self.other.id, days)                 # never told to come on a day off
        # the rules screen's example agrees
        rows = Rules.office_preview(self.policy, first, 6, employee=self.other)
        self.assertTrue(rows and all(r['skipped'] and r['reason'] == 'off' for r in rows), rows)
        self.assertEqual(rows[0]['holiday'], 'not a working day')
        self.assertEqual([r['date'] for r in rows[:4]], fridays)
        full = Rules.office_preview(self.policy, first, 6, employee=self.emp)
        self.assertEqual([r['date'] for r in full[:4] if not r['skipped']], fridays)
        self.assertLessEqual(len(rows), 8)                    # a short list
        screen = self.env['pb.remote.hr'].with_user(self.hr_mgr_user).rules_preview(
            self.policy.id, {}, {'employee_id': self.other.id})
        self.assertEqual(len(screen['office']), 2)
        self.assertTrue(any('does not work on these office days' in w for w in screen['office_warnings']),
                        screen['office_warnings'])
        # a Thursday cycle: the part-timer works it, so it stays
        self.policy.write({'office_first_date': date(2027, 1, 7)})
        days = Rules.office_days(self.other, first, last)
        self.assertEqual(sorted(days[self.other.id]),
                         [date(2027, 1, 7), date(2027, 1, 14), date(2027, 1, 21), date(2027, 1, 28)])
        # the rules screen's holiday warning counts only people who work that day
        self.policy.write({'office_first_date': date(2027, 1, 8)})
        self.company.resource_calendar_id = self.calendar
        self.holiday(date(2027, 1, 8))
        other_week = self.env['resource.calendar'].create({
            'name': 'DEMO rv3 other week', 'tz': 'Asia/Ho_Chi_Minh', 'company_id': self.company.id})
        self.mgr.resource_calendar_id = other_week        # works Fridays, no holiday
        self.other.resource_calendar_id = part            # no holiday, but off on Fridays
        hr = self.env['pb.remote.hr'].with_user(self.hr_mgr_user)
        warnings = hr.rules_preview(self.policy.id, {}, {})['office_warnings']
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn('1 person', warnings[0])
