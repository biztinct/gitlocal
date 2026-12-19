# -*- coding: utf-8 -*-
"""OPENROLE P1 — the "Open a role" screen's files, read as text (S1–S8).

Cloned from `pb_leave_setup/tests/test_policy_static.py`: what nothing at
runtime would report — a vendor word on screen, an icon name that silently
draws a tick, a string that never reaches the Vietnamese or Indonesian page,
a restyled shell class, a lost pb_learn anchor.
"""

import ast
import re
from pathlib import Path

from lxml import etree

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged

ROOT = Path(get_module_path('pb_hiring'))
JS = ('role_studio.js', 'role_studio_steps.js', 'role_studio_words.js')
XML = 'role_studio.xml'
SCSS = 'role_studio.scss'
PY = 'models/role_studio.py'
VENDOR = re.compile(r'(?i)\bodoo\b')
EMOJI = re.compile('[\U0001F000-\U0001FAFF☀-➿]')
#: Strings this phase added to files it edits (the board, the role page, the palette).
EDITED_JS = ("Continue set-up", "Being set up. Finish it and open it",
             "The sign-off is confirmed.",
             "That could not be saved. Check your answers and try again.")
EDITED_XML = ("Continue set-up", "Confirm the sign-off",
              "Open a role in a few steps, then publish it and meet candidates. "
              "The hiring request only has to be agreed before an offer is sent.")


def _read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding='utf-8')


def _xml_texts(source):
    tree = etree.fromstring(source.encode('utf-8'))
    out = set()
    for node in tree.iter():
        if not isinstance(node.tag, str):
            continue
        for text in (node.text, node.tail):
            if text and re.search(r'[A-Za-z]', text):
                out.add(text.strip())
        if node.tag[:1].isupper():
            continue                    # a component: its attributes are expressions
        for attr in ('title', 'placeholder', 'aria-label', 'label', 'alt'):
            if node.get(attr) and re.search(r'[A-Za-z]', node.get(attr)):
                out.add(node.get(attr).strip())
    return out


def _js_strings(source):
    return set(re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', source))


def _py_strings(source):
    tree = ast.parse(source)
    return {node.args[0].value for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == '_' and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)}


