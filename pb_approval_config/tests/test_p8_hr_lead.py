# -*- coding: utf-8 -*-
"""APPROVALS P8 — the HR lead takes several people ("any one of them").

T1 the upgrade sets the group flag on a copy that had it unset, and running it
again changes nothing; T2 each existing holder becomes the only member, their
backup is kept but never used; T3 the screen refuses a self-service login that
cannot hold a seat (the same refusal a single holder meets); T4 a person added
on People & backups can decide what is already waiting; T5 the readers on this
module's screens (the People grid, "Move it" candidates).
"""

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.tests.common import build, role_step
from odoo.addons.pb_approval_config.models.hr_lead_pool import (
    make_hr_lead_a_group,
)

from .common import MatrixCase


@tagged('post_install', '-at_install')
class TestP8HrLead(MatrixCase):

    # ------------------------------------------------------------- helpers
    def _hr_route(self):
        """The generic process routed to the company's HR lead."""
        Binding = self.env['biz.approval.binding'].sudo()
        Binding.search([('company_id', '=', self.company.id),
                        ('process_id', '=', self.process.id)]).write(
            {'active': False})
        flow = self.env['biz.approval.workflow'].sudo().create({
            'name': 'P8 HR lead route', 'company_id': self.company.id,
            'process_id': self.process.id, 'owner_user_id': self.boss.id})
        version = self.env['biz.approval.workflow.version'].sudo().create({
            'workflow_id': flow.id, 'revision': 1, 'status': 'draft',
            'definition': build([role_step('hr', 'hr_lead', scope='company',
                                           title='HR lead check')])})
        engine = self.engine.sudo()
        checks = engine.validate_for_publish(version.id)
        engine.publish(version.id, version.draft_revision, None, 'test',
                       [w['code'] for w in checks['warnings']])
        Binding.create({'company_id': self.company.id,
                        'process_id': self.process.id, 'scope_key': '',
                        'scope_label': self.company.name, 'kind_key': 'any',
                        'workflow_id': flow.id, 'mode': 'follow'})
        return flow

    def _cell(self, role_key='hr_lead', scope_key=''):
        grid = self.as_admin('pb.approval.matrix').get_people(self.company.id)
        return next(c for role in grid['roles'] if role['key'] == role_key
                    for c in role['cells'] if c['scope_key'] == scope_key)

    # ============================================================== T1 flag
    def test_t1_the_upgrade_sets_the_flag_once(self):
        self.assertTrue(self.role_hr_lead.is_pool,
                        'this database has been upgraded: HR lead is a group')
        row = self.hold(self.role_hr_lead, self.hr, backup=self.fin)
        # put this copy back to how a database looked before P8
        cr = self.env.cr
        cr.execute("UPDATE biz_approval_role SET is_pool = FALSE "
                   "WHERE key = 'hr_lead'")
        cr.execute("DELETE FROM biz_approval_resp_pool_rel WHERE resp_id = %s",
                   (row.id,))
        self.env.invalidate_all()
        self.assertFalse(self.role_hr_lead.is_pool)
        self.env.flush_all()
        cr.execute("SELECT write_date FROM biz_approval_responsibility "
                   "WHERE id = %s", (row.id,))
        stamp = cr.fetchone()[0]

        first = make_hr_lead_a_group(self.env)
        self.assertEqual(first['flag_set'], 1)
        self.assertGreaterEqual(first['filled'], 1)
        self.assertGreaterEqual(first['with_backup'], 1)
        self.assertTrue(self.role_hr_lead.is_pool)

        second = make_hr_lead_a_group(self.env)
        self.assertEqual((second['flag_set'], second['filled']), (0, 0),
                         'a second run changes nothing')
        cr.execute("SELECT write_date FROM biz_approval_responsibility "
                   "WHERE id = %s", (row.id,))
        self.assertEqual(cr.fetchone()[0], stamp,
                         'the row itself was never written')

    # =============================================== T2 holder, backup kept
    def test_t2_the_holder_is_the_only_member_and_the_backup_is_unused(self):
        row = self.hold(self.role_hr_lead, self.hr, backup=self.fin)
        self.env.cr.execute(
            "DELETE FROM biz_approval_resp_pool_rel WHERE resp_id = %s",
            (row.id,))
        self.env.invalidate_all()
        make_hr_lead_a_group(self.env)
        self.assertEqual(row.pool_user_ids, self.hr)
        self.assertEqual(row.backup_user_id, self.fin,
                         'the backup is kept, recoverable')
        self._hr_route()
        # HR lead asks for something themselves: a single holder's backup
        # would have taken the seat; the group's stored backup does not
        request = self.env['biz.approval.request'].browse(
            self.ask(user=self.hr)['request_id'])
        seats = request.seat_ids
        self.assertEqual(seats.user_id, self.hr)
        self.assertNotIn(self.fin, seats.user_id | seats.acting_user_id)
        cell = self._cell()
        self.assertEqual(cell['state'], 'pool')
        self.assertEqual(cell['pool_names'], [self.hr.name])
        self.assertEqual(cell['pool_ids'], [self.hr.id])

    def test_t2_saving_a_group_does_not_wipe_the_stored_backup(self):
        row = self.hold(self.role_hr_lead, self.hr, backup=self.fin)
        self.as_admin('pb.approval.matrix').set_responsibility(
            self.company.id, 'hr_lead', '', self.hr.id, False, False, '',
            [self.hr.id, self.asker.id])
        self.assertEqual(row.pool_user_ids, self.hr | self.asker)
        self.assertEqual(row.backup_user_id, self.fin)

    # ======================================================== T3 the screen
    def test_t3_any_one_of_on_people_and_backups(self):
        matrix = self.as_admin('pb.approval.matrix')
        matrix.set_responsibility(self.company.id, 'hr_lead', '', self.hr.id,
                                  False, False, '', [self.hr.id, self.fin.id])
        cell = self._cell()
        self.assertEqual(cell['state'], 'pool')
        self.assertEqual(sorted(cell['pool_names']),
                         sorted([self.hr.name, self.fin.name]))
        self.assertEqual(sorted(cell['pool_ids']),
                         sorted([self.hr.id, self.fin.id]))
        event = self.env['biz.approval.event'].sudo().search([
            ('company_id', '=', self.company.id),
            ('kind', '=', 'responsibility_changed')], limit=1)
        self.assertIn(self.fin.name, event.summary)
        # one person only is a group of that person
        matrix.set_responsibility(self.company.id, 'hr_lead', '', self.fin.id)
        self.assertEqual(self._cell()['pool_names'], [self.fin.name])

    def test_t3_a_self_service_login_that_cannot_hold_a_seat_is_refused(self):
        portal = self.env['res.users'].with_context(
            no_reset_password=True).create({
                'name': 'Pia Portal', 'login': 'am_p8_portal',
                'company_id': self.company.id,
                'company_ids': [(6, 0, [self.company.id])],
                'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        # a client's admin AND a system administrator (the platform person,
        # whose pool members were never checked before P8)
        system = self._user('am_p8_system', 'Sid System', groups=[
            'base.group_user', 'base.group_system',
            'biz_approval_workflow.group_approval_admin'])
        for who in (self.boss, system):
            with self.assertRaises(UserError) as caught:
                self.env['pb.approval.matrix'].with_user(who).with_company(
                    self.company).set_responsibility(
                        self.company.id, 'hr_lead', '', self.hr.id, False,
                        False, '', [self.hr.id, portal.id])
            self.assertIn('Pia Portal', str(caught.exception))
        # the single-holder refusal is unchanged
        with self.assertRaises(UserError):
            self.as_admin('pb.approval.matrix').set_responsibility(
                self.company.id, 'finance', '', portal.id)

    # ====================================== T4 added while a request waits
    def test_t4_a_person_added_on_screen_can_decide_what_waits(self):
        self.hold(self.role_hr_lead, self.hr)
        self._hr_route()
        request = self.env['biz.approval.request'].browse(
            self.ask()['request_id'])
        self.assertEqual(request.seat_ids.user_id, self.hr)
        saved = self.as_admin('pb.approval.matrix').set_responsibility(
            self.company.id, 'hr_lead', '', self.hr.id, False, False, '',
            [self.hr.id, self.fin.id])
        self.assertEqual(saved['added_to_waiting'], 1)
        request.invalidate_recordset()
        self.assertIn(self.fin, request.seat_ids.filtered(
            lambda s: s.status == 'open').user_id)
        # the new person sees it as their turn and decides it
        def mine(user):
            listing = self.Inbox.with_user(user).with_company(
                self.company).list_requests('mine')
            return [c['id'] for c in listing['cards']]
        self.assertIn(request.id, mine(self.fin))
        self.assertIn(request.id, mine(self.hr))
        self.engine.with_user(self.fin).decide(request.id, 'hr', 'approve')
        request.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))
        self.assertFalse(request.seat_ids.filtered(
            lambda s: s.status == 'open'))
        self.assertNotIn(request.id, mine(self.hr),
                         'the first person\'s list clears')
        # nothing new waits: saving again adds nobody
        again = self.as_admin('pb.approval.matrix').set_responsibility(
            self.company.id, 'hr_lead', '', self.hr.id, False, False, '',
            [self.hr.id, self.fin.id])
        self.assertEqual(again['added_to_waiting'], 0)

    # ================================================== T5 screen readers
    def test_t5_move_it_offers_everybody_in_a_group(self):
        self.hold(self.role_hr_lead, self.hr)
        self._hr_route()
        request = self.env['biz.approval.request'].browse(
            self.ask()['request_id'])
        # a group elsewhere whose SECOND person was invisible before P8
        signatory = self.env.ref('pb_approval_config.role_signatory')
        self.env['biz.approval.responsibility'].create({
            'company_id': self.company.id, 'role_id': signatory.id,
            'scope_key': '', 'user_id': self.officer.id,
            'pool_user_ids': [(6, 0, (self.officer | self.fin).ids)]})
        ids = [p['id'] for p in self.Inbox.with_user(self.boss)
               ._move_candidates(request)]
        self.assertIn(self.fin.id, ids)
        self.assertIn(self.officer.id, ids)
        self.assertNotIn(self.hr.id, ids, 'already on the step')

    def test_t5_covered_by_names_the_whole_group(self):
        signatory = self.env.ref('pb_approval_config.role_signatory')
        self.env['biz.approval.responsibility'].create({
            'company_id': self.company.id, 'role_id': signatory.id,
            'scope_key': '', 'user_id': self.officer.id,
            'pool_user_ids': [(6, 0, (self.officer | self.fin).ids)]})
        grid = self.as_admin('pb.approval.matrix').get_people(self.company.id)
        row = next(r for r in grid['roles'] if r['key'] == 'signatory')
        inherited = [c for c in row['cells'] if c.get('state') == 'inherited']
        for cell in inherited:
            self.assertIn(self.fin.name, cell['text'])
            self.assertIn(self.officer.name, cell['text'])

    # ======================== the owner's point: a group of one (2026-12-10)
    def test_p8_a_group_of_one_says_so_on_the_request_and_on_the_screen(self):
        self.hold(self.role_hr_lead, self.hr)
        self.assertTrue(self._cell()['pool_single'],
                        'People & backups shows the quiet hint')
        self._hr_route()
        request = self.env['biz.approval.request'].browse(
            self.ask(user=self.hr)['request_id'])
        self.assertEqual(request.state, 'pending')
        # the card in the inbox says it plainly, not "waiting for Hana HR"
        card = self.Inbox.sudo()._card(request)
        self.assertIn('nobody can approve it yet', card['nobody_note'])
        self.assertIn('second person', card['nobody_note'])
        detail = self.Inbox.with_user(self.hr).with_company(
            self.company).get_request(request.id)
        self.assertTrue(any('nobody can approve it yet' in n
                            for n in detail['seat_notes']),
                        'the request itself says it too')
        # a second person mends it: the hint goes, the card names people
        self.as_admin('pb.approval.matrix').set_responsibility(
            self.company.id, 'hr_lead', '', self.hr.id, False, False, '',
            [self.hr.id, self.fin.id])
        self.assertFalse(self._cell()['pool_single'])
        request.invalidate_recordset()
        card = self.Inbox.sudo()._card(request)
        self.assertIn(self.fin.name, card['waiting_for'])
        self.assertFalse(card['nobody_note'])

    # ======== with the country rules that landed beside P8 (origin/19.1)
    def _country_route(self, steps):
        Binding = self.env['biz.approval.binding'].sudo()
        Binding.search([('company_id', '=', self.company.id),
                        ('process_id', '=', self.process.id)]).write(
            {'active': False})
        flow = self.env['biz.approval.workflow'].sudo().create({
            'name': 'P8 country route', 'company_id': self.company.id,
            'process_id': self.process.id, 'owner_user_id': self.boss.id})
        version = self.env['biz.approval.workflow.version'].sudo().create({
            'workflow_id': flow.id, 'revision': 1, 'status': 'draft',
            'definition': build(steps)})
        engine = self.engine.sudo()
        checks = engine.validate_for_publish(version.id)
        self.assertFalse(checks['errors'], checks['errors'])
        engine.publish(version.id, version.draft_revision, None, 'test',
                       [w['code'] for w in checks['warnings']])
        Binding.create({'company_id': self.company.id,
                        'process_id': self.process.id, 'scope_key': '',
                        'scope_label': self.company.name, 'kind_key': 'any',
                        'workflow_id': flow.id, 'mode': 'follow'})

    def _country_employee(self, country, manager=None):
        employees = self.env['hr.employee'].sudo().with_company(self.company)
        if 'payroll_country' not in employees._fields:
            self.skipTest('Employee country of work is unavailable')
        return employees.create({
            'name': 'DEMO P8 Asker', 'user_id': self.asker.id,
            'company_id': self.company.id, 'payroll_country': country,
            'parent_id': manager.id if manager else False})

    def test_p8_a_country_step_and_an_hr_lead_step_together(self):
        """A country rule names one person per country (or the manager); an
        HR-lead step on the same route still reaches the whole group."""
        self._country_employee('VN')
        self.hold(self.role_hr_lead, self.hr)
        self.as_admin('pb.approval.matrix').set_responsibility(
            self.company.id, 'hr_lead', '', self.hr.id, False, False, '',
            [self.hr.id, self.officer.id])
        country = {'key': 'c1', 'kind': 'approve', 'title': 'By country',
                   'who': {'mode': 'country',
                           'countries': {'VN': self.fin.id}},
                   'min_amount': 0, 'condition': None}
        self._country_route([country, role_step('hr', 'hr_lead',
                                                scope='company',
                                                title='HR lead check')])
        request = self.env['biz.approval.request'].browse(
            self.ask()['request_id'])
        steps = request.step_ids.sorted('sequence')
        self.assertEqual(steps[0].seat_ids.user_id, self.fin)
        self.assertEqual(steps[1].seat_ids.user_id, self.hr | self.officer,
                         'the HR-lead step reaches the whole group')
        self.engine.with_user(self.fin).decide(request.id, 'c1', 'approve')
        self.engine.with_user(self.officer).decide(request.id, 'hr',
                                                   'approve')
        request.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))

    def test_p8_a_stuck_country_step_moves_on_by_itself(self):
        """Country not in the rules and no manager yet: stuck. The manager is
        recorded later; the hourly job resolves the step from the frozen facts
        and the manager is asked."""
        self.env.cr.execute("UPDATE biz_approval_request SET state = "
                            "'cancelled' WHERE state = 'blocked'")
        employee = self._country_employee('SG')
        country = {'key': 'c1', 'kind': 'approve', 'title': 'By country',
                   'who': {'mode': 'country',
                           'countries': {'VN': self.fin.id}},
                   'min_amount': 0, 'condition': None}
        self._country_route([country])
        request = self.env['biz.approval.request'].browse(
            self.ask()['request_id'])
        self.assertEqual(request.state, 'blocked')
        self.assertEqual(self.engine._cron_retry_stuck(), 0,
                         'still nobody: left as it was')
        boss_emp = self.env['hr.employee'].sudo().create({
            'name': 'DEMO P8 Manager', 'user_id': self.hr.id,
            'company_id': self.company.id})
        employee.parent_id = boss_emp
        self.assertEqual(self.engine._cron_retry_stuck(), 1)
        request.invalidate_recordset()
        self.assertEqual(request.state, 'pending')
        self.assertEqual(request.seat_ids.filtered(
            lambda s: s.status == 'open').user_id, self.hr)
        self.assertTrue(self.env['biz.approval.outbox'].sudo().search_count([
            ('request_id', '=', request.id), ('kind', '=', 'your_turn'),
            ('user_id', '=', self.hr.id)]))
