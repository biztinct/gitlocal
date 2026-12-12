# -*- coding: utf-8 -*-
"""OPENROLE P7 — loose ends and the close-out checks.

The handover's §6 cases (docs/handovers/openrole/OPENROLE_P7_HANDOVER.md):
1. the role page's Activity tab carries the role's own notes (a close note and
   a sign-off note), read with the same access as the tab;
2. the schedule sheet's type-a-name search asks the server, so the 640th
   employee of a company is found — with the sheet's own gate;
3. static: every retired catalogue entry is gone (and its words are gone from
   the code), the Standard template has an Indonesian name, the kinds of role
   are translated where plainly right, no vendor word in the files OPENROLE
   touched, Ctrl+Enter is taken before the web client's hotkey service, the
   lessons and the helper follow the screens.
"""

import ast
import importlib.util
import json
import re
from pathlib import Path

import polib
from markupsafe import Markup

from odoo.exceptions import AccessError
from odoo.modules.module import get_module_path
from odoo.tests import tagged

from .test_requests_p3 import P3Case

ROOT = Path(get_module_path('pb_hiring'))
ADDONS = ROOT.parent

#: Catalogue entries OPENROLE left unused (P1's quick dialog, P6b's retired
#: request pop-up, the old empty board, the old Details-tab sentences) — their
#: words exist neither in the code nor in the data any more (P7 §4.2).
RETIRED_MSGIDS = (
    'Let’s shape your next hire.',
    'BUILD YOUR TEAM',
    'Budget & review',
    "Make the offer from the role's Details tab — Offer & joining.",
    'Advert & publishing',
    'They are at the last working column. The offer comes next, from the Details tab.',
    'Add a preset',
    'Applications received → Shortlist → Recruiter review → your discussions. Each discussion has a named owner and a clear focus.',
    'Include an assignment after the recruiter review',
    'Publish it, add candidates, or ask a manager for the request',
    'Request & role',
    'Publish it, add candidates, or ask a manager for the hiring request. The request only matters when you send an offer.',
    'Open a role in five fields and you can publish it and meet\n               candidates straight away. Ask the manager for the hiring\n               request whenever you like — it only has to be agreed before an\n               offer is sent.',
    '· Saved first; you send it in from the role.',
    'Close request',
    'Request steps',
    'Who does your team need?',
    'Position title',
    'e.g. Senior Product Designer',
    'Department / function',
    'Country of position',
    'Choose country',
    'Reason for the position',
    'Number of openings',
    'City / work location',
    'Office, field location or remote',
    'Give the role a clear purpose.',
    'Choose manager',
    'e.g. Individual contributor, Lead',
    'Define the role',
    'Purpose, responsibilities, must-have experience and success in the first 90 days',
    'Or attach an existing / sample JD',
    'Make every conversation count.',
    '· interviewer',
    'Discussion focus',
    'What will this conversation assess?',
    'Assignment brief',
    'Ready for a considered decision.',
    'Sending it in is your agreement. The Head of HR agrees it next; the role does not wait for it — only the offer does.',
    'Annual budget for this request',
    'When should the position be closed?',
    'Start again from a template…',
    'Create hiring request',
    'Every conversation has a scorecard. The kind of role chooses one for each round; pick another for any round.',
    "What every interviewer answers after a conversation: written answers, star ratings, scored lines or yes/no questions — and always the decision, Yes, Maybe, No or Hold. A role picks one per round from its kind of role; a round can name its own on the role's Details tab. The starting five are examples to edit.",
    'From a template…',
    '· suggested',
    'No advert yet. Start from a template for this kind of role (the suggested one fits its department), share it with the manager for input, then make it final.\n      Publishing without one writes it from the suggested template.',
    'OPEN A ROLE',
    'Five things, and the role exists.',
    'The stages and the application form fill in from the department and country. You can publish it and meet candidates straight away — the hiring request only matters when you send an offer.',
    'How many seats?',
    'Who recruits it?',
    'The hiring rule for the country decides',
    'Add the role title, department and country.',
    'Add the reporting manager, role level and a role description or JD attachment.',
    'Choose an interviewer and focus for each discussion.',
    'Add a target closing date and a positive annual budget with its currency.',
    "The advert was written from the %s template. Change it on the role's Details tab — Advert & publishing.",
    "Read the line on the role's Offer & joining tab. Nothing is blocked; it is your call.",
)

#: Kinds of role whose English system label has a plain translation (§4.3).
KIND_LINES = {'Tech': 'tech', 'Operations': 'operations', 'Other': 'other'}


def _read(path):
    return Path(path).read_text(encoding='utf-8')