@tagged('post_install', '-at_install', 'openrole_p1')
class TestRoleStudioStatic(TransactionCase):

    def test_s1_no_vendor_word_and_no_emoji(self):
        for name in JS:
            src = _read('static', 'src', 'js', name)
            self.assertNotRegex(src, EMOJI, name)
            for msg in _js_strings(src):
                self.assertNotRegex(msg, VENDOR, (name, msg))
        xml = _read('static', 'src', 'xml', XML)
        self.assertNotRegex(xml, EMOJI)
        for msg in _xml_texts(xml):
            self.assertNotRegex(msg, VENDOR, msg)
        for msg in _py_strings(_read(PY)):
            self.assertNotRegex(msg, VENDOR, msg)
        self.assertNotRegex(_read(PY), EMOJI)
        action = etree.fromstring(_read('views', 'role_studio_action.xml').encode('utf-8'))
        for text in action.xpath('//field/text()'):
            self.assertNotRegex(text, VENDOR)

    def test_s2_every_icon_name_exists(self):
        icons = (Path(get_module_path('pb_import_kit')) / 'static/src/js/import_icons.js').read_text()
        known = set(re.findall(r'^    (\w+):', icons, re.M))
        self.assertIn('userPlus', known, 'the icon registry did not parse')
        used = set()
        sources = [_read('static', 'src', 'xml', XML),
                   _read('static', 'src', 'xml', 'hiring_board_p1.xml')]
        sources += [_read('static', 'src', 'js', name) for name in JS]
        for src in sources:
            for call in re.findall(r'\b(?:icon|gsIcon|ic)\(([^)]*)\)', src):
                used |= set(re.findall(r"""['"](\w+)['"]""", call))
        used |= set(re.findall(r'icon:\s*"(\w+)"', _read('static', 'src', 'js', 'hiring_palette.js')))
        self.assertTrue(used)
        self.assertFalse(sorted(used - known), 'unknown icon names draw a tick')

    def test_s3_exact_translation_import_and_literal_first_argument(self):
        for name in JS:
            src = _read('static', 'src', 'js', name)
            if '_t(' not in src:
                continue
            self.assertIn('import { _t } from "@web/core/l10n/translation";', src, name)
            for match in re.finditer(r'\b_t\(\s*(.)', src):
                self.assertEqual(match.group(1), '"', (name, src[match.start():match.start() + 40]))

    def test_s4_every_new_string_reaches_vietnamese_and_indonesian(self):
        import polib
        wanted = {}
        for name in JS:
            for msg in _js_strings(_read('static', 'src', 'js', name)):
                wanted.setdefault(msg.replace('\\"', '"'), set()).add('odoo-javascript')
        for msg in _xml_texts(_read('static', 'src', 'xml', XML)):
            wanted.setdefault(msg, set()).add('odoo-javascript')
        for msg in EDITED_JS + EDITED_XML:
            wanted.setdefault(msg, set()).add('odoo-javascript')
        for msg in _py_strings(_read(PY)):
            wanted.setdefault(msg, set()).add('odoo-python')
        self.assertGreater(len(wanted), 100)
        for lang in ('vi_VN', 'id_ID'):
            catalog = polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang)))
            entries = {}
            for entry in catalog:
                entries.setdefault(entry.msgid, []).append(entry)
            for msg, flags in wanted.items():
                with self.subTest(lang=lang, msg=msg):
                    found = entries.get(msg)
                    self.assertTrue(found, 'no %s entry' % lang)
                    self.assertTrue(any(e.msgstr for e in found), 'empty msgstr')
                    self.assertFalse(any(VENDOR.search(e.msgstr) for e in found))
                    comments = '\n'.join(e.comment or '' for e in found)
                    self.assertIn('module: pb_hiring', comments)
                    for flag in flags:
                        self.assertIn(flag, comments)
                    self.assertTrue(any(path.startswith('code:addons/pb_hiring/')
                                        for e in found for path, _line in e.occurrences))
        # the three new fields and the four choices, as the model shows them
        vi = self.env['pb.hiring.requisition'].with_context(lang='vi_VN')
        if self.env['res.lang']._lang_get('vi_VN'):
            labels = dict(vi._fields['pb_signoff_path']._description_selection(vi.env))
            self.assertNotEqual(labels['ask'], 'Ask the manager')

    def test_s5_the_action_tag_is_registered_in_js_and_xml(self):
        self.assertIn('registry.category("actions").add("pb_hiring_role_studio"',
                      _read('static', 'src', 'js', 'role_studio.js'))
        self.assertIn('<field name="tag">pb_hiring_role_studio</field>',
                      _read('views', 'role_studio_action.xml'))
        act = self.env.ref('pb_hiring.action_pb_hiring_role_studio')
        self.assertEqual((act.tag, act.path, act.name),
                         ('pb_hiring_role_studio', 'open-a-role', 'Open a role'))

    def test_s6_the_shell_is_used_not_restyled(self):
        src = re.sub(r'/\*.*?\*/', '', _read('static', 'src', 'scss', SCSS), flags=re.S)
        src = re.sub(r'//[^\n]*', '', src)
        selectors = re.findall(r'([^{};]+)\{', src)
        self.assertTrue(selectors)
        for sel in selectors:
            self.assertNotIn('.pbgs-', sel, 'a pbgs- class is restyled: %s' % sel.strip())
        self.assertFalse(re.search(r'(?<![\w-])(min|max)\(', src.replace('unquote(', '')),
                         'bare Sass min()/max() breaks the whole bundle')
        self.assertIn('.pbor', src)

    def test_s7_the_learning_anchors_stay(self):
        board = _read('static', 'src', 'xml', 'hiring_board.xml')
        self.assertIn('data-coach="hi-raise"', board)
        # OPENROLE P6b: the request wizard is retired; its anchor left the
        # registry in the same commit (`pb_learn` anchors.json)
        self.assertNotIn('data-coach="hi-wizard"', board)
        self.assertIn('data-coach="hi-askform"', _read('static', 'src', 'xml', 'hiring_requests_p3.xml'))
        self.assertNotIn('startOpenRole', board, 'the quick dialog is retired')
        self.assertNotIn('state.openingRole', _read('static', 'src', 'xml', 'hiring_requests_p3.xml'))

    def test_s8_the_new_files_are_in_the_manifest_and_the_gates(self):
        manifest = ast.literal_eval(_read('__manifest__.py'))
        assets = manifest['assets']['web.assets_backend']
        for path in ('static/src/scss/role_studio.scss', 'static/src/js/role_studio_words.js',
                     'static/src/js/role_studio_steps.js', 'static/src/js/role_studio.js',
                     'static/src/xml/role_studio.xml'):
            self.assertIn('pb_hiring/' + path, assets)
        self.assertIn('views/role_studio_action.xml', manifest['data'])
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 2, 32, 0))
        gates = _read('tests', 'test_hiring.py')
        for name in ("'role_studio.js'", "'role_studio_steps.js'", "'role_studio_words.js'",
                     "'role_studio.xml'", "'role_studio.py'", "'role_studio_action.xml'"):
            self.assertIn(name, gates)


