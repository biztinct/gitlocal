# -*- coding: utf-8 -*-
"""D7-D9: the fix is for the support team. Nobody else ever receives it."""
import ast
import json
from pathlib import Path
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.tests.common import role_step

from ..desk import registry as R
from .common import REQUEST, DeskCase, FakeProvider, manager_step, strings

ASK_KEYS = {'case_id', 'state', 'headline', 'checks', 'used', 'limit', 'limit_hit', 'ai'}
CASE_KEYS = {'ok', 'case_id', 'state', 'subject', 'question', 'headline', 'lines', 'tried',
             'ticket_ref', 'created', 'updated'}


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskCase(DeskCase):

    def stuck(self):
        self.route([manager_step()])
        return self.sent()

    def answered(self, user, request, question='Why is this stuck?'):
        return self.ask_desk(user, request, question)['case_id']

    def situations(self):
        """(name, person, request) for the set-up reasons the pack knows."""
        yield 'stuck_none', self.preparer, self.stuck()
        self.e_staff.parent_id = self.e_boss
        yield 'stuck_no_login', self.hr, self.sent(name='Two')
        waits = self.sent(name='Three')
        off = self._user('desk_off', 'Offa Gone')
        self.e_boss.user_id = off
        off.active = False
        yield 'stuck_login_off', self.preparer, waits
        self.e_boss.user_id = self.alice
        yield 'stuck_ready_now', self.preparer, waits
        self.e_boss.user_id = False
        self.env['biz.approval.binding'].search(
            [('company_id', '=', self.company.id)]).write({'active': False})
        yield 'manager_no_login', self.hr, self.skipped_manager()
        self.e_staff.parent_id = False
        yield 'manager_none', self.preparer, self.sent(name='Five')
        self.env['biz.approval.binding'].search(
            [('company_id', '=', self.company.id)]).write({'active': False})
        self.route([role_step('ok', 'approver', scope='company')])
        yield 'path_without_manager', self.preparer, self.sent(name='Six')
        yield 'own_request', self.bob, self.sent(user=self.bob, name='Seven')
        waits = self.sent(name='Eight')
        self.bob.active = False
        yield 'holder_login_off', self.preparer, waits

    # -------------------------------------------------------------- the rule
    def test_no_answer_carries_the_support_note(self):
        system = self._user('desk_system', 'Sys Tem', groups=[
            'base.group_user', 'base.group_system', 'hr.group_hr_manager'])
        seen = set()
        for code, user, request in self.situations():
            self.env.invalidate_all()           # the directory is a database view
            found = self.findings(user, request)
            self.assertIn(code, found)
            for name, finding in found.items():
                if finding['verdict']['kind'] != 'setup':
                    continue
                seen.add(name)
                desk = self.desk(user)
                look = self.look(user, request)
                with self.ai(FakeProvider({'pick': name, 'sure': True,
                                           'reply': finding['verdict']['fix_steps'][0]})):
                    answer = desk.rpc_ask(look['case_id'], 'Why is that?')
                self.assertEqual((answer['state'], set(answer)), ('setup', ASK_KEYS), name)
                self.assertEqual(answer['headline'], finding['verdict']['reason_user'])
                note = self.note(user, look['case_id'])
                self.assertEqual(note['reason'], finding['verdict']['reason'])
                step = desk.rpc_step(look['case_id'], 'unsolved', '')
                case = desk.rpc_case(look['case_id'])
                self.assertEqual(set(case), CASE_KEYS)
                self.assertNothingOf(note, answer, step, case, desk.rpc_status(),
                                     self.desk(system).rpc_case(look['case_id']))
                # The card and the dots repeat the approvals screen ("Waiting for
                # Bob"), so there only what is new in the note is looked for.
                shown = ' '.join(strings(look['subject']))
                fresh = {'reason': note['reason'], 'fix_steps': note['fix_steps'],
                         'where': note['where'],
                         'facts': [f for f in note['facts']
                                   if f['label'] not in shown and f['value'] not in shown]}
                self.assertNothingOf(fresh, look, desk.rpc_spot(REQUEST, [request.id]))
        self.assertGreaterEqual(len(seen), 9, seen)

    def test_the_soft_sentence_names_nothing(self):
        """No box, no place, no person and no way to fix it."""
        for _code, user, request in self.situations():
            self.env.invalidate_all()
            state, ctx = R.open_subject(self.as_user(user), user.id, REQUEST, request.id)
            self.assertEqual(state, 'ok')
            for finding in R.run_checks(ctx):
                verdict = finding['verdict'] or {}
                if verdict.get('kind') != 'setup':
                    continue
                text = verdict['reason_user']
                self.assertSoft(text)
                for person in ctx.people:
                    self.assertNotIn(person, text)

    def assertSoft(self, text):
        self.assertRegex(text, r'^[A-Z][^.]*\.$')                   # one sentence
        self.assertNotRegex(text, r'(?i)\b(record|login|path|approver|setting|press|'
                                  r'choose|open|give|switch|company|version)\b')

    def test_every_soft_sentence_in_the_code(self):
        """Also the ones no situation above reaches: whatever is written as the
        third argument of `setup(...)`, or kept in `user` / `why` for it."""
        tree = ast.parse((Path(__file__).resolve().parents[1]
                          / 'desk/checks_approvals.py').read_text())
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, 'id', '') == 'setup':
                spot = node.args[2]
            elif isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in (
                    'user', 'why'):
                spot = node.value
            else:
                continue
            for call in ast.walk(spot):
                if isinstance(call, ast.Call) and getattr(call.func, 'attr', '') == '_':
                    self.assertEqual(len(call.args) + len(call.keywords), 1)    # no holes
                    found.add(call.args[0].value)
        self.assertGreaterEqual(len(found), 18, found)
        for text in found:
            self.assertSoft(text)

    def test_an_info_answer_still_answers(self):
        answer = self.ask_desk(self.preparer, self.waiting(), 'Who is this waiting for?')
        self.assertEqual(set(answer), ASK_KEYS | {'facts'})
        self.assertEqual((answer['state'], answer['headline']),
                         ('answer', 'This request is waiting for Bob Approver.'))
        self.assertIn({'label': 'Waiting for', 'value': 'Bob Approver'}, answer['facts'])
        self.assertEqual(self.note(self.preparer, answer['case_id']), {})

    # ------------------------------------------------------ the support note
    def test_support_note_is_for_its_own_case(self):
        case_id = self.answered(self.preparer, self.stuck())
        note = self.note(self.preparer, case_id)
        self.assertEqual(set(note), {'reason', 'facts', 'fix_steps', 'where'})
        self.assertEqual({k for f in note['facts'] for k in f}, {'label', 'value'})
        self.assertTrue(all(f['value'] for f in note['facts']))
        # another person: with their own id, and with the owner's id
        self.assertEqual(self.note(self.bob, case_id), {})
        self.assertEqual(self.desk(self.bob)._support_note(case_id, self.preparer.id), {})
        for bad in (0, -1, None, 'x', True, [case_id], {}, case_id + 10 ** 6, 2 ** 40):
            self.assertEqual(self.note(self.preparer, bad), {})
        for bad in (0, None, True, 'x', str(self.preparer.id)):
            self.assertEqual(self.desk(self.preparer)._support_note(case_id, bad), {})

    def test_no_note_with_an_unrelated_question(self):
        """The ticket is about the last question; the note belongs to an earlier one."""
        request = self.stuck()
        look = self.look(self.preparer, request)
        desk, helpdesk = self.desk(self.preparer), self.env['pb.desk'].with_user(self.preparer)

        def ask(pick, state):
            with self.ai(FakeProvider({'pick': pick, 'sure': True})):
                said = desk.rpc_ask(look['case_id'], 'Something typed')
            self.assertEqual(said['state'], state)
            return helpdesk._desk_support_note(look['case_id'], self.preparer.id)
        note = ask('stuck_none', 'setup')
        self.assertTrue(note['reason'] and note['fix_steps'])
        desk.rpc_step(look['case_id'], 'unsolved', '')
        self.assertEqual(self.note(self.preparer, look['case_id']), note)
        self.assertEqual(ask('none', 'other'), {})
        desk.rpc_step(look['case_id'], 'unsolved', '')
        self.assertEqual(self.note(self.preparer, look['case_id']), {})
        # the next real answer about the record brings its own again
        self.assertEqual(ask('stuck_none', 'setup'), note)

    def test_the_helpdesk_gets_it_on_the_server(self):
        case_id = self.answered(self.preparer, self.stuck())
        helpdesk = self.env['pb.desk'].with_user(self.preparer)
        self.assertEqual(helpdesk._desk_support_note(case_id, self.preparer.id),
                         self.note(self.preparer, case_id))
        self.assertEqual(self.env['pb.desk'].with_user(self.bob)._desk_support_note(
            case_id, self.bob.id), {})
        self.assertEqual(helpdesk._desk_support_note(0, self.preparer.id), {})

    def test_the_helpdesk_with_and_without_the_method(self):
        """The Helpdesk may be older than this module, or have its own note."""
        from odoo.addons.pb_helpdesk.desk import Desk
        mine = self.answered(self.preparer, self.stuck())
        helpdesk = self.env['pb.desk'].with_user(self.preparer)
        calls = []

        def stub(desk, case_id, uid):
            calls.append((case_id, uid))
            return {'reason': 'from the Helpdesk'} if case_id == 7 else {}

        with patch.object(Desk, '_desk_support_note', stub, create=True):
            self.assertEqual(helpdesk._desk_support_note(mine, self.preparer.id),
                             self.note(self.preparer, mine))
            self.assertEqual(calls, [(mine, self.preparer.id)])
            self.assertEqual(helpdesk._desk_support_note(7, self.preparer.id),
                             {'reason': 'from the Helpdesk'})
            self.assertEqual(self.env['pb.desk'].with_user(self.bob)._desk_support_note(
                mine, self.bob.id), {})
        if '_desk_support_note' in vars(Desk):
            return                                      # this Helpdesk has it
        self.assertEqual(helpdesk._desk_support_note(mine, self.preparer.id),
                         self.note(self.preparer, mine))
        self.assertEqual(helpdesk._desk_support_note(7, self.preparer.id), {})

    def test_no_browser_way_to_the_note(self):
        """Not by method name, and not by reading the row as an administrator."""
        from odoo.service.model import get_public_method
        for model, name in (('payai.desk', '_support_note'), ('pb.desk', '_desk_support_note'),
                            ('payai.desk.case', '_own')):
            with self.assertRaises(AccessError):
                get_public_method(self.env[model], name)
        case_id = self.answered(self.preparer, self.stuck())
        system = self._user('desk_system', 'Sys Tem',
                            groups=['base.group_user', 'base.group_system'])
        case = self.env['payai.desk.case'].with_user(system).browse(case_id)
        # PAYAIPRIVACY — an administrator holds no access line on the table:
        # other people's cases are read inside `rpc_case` only, after its checks.
        self.assertNotIn('support_json', case.fields_get())
        for call in (lambda: case.read(['state']),
                     lambda: case.read(),
                     lambda: case.search([]),
                     lambda: case.read(['support_json']),
                     lambda: case.export_data(['support_json']),
                     lambda: case.search([('support_json', 'ilike', 'manager')]),
                     lambda: case.support_json):
            with self.assertRaises(AccessError):
                call()

    def test_a_later_safe_answer_keeps_the_note(self):
        """A ticket after two questions still tells support about the cause."""
        request = self.skipped_manager()
        case_id = self.answered(self.hr, request, 'Why was the manager not asked?')
        note = self.note(self.hr, case_id)
        answer = self.desk(self.hr).rpc_ask(case_id, 'Who is this waiting for?')
        self.assertEqual(answer['state'], 'answer')
        self.assertEqual(self.note(self.hr, case_id), note)
        case = self.desk(self.hr).rpc_case(case_id)
        self.assertEqual([line['state'] for line in case['lines']], ['setup', 'answer'])
        self.assertEqual(case['headline'], answer['headline'])

    # ----------------------------------------------------------------- tried
    def test_steps_and_state(self):
        case_id = self.answered(self.preparer, self.stuck())
        desk = self.desk(self.preparer)
        for kind in ('delete', 'door', 'forwarded', None, ['solved']):
            self.assertFalse(desk.rpc_step(case_id, kind, 'x')['ok'])
        self.assertTrue(desk.rpc_step(case_id, 'unsolved', "Still\n stuck " + 'x' * 900)['ok'])
        case = desk.rpc_case(case_id)
        self.assertEqual((case['state'], case['question']), ('unsolved', 'Why is this stuck?'))
        self.assertTrue(case['tried'][0]['text'].startswith('Still stuck'))
        self.assertEqual(len(case['tried'][0]['text']), 300)
        self.assertTrue(desk.rpc_step(case_id, 'ticket', 'T-00012')['ok'])
        case = desk.rpc_case(case_id)
        self.assertEqual((case['state'], case['ticket_ref']), ('ticket', 'T-00012'))
        self.assertNotIn('code', json.dumps(case['lines']))

    def test_a_look_says_which_ticket_i_raised(self):
        """`ticket_ref` of `rpc_look`: the caller's own, for that record only."""
        request, other = self.stuck(), self.sent(name='Two')
        first = self.look(self.preparer, request)
        self.assertEqual(first['ticket_ref'], '')
        self.desk(self.preparer).rpc_step(first['case_id'], 'ticket', '11')
        self.assertEqual(self.look(self.preparer, request)['ticket_ref'], '11')
        self.assertEqual(self.look(self.preparer, other)['ticket_ref'], '')
        # the HR lead can open the same record and hears nothing of it
        theirs = self.look(self.hr, request)
        self.assertEqual((theirs['ok'], theirs['ticket_ref']), (True, ''))
        self.assertFalse(self.desk(self.hr).rpc_step(first['case_id'], 'ticket', '99')['ok'])
        # looks without a ticket in between change nothing; the newest ticket counts
        again = self.look(self.preparer, request)
        self.desk(self.preparer).rpc_step(again['case_id'], 'ticket', '12')
        self.look(self.preparer, request)
        self.assertEqual(self.look(self.preparer, request)['ticket_ref'], '12')
        # no access to the record: nothing at all
        self.assertNotIn('ticket_ref', self.desk(self.bob).rpc_look('hr.employee', 1))

    def test_case_is_private(self):
        case_id = self.answered(self.preparer, self.stuck())
        self.assertFalse(self.desk(self.bob).rpc_case(case_id)['ok'])
        self.assertFalse(self.desk(self.hr).rpc_case(case_id)['ok'])
        system = self._user('desk_system', 'Sys Tem', groups=[
            'base.group_user', 'base.group_system', 'hr.group_hr_manager'])
        self.assertTrue(self.desk(system).rpc_case(case_id)['ok'])

    def test_no_way_back_to_the_removed_calls(self):
        for name in ('rpc_forward', 'rpc_recheck'):
            self.assertFalse(hasattr(type(self.env['payai.desk']), name))
