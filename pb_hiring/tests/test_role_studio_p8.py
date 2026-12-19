# -*- coding: utf-8 -*-
"""OPENROLE P8 — the owner's five answers of 2026-12-13.

The handover's numbered cases 1–9 and 11 (docs/handovers/openrole/
OPENROLE_P8_HANDOVER.md §7); case 10 (the shared shell) lives in
`pb_guided_studio/tests/test_static.py`, case 12 is the other OPENROLE tags.

D1 one press for team heads · D3 boards posted by hand are ready · D4 the two
kind-of-role names · D5 a dark look for the guided screens (static here) ·
D6 the usual interview plan on the untouched starter templates.
"""

import ast
import re
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import polib

from odoo import fields
from odoo.exceptions import UserError
from odoo.modules.module import get_module_path
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.models.chain_shim import route
from odoo.addons.pb_hiring.models.board_p1 import STARTERS, STARTER_PLANS
from odoo.addons.pb_hiring.models.role_studio import NOT_BY_HAND

from .test_requests_p3 import P3Case

ROOT = Path(get_module_path('pb_hiring'))
ADDONS = ROOT.parent

#: The keys of the send-in checklist (`_request_checklist`, FACTS §9.6) and,
#: for each, the request-mode answer that settles it (case 2).
CHECKLIST = {
    'role': ('title', 'role'), 'why': ('role_type', 'role'),
    'headcount': ('headcount', 'role'), 'city': ('location', 'role'),
    'reports_to': ('reporting_manager_id', 'role'), 'level': ('pb_role_level', 'role'),
    'needs': ('requirements', 'role'), 'budget': ('budget_cost', 'signoff'),
    'close_by': ('pb_target_close_date', 'signoff'), 'rounds': ('interviews', 'interviews'),
}

#: The new kind names, in each language (D4).
KINDS = {
    'non_tech': {'en_US': 'Business roles', 'vi_VN': 'Khối nghiệp vụ',
                 'id_ID': 'Peran bisnis'},
    'gtm': {'en_US': 'Sales and marketing', 'vi_VN': 'Kinh doanh và tiếp thị',
            'id_ID': 'Penjualan dan pemasaran'},
}

#: Every user-visible string P8 adds (case 8 / R5).
P8_PY = (
    "Say where the role is based.",
    "Sending it is your agreement: it goes straight in for sign-off.",
    "It is over budget, so %s were told.",
    "The request could not be sent in. Nothing was kept.",
    "Agreed — no sign-off is needed for %s.",
    "Sent for sign-off to %s.",
    "You post it yourself after opening — the role's publishing reminds you.",
    "Business roles", "Sales and marketing",
)


def _read(path):
    return Path(path).read_text(encoding='utf-8')