# =========================================================================
#  OPENROLE P2 — step 4 "Stages", the journey card, named templates
# =========================================================================
#: Strings P2 added to files outside the role studio's own (the studio's own
#: files are read whole by the P1 tests above, so their new strings are
#: checked there too).
P2_JS = ("Give the template a name, or pick a department or a country.",
         "Any kind of role", "the fallback", "Click to rename")
P2_XML = ("Add a template", "Template name", "Kind of role", "Any kind of role")
P2_PY = ("Keep a template name under 60 characters.",
         "There is already a template called %s. Pick another name.",
         "That kind of role is not one of the options.", "Template %s added.")


@tagged('post_install', '-at_install', 'openrole_p2')
class TestRoleStudioStaticP2(TransactionCase):

    def test_p2_s1_new_strings_reach_both_catalogues(self):
        import polib
        wanted = {msg: 'odoo-javascript' for msg in P2_JS + P2_XML}
        wanted.update({msg: 'odoo-python' for msg in P2_PY})
        steps = _read('static', 'src', 'js', 'role_studio_words.js')
        for msg in ("Stages", "Which stages will candidates go through?",
                    "Start from a template, then remove what this role does not need.",
                    "From the kind of role", "Open with the usual set-up",
                    "The candidate's journey", "Suggested — check it"):
            self.assertIn('_t("%s")' % msg.replace('"', '\\"'), steps)
            wanted[msg] = 'odoo-javascript'
        for lang in ('vi_VN', 'id_ID'):
            catalog = polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang)))
            entries = {}
            for entry in catalog:
                entries.setdefault(entry.msgid, []).append(entry)
            for msg, flag in wanted.items():
                with self.subTest(lang=lang, msg=msg):
                    found = entries.get(msg)
                    self.assertTrue(found and any(e.msgstr for e in found), 'no %s entry' % lang)
                    self.assertFalse(any(VENDOR.search(e.msgstr) for e in found))
                    self.assertIn(flag, '\n'.join(e.comment or '' for e in found))
                    self.assertTrue(any(path.startswith('code:addons/pb_hiring/')
                                        for e in found for path, _line in e.occurrences))

    def test_p2_s2_starter_names_are_plain_and_translated(self):
        from odoo.addons.pb_hiring.models.board_p1 import STARTERS
        self.assertEqual([s[1] for s in STARTERS], ['tech', 'non_tech', 'operations'])
        for name, _kind, keys, words in STARTERS:
            self.assertNotRegex(name, VENDOR)
            self.assertEqual(set(words), {'vi_VN', 'id_ID'})
            for text in words.values():
                self.assertTrue(text.strip())
                self.assertNotRegex(text, VENDOR)
            self.assertTrue(set(keys) <= {'panel_review', 'phone', 'assignment', 'discussion_1',
                                          'discussion_2', 'discussion_3', 'reference'},
                            'starters hold optional stages only')

    def test_p2_s3_step_four_is_wired_and_the_shell_is_not_restyled(self):
        words = _read('static', 'src', 'js', 'role_studio_words.js')
        self.assertIn('key: "stages", group: "optional"', words)
        self.assertLess(words.index('key: "team"'), words.index('key: "stages"'))
        self.assertLess(words.index('key: "stages"'), words.index('key: "check"'))
        xml = _read('static', 'src', 'xml', XML)
        self.assertIn('<StepStages t-elif="studio.current.key === \'stages\'"', xml)
        self.assertIn('t-set-slot="footer-extra"', xml)
        self.assertIn('skip="noSkip"', xml)
        self.assertIn('pb_hiring.RoleStudioStepStages', xml)
        # no inline statements in handlers (RC32), no reserved loop names (LP12)
        self.assertNotRegex(xml, r't-on-[a-z]+="\([^)]*\)\s*=>\s*\{')
        self.assertNotRegex(xml, r't-as="(lt|gt|and|or)"')
        scss = re.sub(r'//[^\n]*', '', _read('static', 'src', 'scss', SCSS))
        for sel in re.findall(r'([^{};]+)\{', scss):
            self.assertNotIn('.pbgs-', sel)
        self.assertIn('.pbor-stage', scss)
        self.assertIn('.pbor-chain', scss)
        self.assertIn('prefers-reduced-motion', scss)

    def test_p2_s4_icons_of_the_edited_set_up_page_exist(self):
        icons = (Path(get_module_path('pb_import_kit')) / 'static/src/js/import_icons.js').read_text()
        known = set(re.findall(r'^    (\w+):', icons, re.M))
        used = set()
        for src in (_read('static', 'src', 'xml', 'hiring_setup.xml'), _read('static', 'src', 'xml', XML)):
            for call in re.findall(r'\b(?:icon|ic)\(([^)]*)\)', src):
                used |= set(re.findall(r"""['"](\w+)['"]""", call))
        used |= set(re.findall(r'icon:\s*"(\w+)"', _read('static', 'src', 'js', 'role_studio.js')))
        self.assertIn('lock', used)
        self.assertFalse(sorted(used - known))

    def test_p2_s5_version_and_migration(self):
        manifest = ast.literal_eval(_read('__manifest__.py'))
        # OR11: "at least" — a later phase pins its own version in its own test.
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 2, 33, 0))
        self.assertTrue((ROOT / 'migrations' / '19.0.2.33.0' / 'post-10_openrole_p2.py').exists())
        field = self.env['pb.hiring.requisition']._fields['pb_stage_preset_id']
        self.assertEqual((field.comodel_name, field.ondelete, field.copy),
                         ('pb.hiring.stage.preset', 'set null', False))
        self.assertNotRegex(field.string, VENDOR)


