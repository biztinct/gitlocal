# -*- coding: utf-8 -*-
"""LEAVESETUP P3 — tests 1–7, 11 and 12 (8 and 9 live with the Settings page,
`pb_settings/tests/test_leavesetup_p3.py`; 10 with Learn,
`pb_learn/tests/test_leavesetup_lessons.py`).

Everything goes through the page's server half (`pb.leave.setup`) as the
person the test names, on P1's fixture company (`LeaveSetupCase`, kept on
its leave route at creation — C2 would otherwise switch it over).
"""
import re
from datetime import date, datetime
from unittest.mock import patch

import polib

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from . import test_leavesetup_p2 as p2
from .test_leavesetup_p1 import LeaveSetupCase

ROOT, ADDONS = p2.ROOT, p2.ADDONS
#: Words that never reach a screen: P2's list, and "engine" (handover §0).
BANNED_P3 = re.compile(r'(?i)\b(?:odoo|workflows?|bindings?|routes?|adopt\w*|engines?)\b')
ALLOWANCE_JS = ROOT / 'static/src/js/leave_set_up_allowance.js'


@tagged('post_install', '-at_install', 'leavesetup')
class TestLeaveSetupP3(LeaveSetupCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.sg = ref('base.sg')
        cls.id_ = ref('base.id')
        # a reader who may also open People & backups (the Approvals page's set-up right)
        cls.boss_admin = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO Paz People', 'login': 'ls_p3_people', 'email': 'ls_p3_people@example.com',
            'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
            'group_ids': [(6, 0, [ref(g).id for g in (
                'base.group_user', 'hr_holidays.group_hr_holidays_manager',
                'biz_approval_workflow.group_approval_config')])]})

    # ============================================================ helpers
    def fac(self, user=None):
        return self.env['pb.leave.setup'].with_user(
            user or self.admin).with_company(self.company)

    def board(self, user=None):
        return self.fac(user).get_set_up()

    def keys(self, data=None):
        return {c['key'] for c in (data or self.board())['checks']}

    def in_singapore(self):
        """The company works in Singapore: its people's country of work and
        its calendar's country (a holiday calendar for Singapore, empty)."""
        self.company.country_id = self.sg
        calendar = self.company.resource_calendar_id
        calendar.pb_country_id = self.sg
        self.env['hr.employee'].search([('company_id', '=', self.company.id)]).invalidate_recordset()
        return calendar

    def holiday(self, calendar, name='DEMO LS P3 holiday'):
        day = date(date.today().year, 6, 15)
        return self.env['resource.calendar.leaves'].sudo().create({
            'name': name, 'calendar_id': calendar.id, 'company_id': self.company.id,
            'date_from': datetime.combine(day, datetime.min.time()),
            'date_to': datetime.combine(day, datetime.max.time().replace(microsecond=0)),
            'time_type': 'leave'})

    def settle_pay(self):
        """Every kind this page lists has a pay answer (shared kinds of the
        test database included; the transaction is rolled back)."""
        open_ids = [k['id'] for k in self.board()['kinds'] if k['pay_open']]
        self.Kind.with_context(active_test=False).browse(open_ids).write(
            {'pb_pay_treatment': 'paid', 'pb_pay_funding': 'employer'})

    # ================================================================== 1
    def test_01_the_moved_list_saves_through_the_same_calls(self):
        kind = self.kind('hr', requires_allocation=True, pb_ls_earning='yearly',
                         pb_ls_days_per_year=12, active=True)
        Fac = self.fac()
        # the three payloads the adapter sends (leave_set_up_allowance.js saveKindCell)
        Fac.save_kind(kind.id, {'days_per_year': 15})
        self.assertEqual(kind.pb_ls_days_per_year, 15)
        Fac.save_kind(kind.id, {'pay': 'unpaid', 'funding': 'none'})
        self.assertEqual((kind.pb_pay_treatment, kind.pb_pay_funding), ('unpaid', 'none'))
        Fac.save_kind(kind.id, {'pay': 'paid', 'funding': 'employer'})
        Fac.save_kind(kind.id, {'funding': 'external'})
        self.assertEqual((kind.pb_pay_treatment, kind.pb_pay_funding), ('paid', 'external'))
        # Undo of a pay change: pay, who pays and both shares as they were
        row = Fac._row(kind)
        Fac.save_kind(kind.id, {'pay': 'unpaid', 'funding': 'none'})
        Fac.save_kind(kind.id, {'pay': row['pay'], 'funding': row['funding'],
                                'pay_pct': row['pay_pct'], 'employer_pct': row['employer_pct']})
        self.assertEqual(Fac._row(kind)['funding'], 'external')
        # the row carries every key the list reads
        for key in ('days_per_year', 'pay', 'funding', 'pay_pct', 'employer_pct', 'pay_label',
                    'policy', 'earning', 'counted', 'state', 'pay_open'):
            self.assertIn(key, row)
        # the step reads the switched-on kinds through the list's own page
        page = Fac.get_kinds_page({'state': ['on']}, None, None, 0, 200)
        self.assertIn(kind.id, [r['id'] for r in page['rows']])
        # a kind a leave policy owns keeps the existing sentence, nothing written
        Setup = type(self.env['pb.leave.setup'])
        with patch.object(Setup, '_policy_bound', return_value=True):
            with self.assertRaises(UserError) as caught:
                Fac.save_kind(kind.id, {'pay': 'unpaid', 'funding': 'none'})
        self.assertEqual(caught.exception.args[0], 'How this kind is paid is set by your leave policy.')
        self.assertEqual(kind.pb_pay_treatment, 'paid')
        # the code: moved here, not copied (pb_settings has none, test 8)
        code = ALLOWANCE_JS.read_text()
        for line in ('orm.call(MODEL, "save_kind", [row.id, { days_per_year: Number(value) || 0 }])',
                     'orm.call(MODEL, "save_kind", [row.id, { funding: value }])',
                     'orm.call(MODEL, "save_kind", [row.id, { pay: value, funding }])',
                     'const vals = { pay: value, funding: was.funding };',
                     'vals.pay_pct = was.pct', 'vals.employer_pct = was.employerPct',
                     '"get_kinds_page", [{ state: ["on"] }, null, null, 0, MAX_ROWS]',
                     'type: "static", show: (row) => row.name'):
            self.assertIn(line, code)
        self.assertIn('readonly: (row) => (row.policy ? row.payLabel : false)', code)

    # ================================================================== 2
    def test_02_allowance_and_holidays_say_when_they_are_done(self):
        self.settle_pay()
        self.assertEqual(self.board()['steps']['allowance']['state'], 'done')
        undecided = self.kind('manager', active=True, pb_pay_treatment='unconfigured',
                              pb_pay_funding='unconfigured')
        self.assertEqual(self.board()['steps']['allowance']['state'], 'warn')
        undecided.write({'pb_pay_treatment': 'unpaid', 'pb_pay_funding': 'none'})
        self.assertEqual(self.board()['steps']['allowance']['state'], 'done')
        # holidays: nobody has a country yet, nothing to plan for
        self.assertEqual(self.board()['steps']['holidays']['state'], 'done')
        calendar = self.in_singapore()
        data = self.board()
        self.assertEqual([c['code'] for c in data['holidays']['countries']], ['SG'])
        self.assertEqual(data['holidays']['countries'][0]['count'], 0)
        self.assertEqual(data['holidays']['countries'][0]['calendar'], calendar.name)
        self.assertEqual(data['steps']['holidays']['state'], 'warn')
        self.holiday(calendar)
        data = self.board()
        self.assertEqual(data['holidays']['countries'][0]['count'], 1)
        self.assertEqual(data['steps']['holidays']['state'], 'done')
        self.assertEqual(data['holidays']['year'], date.today().year)

    # ================================================================== 3
    def test_03_the_new_checks_come_and_go(self):
        calendar = self.in_singapore()
        self.assertIn('holidays:SG', self.keys())
        found = next(c for c in self.board()['checks'] if c['key'] == 'holidays:SG')
        self.assertEqual((found['level'], found['go']), ('fix', {'step': 'holidays'}))
        self.holiday(calendar)
        self.assertNotIn('holidays:SG', self.keys())
        # a kind for a country the customer has a company in, but where nobody of this company works:
        # nobody can ask for it
        self.env['res.company'].create({'name': 'DEMO LS P3 Indonesia', 'country_id': self.id_.id})
        far = self.kind('manager', active=True, pb_policy_country_id=self.id_.id)
        reach = 'reach:%d' % far.id
        self.assertIn(reach, self.keys())
        self.assertEqual(next(c for c in self.board()['checks'] if c['key'] == reach)['level'], 'look')
        far.pb_policy_country_id = self.sg
        self.assertNotIn(reach, self.keys())
        # a team nobody holds: "Choose who" opens People & backups on that team
        self.fac().adopt_paths()
        payroll = self.fac().save_path(0, {'name': 'DEMO P3 payroll', 'division_id': False,
                                           'steps': [{'kind': 'payroll'}]})['path']
        self.fac().set_kind_path(self.kind('manager', active=True).id, payroll['id'])
        self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id), ('role_id', '=', self.role_pay.id)]).write({'active': False})
        team = 'team:payroll:%d' % payroll['id']
        seen = next(c for c in self.board(self.boss_admin)['checks'] if c['key'] == team)
        self.assertEqual(seen['people'], 'payroll_mgr')
        action = self.fac(self.boss_admin).get_people_action(seen['people'])
        self.assertEqual(action['params'], {'tab': 'people', 'role_key': 'payroll_mgr'})
        # somebody who may not open People & backups gets no door, only "Show me"
        self.assertFalse(next(c for c in self.board()['checks'] if c['key'] == team)['people'])
        self.assertFalse(self.fac().get_people_action('payroll_mgr'))
        self.env['biz.approval.responsibility'].create({
            'company_id': self.company.id, 'role_id': self.role_pay.id, 'scope_key': '',
            'scope_label': self.company.name, 'user_id': self.pay.id})
        self.assertNotIn(team, self.keys())

    # ================================================================== 4
    def test_04_finished_only_when_nothing_is_left_to_fix(self):
        self.kind('manager', active=True)
        calendar = self.in_singapore()
        self.settle_pay()
        data = self.board()
        self.assertIn('adopt', self.keys(data))
        self.assertFalse(data['finished'])
        self.fac().adopt_paths()
        self.assertFalse(self.board()['finished'], 'Singapore has no holiday yet')
        self.holiday(calendar)
        data = self.board()
        self.assertFalse([c for c in data['checks'] if c['level'] == 'fix'], data['checks'])
        self.assertTrue(data['finished'])
        on = [k for k in data['kinds'] if k['active']]
        self.assertEqual(data['summary'], {'kinds_on': len(on), 'paths_in_use': len(data['in_use']),
                                           'countries': 1})
        self.assertEqual(set(data['in_use']), {k['main_path_id'] for k in on})
        self.assertTrue(all(s['state'] == 'done' for s in data['steps'].values()), data['steps'])
        # one kind with no pay answer: not finished any more
        self.kind('manager', active=True, pb_pay_treatment='unconfigured', pb_pay_funding='unconfigured')
        data = self.board()
        self.assertFalse(data['finished'])
        self.assertEqual(data['steps']['check']['state'], 'warn')

    # ================================================================== 5
    def test_05_a_shared_kind_asks_before_it_changes_other_companies(self):
        beta = self.env['res.company'].create({'name': 'DEMO LS P3 Beta'})
        shared = self.kind('no_validation', shared=True, active=True)
        self.assertEqual(self.main(shared).path_id, self.ready('none'))
        self.assertEqual(self.main(shared, beta).path_id, self.ready('none', beta))
        out = self.fac().set_kind_path(shared.id, self.ready('manager').id)
        self.assertIn('confirm', out)
        self.assertIn('DEMO LS P3 Beta', out['confirm']['companies'])
        self.assertNotIn(self.company.name, out['confirm']['companies'])
        n = len(out['confirm']['companies'])
        self.assertIn(('1 other company' if n == 1 else '%s other companies' % n), out['confirm']['line'])
        self.assertEqual(self.main(shared).path_id, self.ready('none'), 'nothing written')
        self.assertEqual(shared.leave_validation_type, 'no_validation')
        out = self.fac().set_kind_path(shared.id, self.ready('manager').id, confirmed=True)
        self.assertEqual(out['main_path_id'], self.ready('manager').id)
        self.assertEqual(shared.leave_validation_type, 'manager')
        self.assertEqual(self.main(shared, beta).path_id, self.ready('hr', beta), 'mirrored')
        # back ON "No approval": a person who works in every company is asked, then it applies to all
        everywhere = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO Eve Everywhere', 'login': 'ls_p3_everywhere', 'email': 'ls_p3_everywhere@example.com',
            'company_id': self.company.id,
            'company_ids': [(6, 0, self.env['res.company'].search([]).ids)],
            'group_ids': [(6, 0, [self.env.ref(g).id for g in (
                'base.group_user', 'hr_holidays.group_hr_holidays_manager')])]})
        out = self.fac(everywhere).set_kind_path(shared.id, self.ready('none').id)
        self.assertIn('DEMO LS P3 Beta', out['confirm']['companies'])
        self.assertEqual(self.main(shared).path_id, self.ready('manager'))
        self.fac(everywhere).set_kind_path(shared.id, self.ready('none').id, confirmed=True)
        self.assertEqual(self.main(shared, beta).path_id, self.ready('none', beta))
        self.assertEqual(shared.leave_validation_type, 'no_validation')
        # anybody else keeps the P2 refusal (test 4 of P2), and the drawer's save asks the same question
        self.fac().set_kind_path(shared.id, self.ready('both').id, confirmed=True)
        with self.assertRaises(UserError):
            self.fac().set_kind_path(shared.id, self.ready('none').id)
        with self.assertRaises(UserError):
            self.fac().save_kind(shared.id, {'name': shared.name, 'path_id': self.ready('none').id})
        # a kind of this company only is never asked about
        mine = self.kind('no_validation', active=True)
        out = self.fac().set_kind_path(mine.id, self.ready('manager').id)
        self.assertNotIn('confirm', out)
        self.assertEqual(out['main_path_id'], self.ready('manager').id)

    def test_05b_the_drawer_waits_for_the_yes(self):
        self.env['res.company'].create({'name': 'DEMO LS P3 Gamma'})
        shared = self.kind('no_validation', shared=True, active=True)
        out = self.fac().save_kind(shared.id, {'name': 'DEMO LS P3 renamed',
                                               'path_id': self.ready('hr').id})
        self.assertIn('DEMO LS P3 Gamma', out['confirm']['companies'])
        self.assertEqual(out['confirm_path_id'], self.ready('hr').id)
        self.assertEqual(shared.name, 'DEMO LS P3 renamed', 'the rest is saved')
        self.assertEqual(self.main(shared).path_id, self.ready('none'), 'the path waits')

    # ================================================================== 6
    def test_06_a_new_company_starts_on_its_paths(self):
        shared = self.kind('both', shared=True)
        with self.assertLogs('odoo.addons.pb_leave_setup.models.leave_set_up', level='INFO') as logs:
            fresh = self.env['res.company'].create({'name': 'DEMO LS P3 Fresh'})
        self.assertTrue(any('on approval paths' in line for line in logs.output), logs.output)
        self.assertEqual(len(self.Path.with_context(active_test=False).search(
            [('company_id', '=', fresh.id), ('ready_key', '!=', False)])), 4)
        visible = self.Kind.with_context(active_test=False).search_count(
            ['|', ('company_id', '=', False), ('company_id', '=', fresh.id)])
        mains = self.Use.search([('company_id', '=', fresh.id), ('division_id', '=', False)])
        self.assertEqual(len(mains), visible)
        self.assertEqual(len(mains.leave_type_id), visible, 'one main row per kind')
        self.assertEqual(self.main(shared, fresh).path_id, self.ready('both', fresh))
        self.assertTrue(fresh.pb_lp_adopted)
        bindings = self.Binding.search([('company_id', '=', fresh.id), ('kind_key', '=like', 'lp:%'),
                                        ('active', '=', True)])
        self.assertEqual(len(bindings), 3, 'manager, both, hr (No approval never reaches a route)')
        self.assertTrue(fresh._lp_legacy_workflow(), 'its own leave route is kept, deciding nothing')
        # a company whose switch-over fails is still created, on its route, with the reason logged
        Company = type(self.env['res.company'])
        with patch.object(Company, '_lp_adopt', side_effect=UserError('DEMO refused')):
            with self.assertLogs('odoo.addons.pb_leave_setup.models.leave_set_up', level='ERROR') as logs:
                broken = self.env['res.company'].create({'name': 'DEMO LS P3 Broken'})
        self.assertTrue(broken.exists())
        self.assertFalse(broken.pb_lp_adopted)
        self.assertTrue(any('left on its leave route' in line for line in logs.output))
        self.assertEqual(len(self.Path.with_context(active_test=False).search(
            [('company_id', '=', broken.id), ('ready_key', '!=', False)])), 4, 'its paths are there')

    # ================================================================== 7
    def test_07_what_decides_today_is_said_only_while_it_does(self):
        data = self.board()
        self.assertEqual(data['legacy']['state'], 'default')
        self.assertTrue(data['legacy']['lines'][0])
        self.assertEqual(data['legacy']['lines'][0], self.fac().adoption_preview()['today'][0])
        self.fac().adopt_paths()
        data = self.board()
        self.assertEqual(data['legacy']['lines'], [])
        code = (ROOT / 'static/src/js/leave_set_up_board.js').read_text()
        self.assertIn('get todayLine()', code)
        self.assertIn('t-esc="todayLine"', (ROOT / 'static/src/xml/leave_set_up.xml').read_text())


