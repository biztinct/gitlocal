# -*- coding: utf-8 -*-
"""S1-S8: what the Desk must never do."""
import json
import re
from pathlib import Path
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.tests.common import role_step

from ..desk import registry as R
from .common import REQUEST, DeskCase, FakeProvider


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskSecurity(DeskCase):

    def assertEmptyHanded(self, value, *secrets):
        text = json.dumps(value, ensure_ascii=False, default=str)
        for secret in secrets:
            self.assertNotIn(secret, text)

    def test_s2_no_access_gives_no_facts(self):
        request = self.waiting()
        self.age(request, 30)
        secrets = ('Bob Approver', 'Preparer Pat', 'A sign-off please')
        # The fact that makes the rule necessary: any staff login can read the
        # steps and seats straight from the database (ledger F17).
        steps = self.as_user(self.dave)['biz.approval.request.step'].search(
            [('request_id', '=', request.id)])
        self.assertTrue(steps)
        for user in (self.dave, self.outsider):
            before = self.env['payai.desk.case'].search_count([])
            look = self.look(user, request)
            self.assertEqual((look['ok'], look['state']), (False, 'no_access'))
            self.assertEqual(set(look), {'ok', 'state', 'text'})
            self.assertEmptyHanded(look, *secrets)
            self.assertEqual(self.env['payai.desk.case'].search_count([]), before)
            self.assertEqual(self.desk(user).rpc_spot(REQUEST, [request.id]), {})
        # the same id is open to the person it waits for
        self.assertTrue(self.look(self.bob, request)['ok'])
        self.assertIn(request.id, self.desk(self.bob).rpc_spot(REQUEST, [request.id]))

    def test_s2_another_company(self):
        """An HR manager sees every request of THEIR company and no other."""
        abroad = self._user('desk_hr_beta', 'Beatrix Abroad', company=self.other_company,
                            groups=['base.group_user', 'hr.group_hr_manager',
                                    'biz_approval_workflow.group_approval_admin'])
        request = self.waiting()
        self.age(request, 30)
        self.assertTrue(self.look(self.hr, request)['ok'])
        look = self.look(abroad, request)
        self.assertEqual((look['ok'], look['state']), (False, 'no_access'))
        self.assertEmptyHanded(look, 'Bob', 'Pat', 'sign-off')
        self.assertEqual(self.desk(abroad).rpc_spot(REQUEST, [request.id]), {})

    def test_s2_guessed_ids(self):
        request = self.waiting()
        desk = self.desk(self.dave)
        for guess in (request.id, str(request.id)):
            self.assertEqual(desk.rpc_look(REQUEST, guess)['state'], 'no_access')
        for guess in (request.id + 100000, 0, -1, None, True, 'x', [request.id], {}):
            self.assertEqual(desk.rpc_look(REQUEST, guess)['state'], 'gone')
        self.assertEqual(desk.rpc_spot(REQUEST, ['x', None, -4, True, request.id]), {})
        self.assertEqual(desk.rpc_spot(REQUEST, 'abc'), {})

    def test_s2_a_case_is_not_a_key(self):
        """Losing sight of the record closes the case's answers too."""
        request = self.waiting()
        case_id = self.look(self.bob, request)['case_id']
        gone = R.DeskContext(self.as_user(self.bob), self.bob.id)
        provider = FakeProvider({'pick': 'waiting_for', 'sure': True})
        with patch.object(R, 'open_subject', lambda *a, **k: ('no_access', gone)), \
                self.ai(provider):
            answer = self.desk(self.bob).rpc_ask(case_id, 'Why?')
        self.assertEqual((answer['state'], answer['checks']), ('no_access', []))
        self.assertNotIn('facts', answer)
        self.assertFalse(provider.calls)
        # and somebody else's case number opens nothing
        other = self.desk(self.dave)
        self.assertEqual(other.rpc_ask(case_id, 'Why?')['state'], 'gone')
        self.assertFalse(other.rpc_case(case_id)['ok'])
        self.assertFalse(other.rpc_step(case_id, 'solved', '')['ok'])

    def test_s2_an_old_answer_closes_with_the_record(self):
        """`rpc_case` opens the record again: no access now, no old answer."""
        self.hold(self.role_approver, self.bob)
        self.route([role_step('ok', 'approver', scope='company')])
        request = self.sent()
        answer = self.ask_desk(self.hr, request, 'Who is this waiting for?')
        self.assertIn('Bob Approver', answer['headline'])
        desk = self.desk(self.hr)
        self.assertIn('Bob Approver', str(desk.rpc_case(answer['case_id'])))
        self.hr.group_ids = [(3, self.env.ref('hr.group_hr_manager').id)]
        self.env.invalidate_all()
        self.assertEqual(desk.rpc_case(answer['case_id']), {
            'ok': False, 'text': 'You cannot open this record, so PayAI cannot explain it.'})
        # the same door for a system administrator reading somebody's case
        system = self._user('desk_system2', 'Sys Two', company=self.other_company,
                            groups=['base.group_user', 'base.group_system'])
        got = self.desk(system).rpc_case(answer['case_id'])
        self.assertFalse(got['ok'])
        self.assertEmptyHanded(got, 'Bob', 'Pat')

    def test_s3_refuses_wider_rights(self):
        request = self.waiting()
        env = self.as_user(self.bob)
        _state, ctx = R.open_subject(env, self.bob.id, REQUEST, request.id)
        for check in R.CHECKS[REQUEST]:
            with self.assertRaises(R.DeskRefused):
                check['run'](env['base'].sudo().env, ctx.record, ctx)
            with self.assertRaises(R.DeskRefused):
                check['run'](env, ctx.record.sudo(), ctx)
            with self.assertRaises(R.DeskRefused):
                check['run'](self.as_user(self.hr), ctx.record, ctx)
        with self.assertRaises(R.DeskRefused):
            R.open_subject(env['base'].sudo().env, self.bob.id, REQUEST, request.id)
        with self.assertRaises(R.DeskRefused):
            R.run_spot(self.as_user(self.hr), self.bob.id, REQUEST, [request.id])
        for call in (lambda d: d.rpc_status(), lambda d: d.rpc_look(REQUEST, request.id),
                     lambda d: d.rpc_spot(REQUEST, [request.id])):
            with self.assertRaises(AccessError):
                call(self.desk(self.bob).sudo())

    def test_s3_a_closed_record_adds_nothing(self):
        request = self.waiting()
        checks = list(R.CHECKS[REQUEST])

        def closed(env, record, ctx):
            raise AccessError('Secret Person is on hr.employee(7)')

        def broken(env, record, ctx):
            raise ValueError('Secret Person')

        checks[1:1] = [{'key': 'closed', 'label': 'closed', 'run': closed},
                       {'key': 'broken', 'label': 'broken', 'run': broken}]
        with patch.dict(R.CHECKS, {REQUEST: checks}), self.assertLogs(level='ERROR'):
            answer = self.ask_desk(self.bob, request, 'Who is this waiting for?')
        self.assertEqual(answer['state'], 'answer')
        self.assertEmptyHanded(answer, 'Secret', 'hr.employee', 'closed', 'broken')

    def test_s4_only_listed_subjects(self):
        desk = self.desk(self.hr)
        for model in ('res.users', 'hr.department', 'pb.job.change',
                      'biz.approval.request.seat', 'ir.model', 'no.such.model', '', None, 7, ['hr.leave']):
            self.assertEqual(desk.rpc_look(model, 1)['state'], 'unknown')
            self.assertEqual(desk.rpc_spot(model, [1]), {})
        self.assertEqual(sorted(desk.rpc_status()['subjects']),
                         [REQUEST, 'hr.contract', 'hr.employee', 'hr.leave'])

    def test_s5_nothing_about_access_requests(self):
        """A request about somebody's role or access is not explained at all."""
        request = self.waiting()
        with patch('odoo.addons.pb_payai_actions.payai.gate.access_request',
                   lambda *a, **k: True):
            look = self.look(self.bob, request)
        self.assertEqual((look['ok'], look['state']), (False, 'unknown'))
        self.assertEmptyHanded(look, 'Preparer Pat', 'A sign-off please')

    def test_s8_office_staff_only(self):
        request = self.waiting()
        for user in (self.portal, self.env.ref('base.public_user')):
            desk = self.env['payai.desk'].with_user(user)
            for call in (
                    lambda: desk.rpc_status(), lambda: desk.rpc_spot(REQUEST, [request.id]),
                    lambda: desk.rpc_look(REQUEST, request.id), lambda: desk.rpc_ask(1, 'x'),
                    lambda: desk.rpc_step(1, 'solved', ''),
                    lambda: desk.rpc_case(1)):
                with self.assertRaises(AccessError):
                    call()

    def test_s8_no_direct_way_to_the_cases(self):
        self.look(self.bob, self.waiting())
        Case = self.env['payai.desk.case'].with_user(self.bob)
        for right in ('read', 'write', 'create', 'unlink'):
            self.assertFalse(Case.has_access(right))

    def test_sudo_stays_where_the_report_says(self):
        """A new sudo in this module needs a reason in the report first."""
        root = Path(__file__).resolve().parents[1]
        code = re.compile(r'^(?!\s*#).*(\.sudo\(|with_user\(|cr\.execute\()', re.M)
        count = {p.name: len(code.findall(p.read_text()))
                 for folder in ('desk', 'models') for p in (root / folder).glob('*.py')}
        self.assertEqual({k: v for k, v in count.items() if v},
                         {'payai_desk_case.py': 3, 'payai_desk.py': 1})
