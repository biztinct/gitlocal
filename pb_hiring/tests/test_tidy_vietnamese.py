# -*- coding: utf-8 -*-
"""SETTINGSFLOW tidy (2026-12-09), items 1 and 4 — T1 and T5.

Item 1: the Settings step titles "Attendance connectors" (Workforce › Settings,
pb_clock) and "Workflow Studio" (main Settings, pb_lifecycle) reach the
browser in Vietnamese. Item 4: every word the Calendar › Connect screen and
the Calendar providers screen draw (both shown inside Settings) does too.

Read the way the server builds the browser catalogue: `PoFileReader` merges
the module's `.pot` when there is one (ledger SF16/SF83), and only rows with
`odoo-javascript` and a code occurrence reach the browser.
"""
import logging
import os
import re

from lxml import etree

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tools.translate import PoFileReader

#: (module, msgid) — step titles and leads named by the tidy handover.
STEP_WORDS = [
    ('pb_clock', 'Attendance connectors'),
    ('pb_clock', 'Guided Windows setup, secure IT invitations and connection health.'),
    ('pb_lifecycle', 'Workflow Studio'),
    ('pb_hiring', 'Calendar providers'),
    ('pb_hiring', 'Calendars'),
]


def _web(module):
    """The module's Vietnamese rows that reach the browser: {msgid: msgstr}."""
    path = os.path.join(get_module_path(module), 'i18n', 'vi_VN.po')
    out = {}
    log = logging.getLogger('odoo.tools.translate')
    log.disabled = True
    try:
        with open(path, 'rb') as fh:
            for row in PoFileReader(fh):
                if row.get('type') == 'code' and row.get('value') and 'odoo-javascript' in row['comments']:
                    out[row['src']] = row['value']
    finally:
        log.disabled = False
    return out


def _screen_words():
    """Every word the two Calendar settings screens draw: template text and
    translatable attributes of CalendarAdmin and of SharedCalendar's
    `connectionsOnly` part, and every `_t` of shared_calendar.js that those
    screens (or their notifications) use."""
    root = get_module_path('pb_hiring')
    tree = etree.parse(os.path.join(root, 'static/src/xml/shared_calendar.xml'))
    parts = tree.xpath('//t[@t-name="pb_hiring.CalendarAdmin"]') + tree.xpath(
        '//t[@t-name="pb_hiring.SharedCalendar"]//t[@t-if="props.connectionsOnly"]')
    words = []
    for part in parts:
        for node in part.iter():
            for text in (node.text, node.tail if node is not part else None):
                if text and text.strip():
                    words.append(text.strip())
            for attr in ('placeholder', 'title', 'aria-label', 'alt', 'label'):
                if node.get(attr):
                    words.append(node.get(attr).strip())
            for attr in ('t-esc', 't-out', 't-att-placeholder', 't-att-aria-label'):
                # a quoted English literal in an expression is never translated
                if node.get(attr) and re.search(r"'[A-Z][a-z]+ [a-z]", node.get(attr)):
                    words.append('UNTRANSLATABLE LITERAL: %s' % node.get(attr))
    with open(os.path.join(root, 'static/src/js/shared_calendar.js'), encoding='utf-8') as fh:
        js = fh.read()
    start = js.index('get providers()')
    end = js.index('async refresh()')
    words += re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', js[start:end])
    start = js.index('class CalendarAdmin')
    end = js.index('class PayrollCalendar')
    words += re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', js[start:end])
    sync = js[js.index('async sync('):js.index('async newEvent(')] if 'async newEvent(' in js[js.index('async sync('):] \
        else js[js.index('async sync('):]
    words += re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', sync.split('\n    }\n')[0])
    return {w.replace('\\"', '"') for w in words if w not in ('G', 'M', '×')}


@tagged('post_install', '-at_install')
class TestTidyVietnamese(TransactionCase):

    def test_t1_step_titles_reach_the_browser_in_vietnamese(self):
        for module, msgid in STEP_WORDS:
            if not get_module_path(module, display_warning=False):
                continue
            said = _web(module).get(msgid)
            self.assertTrue(said, '%s: "%s" has no Vietnamese for the browser' % (module, msgid))
            self.assertNotEqual(said, msgid, '%s: "%s" is still English' % (module, msgid))
            self.assertNotIn('odoo', said.lower())                      # T5

    def test_t1b_workflow_studio_reads_the_same_everywhere(self):
        """The name is translated, so the sentences that name it say the same name."""
        path = os.path.join(get_module_path('pb_lifecycle'), 'i18n', 'vi_VN.po')
        with open(path, encoding='utf-8') as fh:
            text = fh.read()
        strs = re.findall(r'^msgstr "(.*)"$', text, re.M)
        self.assertFalse([s for s in strs if 'Workflow Studio' in s])

    def test_t4_calendar_connections_and_providers_in_vietnamese(self):
        web = _web('pb_hiring')
        words = _screen_words()
        self.assertGreater(len(words), 60)
        literals = sorted(w for w in words if w.startswith('UNTRANSLATABLE'))
        self.assertFalse(literals, literals)
        missing = sorted(w for w in words if not web.get(w))
        self.assertFalse(missing, 'shown in English to a Vietnamese reader: %s' % missing)
        for word in words:                                                # T5
            self.assertNotIn('odoo', web[word].lower(), word)
