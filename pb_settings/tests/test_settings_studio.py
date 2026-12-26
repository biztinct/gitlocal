# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P2 — the guided Settings pages.

T2/T3/T6 call `pb.settings.step_facts` the way the page does (as a real user,
never as the superuser: SF-R8 says the facts are read under the reader's own
rights). T4/T5 read the words and the page's code back out of the files,
because a missing word or a wrong icon is invisible at runtime (it falls back).
"""
import json
import os
import re

from unittest.mock import patch

from odoo.modules.module import get_module_path
from odoo.tools import config
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.pb_settings.models import step_facts as facts_module
from .test_settings import _code, _homes, _icons, _js, _pb_js, _retired

_STUDIO = 'static/src/js/settings_studio.js'


def _src(rel):
    return _pb_js('pb_settings', rel)


def _block_after(src, start):
    """The `{...}` that follows `start` (brace matched, strings skipped)."""
    at = src.index(start) + len(start)
    while src[at] != '{':
        at += 1
    depth, i, quote = 0, at, None
    while i < len(src):
        ch = src[i]
        if quote:
            if ch == '\\':
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in '"\'`':
            quote = ch
        elif ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return src[at:i + 1]
        i += 1
    raise AssertionError('unbalanced braces after %r' % start)


def _words():
    """{ref: [q, lead, *chips]} from stepWords(), and the SAME_AS aliases."""
    src = _code(_src(_STUDIO))
    body = _block_after(src, 'cache = ')
    keys = list(re.finditer(r'^\s{8}(?:"([^"]+)"|(\w+)):\s*W\(', body, re.M))
    words = {}
    for n, m in enumerate(keys):
        end = keys[n + 1].start() if n + 1 < len(keys) else len(body)
        words[m[1] or m[2]] = re.findall(r'_t\("((?:\\.|[^"\\])*)"\)', body[m.end():end])
    same = dict(re.findall(r'^\s{4}(\w+):\s*"([\w/.]+)",', _block_after(src, 'export const SAME_AS = '), re.M))
    return words, same


def _category_cards():
    """{category key: {card ids}} from every file that registers a category."""
    out = {}
    hub = _js()
    body = hub.split('export const CATEGORIES = [', 1)[1].split('\n];', 1)[0]
    for chunk in re.split(r'\n    \{', body)[1:]:
        key = re.search(r'key:\s*"(\w+)"', chunk)
        if key:
            out.setdefault(key[1], set()).update(re.findall(r'\{\s*id:\s*"(\w+)"', chunk))
    native = _src('static/src/js/native_settings.js')
    sections = native.split('const sections = {', 1)[1].split('\n};', 1)[0]
    for key in re.findall(r'^\s{4}(\w+): \{', sections, re.M):
        out.setdefault(key, set()).add(key)
    root = os.path.dirname(get_module_path('pb_settings'))
    reg = re.compile(r"""(?:SETTINGS_CATEGORIES\)|["']pb_settings_category["']\)|\bcategories)\.add\(\s*["'](\w+)["']\s*,""")
    for module in sorted(os.listdir(root)):
        static = os.path.join(root, module, 'static', 'src')
        if not os.path.isdir(static):
            continue
        for dirpath, _dirs, files in os.walk(static):
            for name in files:
                if not name.endswith('.js'):
                    continue
                with open(os.path.join(dirpath, name), encoding='utf-8') as fh:
                    src = _code(fh.read())
                if 'SETTINGS_CATEGORIES' not in src and 'pb_settings_category' not in src:
                    continue
                for m in reg.finditer(src):
                    block = _block_after(src, m.group(0))
                    cards = block.split('cards', 1)[1] if 'cards' in block else ''
                    ids = set(re.findall(r"""\bid:\s*["'](\w+)["']""", cards))
                    if 'purposes.map' in cards:          # AI providers: one card per purpose
                        ids |= set(re.findall(r"""\{\s*id:\s*["'](\w+)["']""", src))
                    out.setdefault(m[1], set()).update(ids)
                # A module adding a card to a category it does not register
                # (My Payobook page into the Form builder category).
                for key, cid in re.findall(
                        r"""\.get\(\s*["'](\w+)["']\)[\s\S]{0,400}?\bid:\s*["'](\w+)["']""", src):
                    out.setdefault(key, set()).add(cid)
    return out


