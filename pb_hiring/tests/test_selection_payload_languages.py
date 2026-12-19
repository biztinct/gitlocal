"""Compare translated payloads with the field metadata a client sees in the same language."""

import ast
import json
from pathlib import Path
from unittest.mock import patch

from lxml import html

from odoo import fields
from odoo.addons.http_routing.tests.common import MockRequest
from odoo.exceptions import UserError
from odoo.http import Response
from odoo.modules.module import get_module_path
from odoo.tests import tagged

from ..controllers import joining_pages
from .test_interviews import InterviewCase
from .test_offer import OfferCase


LANGUAGES = ('en_US', 'vi_VN', 'id_ID')


class SelectionAssertions:

    def labels(self, reader, model, field):
        metadata = reader.env[model].fields_get([field], attributes=['selection'])
        return dict(metadata[field]['selection'])

    def assertOptions(self, reader, options, model, field):
        expected = self.labels(reader, model, field)
        self.assertEqual([(row['key'], row['label']) for row in options], list(expected.items()))


@tagged('post_install', '-at_install', 'hiring_translations')
class TestSelectionPayloadLanguages(SelectionAssertions, OfferCase):

    def test_board_filter_options_and_setup(self):
        options = (
            ('states', 'pb.hiring.requisition', 'state'),
            ('role_types', 'pb.hiring.requisition', 'role_type'),
            ('budget_states', 'pb.hiring.requisition', 'budget_status'),
            ('request_states', 'pb.hiring.requisition', 'request_state'),
            ('screen_tags', 'hr.applicant', 'pb_screen'),
            ('interview_states', 'pb.hiring.interview', 'state'),
            ('modes', 'pb.hiring.interview', 'mode'),
            ('step_kinds', 'pb.hiring.interview', 'kind'),
            ('no_show_reasons', 'pb.hiring.interview', 'no_show_by'),
            ('delay_kinds', 'pb.hiring.reschedule', 'delay_kind'),
            ('decisions', 'pb.hiring.interview', 'decision'),
            ('recommendations', 'pb.hiring.feedback', 'recommendation'),
            ('offer_states', 'pb.hiring.offer', 'state'),
            ('bgv_results', 'pb.hiring.bgv.item', 'result'),
            ('offer_kinds', 'pb.hiring.offer.line', 'kind'),
            ('offer_periods', 'pb.hiring.offer.line', 'period'),
        )
        for lang in LANGUAGES:
            reader = self.env['pb.hiring'].sudo().with_context(lang=lang)
            board = reader.get_board(limit=1)
            for key, model, field in options:
                with self.subTest(lang=lang, key=key):
                    self.assertOptions(reader, board[key], model, field)
            setup = reader.get_setup()
            for section, key, model, field in (
                ('scorecards', 'families', 'pb.hiring.scorecard', 'family'),
                ('scorecards', 'rounds', 'pb.hiring.scorecard', 'applies_to'),
                ('scorecards', 'kinds', 'pb.hiring.scorecard.part', 'kind'),
                ('scorecards', 'decisions', 'pb.hiring.feedback', 'decision'),
                ('prejoin', 'kinds', 'pb.hiring.prejoin', 'kind'),
                ('prejoin', 'owners', 'pb.hiring.prejoin', 'owner'),
            ):
                with self.subTest(lang=lang, key=key):
                    self.assertOptions(reader, setup[section][key], model, field)

    def test_role_request_candidate_and_export(self):
        self.applicant.pb_screen = 'shortlisted'
        self.req._ensure_advert()
        self.env['pb.hiring.step'].sudo().create({
            'requisition_id': self.req.id, 'name': 'DEMO interview', 'kind': 'interview',
        })
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                req = self.req.with_context(lang=lang)
                facade = req.env['pb.hiring'].sudo()
                role = facade.get_requisition(req.id)
                for key, field in (('state_label', 'state'), ('role_type_label', 'role_type'),
                                   ('budget_label', 'budget_status')):
                    self.assertEqual(role[key], self.labels(req, req._name, field)[req[field]])
                for key, model, field in (('steps', 'pb.hiring.step', 'kind'),
                                          ('jds', 'pb.hiring.jd', 'state')):
                    self.assertTrue(role[key])
                    choices = self.labels(req, model, field)
                    for row in role[key]:
                        self.assertEqual(row[field + '_label'], choices[row[field]])
                self.assertOptions(req, role['role_families'], req._name, 'scorecard_family')
                scheduling = facade.get_schedule_defaults(self.applicant.id)
                families = self.labels(req, 'pb.hiring.scorecard', 'family')
                rounds = self.labels(req, 'pb.hiring.scorecard', 'applies_to')
                schedule_cards = {item['id']: item['family'] for item in scheduling['scorecards']}
                for item in role['scorecard_choices']:
                    card = req.env['pb.hiring.scorecard'].browse(item['id'])
                    self.assertEqual(item['family'], families[card.family])
                    self.assertEqual(item['applies'], rounds[card.applies_to])
                    self.assertEqual(schedule_cards[card.id], item['family'])
                    detail = card._payload()
                    self.assertEqual(detail['family_label'], item['family'])
                    self.assertEqual(detail['applies_label'], item['applies'])
                    for part in detail['parts']:
                        self.assertEqual(part['kind_label'], self.labels(req, 'pb.hiring.scorecard.part', 'kind')[part['kind']])
                request = facade._request_block(req)
                self.assertEqual(request['label'], self.labels(req, req._name, 'request_state')[req.request_state])
                self.assertOptions(req, request['budget_agreements'], req._name, 'budget_agreement')
                budget = req._approval_detail(False)['chips'][-1]['value']
                self.assertEqual(budget, role['budget_label'])
                _, rows = req.env['pb.hiring.analytics']._roles_sheet({'department_id': self.dept.id})
                exported = next(item for item in rows if item[0] == req.title)
                self.assertEqual(exported[3:5], [role['state_label'], request['label']])
                candidate = next(item for item in facade._candidates(req) if item['id'] == self.applicant.id)
                screen = self.labels(req, 'hr.applicant', 'pb_screen')['shortlisted']
                self.assertEqual(candidate['screen_label'], screen)
                self.assertEqual(facade.get_candidate(self.applicant.id)['screen_label'], screen)
                notice = facade._act_screen({'applicant_id': self.applicant.id, 'tag': 'shortlisted'})
                self.assertIn(screen, notice['note'])
                story = facade.get_timeline(self.applicant.id)
                self.assertTrue(any(screen in item['text'] for item in story if item['kind'] == 'first_look'))
                card = facade._card(self.applicant.with_context(lang=lang), [], 0, req,
                                    fields.Datetime.now(), fields.Date.today(), True)
                self.assertEqual(card['screen_label'], screen)
                for family in ('non_tech', 'gtm'):
                    notice = facade._act_role_family({'id': req.id, 'family': family})
                    self.assertIn(self.labels(req, req._name, 'scorecard_family')[family], notice['note'])

    def test_offer_approval_journey_prejoin_and_documents(self):
        offer = self._offer()
        documents = self.env['pb.hiring.docreq'].sudo().open_for(offer.id)
        offer.write({'week_answer': 'still_on', 'join_status': 'pending', 'drop_reason': 'other_offer'})
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                local = offer.with_context(lang=lang)
                facade = local.env['pb.hiring'].sudo()
                reason = self.labels(local, local._name, 'drop_reason')[local.drop_reason]
                self.assertEqual(local.pb_drop_words, reason)
                row = facade._offer_row(local, full=True)
                self.assertEqual(row['drop_words'], reason)
                panel = facade._joining_payload(local, can_recruit=True)
                self.assertEqual(panel['dropped_words'], reason)
                self.assertEqual(panel['join_status_label'], self.labels(local, local._name, 'join_status')['pending'])
                self.assertEqual(panel['week']['answer_label'], self.labels(local, local._name, 'week_answer')['still_on'])
                self.assertOptions(local, panel['drop_reasons'], local._name, 'drop_reason')
                task = local.env['pb.hiring.prejoin'].new({
                    'offer_id': local.id, 'kind': 'todo', 'owner': 'manager', 'state': 'open',
                })
                item = facade._item_row(task, local, can_recruit=True)
                for field in ('kind', 'owner', 'state'):
                    self.assertEqual(item[field + '_label'], self.labels(local, task._name, field)[task[field]])
                document_model = 'pb.hiring.offer.document'
                self.assertOptions(local, panel['doc_kinds'], document_model, 'kind')
                doc_kinds = self.labels(local, document_model, 'kind')
                for item in local._doc_set()['rows']:
                    self.assertEqual(item['label'], doc_kinds[item['kind']])
                document = local.env[document_model].new({'offer_id': local.id, 'kind': 'employment_agreement'})
                self.assertEqual(document.display_name, doc_kinds[document.kind])
                self.assertIn(document.display_name, document._vault_name())
                periods = self.labels(local, 'pb.hiring.offer.line', 'period')
                kinds = self.labels(local, 'pb.hiring.offer.line', 'kind')
                approval = local._approval_detail(False)['rows']
                for item, approval_item in zip(row['lines'], approval, strict=True):
                    self.assertEqual(item['kind_label'], kinds[item['kind']])
                    self.assertEqual(item['period_label'], periods[item['period']])
                    self.assertEqual(approval_item[2], item['period_label'])
                    self.assertIn(item['period_label'], str(local._lines_table()))
                chips = {c['key']: c['note'] for c in facade._journey(local.requisition_id)['chips']}
                self.assertEqual(chips['offer'], row['state_label'])
                self.assertEqual(chips['candidate'], row['decision_label'])
                bgv = local.requisition_id.bgv_ids[:1]
                self.assertEqual(chips['bgv'], self.labels(local, bgv._name, 'state')[bgv.state])
                check = bgv.item_ids[:1]
                updated = facade._act_set_bgv_item({'item_id': check.id, 'result': 'ok'})
                result = self.labels(local, check._name, 'result')['ok']
                self.assertIn(result, updated['note'])
                self.assertEqual(updated['bgv']['state_label'], chips['bgv'])
                self.assertEqual(next(i for i in updated['bgv']['items'] if i['id'] == check.id)['result_label'], result)
                docs = facade._docreq_payload(documents.with_context(lang=lang))
                self.assertEqual(docs['state_label'], self.labels(local, documents._name, 'state')[docs['state']])
                facts = local.page_facts()
                self.assertEqual(facts['decision_label'], row['decision_label'])
                self.assertEqual([r['period'] for r in facts['lines']], [r['period_label'] for r in row['lines']])
                state = self.labels(local, local._name, 'state')[local.state]
                for action in (local.action_record_signed, local.action_send_to_candidate, local.action_change_join_date,
                               local.action_did_not_join, local.action_confirm_joined):
                    with self.subTest(action=action.__name__), self.assertRaises(UserError) as caught:
                        if action.__name__ == 'action_change_join_date':
                            action(fields.Date.today())
                        else:
                            action()
                    self.assertIn(state, str(caught.exception))

    def test_cv_history_headers_and_reviewed_text(self):
        applicant = self.applicant.sudo()
        applicant.pb_cv_employment = [{
            'employer': 'Demo & Co.', 'title': '<demo role>', 'start': '2019', 'current': True,
        }]
        for lang, headings, present in (
            ('en_US', ['Employer', 'Role', 'From', 'To'], 'Present'),
            ('vi_VN', ['Doanh nghiệp', 'Vị trí', 'Từ', 'Đến'], 'Hiện tại'),
            ('id_ID', ['Pemberi kerja', 'Posisi', 'Dari', 'Sampai'], 'Sekarang'),
        ):
            with self.subTest(lang=lang):
                table = html.fromstring(applicant.with_context(lang=lang).pb_cv_employment_html)
                self.assertEqual(table.xpath('//th/text()'), headings)
                self.assertEqual(table.xpath('//td/text()'), ['Demo & Co.', '<demo role>', '2019', present])

    def test_joining_laptop_answers_and_country_specific_document_timing(self):
        offer = self._offer()
        answers = {'kind': 'any', 'keyboard': 'vi', 'screen': 'large',
                   'extras': ['mouse', 'stand'], 'note': 'a mouse'}
        offer.laptop_prefs_json = json.dumps(answers)
        task = self.env['pb.hiring.prejoin'].sudo().create({
            'offer_id': offer.id, 'kind': 'laptop', 'title': 'DEMO preferences',
            'owner': 'candidate', 'answer_json': json.dumps(answers),
        })
        for lang, keyboard, keyboard_value, extras, timing_vn, timing_id in (
            ('en_US', 'Keyboard', 'Vietnamese', 'a mouse, a laptop stand',
             'after about two months', 'now, in both languages'),
            ('vi_VN', 'Bàn phím', 'Tiếng Việt', 'chuột, giá đỡ máy tính',
             'sau khoảng hai tháng', 'ngay bây giờ, bằng cả hai ngôn ngữ'),
            ('id_ID', 'Papan ketik', 'Bahasa Vietnam', 'mouse, dudukan laptop',
             'setelah sekitar dua bulan', 'sekarang, dalam kedua bahasa'),
        ):
            with self.subTest(lang=lang):
                local = offer.with_context(lang=lang)
                panel = local.env['pb.hiring'].sudo()._joining_payload(local, can_recruit=True)
                self.assertEqual(panel['laptop'][1], {'label': keyboard, 'value': keyboard_value})
                self.assertEqual(panel['laptop'][3]['value'], extras)
                self.assertEqual(panel['laptop'][4]['value'], answers['note'])
                rendered = task.with_context(lang=lang).pb_answer_words
                self.assertIn(f'{keyboard}: {keyboard_value}', rendered)
                self.assertIn(extras, rendered)
                self.assertTrue(rendered.endswith(answers['note']))
                for code, discriminator, timing in (('vn', 'after about two months', timing_vn),
                                                     ('id', 'now, in both languages', timing_id)):
                    local.requisition_id.country_id = self.env.ref('base.' + code)
                    rows = local._doc_set()['rows']
                    self.assertEqual(rows[0]['when'], 'now')
                    self.assertEqual((rows[1]['when'], rows[1]['when_label']), (discriminator, timing))

    def test_selection_constants_are_only_converted_for_key_checks(self):
        root = Path(get_module_path('pb_hiring'))
        trees = {path: ast.parse(path.read_text(encoding='utf-8'))
                 for folder in ('models', 'controllers') for path in (root / folder).glob('*.py')}
        selection_lists = {node.args[0].id for tree in trees.values() for node in ast.walk(tree)
                           if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                           and node.func.attr == 'Selection' and node.args
                           and isinstance(node.args[0], ast.Name)}
        for path, tree in trees.items():
            membership_checks = {operand for node in ast.walk(tree) if isinstance(node, ast.Compare)
                                 for operator, operand in zip(node.ops, node.comparators)
                                 if isinstance(operator, (ast.In, ast.NotIn))}
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == 'dict' and node.args and isinstance(node.args[0], ast.Name)
                        and node.args[0].id in selection_lists and node not in membership_checks):
                    self.fail(f'{path.name}:{node.lineno} reads untranslated {node.args[0].id} labels')

    def test_cover_approval_and_drop_action_notes(self):
        cover_model = self.env['pb.hiring.cover'].sudo()
        recruiter = self.env.ref('base.user_admin')
        stand_in = self.env.ref('base.user_root')
        offer = self._offer()
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                with patch.object(type(cover_model), '_resolve_approver', return_value=(stand_in, 'rule')):
                    cover = cover_model.with_context(lang=lang).create({
                        'recruiter_id': recruiter.id, 'cover_user_id': stand_in.id,
                        'date_to': fields.Date.today(), 'reason': 'DEMO interview cover',
                    })
                    cover.action_submit()
                source = self.labels(cover, cover._name, 'approver_source')['rule']
                self.assertTrue(any(source in (msg.body or '') for msg in cover.message_ids))
                local = offer.with_context(lang=lang)
                local._chain_state_write('signed')
                reason = self.labels(local, local._name, 'drop_reason')['other_offer']
                before = local.message_ids
                with patch.object(type(local), '_drop_candidate', autospec=True, return_value=True) as move:
                    local.action_did_not_join(reason='other_offer')
                self.assertIn(reason, move.call_args.args[-1])
                self.assertTrue(any(reason in (msg.body or '') for msg in local.message_ids - before))

    def test_closed_role_errors_and_advert_state(self):
        platform = self.env['hr.job.platform'].sudo().create({
            'name': 'DEMO Language Board', 'email': 'demo-board@example.com',
        })
        posting = self.env['pb.hiring.posting'].sudo().create({
            'requisition_id': self.req.id, 'platform_id': platform.id,
        })
        self.req._chain_state_write('closed')
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                req = self.req.with_context(lang=lang)
                rows = req.env['pb.hiring']._postings(req)
                row = next(r for r in rows if r['id'] == posting.id)
                self.assertEqual(row['state_label'], self.labels(req, posting._name, 'state')[posting.state])
                state = self.labels(req, req._name, 'state')[req.state]
                with self.assertRaises(UserError) as error:
                    req._open_for_candidates()
                self.assertIn(state, str(error.exception))
                with self.assertRaises(UserError) as error:
                    req.env[posting._name].publish_for(req.id)
                self.assertIn(state, str(error.exception))

    def test_connections_before_and_after_configuration(self):
        company = self.env['res.company'].sudo().create({'name': 'DEMO Connections Language'})
        facade = self.env['pb.hiring'].sudo().with_company(company)
        for configured in (False, True):
            if configured:
                facade.env['pb.hiring.connection'].create({'provider': 'email', 'company_id': company.id})
            for lang in LANGUAGES:
                with self.subTest(configured=configured, lang=lang):
                    reader = facade.with_context(lang=lang)
                    cards = reader.connection_overview()['cards']
                    card = next(c for c in cards if c['key'] == 'email')
                    self.assertEqual(card['title'], self.labels(reader, 'pb.hiring.connection', 'provider')['email'])
                    self.assertEqual('/hiring/connect/email/' in card['callback'], configured)

    def test_week_confirmation_and_drop_reason_on_page_and_board(self):
        offer = self._offer()
        offer.write({'state': 'dropped', 'drop_reason': 'other_offer', 'week_answer': 'still_on'})
        ask = self.env['pb.hiring.join.ask'].sudo().create({
            'offer_id': offer.id, 'name': 'DEMO Reader', 'token': 'demo-week-page-language',
        })
        page = joining_pages.PbHiringJoiningPages()
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                local = offer.with_context(lang=lang)
                with MockRequest(local.env, path=f'/hiring/w/{ask.token}', context={'lang': lang}) as request:
                    with patch.object(request, 'render', return_value=Response()) as render:
                        page.hiring_week_view(ask.token)
                    template, values = render.call_args.args
                self.assertEqual(template, 'pb_hiring.hiring_week_page')
                reasons = self.labels(local, local._name, 'drop_reason')
                self.assertEqual(values['facts']['answer'], self.labels(local, local._name, 'week_answer')['still_on'])
                self.assertEqual(dict(values['reasons']), reasons)
                story = local.env['pb.hiring'].sudo().get_timeline(self.applicant.id)
                self.assertTrue(any(reasons['other_offer'] in row['text'] for row in story if row['kind'] == 'offer'))
                funnel = local.env['pb.hiring.analytics'].sudo().get_funnel(department_id=self.dept.id)
                row = next(r for r in funnel['reasons'] if r['key'] == 'other_offer')
                self.assertEqual(row['reason'], reasons['other_offer'])

    def test_channel_publish_panel_connector_and_agency_states(self):
        channel_model = self.env['pb.hiring.channel'].sudo()
        channel_model._ensure_for(self.company)
        channel = channel_model.search([('company_id', '=', self.company.id), ('key', '=', 'linkedin')], limit=1)
        self.assertTrue(channel)
        channel.feed_enabled = True
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                local = channel.with_context(lang=lang)
                facade = local.env['pb.hiring'].sudo()
                info = local._payload()
                kind = self.labels(local, local._name, 'kind')[local.kind]
                self.assertEqual(info['kind_label'], kind)
                self.assertEqual(info['connector_label'], self.labels(local, local._name, 'connector')[local.connector])
                catalogue = next(row for row in facade.job_board_catalogue()['boards'] if row['key'] == local.key)
                self.assertEqual(catalogue['status'], self.labels(local, local._name, 'linkedin_source_stage')[
                    local.linkedin_source_stage or 'draft'])
                self.assertEqual(catalogue['onboarding_label'], self.labels(local, local._name, 'onboarding_stage')[
                    local.onboarding_stage or 'not_started'])
                role = self.req.with_context(lang=lang)
                places = local.env['pb.hiring.role.studio']._places_block(req=role)['rows']
                self.assertTrue(places)
                kinds = self.labels(local, local._name, 'kind')
                for place in places:
                    self.assertEqual(place['kind_line'], kinds[place['kind']])
                role_channel = local.env['pb.hiring.role.channel'].new({
                    'requisition_id': role.id, 'channel_id': local.id, 'state': 'posted',
                })
                status = self.labels(local, role_channel._name, 'state')[role_channel.state]
                self.assertEqual(local.env['pb.hiring.channel.connector'].status(role_channel)['note'], status)
                panel = facade._p7_row_payload(role, role_channel, {}, False, False)
                self.assertEqual((panel['kind_label'], panel['state_label']), (kind, status))
                submission_model = local.env['pb.hiring.agency.submission']
                for value in ('refused_rule', 'withdrawn', 'accepted'):
                    submission = submission_model.new({'state': value, 'requisition_id': role.id})
                    expected = (self.labels(local, submission._name, 'coarse_stage')['not_selected']
                                if value == 'accepted' else self.labels(local, submission._name, 'state')[value])
                    self.assertEqual(submission.coarse_label, expected)
                referral = local.env['pb.hiring.referral'].new({'requisition_id': role.id})
                self.assertEqual(referral.state_label, self.labels(local, referral._name, 'state')[referral.state])