# =========================================================================
#  OPENROLE P3 — step 5 "Interviews", the plan card, the schedule pre-fill
# =========================================================================
P3_MODEL_LINES = (
    'field_description:pb_hiring.field_pb_hiring_step__pb_panel_employee_ids',
    'field_description:pb_hiring.field_pb_hiring_step__pb_mode',
    'field_description:pb_hiring.field_pb_hiring_step__pb_minutes',
    'field_description:pb_hiring.field_pb_hiring_stage_preset__round_ids',
    'model:ir.model,name:pb_hiring.model_pb_hiring_stage_preset_round',
    'selection__pb_hiring_step__pb_mode__in_person',
    'selection__pb_hiring_step__pb_mode__video',
    'selection__pb_hiring_step__pb_mode__phone',
    'selection__pb_hiring_interview__mode__video',
)


@tagged('post_install', '-at_install', 'openrole_p3')
class TestRoleStudioStaticP3(TransactionCase):

    def _catalogue(self, lang):
        import polib
        entries = {}
        for entry in polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang))):
            entries.setdefault(entry.msgid, []).append(entry)
        return entries

    def test_p3_s1_new_strings_reach_both_catalogues(self):
        words = _read('static', 'src', 'js', 'role_studio_words.js')
        for msg in ("Interviews", "Who interviews, and how?",
                    "Set each round once. It fills in the booking for you.",
                    "Nobody yet — choose when you book", "The interview plan",
                    "About %s of interviews for each candidate", "Save it to the template"):
            self.assertIn('_t("%s"' % msg, words)
        p5 = _xml_texts(_read('static', 'src', 'xml', 'hiring_p5.xml'))
        self.assertIn('Interviewers', p5)
        for lang in ('vi_VN', 'id_ID'):
            entries = self._catalogue(lang)
            for msg in ('Interviewers', 'Closing…', 'In person', 'On a video call', 'On the phone',
                        'Length (minutes)', 'Interview plan of a stage template'):
                with self.subTest(lang=lang, msg=msg):
                    found = entries.get(msg)
                    self.assertTrue(found and any(e.msgstr for e in found), 'no %s entry' % lang)
                    self.assertFalse(any(VENDOR.search(e.msgstr) for e in found))
            lines = '\n'.join(path for found in entries.values() for e in found
                              for path, _line in e.occurrences)
            for model_line in P3_MODEL_LINES:
                with self.subTest(lang=lang, line=model_line):
                    self.assertIn(model_line, lines)
            # the web needs the javascript flag on a string the screen draws (OR5)
            other = entries['Other']
            self.assertIn('odoo-javascript', '\n'.join(e.comment or '' for e in other))

    def test_p3_s2_step_five_and_the_sheet_are_wired(self):
        words = _read('static', 'src', 'js', 'role_studio_words.js')
        self.assertIn('key: "interviews", group: "optional"', words)
        self.assertLess(words.index('key: "stages"'), words.index('key: "interviews"'))
        self.assertLess(words.index('key: "interviews"'), words.index('key: "check"'))
        xml = _read('static', 'src', 'xml', XML)
        self.assertIn('<StepInterviews t-elif="studio.current.key === \'interviews\'"', xml)
        self.assertIn('pb_hiring.RoleStudioStepInterviews', xml)
        self.assertIn('t-elif="onInterviews"', xml)
        self.assertNotRegex(xml, r't-on-[a-z]+="\([^)]*\)\s*=>\s*\{')
        self.assertNotRegex(xml, r't-as="(lt|gt|and|or)"')
        board = _read('static', 'src', 'xml', 'hiring_board.xml')
        self.assertIn('t-on-change="onScheduleStep"', board)
        self.assertIn("touchSchedule('duration_minutes')", board)
        self.assertIn("touchSchedule('mode')", board)
        p5 = _read('static', 'src', 'js', 'hiring_p5.js')
        self.assertIn('applyRoundDefaults(form, d)', p5)
        self.assertIn('onScheduleStep(ev)', p5)
        self.assertIn('rd.panel', _read('static', 'src', 'xml', 'hiring_p5.xml'))
        scss = re.sub(r'//[^\n]*', '', _read('static', 'src', 'scss', SCSS))
        self.assertIn('.pbor-iv', scss)
        for sel in re.findall(r'([^{};]+)\{', scss):
            self.assertNotIn('.pbgs-', sel)

    def test_p3_s3_icons_exist_and_no_vendor_word(self):
        icons = (Path(get_module_path('pb_import_kit')) / 'static/src/js/import_icons.js').read_text()
        known = set(re.findall(r'^    (\w+):', icons, re.M))
        steps = _read('static', 'src', 'js', 'role_studio_steps.js')
        mode_icons = re.search(r'MODE_ICONS = \{([^}]*)\}', steps).group(1)
        used = set(re.findall(r'"(\w+)"', mode_icons)) | {'circle'}
        self.assertEqual(len(used), 4)
        self.assertFalse(sorted(used - known), 'unknown icon names draw a tick')
        for msg in _xml_texts(_read('static', 'src', 'xml', 'hiring_p5.xml')):
            self.assertNotRegex(msg, VENDOR, msg)

    def test_p3_s4_version_model_access_and_fields(self):
        manifest = ast.literal_eval(_read('__manifest__.py'))
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 2, 34, 0))
        csv = _read('security', 'ir.model.access.csv')
        rows = [ln.split(',') for ln in csv.splitlines()
                if ',model_pb_hiring_stage_preset_round,' in ln]
        perms = {r[3]: ''.join(r[4:8]) for r in rows}
        self.assertEqual(perms, {'pb_hiring.group_hiring_user': '1000',
                                 'pb_hiring.group_hiring_manager': '1111',
                                 'base.group_system': '1111'})
        self.assertTrue(self.env.ref('pb_hiring.rule_stage_preset_round_company'))
        Step = self.env['pb.hiring.step']
        panel = Step._fields['pb_panel_employee_ids']
        self.assertEqual((panel.comodel_name, panel.relation, panel.copy),
                         ('hr.employee', 'pb_hiring_step_panel_rel', False))
        self.assertEqual(dict(Step._fields['pb_mode'].selection),
                         dict(self.env['pb.hiring.interview']._fields['mode'].selection))
        self.assertFalse(Step._fields['pb_mode'].required)
        self.assertEqual(Step._fields['pb_minutes'].default(Step), 0)
        Round = self.env['pb.hiring.stage.preset.round']
        self.assertEqual(Round._fields['preset_id'].ondelete, 'cascade')
        self.assertEqual(Round._fields['scorecard_id'].ondelete, 'set null')
        for name in ('pb_panel_employee_ids', 'pb_mode', 'pb_minutes'):
            self.assertNotRegex(Step._fields[name].string, VENDOR)