def _version(text):
    return tuple(int(x) for x in ast.literal_eval(text)['version'].split('.'))


@tagged('post_install', '-at_install', 'openrole_p7')
class TestRoleStudioP7(P3Case):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        cls.outsider = Users.create({
            'name': 'DEMO Or7 Outsider', 'login': 'or7.outsider@example.com',
            'email': 'or7.outsider@example.com', 'company_id': cls.co.id,
            'company_ids': [(6, 0, [cls.co.id])],
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})

    def _studio(self, user):
        return self.env['pb.hiring.role.studio'].with_user(user).with_company(self.co)

    # ------------------------------------------------ 1. the role's notes
    def test_01_activity_carries_the_close_and_sign_off_notes(self):
        req = self._role(title='DEMO Or7 Seat Planner')
        req.sudo().write({'pb_signoff_path': 'agreed',
                          'pb_outside_agreed_by_id': self.manager.id,
                          'pb_outside_agreed_on': '2026-12-01'})
        res = self._studio(self.lead).confirm_agreed(req.id)
        self.assertTrue(res.get('ok'), res)
        res = self._studio(self.lead).close(req.id, 'DEMO the team found someone inside')
        self.assertNotEqual(res.get('ok'), False, res)
        data = self._facade(self.recruiter).get_requisition(req.id)
        notes = data['board']['notes']
        texts = [n['text'] for n in notes]
        self.assertTrue(any('DEMO the team found someone inside' in t for t in texts), texts)
        self.assertTrue(any('Sign-off confirmed by' in t for t in texts), texts)
        # newest first, each with who and when; words only (no markup)
        self.assertIn('DEMO the team found someone inside', texts[0])
        self.assertTrue(all(n['at'] and 'id' in n and 'by' in n for n in notes))
        self.assertFalse(any('<' in t for t in texts))
        # the same people as the tab: someone who cannot open the role gets nothing
        with self.assertRaises(AccessError):
            self._facade(self.outsider).get_requisition(req.id)

    def test_01b_a_change_without_words_is_left_out(self):
        req = self._role(title='DEMO Or7 Seat Quiet')
        req.sudo().message_post(body='')
        req.sudo().message_post(body=Markup('<p>DEMO a comment on the role</p>'))
        notes = self.env['pb.hiring']._role_notes(req)
        self.assertEqual([n['text'] for n in notes if 'DEMO' in n['text']],
                         ['DEMO a comment on the role'])
        self.assertTrue(all(n['text'] for n in notes))

    # ---------------------------------- 2. the sheet's people search, 650 people
    def test_02_the_sheet_search_finds_the_640th_person(self):
        Emp = self.env['hr.employee'].sudo()
        Emp.create([{'name': 'DEMO Or7 Person %03d' % i, 'company_id': self.co.id}
                    for i in range(650)])
        req = self._role(title='DEMO Or7 Seat Search')
        board = self._facade(self.recruiter).get_requisition(req.id)
        listed = {p['name'] for p in board['panel_people']}
        self.assertLessEqual(len(board['panel_people']), 600)
        self.assertNotIn('DEMO Or7 Person 639', listed,
                         'the sheet list holds the first 600 people only')
        rows = self._studio(self.recruiter).interview_people(req.id, 'person 639')
        self.assertEqual([r['name'] for r in rows], ['DEMO Or7 Person 639'])
        # capped at 20, as the set-up's own search
        self.assertEqual(len(self._studio(self.recruiter).interview_people(req.id, 'or7 person')), 20)
        # the gate is the sheet's: a team head or a plain employee is refused
        for user in (self.stranger, self.outsider):
            with self.assertRaises(AccessError):
                self._studio(user).interview_people(req.id, 'person 639')
        js = _read(ROOT / 'static/src/js/hiring_board.js')
        self.assertIn('"pb.hiring.role.studio", "interview_people"', js)
        self.assertIn('t-on-input="onPanelQuery"', _read(ROOT / 'static/src/xml/hiring_board.xml'))
        self.assertIn('self._hiring()._require_recruit(req)', _read(ROOT / 'models/role_studio.py'))

    # ------------------------------------- 3. the Standard template, Indonesian
    def test_03_standard_has_an_indonesian_name(self):
        self.env['res.lang']._activate_lang('id_ID')
        co = self.env['res.company'].create({'name': 'DEMO Or7 New Co'})
        Preset = self.env['pb.hiring.stage.preset'].sudo()
        Preset._ensure_standard()
        std = Preset.search([('company_id', '=', co.id), ('is_standard', '=', True)])
        self.assertEqual(len(std), 1)
        self.assertEqual(std.with_context(lang='id_ID').name, 'Standar')
        self.assertEqual(std.with_context(lang='en_US').name, 'Standard')
        # the migration fills a row that still carries the English only
        std.update_field_translations('name', {'id_ID': 'Standard'})
        self.env.flush_all()
        spec = importlib.util.spec_from_file_location(
            'or7_mig', ROOT / 'migrations/19.0.2.39.0/post-10_standard_id.py')
        mig = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mig)
        mig.migrate(self.env.cr, '19.0.2.38.0')
        self.env.invalidate_all()
        self.assertEqual(std.with_context(lang='id_ID').name, 'Standar')
        # a name somebody typed is never touched
        std.update_field_translations('name', {'id_ID': 'DEMO Punya kami'})
        self.env.flush_all()
        mig.migrate(self.env.cr, '19.0.2.38.0')
        self.env.invalidate_all()
        self.assertEqual(std.with_context(lang='id_ID').name, 'DEMO Punya kami')