@tagged('post_install', '-at_install', 'hiring_translations')
class TestInterviewSelectionPayloadLanguages(SelectionAssertions, InterviewCase):

    def test_interview_state_errors_and_recorded_decisions(self):
        interview = self._schedule(kind='interview')
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                local = interview.with_context(lang=lang)
                local.write({'kind': 'interview', 'state': 'scheduled'})
                kind = self.labels(local, local._name, 'kind')['interview']
                with self.assertRaises(UserError) as error:
                    local.action_debrief(decision='hold')
                self.assertIn(kind, str(error.exception))
                who = self.labels(local, local._name, 'no_show_by')['candidate']
                before = local.message_ids
                local.action_no_show('candidate')
                self.assertTrue(any(who in (m.body or '') for m in local.message_ids - before))
                with self.assertRaises(UserError) as error:
                    local.reschedule({})
                self.assertIn(self.labels(local, local._name, 'state')['no_show'], str(error.exception))
                local.write({'kind': 'final', 'state': 'done'})
                before = local.message_ids
                local.action_debrief(decision='hold')
                decision = self.labels(local, local._name, 'decision')['hold']
                self.assertTrue(any(decision in (m.body or '') for m in local.message_ids - before))
                row = local.env['pb.hiring'].sudo()._interview_row(local)
                self.assertEqual(row['decision_label'], decision)

    def test_finalist_round_and_feedback_summary(self):
        interview = self._schedule(kind='interview')
        stage = self.env['hr.recruitment.stage'].sudo().create({
            'name': 'DEMO Finalist Language', 'pb_key': 'discussion_1', 'job_ids': [(4, self.req.job_id.id)],
        })
        self.applicant.sudo().write({'stage_id': stage.id})
        feedback = interview.feedback_ids.sorted('id')
        self.assertEqual(len(feedback), 2)
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                local = interview.with_context(lang=lang)
                rows = feedback.with_context(lang=lang)
                rows.write({'state': 'submitted'})
                rows[0].write({'decision': 'maybe'})
                rows[1].write({'decision': False, 'recommendation': 'strong_yes'})
                local.scorecard_id = False
                facade = local.env['pb.hiring'].sudo()
                finalists = facade.get_finalists(local.requisition_id.id)
                self.assertOptions(local, finalists['decisions'], rows._name, 'decision')
                candidate = next(c for c in finalists['candidates'] if c['id'] == self.applicant.id)
                round_ = next(r for r in candidate['rounds'] if r['interview_id'] == local.id)
                self.assertEqual(round_['label'], self.labels(local, local._name, 'kind')[local.kind])
                decisions = self.labels(local, rows._name, 'decision')
                self.assertEqual(round_['opinions'][0]['decision_label'], decisions['maybe'])
                strong = self.labels(local, rows._name, 'recommendation')['strong_yes']
                before = local.message_ids
                rows[0]._summarise_if_complete()
                self.assertTrue(any(decisions['maybe'] in (m.body or '') and strong in m.body
                                    for m in local.message_ids - before))
                before = local.message_ids
                parts = rows[0].parts_for_page()
                values = {'yes_no': 'yes', 'rating': 4, 'line': 4}
                answers = {part['id']: values.get(part['kind'], 'DEMO comment') for part in parts}
                rows[0].submit_answers(answers, 'hold')
                self.assertTrue(any(decisions['hold'] in (m.body or '') for m in local.message_ids - before))

    def test_scorecard_verdict_and_interview_calendar(self):
        interview = self._schedule(kind='interview')
        feedback = interview.feedback_ids[:1]
        self.assertTrue(feedback)
        feedback.write({'decision': False, 'recommendation': 'strong_yes'})
        for lang in LANGUAGES:
            with self.subTest(lang=lang):
                local = interview.with_context(lang=lang)
                facade = local.env['pb.hiring'].sudo()
                kind = self.labels(local, local._name, 'kind')[local.kind]
                self.assertIn(kind, local._event_title())
                form = feedback.with_context(lang=lang).page_facts()
                self.assertOptions(local, form['decisions'], feedback._name, 'decision')
                proxy_form = facade.get_feedback_form(feedback.id)
                self.assertEqual(proxy_form['decisions'], form['decisions'])
                self.assertOptions(local, form['recommendations'], feedback._name, 'recommendation')
                block = facade._scorecard_block(local, fields.Datetime.now(), can_recruit=True)
                row = next(item for item in block['rows'] if item['id'] == feedback.id)
                verdict = self.labels(local, feedback._name, 'recommendation')['strong_yes']
                self.assertEqual((row['decision_label'], row['verdict']), (verdict, verdict))
                panel = facade._act_interview_panel({'interview_id': local.id})
                self.assertEqual(next(r for r in panel['rows'] if r['id'] == feedback.id)['verdict'], verdict)
