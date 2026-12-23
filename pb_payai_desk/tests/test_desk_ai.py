# -*- coding: utf-8 -*-
"""What the AI is given, that it only picks, and what happens without it."""
import json
from unittest.mock import patch

from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.tests.common import role_step

from ..desk.answer import redact_question
from .common import DeskCase, FakeProvider, manager_step
from .test_desk_case import ASK_KEYS

WHY = 'Why was Marta not asked?'

SOFT = 'This went to somebody else because the manager cannot approve yet.'


def reply(pick='none', sure=True, **more):
    return dict({'pick': pick, 'sure': sure}, **more)


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskAI(DeskCase):

    def setUp(self):
        super().setUp()
        self.e_staff.parent_id = self.e_boss

    def model(self, user):
        return self.env['payai.desk.case'].search([('user_id', '=', user.id)], limit=1).model_used

    def test_everyday_model_picks(self):
        request = self.skipped_manager()
        provider = FakeProvider(reply('manager_no_login'))
        with self.ai(provider, desk_hard_model='gpt-6-sol'):
            answer = self.ask_desk(self.hr, request, WHY)
        self.assertEqual((answer['state'], answer['headline']), ('setup', SOFT))
        self.assertEqual(self.model(self.hr), 'gpt-6-luna')
        self.assertEqual(len(provider.calls), 1)
        self.assertEqual((provider.calls[0]['model'], provider.calls[0]['max_tokens']),
                         ('gpt-6-luna', 400))

    def test_names_never_reach_the_model(self):
        request = self.skipped_manager()
        provider = FakeProvider(reply('manager_no_login'))
        with self.ai(provider):
            self.ask_desk(self.hr, request,
                          'Why was Marta Lindqvist not asked for preparer pat, when Bob '
                          'Approver was?')
        for name in ('Marta', 'Lindqvist', 'Preparer', 'preparer pat', 'Bob', 'Hanna',
                     'A sign-off please', 'Route'):
            self.assertNotIn(name, provider.sent)
        self.assertIn('[person-', provider.sent)
        user = json.loads(provider.calls[0]['messages'][1]['content'])
        self.assertEqual(set(user), {'question', 'findings'})
        self.assertEqual(set(user['findings'][0]), {'code', 'answers', 'reason', 'facts'})

    def test_parts_of_a_known_name_stay_home(self):
        request = self.skipped_manager()
        provider = FakeProvider(reply('manager_no_login'))
        with self.ai(provider):
            self.ask_desk(self.hr, request, 'why was marta (or LINDQVIST) not asked for '
                                            "pat's 15000000? is the manager away?")
        question = json.loads(provider.calls[0]['messages'][1]['content'])['question']
        self.assertNotRegex(question, r'(?i)marta|lindqvist|\bpat\b|15000000')
        self.assertIn('is the manager away?', question)
        # accents typed or not, and one mark per person
        mapping = {'[person-1]': 'Nguyễn Thị Mai', '[person-12]': 'Lê Văn An'}
        self.assertEqual(
            redact_question('Mai hỏi: nguyen duyệt cho an, còn NGUYỄN THỊ MAI?', mapping, set()),
            '[person-1] hỏi: [person-1] duyệt cho [person-12], còn [person-1]?')

    def test_step_up_once(self):
        request = self.skipped_manager()
        for first in (reply('none'), reply('manager_no_login', sure=False)):
            provider = FakeProvider(first, reply('manager_no_login'))
            with self.ai(provider, desk_hard_model='gpt-6-sol'):
                answer = self.ask_desk(self.hr, request, WHY)
            self.assertEqual([c['model'] for c in provider.calls], ['gpt-6-luna', 'gpt-6-sol'])
            self.assertEqual((answer['state'], self.model(self.hr)), ('setup', 'gpt-6-sol'))

    def test_no_match(self):
        """Not about this record: normal PayAI. About it, but a guess: not sure."""
        request = self.skipped_manager()
        for answers, state in (
                ([reply('none'), reply('none')], 'other'),
                ([reply('none'), reply('manager_no_login', sure=False)], 'unsure'),
                ([reply('manager_no_login', sure=False), reply('none')], 'other')):
            provider = FakeProvider(*answers)
            with self.ai(provider, desk_hard_model='gpt-6-sol'):
                answer = self.ask_desk(self.hr, request, 'Is it raining?')
            self.assertEqual((answer['state'], len(provider.calls)), (state, 2))
            self.assertNotIn('facts', answer)
        with self.ai(FakeProvider(reply('manager_no_login', sure=False))):
            self.assertEqual(self.ask_desk(self.hr, request, 'Hm?')['state'], 'unsure')

    def test_an_invented_pick_is_none(self):
        request = self.skipped_manager()
        for bad in (reply('manager_fired'), reply(['manager_no_login']), 'not json', '[]', ''):
            with self.ai(FakeProvider(bad)):
                self.assertEqual(self.ask_desk(self.hr, request, WHY)['state'], 'other')
        with self.ai(FakeProvider('{"pick": "manager_no_login"}')):
            self.assertEqual(self.ask_desk(self.hr, request, WHY)['state'], 'unsure')

    def test_only_the_pick_is_read(self):
        """Whatever else the model writes, a person reads the checks' words."""
        request = self.skipped_manager()
        extra = {'reply': 'Zoltan refused. Choose a manager on the record.',
                 'headline': 'Zoltan refused', 'fix': 'Give Marta a login'}
        with self.ai(FakeProvider(reply('manager_no_login', **extra),
                                  reply('waiting_for', **extra))):
            setup = self.ask_desk(self.hr, request, WHY)
            info = self.ask_desk(self.hr, request, WHY)
        self.assertEqual((setup['state'], setup['headline']), ('setup', SOFT))
        self.assertEqual((info['state'], info['headline']),
                         ('answer', 'This request is waiting for Bob Approver.'))
        for case_id in (setup['case_id'], info['case_id']):
            case = self.env['payai.desk.case'].browse(case_id)
            self.assertNotRegex('%s %s' % (case.answer_json, case.support_json), 'Zoltan|Give Marta a login')
        self.assertNotRegex(json.dumps([setup, info]), 'Zoltan|Choose|Marta')

    # ------------------------------------------------------------ without AI
    def test_one_problem_answers_without_ai(self):
        answer = self.ask_desk(self.hr, self.skipped_manager(), 'What is wrong here?')
        self.assertEqual((answer['state'], answer['headline']), ('setup', SOFT))
        self.assertFalse(self.model(self.hr))
        self.assertFalse(answer['limit_hit'])

    def test_no_problem_goes_to_payai(self):
        answer = self.ask_desk(self.preparer, self.waiting(), 'What is wrong here?')
        self.assertEqual((answer['state'], answer['headline']), ('other', ''))
        self.assertTrue(answer['checks'])

    def test_a_ready_made_question_needs_no_ai(self):
        answer = self.ask_desk(self.preparer, self.waiting(), 'Who is this waiting for?')
        self.assertIn('Bob Approver', answer['headline'])

    def test_a_pressed_question_is_free_with_ai_on(self):
        """Its own finding, no call, nothing counted, even with the AI ready."""
        request = self.skipped_manager()
        provider = FakeProvider()
        with self.ai(provider, desk_hard_model='gpt-6-sol'):
            used = self.desk(self.hr).rpc_status()['used']
            setup = self.ask_desk(self.hr, request, 'Why was the manager not asked?')
            info = self.ask_desk(self.hr, request, 'Who is this waiting for?')
            self.assertEqual(self.desk(self.hr).rpc_status()['used'], used)
        self.assertFalse(provider.calls)
        self.assertEqual((setup['state'], setup['headline']), ('setup', SOFT))
        self.assertEqual((info['state'], info['headline']),
                         ('answer', 'This request is waiting for Bob Approver.'))
        self.assertEqual((setup['used'], info['used']), (used, used))
        self.assertFalse(self.model(self.hr))

    def test_a_pressed_question_ignores_case_and_spaces(self):
        request = self.skipped_manager()
        provider = FakeProvider()
        with self.ai(provider):
            answer = self.ask_desk(self.hr, request,
                                   '  WHY was   the Manager NOT asked?  ')
        self.assertEqual((answer['state'], answer['headline'], answer['used']),
                         ('setup', SOFT, 0))
        self.assertFalse(provider.calls)

    def test_a_typed_question_still_asks_the_ai_once(self):
        request = self.skipped_manager()
        provider = FakeProvider(reply('manager_no_login'))
        with self.ai(provider):
            answer = self.ask_desk(self.hr, request, 'why has nobody signed this off yet')
        self.assertEqual((len(provider.calls), answer['used']), (1, 1))
        self.assertEqual((answer['state'], answer['headline']), ('setup', SOFT))

    def test_a_pressed_setup_question_keeps_the_contract(self):
        """The soft sentence and nothing else: no facts, no fix."""
        request = self.skipped_manager()
        with self.ai(FakeProvider()):
            answer = self.ask_desk(self.hr, request, 'Why was the manager not asked?')
        self.assertEqual(set(answer), ASK_KEYS)
        self.assertEqual((answer['state'], answer['headline']), ('setup', SOFT))
        note = self.note(self.hr, answer['case_id'])
        self.assertNothingOf(note, answer, self.desk(self.hr).rpc_case(answer['case_id']))

    def test_a_provider_that_fails(self):
        request = self.skipped_manager()
        with self.ai(FakeProvider(RuntimeError('secret'))):
            answer = self.ask_desk(self.hr, request, WHY)
        self.assertEqual((answer['state'], answer['headline']), ('setup', SOFT))
        self.assertNotIn('secret', json.dumps(answer))
        self.assertEqual(self.desk(self.hr).rpc_status()['used'], 0)

    def test_a_hard_model_that_fails_leaves_not_sure(self):
        """The everyday model was unsure and nobody else could say: no guess, not
        even the only problem there is. Only the call that answered is counted."""
        request = self.skipped_manager()
        for used, first in enumerate((reply('manager_no_login', sure=False), reply('none')), 1):
            provider = FakeProvider(first, RuntimeError('x'))
            with self.ai(provider, desk_hard_model='gpt-6-sol'):
                answer = self.ask_desk(self.hr, request, 'hm?')
            self.assertEqual((answer['state'], answer['headline'], answer['limit_hit']),
                             ('unsure', 'I am not sure.', False))
            self.assertEqual((len(provider.calls), answer['used']), (2, used))
            self.assertEqual(self.note(self.hr, answer['case_id']), {})

    def test_which_connection_answers(self):
        """The company's own row decides alone; without one, the connection of
        PayAI chat; a document-reading row never. The checks always answer."""
        request = self.skipped_manager()
        Config = self.env['payroll.ai.config']
        Config.search([]).unlink()
        desk = self.desk(self.hr)
        provider = FakeProvider(*[reply('manager_no_login')] * 2)

        def asked(ai, limit, used):
            status = desk.rpc_status()
            self.assertEqual((status['enabled'], status['ai'], status['limit']),
                             (True, ai, limit))
            answer = self.ask_desk(self.hr, request, WHY)
            self.assertEqual((answer['state'], answer['headline'], answer['used']),
                             ('setup', SOFT, used))
            self.assertEqual(len(provider.calls), used)

        def row(company, **values):
            return Config.create(dict({
                'provider_type': 'openai', 'api_key': 'example-only', 'is_active': True,
                'purpose': 'insights', 'company_id': company.id}, **values))

        with patch.object(self.registry['payroll.ai.config'], 'get_provider',
                          lambda config: provider):
            asked(False, 100, 0)                                    # nothing at all
            row(self.company, purpose='doc_ocr', desk_monthly_limit=3)
            asked(False, 100, 0)                                    # only a document row
            theirs = row(self.other_company, desk_monthly_limit=9)
            asked(True, 9, 1)                                       # the chat's connection
            mine = row(self.company, is_active=False, desk_monthly_limit=5)
            asked(False, 5, 1)                                      # ours is off: no AI
            mine.is_active = True
            asked(True, 5, 2)                                       # ours; one count per person
            mine.desk_enabled = False
            self.assertTrue(theirs.desk_enabled)
            self.assertFalse(desk.rpc_status()['enabled'])

    def test_ai_is_for_people_with_payai(self):
        from odoo.addons.pb_payroll_ai_insights.tests.common import drop_staff_payai
        drop_staff_payai(self.env)
        provider = FakeProvider()
        with self.ai(provider):
            self.assertFalse(self.desk(self.officer).rpc_status()['ai'])
            self.assertTrue(self.desk(self.hr).rpc_status()['ai'])

    # ----------------------------------------------------------------- usage
    def test_usage_per_person_per_month(self):
        request = self.skipped_manager()
        with self.ai(FakeProvider(reply('none'), reply('manager_no_login')),
                     desk_hard_model='gpt-6-sol', desk_monthly_limit=3):
            answer = self.ask_desk(self.hr, request, WHY)
            self.assertEqual((answer['used'], answer['limit']), (2, 3))
            status = self.desk(self.hr).rpc_status()
            self.assertEqual((status['enabled'], status['ai'], status['used'], status['limit']),
                             (True, True, 2, 3))
            self.assertEqual(self.desk(self.bob).rpc_status()['used'], 0)
        case = self.env['payai.desk.case'].search([('user_id', '=', self.hr.id)], limit=1)
        self.assertEqual((case.ai_calls, case.tokens_in, case.tokens_out), (2, 200, 40))
        self.env.cr.execute("UPDATE payai_desk_usage SET month = '2020-01'")
        self.assertEqual(self.desk(self.hr).rpc_status()['used'], 0)

    def test_over_the_limit_is_still_useful(self):
        request = self.skipped_manager()
        provider = FakeProvider(reply('manager_no_login'))
        with self.ai(provider, desk_monthly_limit=1):
            self.assertFalse(self.ask_desk(self.hr, request, WHY)['limit_hit'])
            answer = self.ask_desk(self.hr, request, WHY)
        self.assertEqual(len(provider.calls), 1)
        self.assertTrue(answer['limit_hit'])
        self.assertEqual((answer['used'], answer['limit']), (1, 1))
        self.assertEqual((answer['state'], answer['headline']), ('setup', SOFT))

    def test_the_second_model_respects_the_limit(self):
        provider = FakeProvider(reply('none'))
        with self.ai(provider, desk_hard_model='gpt-6-sol', desk_monthly_limit=1):
            answer = self.ask_desk(self.hr, self.skipped_manager(), WHY)
        self.assertEqual(len(provider.calls), 1)
        self.assertTrue(answer['limit_hit'])

    def test_zero_is_no_limit(self):
        request = self.skipped_manager()
        provider = FakeProvider(*[reply('manager_no_login')] * 4)
        with self.ai(provider, desk_monthly_limit=0):
            for i in range(4):
                self.assertEqual(self.ask_desk(self.hr, request, WHY)['used'], i + 1)
        self.assertEqual(len(provider.calls), 4)

    def test_the_call_is_counted_before_it_is_made(self):
        """Somebody who asks again while the first answer is on its way."""
        request = self.skipped_manager()
        test, inner = self, []

        class Slow(FakeProvider):
            def generate_json(self, *args, **kwargs):
                if not inner:
                    inner.append(None)
                    inner[0] = test.ask_desk(test.hr, request, WHY)
                return super().generate_json(*args, **kwargs)

        provider = Slow(reply('manager_no_login'), reply('manager_no_login'))
        with self.ai(provider, desk_monthly_limit=1):
            self.assertFalse(self.ask_desk(self.hr, request, WHY)['limit_hit'])
        self.assertTrue(inner[0]['limit_hit'])
        self.assertEqual(len(provider.calls), 1)

    def test_switched_off(self):
        request = self.skipped_manager()
        case_id = self.look(self.hr, request)['case_id']
        provider = FakeProvider()
        with self.ai(provider, desk_enabled=False):
            desk = self.desk(self.hr)
            status = desk.rpc_status()
            self.assertEqual((status['enabled'], status['ai'], status['subjects']),
                             (False, False, []))
            self.assertFalse(desk.rpc_look(request._name, request.id)['ok'])
            self.assertEqual(desk.rpc_spot(request._name, [request.id]), {})
            self.assertEqual(desk.rpc_ask(case_id, WHY)['state'], 'other')

    def test_free_text_stays_home(self):
        """A reason somebody typed can name anybody; it is shown, never sent."""
        self.hold(self.role_approver, self.bob)
        self.route([manager_step(kind='review', missing_manager='next'),
                    role_step('ok', 'approver', scope='company')])
        request = self.sent()
        self.decide(request, self.bob, 'ok', action='reject',
                    reason='Ask zebediah about the budget')
        provider = FakeProvider(reply('decided'))
        with self.ai(provider):
            answer = self.ask_desk(self.preparer, request, 'Who said no?')
        self.assertIn('zebediah', json.dumps(answer['facts']))
        self.assertNotIn('zebediah', provider.sent)
