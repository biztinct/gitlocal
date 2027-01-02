# -*- coding: utf-8 -*-
"""SETTINGSFLOW P5 — Learn catch-up for the guided Settings page.

T3  the practice copy of Settings (`hub_settings`, `hub_settings_first`) draws
    both modes, names no retired card, and every door it draws opens a replica
    that exists.
T4  every place a lesson, answer, walkthrough or screen guide writes as
    "Settings › <step> [› <card>]" (or "<Menu> › Settings › <step>") names a
    step that is on today's Settings pages.
"""
import os
import re

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged

from .common import load_content, walk_pairs

# ---------------------------------------------------------------- T4's list
# The steps of the MAIN Settings page and what each one opens, as the page
# draws them today (SETTINGSFLOW P1–P4). Source: pb_settings
# static/src/js/settings_hub.js CATEGORIES + the categories other modules
# register into `pb_settings_category` (a step keeps its category's label,
# ledger SF-R7); the values are the Open buttons / tabs on that step that the
# content names. Keep this in step with the page: a step added there is added
# here in the same change.
MAIN_STEPS = {
    'Your company': (),
    'Companies & Tenants': (),
    'AI providers': (),
    'Group': (),
    'Access & delegation': ('Hand my access over', 'Roles', 'People', 'Screens', 'Hand-overs'),
    'Navigation': (),
    'Vendors': (),
    'Formula Engine': ('Formula Studio',),
    'Attendance approvals': (),
    'Pay run review': (),
    'Approvals': ('Approval Matrix',),
    'Workflow Studio': (),
    'Integrations': ('Mapping',),
    'Zoho single sign-on': (),
    'Guided setup': ('New configuration',),
    'Outgoing email': (),
    'Branding': (),
    'Form builder': (),
    'PayAI can act': (),
    'Demo data': (),
    'About Payobook': (),
}
# Each menu's own Settings page (pb_settings static/src/js/settings_homes.js,
# MENU_HOMES — ledger SF-R2), by the menu's rail name.
MENU_STEPS = {
    'Payroll': ('Bank layouts', 'Insurance & Tax'),
    'People': ('Documents', 'Journeys', 'Journey checklists', 'Job structure', 'Pay scales', 'Pay bands'),
    'Hiring': ('Hiring set-up',),
    # LEAVESETUP P2/P3: the leave step's category is "Leave set-up" (the
    # Kinds of leave table moved into it).
    'Workforce': ('Set up Workforce', 'Workforce setup', 'Leave set-up', 'Attendance connectors',
                  'Employee self-service'),
    'Home': ('Announcements', 'Ask HR'),
    'Talent': ('Review forms', 'Survey question library', 'Goal years'),
    'Learning': ('Country packs',),
    'Calendar': ('Calendar providers',),
}

_TAG = re.compile(r'<[^>]+>')
_PLACE = re.compile(r'(?:([A-Z][A-Za-z]+) › )?Settings › ')


def _starts(text, names):
    """The longest name `text` starts with, or None."""
    hits = [n for n in names if text.startswith(n)]
    return max(hits, key=len) if hits else None


def settings_place_errors(texts):
    """`[(where, english)]` → the place strings that name no real step."""
    errors = []
    for where, text in texts:
        text = _TAG.sub('', text or '')
        for m in _PLACE.finditer(text):
            menu, rest = m.group(1), text[m.end():]
            if menu and menu in MENU_STEPS:
                if not _starts(rest, MENU_STEPS[menu]):
                    errors.append('%s: "%s › Settings › %s" is not a step of %s › Settings'
                                  % (where, menu, rest[:40], menu))
                continue
            step = _starts(rest, MAIN_STEPS)
            if not step:
                errors.append('%s: "Settings › %s" names no step of the main Settings'
                              % (where, rest[:40]))
                continue
            after = rest[len(step):]
            if after.startswith(' › ') and not _starts(after[3:], MAIN_STEPS[step]):
                errors.append('%s: "Settings › %s › %s" — %s opens no such thing'
                              % (where, step, after[3:40], step))
    return errors


def _read(rel):
    module, _sep, rest = rel.partition('/')
    with open(os.path.join(get_module_path(module), rest), encoding='utf-8') as fh:
        return fh.read()


