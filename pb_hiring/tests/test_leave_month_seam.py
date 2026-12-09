# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P3 — Calendar › Leave calendar shows Time Off's Month view through
a registry category, with no dependency either way (ruling A9).

Static checks: the category literal here is the one Time Off registers, the
lens falls back to the old leave-only calendar when Time Off is absent, and
the lens keeps its label.
"""
import re
from pathlib import Path

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged

ROOT = Path(__file__).resolve().parents[1]


@tagged('post_install', '-at_install')
class TestLeaveMonthSeam(TransactionCase):

    def _js(self):
        return (ROOT / 'static' / 'src' / 'js' / 'shared_calendar.js').read_text()

    def test_the_category_literal_matches_time_off(self):
        mine = self._js()
        m = re.search(r'const LEAVE_MONTH_VIEW = "([^"]+)"', mine)
        self.assertTrue(m, 'the Calendar names the category by its literal')
        timeoff = get_module_path('pb_timeoff')
        if not timeoff:
            self.skipTest('Time Off is not in this addons path')
        theirs = Path(timeoff, 'static', 'src', 'js', 'leave_month.js').read_text()
        self.assertIn('export const LEAVE_MONTH_VIEW = "%s"' % m.group(1), theirs)

    def test_without_time_off_the_lens_is_as_before(self):
        mine = self._js()
        self.assertIn('views.contains("default") ? views.get("default") : null', mine)
        self.assertIn('Component: SharedCalendar, props: { leaveOnly: true } }', mine)
        self.assertIn('label: _t("Leave calendar")', mine)
        self.assertIn('leaveLens(),', mine)
        manifest = (ROOT / '__manifest__.py').read_text()
        self.assertNotIn("'pb_timeoff'", manifest, 'no dependency on Time Off (ruling A9)')