# =========================================================================
#  OPENROLE P4 — step 6 "Advert", step 7 "Application form", the dialog form
# =========================================================================
P4_VIEW = 'views/role_studio_advert_views.xml'
P4_VIEW_LINE = 'model_terms:ir.ui.view,arch_db:pb_hiring.view_pb_hiring_jd_studio_body'


@tagged('post_install', '-at_install', 'openrole_p4')
class TestRoleStudioStaticP4(TransactionCase):

    def _catalogue(self, lang):
        import polib
        entries = {}
        for entry in polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang))):
            entries.setdefault(entry.msgid, []).append(entry)
        return entries

    def test_p4_s1_new_strings_and_the_view_reach_both_catalogues(self):
        words = _read('static', 'src', 'js', 'role_studio_words.js')
        for msg in ("Advert", "What will candidates read?",
                    "Start from a template. Change the words to fit this role.",
                    "Application form", "What do candidates fill in?",
                    "Pick a form, then take out what this role does not need.",
                    "Edit the text", "Always asked", "See it as a candidate",
                    "It becomes the advert in use when you open the role."):
            self.assertIn('_t("%s"' % msg, words)
        view = etree.fromstring(_read(*P4_VIEW.split('/')).encode('utf-8'))
        form = view.xpath('//form')[0]
        view_strings = {form.get('string')} | {b.get('string') for b in form.iter('button')} \
            | {f.get('placeholder') for f in form.iter('field') if f.get('placeholder')}
        self.assertEqual(len(view_strings), 4)
        for lang in ('vi_VN', 'id_ID'):
            entries = self._catalogue(lang)
            for msg in view_strings:
                with self.subTest(lang=lang, msg=msg):
                    found = entries.get(msg)
                    self.assertTrue(found and any(e.msgstr for e in found), 'no %s entry' % lang)
                    self.assertFalse(any(VENDOR.search(e.msgstr) for e in found))
                    self.assertIn(P4_VIEW_LINE, [path for e in found for path, _l in e.occurrences])
            # the dialog's title is also the action's name, worded on the server
            found = entries['Edit the advert']
            self.assertIn('odoo-python', '\n'.join(e.comment or '' for e in found))

    def test_p4_s2_steps_six_and_seven_are_wired(self):
        words = _read('static', 'src', 'js', 'role_studio_words.js')
        for key in ('advert', 'form'):
            self.assertIn('key: "%s", group: "optional"' % key, words)
        self.assertLess(words.index('key: "interviews"'), words.index('key: "advert"'))
        self.assertLess(words.index('key: "advert"'), words.index('key: "form"'))
        self.assertLess(words.index('key: "form"'), words.index('key: "check"'))
        xml = _read('static', 'src', 'xml', XML)
        self.assertIn('<StepAdvert t-elif="studio.current.key === \'advert\'"', xml)
        self.assertIn('<StepForm t-elif="studio.current.key === \'form\'"', xml)
        self.assertIn('t-elif="onAdvert"', xml)
        self.assertIn('t-elif="onForm"', xml)
        # the candidate preview is a real link in a new tab
        self.assertIn('t-att-href="mine.preview_url" target="_blank" rel="noopener"', xml)
        self.assertNotRegex(xml, r't-on-[a-z]+="\([^)]*\)\s*=>\s*\{')
        self.assertNotRegex(xml, r't-as="(lt|gt|and|or)"')
        # the advert's body: ONE markup per new body (LP12), never a new one per draw
        root = _read('static', 'src', 'js', 'role_studio.js')
        self.assertIn('advertMarkup(body)', root)
        self.assertEqual(root.count('markup('), 2, 'the cache and its empty start only')
        self.assertNotIn('markup(', _read('static', 'src', 'js', 'role_studio_steps.js'))
        # no rich-text editor inside the studio (handover §2)
        for name in JS:
            self.assertNotIn('html_field', _read('static', 'src', 'js', name))
            self.assertNotIn('Wysiwyg', _read('static', 'src', 'js', name))
        scss = re.sub(r'//[^\n]*', '', _read('static', 'src', 'scss', SCSS))
        self.assertIn('.pbor-page', scss)
        for sel in re.findall(r'([^{};]+)\{', scss):
            self.assertNotIn('.pbgs-', sel)

    def test_p4_s3_the_view_is_slim_and_white_labelled(self):
        src = _read(*P4_VIEW.split('/'))
        self.assertNotIn('Odoo', re.sub(r'<!--.*?-->', '', src, flags=re.S))
        tree = etree.fromstring(src.encode('utf-8'))
        form = tree.xpath('//form')[0]
        self.assertEqual([f.get('name') for f in form.iter('field')], ['body'])
        self.assertFalse(tree.xpath('//chatter | //header | //notebook'))
        view = self.env.ref('pb_hiring.view_pb_hiring_jd_studio_body')
        self.assertEqual((view.model, view.mode), ('pb.hiring.jd', 'primary'))
        self.assertFalse(view.inherit_id)
        default = self.env['pb.hiring.jd'].get_views([(False, 'form')])['views']['form']['id']
        self.assertNotEqual(default, view.id, 'never the default advert form')

    def test_p4_s4_version_manifest_and_gates(self):
        manifest = ast.literal_eval(_read('__manifest__.py'))
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 2, 35, 0))
        self.assertIn(P4_VIEW, manifest['data'])
        self.assertGreater(manifest['data'].index(P4_VIEW),
                           manifest['data'].index('views/hiring_views.xml'))
        gates = _read('tests', 'test_hiring.py')
        self.assertIn("('views', 'role_studio_advert_views.xml')", gates)