def _shortcut_ids():
    ws = _src('static/src/js/workspace_settings.js')
    return set(re.findall(r'actionCard\("([\w.]+)"', ws))


@tagged('post_install', '-at_install')
class TestStepFacts(TransactionCase):
    """T2, T3, T6 — the one server call of the guided Settings pages."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.basic = new_test_user(cls.env, login='sf_p2_basic', groups='base.group_user')

    def _facts(self, user, refs, hubs=None):
        return self.env['pb.settings'].with_user(user).step_facts(refs, hubs=hubs)

    def test_t2_unknown_refs_and_missing_models_are_absent_and_the_answer_is_plain_json(self):
        answer = self._facts(self.admin, ['no_such_ref', 42, None, 'company'])
        self.assertNotIn('no_such_ref', answer['facts'])
        self.assertIn('company', answer['facts'])
        # A provider whose model is not installed here: absent, no error.
        facts_module._PROVIDERS['sf_p2_missing'] = '_fact_sf_p2_missing'
        type(self.env['pb.settings'])._fact_sf_p2_missing = lambda self: [self._count_row('no.such.model', None, 'X')]
        try:
            answer = self._facts(self.admin, ['sf_p2_missing', 'company'])
        finally:
            facts_module._PROVIDERS.pop('sf_p2_missing', None)
            del type(self.env['pb.settings'])._fact_sf_p2_missing
        self.assertNotIn('sf_p2_missing', answer['facts'])
        self.assertIn('company', answer['facts'])
        # Every value is a display string (or False = "Not set"); the whole answer survives JSON.
        answer = self._facts(self.admin, list(facts_module._PROVIDERS))
        json.dumps(answer)
        for ref, rows in answer['facts'].items():
            self.assertIn(ref, facts_module._PROVIDERS)
            for row in rows:
                self.assertIsInstance(row['label'], str, ref)
                self.assertTrue(row['value'] is False or isinstance(row['value'], str), (ref, row))
                # P3: "off" = neutral, e.g. no sender on this database (P4: or off on purpose)
                self.assertIn(row.get('tone', ''), ('', 'warn', 'off'), ref)
        # Only Outgoing email may warn in P2.
        warned = {ref for ref, rows in answer['facts'].items() if any(r.get('tone') for r in rows)}
        self.assertLessEqual(warned, {'email'})

    def test_t3_outgoing_email_follows_the_readers_rights(self):
        self.assertNotIn('email', self._facts(self.basic, ['email'])['facts'],
                         'a basic internal user must not be told how the company sends email')
        self.env['mail.mail'].create({'subject': 'SF P2 T3', 'body_html': '<p>x</p>',
                                      'email_to': 'nobody@example.invalid', 'state': 'exception'})
        # P4 (SF-R13): failures warn on every site that is not marked quiet (a server
        # is named here so the rows below also carry its name).
        with patch.dict(config.options, {'smtp_server': 'smtp.example.invalid'}):
            rows = self._facts(self.admin, ['email'])['facts']['email']
        warn = [r for r in rows if r.get('tone') == 'warn']
        self.assertEqual(len(warn), 1, rows)
        self.assertIn('failed this week', warn[0]['value'])
        self.assertTrue(rows[0]['value'], 'the server in use is named')

    def test_t3b_no_sudo_in_the_facts(self):
        src = _code(open(os.path.join(get_module_path('pb_settings'), 'models', 'step_facts.py'),
                         encoding='utf-8').read())
        src = re.sub(r'"""[\s\S]*?"""', '', src)
        src = re.sub(r'#[^\n]*', '', src)
        self.assertNotIn('sudo(', src, 'SF-R8: facts are read under the reader\'s own rights')

    def test_t6_hubs_answer_only_for_menus_the_reader_can_open(self):
        hub = 'pb_settings.action_pb_settings_hub'
        group = self.env.ref('base.group_user')        # any ir.model.data that is not an action
        answer = self._facts(self.admin, [], hubs=[hub, 'nope.not_there', 'base.group_user', 7])
        self.assertTrue(answer['hubs'][hub])
        self.assertFalse(answer['hubs']['nope.not_there'])
        self.assertFalse(answer['hubs']['base.group_user'])
        self.assertNotIn(7, answer['hubs'])
        self.assertTrue(group)
        # A menu whose left-menu entry is for administrators only: not a door for a basic user.
        action = self.env['ir.actions.client'].create({'name': 'SF P2 admin menu', 'tag': 'sf_p2_admin_menu'})
        self.env['ir.model.data'].create({'module': 'pb_settings', 'name': 'sf_p2_admin_menu',
                                          'model': 'ir.actions.client', 'res_id': action.id})
        section = self.env['pb.sidebar.section'].create({'name': 'SF P2', 'technical_key': 'sf_p2'})
        self.env['pb.sidebar.item'].create({
            'name': 'SF P2 admin menu', 'section_id': section.id, 'action_xmlid': 'pb_settings.sf_p2_admin_menu',
            'groups_id': [(6, 0, [self.env.ref('base.group_system').id])]})
        xmlid = 'pb_settings.sf_p2_admin_menu'
        self.assertFalse(self._facts(self.basic, [], hubs=[xmlid])['hubs'][xmlid])
        self.assertTrue(self._facts(self.admin, [], hubs=[xmlid])['hubs'][xmlid])


@tagged('post_install', '-at_install')
class TestStepWords(TransactionCase):
    """T4 — the words of every step live in ONE place and say something true."""

    def test_t4_every_ref_has_words_and_every_word_has_a_ref(self):
        words, same = _words()
        self.assertGreater(len(words), 40, 'stepWords() did not parse')
        cards = _category_cards()
        retired = _retired()
        known = {'glance', 'native_apps'}
        # main Settings: every registered category that is not retired
        for key in cards:
            if key in retired:
                continue
            known.add(key)
            self.assertTrue(key in words or key in same, 'main Settings step %r has no words' % key)
        # a menu's Settings: every card of every category a menu owns
        for menu, (_kind, _probe, refs) in _homes().items():
            for ref in refs:
                cat, _sep, card = ref.partition('/')
                for cid in ([card] if card else sorted(cards.get(cat, ()))):
                    if '%s/%s' % (cat, cid) in retired or cat in retired:
                        continue
                    known.add('%s/%s' % (cat, cid))
                    self.assertIn('%s/%s' % (cat, cid), words, '%s › Settings card %s/%s has no words'
                                  % (menu, cat, cid))
        # the shortcut cards and the two lens cards
        for ref in _shortcut_ids() | {'connections', 'report_builder'}:
            known.add(ref)
            self.assertIn(ref, words, 'shortcut %s has no words' % ref)
        dead = set(words) - known
        self.assertFalse(dead, 'words for refs nobody shows: %s' % sorted(dead))
        for key, ref in same.items():
            self.assertIn(ref, words, key)
            self.assertIn(key, cards, key)

    def test_t4b_the_words_are_plain_and_white_label(self):
        words, _same = _words()
        for ref, (q, lead, *chips) in words.items():
            for text in (q, lead, *chips):
                self.assertNotRegex(text, r'(?i)\bodoo\b', ref)
            self.assertTrue(q.endswith('?'), '%s: a question ends with "?"' % ref)
            self.assertLessEqual(len(lead.split()), 12, '%s: one lead line of about 8 words' % ref)
        areas = _block_after(_code(_src(_STUDIO)), 'export function areaWords() {')
        for text in re.findall(r'_t\("((?:\\.|[^"\\])*)"\)', areas):
            self.assertNotRegex(text, r'(?i)\bodoo\b')
        self.assertEqual(len(re.findall(r'^\s{8}(\w+): \{ name:', areas, re.M)), 11)

    def test_t4c_menu_sections_follow_the_owner_order(self):
        ws = _src('static/src/js/workspace_settings.js')
        block = _block_after(ws, 'const workspaceSections = ')
        order = {m: re.findall(r'\[_t\("([^"]+)"\)', line)
                 for m, line in re.findall(r'^\s{4}(\w+): (.*?)(?=^\s{4}\w+: |\Z)', block, re.M | re.S)}
        self.assertEqual(order['home'], ['Announcements', 'Ask HR'])
        self.assertEqual(order['people'], ['Jobs and pay', 'Employee lifecycle'])
        self.assertEqual(order['hiring'], ['Recruitment', 'Assessment and offers'])
        self.assertEqual(order['workforce'], ['Guided setup', 'Leave and devices', 'Self-service', 'Overtime rules'])
        self.assertEqual(order['talent'], ['Performance', 'Employee voice'])
        self.assertEqual(order['learning'], ['Course administration', 'Communications'])
        self.assertEqual(order['compliance'], ['Safeguards', 'Statutory rules'])
        self.assertRegex(block, r'"bank_layouts", "statutory"')
        self.assertRegex(block, r'"doc_studio", "pb_lifecycle.action_journey_template", "journeys"')


@tagged('post_install', '-at_install')
class TestSettingsStudioStatic(TransactionCase):
    """T5 — the new screen's code keeps the product's static rules."""

    FILES = ('static/src/js/settings_studio.js', 'static/src/js/settings_hub.js',
             'static/src/js/workspace_settings.js', 'static/src/xml/settings_studio.xml',
             'static/src/xml/settings_hub.xml', 'static/src/xml/workspace_settings.xml',
             'static/src/scss/settings_studio.scss')

    def test_t5_translations_icons_and_no_emoji(self):
        known = _icons()
        pot = _src('i18n/pb_settings.pot')
        for rel in self.FILES:
            src = _src(rel)
            self.assertNotRegex(src, '[\U0001F000-\U0001FAFF]', rel)
            for name in re.findall(r"""\b(?:icon|ic|gsIcon)\(\s*['"](\w+)""", src):
                self.assertIn(name, known, '%s: icon %s' % (rel, name))
            for name in re.findall(r"""\bicon:\s*["'](\w+)["']""", src):
                self.assertIn(name, known, '%s: icon %s' % (rel, name))
            if rel.endswith('.js'):
                code = _code(src)
                for call in re.finditer(r'\b_t\(\s*(.)', code):
                    self.assertIn(call[1], ('"', "'"), '%s: _t needs a literal' % rel)
        # every visible string of the new screen is in the template catalogue
        studio = _code(_src(_STUDIO))
        for msg in re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', studio):
            self.assertIn('msgid "%s"' % msg, pot, msg)
        for msg in ("Find a setting", "Opens its full screen. Back brings you here.", "Fix it",
                    "Where this shows", "Everything is working", "Ask Payobook"):
            self.assertIn('msgid "%s"' % msg, pot, msg)

    def test_t5b_the_hub_keeps_its_doors(self):
        hub = _code(_js())
        # Open is the card's old door, padlock included (handover §1 non-goal).
        self.assertIn('openStepCard(card) { return this.openCard(card); }', hub)
        self.assertIn('cardLock.bind="cardLock"', _src('static/src/xml/settings_hub.xml'))
        ws = _code(_src('static/src/js/workspace_settings.js'))
        self.assertIn('openCard.bind="open"', _src('static/src/xml/workspace_settings.xml'))
        self.assertIn('pbst.ws.${this.props.workspace}.step', ws)
        self.assertIn('menuSettingsLabel(config.brand.label)', ws)
        # Learn's place contract (SF12): groups are the lenses, switchTo moves the studio.
        place = hub.split('_publishPlace() {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('lenses: this.groups.map(', place)
        self.assertIn('switchTo: (key) => this.setGroup(key)', place)
        manifest = _src('__manifest__.py')
        self.assertIn("'pb_guided_studio'", manifest)