@tagged('post_install', '-at_install', 'leavesetup')
class TestLeaveSetupP3Words(TransactionCase):
    """11 — every word P1–P3 put on a screen is in the catalogue, Vietnamese
    and Indonesian; 12 — none of them is a vendor name or an internal word.
    (P2's word reader, widened to the P3 file.)"""

    def _p3_words(self):
        words = set()
        for name in ('leave_set_up_allowance.js',):
            source = (ROOT / 'static/src/js' / name).read_text()
            source = re.sub(r'/\*.*?\*/', '', source, flags=re.S)
            source = re.sub(r'^\s*//.*$', '', source, flags=re.M)
            self.assertNotRegex(source, r'\b_t\(\s*[^"\s]')
            words |= set(re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', source))
        return words | p2.TestLeaveSetupP2._visible_words(self)

    def test_11_three_languages(self):
        words = self._p3_words()
        catalogues = {name: polib.pofile(str(ROOT / 'i18n' / name))
                      for name in ('pb_leave_setup.pot', 'vi_VN.po', 'id_ID.po')}
        for word in sorted(words):
            for name, catalogue in catalogues.items():
                entry = catalogue.find(word)
                self.assertIsNotNone(entry, (name, word))
                if name.endswith('.po'):
                    self.assertTrue(entry.msgstr, (name, word))
                    self.assertNotRegex(entry.msgstr, r'(?i)odoo')
                    self.assertTrue(entry.comment or entry.occurrences, (name, word))
        # the Settings step's two new lines (pb_settings has no Indonesian catalogue at all)
        settings = ADDONS / 'pb_settings' / 'i18n'
        for word in ('How is leave set up?', 'Kinds, who approves, allowance and holidays — one page.'):
            for name in ('pb_settings.pot', 'vi_VN.po', 'id_ID.po'):
                if not (settings / name).exists():
                    continue
                entry = polib.pofile(str(settings / name)).find(word)
                self.assertIsNotNone(entry, (name, word))
                if name.endswith('.po'):
                    self.assertTrue(entry.msgstr, (name, word))

    def test_12_no_vendor_name_and_no_internal_word(self):
        words = self._p3_words()
        self.assertGreater(len(words), 100)
        for word in words:
            self.assertNotRegex(word, BANNED_P3, word)
        # the component props of the new parts are words from code, never literal strings (LS-G14)
        xml = (ROOT / 'static/src/xml/leave_set_up.xml').read_text()
        self.assertNotRegex(xml, r'<(?:GsDone|GsListEditor)[^>]*\b(?:title|line|label|backLabel|openLabel)="\'')