@tagged('post_install', '-at_install', 'openrole_p7')
class TestRoleStudioStaticP7(P3Case):

    def _code(self):
        parts = []
        for path in ROOT.rglob('*'):
            if path.is_file() and path.suffix in ('.py', '.js', '.xml', '.csv') \
                    and 'i18n' not in path.parts and 'tests' not in path.parts:
                parts.append(path.read_text(encoding='utf-8', errors='ignore'))
        return '\n'.join(parts)

    def test_s1_retired_entries_are_gone_from_catalogues_and_code(self):
        code = re.sub(r'\s+', ' ', self._code())
        for lang in ('vi_VN', 'id_ID'):
            ids = {e.msgid for e in polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang)))}
            for msg in RETIRED_MSGIDS:
                self.assertNotIn(msg, ids, '%s still carries %r' % (lang, msg))
        for msg in RETIRED_MSGIDS:
            self.assertNotIn(re.sub(r'\s+', ' ', msg), code, msg)

    def test_s2_kinds_translated_where_plainly_right(self):
        for lang in ('vi_VN', 'id_ID'):
            cat = {e.msgid: e for e in polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang)))}
            for msg, key in KIND_LINES.items():
                entry = cat[msg]
                self.assertTrue(entry.msgstr, (lang, msg))
                where = {o[0] for o in entry.occurrences}
                for model in ('pb_hiring_requisition__scorecard_family',
                              'pb_hiring_stage_preset__scorecard_family',
                              'pb_hiring_scorecard__family'):
                    self.assertIn('model:ir.model.fields.selection,name:pb_hiring.selection__%s__%s'
                                  % (model, key), where, (lang, msg))
            # "Non-tech" and "Go-to-market" wait for the owner: no selection line added
            for msg in ('Non-tech', 'Go-to-market'):
                entry = cat.get(msg)
                if entry:
                    self.assertFalse([o for o in entry.occurrences
                                      if o[0].startswith('model:')], (lang, msg))
        self.assertIn("STANDARD_ID = 'Standar'", _read(ROOT / 'models/board_p1.py'))

    def test_s3_no_vendor_word_in_what_openrole_touched(self):
        tech = re.compile(r'@odoo/owl|@odoo-module|odoo-javascript|odoo-python|from odoo\b|'
                          r'import odoo\b|odoo\.[a-z_]+|"odoo"|/odoo/|odoo-bin')
        comment = re.compile(r'/\*.*?\*/|<!--.*?-->|^\s*(?://|#).*$|"""[\s\S]*?"""', re.S | re.M)
        files = [ROOT / p for p in (
            'static/src/js/role_studio.js', 'static/src/js/role_studio_steps.js',
            'static/src/js/role_studio_words.js', 'static/src/xml/role_studio.xml',
            'static/src/xml/hiring_board.xml', 'static/src/xml/hiring_board_p1.xml',
            'static/src/js/hiring_board.js', 'static/src/xml/hiring_requests_p3.xml',
            'static/src/xml/hiring_setup.xml', 'models/role_studio.py', 'models/board_p1.py')]
        files += [ADDONS / 'pb_guided_studio/static/src/js/guided_studio.js',
                  ADDONS / 'pb_guided_studio/static/src/xml/guided_studio.xml',
                  ADDONS / 'pb_learn/static/src/engine/screens.js',
                  ADDONS / 'pb_learn/static/src/engine/fixture.js']
        for path in files:
            text = comment.sub('', tech.sub('', _read(path)))
            self.assertNotRegex(text, r'(?i)\bodoo\b', str(path))
        content = _read(ADDONS / 'pb_learn/static/content/learn_content.json')
        self.assertNotRegex(content, r'(?i)\bodoo\b')
        for lang in ('vi_VN', 'id_ID'):
            for entry in polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang))):
                self.assertNotRegex(entry.msgstr, r'(?i)\bodoo\b', entry.msgid)
        from odoo.addons.pb_payroll_ai_insights.models.payroll_ai_engine import (
            ONBOARDING_SYSTEM_PROMPT)
        hiring = [ln for ln in ONBOARDING_SYSTEM_PROMPT.splitlines()
                  if ln.startswith(('- Hiring:', "- A role's page"))]
        self.assertEqual(len(hiring), 2)
        for ln in hiring:
            self.assertNotRegex(ln, r'(?i)\bodoo\b')

    def test_s4_ctrl_enter_is_taken_before_the_hotkey_service(self):
        shell = _read(ADDONS / 'pb_guided_studio/static/src/js/guided_studio.js')
        doc = shell.index('useExternalListener(document, "keydown"')
        win = shell.index('useExternalListener(window, "keydown"')
        self.assertLess(doc, win)
        block = shell[doc:win]
        for needle in ('ev.key !== "Enter"', 'ev.stopPropagation()', 'studio.primary()',
                       'options.capture', 'state.dialog', 'ownsKey(ev)'):
            self.assertIn(needle, block)
        self.assertGreaterEqual(_version(_read(ADDONS / 'pb_guided_studio/__manifest__.py')),
                                (19, 0, 1, 9, 5))

    def test_s5_the_remove_file_button_says_remove(self):
        words = _read(ROOT / 'static/src/js/role_studio_words.js')
        body = words[words.index('export function removeFile'):]
        body = body[:body.index('}')]
        self.assertIn('_t("Remove %s", name)', body)
        steps = _read(ROOT / 'static/src/js/role_studio_steps.js')
        self.assertIn('removeJdLabel() { return removeFile(', steps)
        self.assertNotIn('useTemplate(', steps)

    def test_s6_lessons_and_helper_follow_the_screens(self):
        reg = json.loads(_read(ADDONS / 'pb_learn/static/src/anchors.json'))
        spec = reg['product']['hb-editsetup']
        self.assertEqual(spec['file'], 'pb_hiring/static/src/xml/hiring_board_p1.xml')
        self.assertIn('data-coach="hb-editsetup"', _read(ADDONS / spec['file']))
        self.assertTrue(reg['product']['hi-askform'].get('reserved'))
        screens = _read(ADDONS / 'pb_learn/static/src/engine/screens.js')
        for key in ('rep-hi-open', 'rep-hi-openbtn', 'rep-hi-rail', 'rep-hi-signoff', 'rep-hi-next'):
            self.assertIn(key, reg['practice'])
            self.assertIn('data-coach="%s"' % key, screens)
        for key in ('rep-hi-route', 'rep-hi-rule', 'rep-hi-send'):
            self.assertNotIn(key, reg['practice'])
        text = json.dumps(json.loads(_read(ADDONS / 'pb_learn/static/content/learn_content.json')),
                          ensure_ascii=False)
        for gone in ('Open a role in five fields', 'five things', 'Five things',
                     'opens a four-part form', 'How many seats?', 'Who recruits it?'):
            self.assertNotIn(gone, text)
        for words in ('Open with the usual set-up', 'Budget and sign-off', 'Edit the set-up',
                      'Mở với thiết lập thông thường', 'Sửa phần thiết lập'):
            self.assertIn(words, text)
        fixture = _read(ADDONS / 'pb_learn/static/src/engine/fixture.js')
        self.assertIn('B("Offers", "Lời mời"), B("Details", "Chi tiết")', fixture)
        self.assertGreaterEqual(_version(_read(ADDONS / 'pb_learn/__manifest__.py')),
                                (19, 0, 20, 13, 46))
        self.assertGreaterEqual(_version(_read(ADDONS / 'pb_payroll_ai_insights/__manifest__.py')),
                                (19, 0, 3, 14, 10))
        self.assertGreaterEqual(_version(_read(ROOT / '__manifest__.py')), (19, 0, 2, 39, 0))

    def test_s7_new_words_are_in_both_catalogues(self):
        for lang in ('vi_VN', 'id_ID'):
            cat = {e.msgid: e for e in polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang)))}
            for msg in ('Notes on this role', 'Moves on the board'):
                self.assertTrue(cat[msg].msgstr, (lang, msg))
                self.assertIn('odoo-javascript', cat[msg].comment, (lang, msg))