def _region(src, name):
    """One replica builder's body, from `    name() {` to the next builder."""
    m = re.search(r'^    %s\(\) \{\n(.*?)^    \},\n' % re.escape(name), src, re.M | re.S)
    return m.group(1) if m else ''


@tagged('post_install', '-at_install')
class TestSettingsflowP5(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.screens = _read('pb_learn/static/src/engine/screens.js')
        cls.fixture = _read('pb_learn/static/src/engine/fixture.js')

    # ------------------------------------------------------------------ T3
    def _menu_settings(self):
        at = self.fixture.index('key: "settings", icon: "settings"')
        return self.fixture[at:self.fixture.index('\n];', at)]

    def test_t3_the_practice_copy_draws_both_modes(self):
        later = _region(self.screens, 'hub_settings')
        first = _region(self.screens, 'hub_settings_first')
        self.assertTrue(later and first, 'both Settings replicas are builders in SCREENS')
        for body in (later, first):
            self.assertIn('data-coach="rep-settings"', body)
            self.assertIn('setTop(', body, 'the First time / Later on switch')
        self.assertIn('At a glance', later)
        self.assertIn('menus with their own Settings', later)
        for words in ('Needed first', 'Ready with defaults', 'Show {n} more', 'Check and go live',
                      'This is right', 'Go live', 'Still needed:'):
            self.assertIn(words, first, words)
        top = self.screens[self.screens.index('function setTop('):]
        top = top[:top.index('\n}\n')]
        for words in ('First time', 'Later on'):
            self.assertIn(words, top)
        # the switch moves between the two views
        self.assertIn('data-nav="hub_settings_first"', self.screens)
        self.assertIn('data-nav="hub_settings"', self.screens)
        self.assertIn('hub_settings_first: {\n    owner: "hub_settings"', self.fixture)

    def test_t3b_no_retired_card_on_the_main_settings(self):
        menu = self._menu_settings()
        code = re.sub(r'/\*.*?\*/', '', menu, flags=re.S)
        for retired in ('Salary Structures', 'Statutory', '"structures"', '"statutory"',
                        'Payroll defaults', '"hr"'):
            self.assertNotIn(retired, code, retired)
        for name in ('hub_settings', 'hub_settings_first'):
            body = _region(self.screens, name)
            self.assertNotIn('Salary Structures', body)
            self.assertNotIn('Statutory', body)
        # Insurance & Tax is reached from Payroll › Settings instead.
        self.assertRegex(self.fixture, r'key: "workspace_settings", label: B\("Settings", "Cài đặt"\), '
                                       r'screen: "statutory",\s*step: B\("Insurance & Tax"')

    def test_t3c_every_door_opens_a_replica_that_exists(self):
        builders = set(re.findall(r'^    (\w+)\(\) \{$', self.screens, re.M))
        targets = set(re.findall(r'screen: "(\w+)"', self._menu_settings()))
        at = self.fixture.index('  settings: {\n    warn:')
        targets |= set(re.findall(r'screen: "(\w+)"', self.fixture[at:self.fixture.index('\n  },\n', at)]))
        targets |= set(re.findall(r'data-nav="(\w+)"', self.screens))
        self.assertTrue(targets)
        self.assertFalse(targets - builders, 'doors to replicas that do not exist: %s'
                         % sorted(targets - builders))

    # ------------------------------------------------------------------ T4
    def test_t4_every_settings_place_names_a_real_step(self):
        texts = [(path, pair.get('en')) for path, pair in walk_pairs(load_content())]
        self.assertTrue(any('Settings › ' in (t or '') for _w, t in texts), 'nothing to check')
        errors = settings_place_errors(texts)
        self.assertFalse(errors, '\n'.join(errors))

    def test_t4b_the_check_fails_on_a_moved_place(self):
        bad = settings_place_errors([
            ('x', 'Open Settings › Insurance & Tax.'),
            ('y', 'In Settings › Approvals › <b>Salary Structures</b>.'),
            ('z', 'Hiring › Settings › Documents.'),
        ])
        self.assertEqual(len(bad), 3, bad)
        self.assertFalse(settings_place_errors([
            ('ok', 'Payroll › Settings › Insurance & Tax, then Settings › Integrations › <b>Mapping</b>.')]))