# =========================================================================
#  OPENROLE P5 — step 8 "Where it goes", "After the offer", the done card
# =========================================================================
#: Words a person setting up a role should never read on step 8 or the card
#: (handover §2 / §6 static): engineer words, user-visible strings only.
ENGINEER = re.compile(r'(?i)\b(connection|connections|api|feed|feeds|token|environment|'
                      r'connector|connectors|catalogue)\b')


def _between(src, start, end):
    at = src.index(start)
    return src[at:src.index(end, at)]


@tagged('post_install', '-at_install', 'openrole_p5')
class TestRoleStudioStaticP5(TransactionCase):

    def _catalogue(self, lang):
        import polib
        entries = {}
        for entry in polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang))):
            entries.setdefault(entry.msgid, []).append(entry)
        return entries

    def _p5_strings(self):
        """The user-visible strings this phase added: the P5 words, the two
        new templates, and the server's step-8 / after-the-offer section."""
        words = _read('static', 'src', 'js', 'role_studio_words.js')
        js = _js_strings(_between(words, '// OPENROLE P5 — step 8', '\n}\n')) | \
            _js_strings(_between(words, '/** OPENROLE P5 — sentences', '/** OPENROLE P4 — sentences')) | \
            _js_strings(_between(words, 'key: "places"', '{key: "check"'))
        xml = _read('static', 'src', 'xml', XML)
        tpl = _xml_texts('<t>%s</t>' % _between(
            xml, '<!-- ============ step 8: where it goes', '<!-- ============ the last step'))
        py_src = _read(PY)
        first = py_src[:py_src.index('#  Step 8 — where it goes (OPENROLE P5)')].count('\n')
        last = first + _between(py_src, '#  Step 8 — where it goes (OPENROLE P5)',
                                '#  Check and open').count('\n')
        py = {node.args[0].value for node in ast.walk(ast.parse(py_src))
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id == '_' and node.args and isinstance(node.args[0], ast.Constant)
              and isinstance(node.args[0].value, str) and first <= node.lineno <= last}
        return js, tpl, py

    def test_p5_s1_strings_reach_both_catalogues_with_the_right_flags(self):
        js, tpl, py = self._p5_strings()
        self.assertGreater(len(js), 40)
        self.assertGreater(len(py), 20)
        wanted = {m: 'odoo-javascript' for m in js | tpl}
        wanted.update({m: 'odoo-python' for m in py})
        fields = {'Places planned': 'pb_plan_channel_ids', 'Places chosen': 'pb_plan_set'}
        for lang in ('vi_VN', 'id_ID'):
            entries = self._catalogue(lang)
            for msg, flag in wanted.items():
                with self.subTest(lang=lang, msg=msg):
                    found = entries.get(msg)
                    self.assertTrue(found and any(e.msgstr for e in found), 'no %s entry' % lang)
                    self.assertIn(flag, '\n'.join(e.comment or '' for e in found))
                    self.assertFalse(any(VENDOR.search(e.msgstr) for e in found))
            for msg, name in fields.items():
                found = entries.get(msg)
                self.assertTrue(found and found[0].msgstr, (lang, msg))
                line = 'model:ir.model.fields,field_description:pb_hiring.field_pb_hiring_requisition__%s' % name
                self.assertIn(line, [path for e in found for path, _l in e.occurrences])
            # the place names the step shows are read in the person's language too
            for msg in ('Careers page', 'Employee referrals', 'Agencies', 'Job board',
                        'Social network'):
                found = entries.get(msg)
                self.assertTrue(found and found[0].msgstr, (lang, msg))
                self.assertIn('odoo-python', '\n'.join(e.comment or '' for e in found))

    def test_p5_s2_no_engineer_word_and_no_vendor_word(self):
        js, tpl, py = self._p5_strings()
        for msg in js | tpl | py:
            self.assertNotRegex(msg, ENGINEER, msg)
            self.assertNotRegex(msg, VENDOR, msg)
        for lang in ('vi_VN', 'id_ID'):
            entries = self._catalogue(lang)
            for msg in js | tpl | py:
                for entry in entries.get(msg, []):
                    self.assertNotRegex(entry.msgstr, VENDOR, (lang, msg))

    def test_p5_s3_nine_steps_wired_in_order(self):
        from odoo.addons.pb_hiring.models.role_studio import STEPS
        words = _read('static', 'src', 'js', 'role_studio_words.js')
        # OPENROLE P6b: only the nine steps of `roleSteps()` (request mode has its own four)
        nine = words[words.index('export function roleSteps()'):]
        nine = nine[:nine.index('\n}\n')]
        keys = re.findall(r'\{key: "(\w+)", group:', nine)
        self.assertEqual(keys, list(STEPS))
        self.assertIn('key: "places", group: "optional"', words)
        xml = _read('static', 'src', 'xml', XML)
        self.assertIn('<StepPlaces t-elif="studio.current.key === \'places\'"', xml)
        self.assertIn('t-elif="onPlaces"', xml)
        self.assertIn('<AfterOffer t-if="r.id" api="api"/>', xml)
        self.assertIn('t-esc="openLabel"', xml)
        self.assertNotRegex(xml, r't-on-[a-z]+="\([^)]*\)\s*=>\s*\{')
        self.assertNotRegex(xml, r't-as="(lt|gt|and|or)"')
        # the folded card is a real <details>, closed by default
        self.assertIn('<details t-if="notReady.length" class="pbgs-card pbor-more pbor-notready">', xml)
        # the done card's door opens the role on its publishing panel
        root = _read('static', 'src', 'js', 'role_studio.js')
        self.assertIn('pb_publish: true', root)
        self.assertIn('ctx.pb_publish', _read('static', 'src', 'js', 'hiring_hub.js'))
        self.assertIn('this.p7OpenSheet()', _read('static', 'src', 'js', 'hiring_board.js'))

    def test_p5_s4_style_icons_version(self):
        scss = re.sub(r'//[^\n]*', '', _read('static', 'src', 'scss', SCSS))
        self.assertIn('.pbor-place', scss)
        for sel in re.findall(r'([^{};]+)\{', scss):
            self.assertNotIn('.pbgs-', sel)
        icons = (Path(get_module_path('pb_import_kit')) / 'static/src/js/import_icons.js').read_text()
        known = set(re.findall(r'^    (\w+):', icons, re.M))
        from odoo.addons.pb_hiring.models.channels_p7 import ICONS
        self.assertFalse(set(ICONS.values()) - known)
        steps = _read('static', 'src', 'js', 'role_studio_steps.js')
        used = set(re.findall(r'row\("\w+", "(\w+)"', steps))
        self.assertEqual(len(used), 5)
        self.assertFalse(used - known)
        manifest = ast.literal_eval(_read('__manifest__.py'))
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 2, 36, 0))
