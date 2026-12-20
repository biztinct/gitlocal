# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 4 fix round 1 (A2) — one name, one number.

The Close lens's "Payroll handoff" figures are NOT the Hours grid's measures:
its overtime adds every approved request (night overtime too), while the
grid's "Overtime approved" leaves night overtime out (it is "Night hours");
its hours count an open clock record by its worked hours and skip days
still to come. So the Close keeps its own names ("Regular hours",
"Overtime", "Bonus hours") and never borrows the grid's, and its lesson uses
the same words as the screen.
"""
from datetime import date, datetime, timedelta

from lxml import etree

from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import file_open

from odoo.addons.pb_mission.learn_manifest import MANIFESTS

GRID_NAMES = {'Normal hours', 'Overtime approved', 'Bonus hours approved'}


@tagged('post_install', '-at_install')
class TestCloseLabels(TransactionCase):

    def _rail_labels(self):
        with file_open('pb_mission/static/src/xml/pb_close_lens.xml', 'rb') as fh:
            root = etree.fromstring(fh.read())
        rail = root.xpath("//aside[contains(@class, 'pbmc-rail')]")[0]
        return [s.text.strip() for s in rail.xpath(".//div[contains(@class, 'pbmc-tot')]/span")]

    def test_rail_uses_the_close_names_not_the_grid_names(self):
        labels = self._rail_labels()
        self.assertEqual(labels[:3], ['Regular hours', 'Overtime', 'Bonus hours'])
        self.assertFalse(GRID_NAMES & set(labels), labels)

    def test_lesson_words_match_the_screen(self):
        labels = self._rail_labels()[:3]
        columns = {}
        for lesson in [MANIFESTS]:
            for item in _walk(lesson):
                if item.get('key') in ('regular', 'overtime', 'bonus') and 'column' in item:
                    columns[item['key']] = item['column']['en']
        self.assertEqual([columns.get(k) for k in ('regular', 'overtime', 'bonus')], labels)

    def test_close_overtime_is_not_the_grid_overtime_approved(self):
        """The reason the names differ, as numbers: an approved night request
        is in the Close's "Overtime" and not in the grid's "Overtime approved"."""
        company = self.env.company
        dept = self.env['hr.department'].create({'name': 'DEMO A2 Close', 'company_id': company.id})
        emp = self.env['hr.employee'].create({'name': 'DEMO A2 Person', 'company_id': company.id,
                                              'department_id': dept.id, 'tz': 'UTC'})
        today = date.today()
        monday = today - timedelta(days=today.weekday() + 14)
        day = monday + timedelta(days=1)
        self.env['hr.attendance'].create({
            'employee_id': emp.id, 'pb_entry_source': 'device',
            'check_in': datetime.combine(day, datetime.min.time()) + timedelta(hours=8),
            'check_out': datetime.combine(day, datetime.min.time()) + timedelta(hours=17)})
        OT = self.env['hr.overtime.request'].sudo()
        for kind, hours in (('weekday', 2.0), ('night', 8.0)):
            req = OT.create({'employee_id': emp.id, 'company_id': company.id, 'date': day,
                             'overtime_type': kind, 'planned_hours': hours, 'actual_hours': hours,
                             'reason': 'DEMO A2'})
            req.write({'state': 'approved', 'approved_hours': hours, 'bonus_hours': 0.0})
        close = self.env['pb.close']._rows_for(dept.id, monday, '')['totals']
        grid = self.env['pb.time.review'].get_period(
            monday.isoformat(), (monday + timedelta(days=6)).isoformat(), {'department': [dept.id]})
        self.assertAlmostEqual(grid['totals']['approved'], 2.0)
        self.assertAlmostEqual(grid['totals']['night'], 8.0)
        self.assertAlmostEqual(close['overtime'], 10.0)
        self.assertNotAlmostEqual(close['overtime'], grid['totals']['approved'])


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, (list, tuple)):
        for v in node:
            yield from _walk(v)