@tagged('post_install', '-at_install', 'openrole_p8')
class TestRoleStudioP8(P3Case):
    """`stranger` runs "P3 Sales" (its manager is `head`): a team head — may
    raise a request, is not on the hiring team. `hr` holds the Head of HR
    seat on the company's hiring route."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Rule = env['pb.hiring.country.rule'].sudo()
        rule = Rule.search([('company_id', '=', cls.co.id),
                            ('country_id', '=', cls.country.id)], limit=1)
        vals = {'recruiter_id': cls.recruiter.id, 'ta_lead_id': cls.lead.id}
        if rule:
            rule.write(vals)
        else:
            Rule.create(dict(vals, company_id=cls.co.id, country_id=cls.country.id))
        env['ir.config_parameter'].sudo().set_param('pb_hiring.notify_mail', '1')
        Channel = env['pb.hiring.channel'].sudo()
        Channel._ensure_for(cls.co)
        cls.ch = {ch.key: ch for ch in Channel.with_context(active_test=False)
                  .search([('company_id', '=', cls.co.id)])}
        cls.vn = env.ref('base.vn')

    # ------------------------------------------------------------ helpers
    def _studio(self, user=None):
        return self.env['pb.hiring.role.studio'].with_user(
            user or self.stranger).with_company(self.co)

    def _vals(self, **extra):
        vals = {
            'title': 'DEMO Field Lead', 'department_id': self.dept.id,
            'country_id': self.country.id, 'role_type': 'new_role',
            'headcount': 2, 'location': 'DEMO Can Tho',
            'reporting_manager_id': self.manager.id, 'pb_role_level': 'Senior',
            'requirements': 'DEMO run the field team',
            'budget_cost': 120000.0, 'currency_id': self.co.currency_id.id,
            'pb_target_close_date': str(fields.Date.today() + timedelta(days=30)),
            'pb_assignment': False,
            'interviews': [{'employee_id': self.manager.id,
                            'focus': 'DEMO can they lead a team'}],
        }
        vals.update(extra)
        return vals

    def _count(self):
        return self.env['pb.hiring.requisition'].sudo().search_count([])

    def _noise(self):
        """(roles, emails, to-dos, the approver's "your turn" notices)."""
        Act = self.env['mail.activity'].sudo()
        # the route tells its approver through its own queue (`biz.approval.outbox`)
        told = self.env['biz.approval.outbox'].sudo().search_count(
            [('user_id', '=', self.hr.id), ('kind', '=', 'your_turn')])
        return (self._count(), self.env['mail.mail'].sudo().search_count([]),
                Act.search_count([]), told)

    def _fast_route(self):
        """The company's hiring requests bound to "No approval needed"."""
        env = self.env
        process = env['biz.approval.process'].sudo()._by_key('hiring_request')
        Binding = env['biz.approval.binding'].sudo()
        Binding.search([('company_id', '=', self.co.id),
                        ('process_id', '=', process.id)]).write({'active': False})
        flow = env['biz.approval.workflow'].sudo().create({
            'name': 'DEMO No approval needed', 'company_id': self.co.id,
            'process_id': process.id, 'owner_user_id': env.ref('base.user_admin').id})
        version = env['biz.approval.workflow.version'].sudo().create({
            'workflow_id': flow.id, 'revision': 1, 'status': 'draft',
            'definition': route({'key': 'fast', 'kind': 'fast',
                                 'title': 'No approval needed',
                                 'who': {'mode': 'people', 'user_ids': []},
                                 'min_amount': 0, 'condition': None})})
        engine = env['biz.approval.engine'].sudo().with_context(
            approval_skip_coverage=True)
        checks = engine.validate_for_publish(version.id)
        self.assertFalse(checks['errors'], checks)
        engine.publish(version.id, version.draft_revision, None, 'DEMO test',
                       [w['code'] for w in checks['warnings']])
        if not Binding.search_count([('company_id', '=', self.co.id),
                                     ('process_id', '=', process.id)]):
            Binding.create({'company_id': self.co.id, 'process_id': process.id,
                            'scope_key': '', 'scope_label': self.co.name,
                            'kind_key': 'any', 'workflow_id': flow.id,
                            'mode': 'follow'})
        self.assertTrue(env['pb.hiring.role.studio']._route_is_fast(self.co))

    # ------------------------------------------------------------ 1. D1
    def test_01_send_request_also_sends_it_in(self):
        before = self._noise()
        res = self._studio().send_request(self._vals())
        self.assertTrue(res['ok'], res)
        new = self.env['pb.hiring.requisition'].browse(res['id'])
        after_new = self._noise()
        # the press a team head made before P8, on the old door's request
        made = self._facade(self.stranger).act('create', {
            'title': 'DEMO Field Lead Press', 'department_id': self.dept.id,
            'country_id': self.country.id, 'role_type': 'new_role', 'headcount': 2,
            'location': 'DEMO Can Tho', 'reporting_manager_id': self.manager.id,
            'role_level': 'Senior', 'requirements': 'DEMO run the field team',
            'interviews': [{'owner_id': self.boss_user.id,
                            'focus': 'DEMO can they lead a team'}],
            'budget_cost': 120000.0, 'currency_id': self.co.currency_id.id,
            'target_close_date': str(fields.Date.today() + timedelta(days=30))})
        mid = self._noise()
        self._facade(self.stranger).act('send_in', {'requisition_id': made['id']})
        old = self.env['pb.hiring.requisition'].browse(made['id'])
        after_old = self._noise()
        self.assertEqual(new.request_state, old.request_state)
        self.assertEqual((new.state, new.request_state), ('setup', 'sent_in'))
        self.assertEqual(new.sudo().sent_in_by_id, self.stranger)
        self.assertTrue(new.sudo().manager_agreed_on, 'sending it is their agreement')
        # the approver is told exactly as the press tells them — once
        self.assertEqual(after_new[3] - before[3], after_old[3] - mid[3])
        self.assertEqual(after_new[3] - before[3], 1, 'the Head of HR is asked, once')
        # the done card's true sentence (the route's own words)
        self.assertTrue(res['headline'].startswith('Sent for sign-off to '), res)
        self.assertIn(self.hr.name, res['headline'])
        self.assertTrue(res['next'])
        self.assertNotIn("Send it in myself", ' '.join(res['next']))
        # a second press answers the first and changes nothing
        again = self._studio().send_request(self._vals())
        self.assertTrue(again['ok'] and again.get('already'))
        self.assertEqual(again['id'], new.id)
        self.assertEqual(self._noise(), after_old)
        self.assertEqual(new.request_state, 'sent_in')

    def test_01b_no_approval_needed_is_agreed_at_once(self):
        self._fast_route()
        check = self._studio().request_check(self._vals(title='DEMO Fast Seat'))
        self.assertIn("It is agreed as soon as it is sent in.", check['checks']['next'])
        res = self._studio().send_request(self._vals(title='DEMO Fast Seat'))
        self.assertTrue(res['ok'], res)
        req = self.env['pb.hiring.requisition'].browse(res['id'])
        self.assertEqual((req.state, req.request_state), ('setup', 'agreed'))
        self.assertEqual(res['headline'],
                         'Agreed — no sign-off is needed for %s.' % self.co.name)
        counts = self._noise()
        again = self._studio().send_request(self._vals(title='DEMO Fast Seat'))
        self.assertTrue(again.get('already'))
        self.assertEqual(self._noise(), counts)
        self.assertEqual(again['headline'], res['headline'])

    # ------------------------------------------------------------ 2. D1
    def test_02_request_mode_asks_everything_send_in_demands(self):
        req = self._role(title='DEMO probe')
        self.assertEqual({key for key, _ok, _w in req._request_checklist()}, set(CHECKLIST),
                         'the send-in checklist changed: request mode must ask it too')
        # a complete request answers every item of the checklist
        res = self._studio().request_check(self._vals())
        self.assertTrue(res['checks']['can_send'], res)
        empty = {'title': '', 'location': '', 'reporting_manager_id': False,
                 'pb_role_level': '', 'requirements': '', 'budget_cost': 0,
                 'pb_target_close_date': False, 'interviews': []}
        for key, (field, step) in CHECKLIST.items():
            if field not in empty:
                continue        # role_type and headcount always carry a value
            with self.subTest(item=key):
                before = self._count()
                vals = self._vals(**{field: empty[field]})
                bad = [r for r in self._studio().request_check(vals)['checks']['rows']
                       if r['kind'] == 'bad']
                self.assertIn(step, {r['step'] for r in bad})
                res = self._studio().send_request(vals)
                self.assertIs(res['ok'], False)
                self.assertEqual(self._count(), before, 'no role exists')
        # where the role is based: required on step 1, refused on its field
        res = self._studio().send_request(self._vals(location='  '))
        self.assertEqual((res['ok'], res['step'], res['field']), (False, 'role', 'location'))
        self.assertEqual(res['message'], 'Say where the role is based.')
        # a headcount of 0 is refused on its field; the reason defaults
        res = self._studio().request_check(self._vals(headcount=0), 'role')
        self.assertEqual((res['step'], res['field']), ('role', 'headcount'))
        made = self._studio().send_request(self._vals(title='DEMO No Why', role_type=False))
        self.assertTrue(made['ok'], made)
        self.assertTrue(self.env['pb.hiring.requisition'].browse(made['id']).role_type)

    # ------------------------------------------------------------ 3. D1
    def test_03_a_refused_send_in_leaves_nothing(self):
        Req = type(self.env['pb.hiring.requisition'])

        def refuse(rec, by_employee=None):
            raise UserError('DEMO the route refused it')
        before = self._noise()
        with patch.object(Req, '_request_send_in', refuse):
            res = self._studio().send_request(self._vals(title='DEMO Refused Seat'))
        self.assertIs(res['ok'], False)
        self.assertEqual(res['step'], 'check')
        self.assertEqual(res['message'], 'DEMO the route refused it')
        self.assertTrue(res['checks']['rows'])
        self.assertEqual(self._noise(), before, 'no role, no email, no to-do')
        self.assertFalse(self.env['pb.hiring.requisition'].sudo().search_count(
            [('title', '=', 'DEMO Refused Seat')]))
        self.assertFalse(self.env['pb.hiring.step'].sudo().search_count(
            [('requisition_id.title', '=', 'DEMO Refused Seat')]))
        # and the next press, with the route back, works
        res = self._studio().send_request(self._vals(title='DEMO Refused Seat'))
        self.assertTrue(res['ok'], res)

    # ------------------------------------------------------------ 4. D1
    def test_04_the_old_verb_and_the_page_press_are_unchanged(self):
        res = self._facade(self.stranger).act('create', {
            'title': 'DEMO OR8 Old Door', 'department_id': self.dept.id})
        req = self.env['pb.hiring.requisition'].browse(res['id'])
        self.assertEqual((req.state, req.request_state), ('setup', 'writing'))
        with self.assertRaises(UserError):
            self._facade(self.stranger).act('send_in', {'requisition_id': req.id})
        self._complete(req, country_id=self.country.id)
        out = self._facade(self.stranger).act('send_in', {'requisition_id': req.id})
        self.assertEqual(out['request_state'], 'sent_in')
        self.assertEqual(req.sudo().sent_in_by_id, self.stranger)
        with self.assertRaises(UserError):
            self._facade(self.stranger).act('send_in', {'requisition_id': req.id})

    # ------------------------------------------------------------ 5. D3
    def test_05_a_board_posted_by_hand_is_ready_and_nothing_is_sent(self):
        Studio = self._studio(self.recruiter)
        res = Studio.save(False, {
            'title': 'DEMO OR8 Seat', 'department_id': self.dept.id,
            'country_id': self.country.id, 'headcount': 1,
            'recruiter_id': self.recruiter.id, 'requested_by_id': self.manager.id,
            'role_type': 'replacement', 'pb_signoff_path': 'none'})
        self.assertTrue(res.get('ok'), res)
        req = self.env['pb.hiring.requisition'].browse(res['role']['id'])
        boards = [self.ch['linkedin'], self.ch['kalibrr']]
        for ch in boards:
            self.assertFalse(ch.contact_email, ch.key)
        rows = {r['key']: r for r in Studio.load(req.id)['places']['rows']}
        for ch in boards:
            with self.subTest(board=ch.key):
                self.assertTrue(rows[ch.key]['ready'])
                self.assertFalse(rows[ch.key]['why_not'])
                self.assertEqual(rows[ch.key]['does'], "You post it yourself after opening "
                                 "— the role's publishing reminds you.")
        Studio.places_save(req.id, [self.ch['careers'].id] + [ch.id for ch in boards])
        self.assertEqual(set(req.pb_plan_channel_ids.ids),
                         {self.ch['careers'].id} | {ch.id for ch in boards})
        mails = self.env['mail.mail'].sudo().search_count([])
        opened = Studio.open(req.id)
        self.assertTrue(opened['ok'], opened)
        for ch in boards:
            rc = self.env['pb.hiring.role.channel'].sudo().search(
                [('requisition_id', '=', req.id), ('channel_id', '=', ch.id)])
            self.assertEqual(rc.state, 'not_posted', ch.key)
            self.assertFalse(rc.sent_on or rc.posting_id or rc.board_reference, ch.key)
        todo = [p for p in opened['places'] if p['kind'] in ('board', 'social')]
        self.assertEqual(len(todo), 2)
        self.assertTrue(all(not p['done'] for p in todo), 'listed "Still to do"')
        # an Open with the careers page sends what it sent before (no board mail)
        bare = Studio.save(False, {
            'title': 'DEMO OR8 Seat Control', 'department_id': self.dept.id,
            'country_id': self.country.id, 'headcount': 1,
            'recruiter_id': self.recruiter.id, 'requested_by_id': self.manager.id,
            'role_type': 'replacement', 'pb_signoff_path': 'none'})['role']['id']
        Studio.places_save(bare, [self.ch['careers'].id])
        mails_mid = self.env['mail.mail'].sudo().search_count([])
        Studio.open(bare)
        control = self.env['mail.mail'].sudo().search_count([]) - mails_mid
        self.assertEqual(mails_mid - mails, control, 'the boards add no email')

    # ------------------------------------------------------------ 6. D3
    def test_06_switched_off_other_country_and_feed_boards_stay_out(self):
        Studio = self._studio(self.recruiter)
        self.ch['kalibrr'].write({'active': False})          # switched off here
        req = self.env['pb.hiring.requisition'].browse(Studio.save(False, {
            'title': 'DEMO OR8 Seat Six', 'department_id': self.dept.id,
            'country_id': self.country.id, 'headcount': 1,
            'recruiter_id': self.recruiter.id, 'role_type': 'replacement',
            'pb_signoff_path': 'none'})['role']['id'])
        rows = {r['key']: r for r in Studio.load(req.id)['places']['rows']}
        self.assertNotIn('kalibrr', rows, 'a board switched off is never offered')
        self.assertNotIn('vietnamworks', rows, 'not in an Indonesia role\'s country')
        self.assertEqual(NOT_BY_HAND, {'careerjet', 'jooble', 'google_jobs'})
        for key in NOT_BY_HAND:
            with self.subTest(board=key):
                self.assertFalse(rows[key]['ready'])
                self.assertTrue(rows[key]['why_not'].startswith('Not set up for'))
                self.assertNotIn('yourself', rows[key]['does'])
        Studio.places_save(req.id, [self.ch[k].id for k in
                                    ('kalibrr', 'vietnamworks', 'careerjet', 'linkedin')])
        self.assertEqual(req.pb_plan_channel_ids, self.ch['linkedin'])
        # a Vietnam role: VietnamWorks ready (by hand), JobStreet never listed
        vn = self.env['pb.hiring.requisition'].browse(Studio.save(False, {
            'title': 'DEMO OR8 Seat VN', 'department_id': self.dept.id,
            'country_id': self.vn.id, 'headcount': 1, 'recruiter_id': self.recruiter.id,
            'role_type': 'replacement', 'pb_signoff_path': 'none'})['role']['id'])
        vrows = {r['key']: r for r in Studio.load(vn.id)['places']['rows']}
        self.assertTrue(vrows['vietnamworks']['ready'])
        self.assertNotIn('jobstreet', vrows)

    # ------------------------------------------------------------ 7. D4
    def test_07_the_two_kind_names(self):
        Lang = self.env['res.lang'].sudo()
        for code in ('vi_VN', 'id_ID'):
            if not Lang.search_count([('code', '=', code), ('active', '=', True)]):
                Lang._activate_lang(code)
                self.env['ir.module.module'].sudo().search(
                    [('name', '=', 'pb_hiring')])._update_translations([code])
        for model, field in (('pb.hiring.requisition', 'scorecard_family'),
                             ('pb.hiring.stage.preset', 'scorecard_family'),
                             ('pb.hiring.scorecard', 'family')):
            for lang in ('en_US', 'vi_VN', 'id_ID'):
                with self.subTest(model=model, lang=lang):
                    env = self.env(context=dict(self.env.context, lang=lang))
                    labels = dict(env[model]._fields[field]._description_selection(env))
                    for value, words in KINDS.items():
                        self.assertEqual(labels[value], words[lang])
            values = dict(self.env[model]._fields[field].selection)
            self.assertIn('non_tech', values)
            self.assertIn('gtm', values)
        # a seeded scorecard still named as the seed is renamed; a renamed one is not
        Card = self.env['pb.hiring.scorecard'].sudo().with_context(active_test=False)
        Card._ensure_seeds()
        mine = Card.search([('company_id', '=', self.co.id), ('seed_key', '=', 'non_tech')])
        theirs = Card.search([('company_id', '=', self.co.id), ('seed_key', '=', 'gtm')])
        self.assertEqual(mine.name, 'Business roles', 'a new company gets the new name')
        mine.name = 'Non-tech'
        theirs.name = 'DEMO Our sales card'
        self.assertGreaterEqual(Card._rename_kind_seeds(), 1)
        self.assertEqual(mine.name, 'Business roles')
        self.assertEqual(theirs.name, 'DEMO Our sales card')
        self.assertEqual(Card._rename_kind_seeds(), 0, 'twice changes nothing')

    # ------------------------------------------------------------ 8. D4 static
    def test_08_no_old_name_left_and_the_catalogues_carry_the_new(self):
        old = re.compile(r'Non-tech|Non tech|Go-to-market|Go to market')
        comment = re.compile(r'/\*.*?\*/|<!--.*?-->|^\s*(?://|#).*$|"""[\s\S]*?"""',
                             re.S | re.M)
        files = [p for p in ROOT.rglob('*') if p.is_file()
                 and p.suffix in ('.py', '.js', '.xml', '.csv')
                 and 'tests' not in p.parts and 'migrations' not in p.parts]
        files += [ADDONS / 'pb_learn' / 'static' / 'content' / 'learn_content.json',
                  ADDONS / 'pb_payroll_ai_insights' / 'models' / 'payroll_ai_engine.py']
        for path in files:
            text = comment.sub('', _read(path))
            if path.name == 'scorecards_p5.py':
                # the renamed seeds' OLD names are the migration's match
                text = text.replace("('non_tech', 'Non-tech', 'Business roles')", '') \
                    .replace("('gtm', 'Go-to-market', 'Sales and marketing')", '')
            with self.subTest(file=str(path.relative_to(ADDONS))):
                self.assertFalse(old.search(text), old.search(text))
        for lang in ('vi_VN', 'id_ID'):
            cat = polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang)))
            ids = [e.msgid for e in cat]
            entries = {e.msgid: e for e in cat}
            for gone in ('Non-tech', 'Go-to-market', "Next, send it in for sign-off from "
                         "the role's page, under Details. Sending it in is your agreement."):
                self.assertNotIn(gone, ids, (lang, gone))
            for msg in P8_PY:
                with self.subTest(lang=lang, msg=msg):
                    self.assertEqual(ids.count(msg), 1)
                    entry = entries[msg]
                    self.assertTrue(entry.msgstr)
                    self.assertNotRegex(entry.msgstr, r'(?i)\bodoo\b')
                    self.assertIn('odoo-python', entry.comment or '')
                    self.assertEqual('%s' in msg, '%s' in entry.msgstr)
            for value, msg in (('non_tech', 'Business roles'), ('gtm', 'Sales and marketing')):
                where = {o[0] for o in entries[msg].occurrences}
                for model in ('pb_hiring_requisition__scorecard_family',
                              'pb_hiring_stage_preset__scorecard_family',
                              'pb_hiring_scorecard__family'):
                    self.assertIn('model:ir.model.fields.selection,name:pb_hiring.selection__%s__%s'
                                  % (model, value), where, (lang, msg))
        # the helper no longer teaches the second press
        prompt = _read(ADDONS / 'pb_payroll_ai_insights' / 'models' / 'payroll_ai_engine.py')
        self.assertNotIn('Send it in myself', prompt)
        self.assertIn('which also sends it in for sign-off', prompt)
        manifest = ast.literal_eval(_read(ROOT / '__manifest__.py'))
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 2, 40, 0))

    # ------------------------------------------------------------ 9. D6
    def test_09_the_starter_plan_fills_only_untouched_starters(self):
        Preset = self.env['pb.hiring.stage.preset'].sudo().with_context(
            active_test=False, lang='en_US')
        Preset._ensure_standard()
        companies = [self.co, self.env['res.company'].create({'name': 'DEMO OR8 Two'})]
        Preset._ensure_standard()
        made = {}
        for co in companies:
            Preset._ensure_starters(co)
            named = Preset.search(Preset._named_domain(co))
            named.mapped('round_ids').unlink()        # laid before P3: no plan
            made[co.id] = {p.scorecard_family: p for p in named}
        one, two = (made[c.id] for c in companies)
        # company 1: tech untouched; non_tech keeps one plan row; operations' stages changed
        one['non_tech'].write({'round_ids': [(0, 0, {'stage_key': 'phone', 'mode': 'phone',
                                                     'minutes': 15})]})
        Stage = self.env['hr.recruitment.stage'].sudo()
        one['operations'].write({'stage_ids': [(4, Stage._pb_stage('discussion_2').id)]})
        # company 2: tech renamed; non_tech archived; operations untouched
        two['tech'].write({'name': 'DEMO Our engineers'})
        two['non_tech'].write({'active': False})
        # an existing role made from the untouched template keeps what it had
        role = self._role(title='DEMO OR8 Existing', pb_stage_preset_id=one['tech'].id)
        steps_before = [(s.id, s.pb_mode, s.pb_minutes) for s in role.sudo().step_ids]
        added = Preset._fill_starter_plans()
        self.assertEqual([(s.id, s.pb_mode, s.pb_minutes) for s in role.sudo().step_ids],
                         steps_before)
        keys = {kind: {k for k in dict((n[1], n[2]) for n in STARTERS)[kind]
                       if k in STARTER_PLANS[kind]} for kind in STARTER_PLANS}

        def plan(preset):
            return {r.stage_key: (r.mode, r.minutes) for r in preset.round_ids}
        self.assertEqual(set(plan(one['tech'])), keys['tech'])
        self.assertEqual(plan(one['tech'])['phone'], ('phone', 30))
        self.assertEqual(plan(one['tech'])['discussion_1'], ('video', 45))
        self.assertEqual(plan(one['non_tech']), {'phone': ('phone', 15)}, 'had a plan row')
        self.assertFalse(plan(one['operations']), 'its stage set changed')
        self.assertFalse(plan(two['tech']), 'renamed')
        self.assertFalse(plan(two['non_tech']), 'archived')
        self.assertEqual(plan(two['operations']),
                         {'phone': ('phone', 30), 'discussion_1': ('in_person', 60)})
        self.assertEqual(added.get(self.co.id), len(keys['tech']))
        self.assertEqual(added.get(companies[1].id), 2)
        # twice: nothing more
        self.assertEqual(Preset._fill_starter_plans(), {})
        # the migration calls the same two helpers
        mig = _read(ROOT / 'migrations' / '19.0.2.40.0' / 'post-10_openrole_p8.py')
        self.assertIn('_fill_starter_plans()', mig)
        self.assertIn('_rename_kind_seeds()', mig)

    # ------------------------------------------------------------ 11. D5 static
    def test_11_open_a_role_follows_the_shell_into_dark(self):
        scss = _read(ROOT / 'static' / 'src' / 'scss' / 'role_studio.scss')
        self.assertNotIn('stays on the light palette', scss)
        body = re.sub(r'/\*.*?\*/', '', scss, flags=re.S)
        body = re.sub(r'//[^\n]*', '', body)
        literal = re.compile(r'#[0-9a-fA-F]{3,8}\b|rgba?\(|(?<![\w-])(white|black)(?![\w-])')
        for line in body.splitlines():
            decl = line.strip()
            if not literal.search(decl):
                continue
            with self.subTest(line=decl):
                # a literal colour only as the value of this screen's own token
                self.assertRegex(decl, r'^--pbor-[\w-]+\s*:')
        for sel in re.findall(r'([^{};]+)\{', body):
            self.assertNotIn('.pbgs-', sel, 'a pbgs- class is restyled: %s' % sel.strip())
        self.assertNotRegex(re.sub(r'unquote\("[^"]*"\)', '', body), r'(?<![\w-])(min|max)\(',
                            'no bare Sass min()/max()')
