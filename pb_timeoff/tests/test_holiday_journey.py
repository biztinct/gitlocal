from odoo import fields
from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import UserError, AccessError


@tagged('post_install', '-at_install', 'pb_journey')
class TestHolidayJourney(TransactionCase):
    def setUp(self):
        super().setUp()
        self.facade = self.env['pb.holidays']
        self.company = self.env.company
        if not self.company.resource_calendar_id:
            self.company.resource_calendar_id = self.env['resource.calendar'].create({'name':'QA weekdays', 'company_id':self.company.id})

    def test_review_gate_publish_and_idempotency(self):
        draft = self.facade.prepare_import(self.company.id, 2090, 'QA reference',
            'QA collective | 2090-06-01 | | collective')
        with self.assertRaises(UserError):
            self.facade.publish_import(draft['id'])
        self.facade.resolve_import(draft['id'], {'0':'include'})
        self.assertEqual(self.facade.publish_import(draft['id'])['added'], 1)
        with self.assertRaises(UserError):
            self.facade.publish_import(draft['id'])
        batch = self.env['pb.holiday.batch'].browse(draft['id'])
        self.assertEqual(batch.state, 'published')
        leave = self.env['resource.calendar.leaves'].search([('pb_holiday_batch_id','=',batch.id)])
        # TIMEOFF2 P4: one row per working-hours calendar of the version's
        # country (the company's), each with the kind and the version
        self.assertTrue(leave)
        self.assertEqual(set(leave.mapped('pb_holiday_kind')), {'collective'})
        self.assertEqual(set(leave.mapped('pb_country_id')), {self.company.country_id} if self.company.country_id
                         else set(leave.mapped('pb_country_id')))

    def test_duplicates_and_invalid_year(self):
        draft = self.facade.prepare_import(self.company.id, 2090, 'QA duplicate',
            'QA one | 2090-07-01\nQA two | 2090-07-01')
        self.assertEqual(draft['rows'][1]['decision'], 'review')
        with self.assertRaises(UserError):
            self.facade.prepare_import(self.company.id, 2090, 'QA', 'QA wrong year | 2089-01-01')

    def test_other_company_denied(self):
        other = self.env['res.company'].create({'name':'QA other calendar'})
        with self.assertRaises(AccessError):
            self.facade.with_context(allowed_company_ids=[self.company.id]).prepare_import(other.id, 2090, 'QA', 'QA | 2090-01-01')

    def test_standard_dates_and_new_calendar(self):
        for year in (2026, 2027):
            data = self.facade.import_workspace(year)
            for code in ('VN', 'IN', 'SG', 'ID'):
                self.assertTrue(data['standards'][code])
                self.assertTrue(all(day.startswith(str(year)) for day in data['standards'][code]))
        self.facade.create_country_calendar(self.company.id, 'SG', 'QA Singapore', 'Asia/Singapore')
        self.assertIn('SG', [c.code for c in self.facade._company_countries(self.company)])
        self.facade.add(self.company.id, 'QA first holiday', '2027-05-03', country='SG')
        result = self.env['pb.timeoff'].get_holiday_calendar(
            scope={'country': 'SG', 'include_calendars': True}, year=2027)
        self.assertIn('SG', [c['code'] for c in result['compare']['columns']])
        self.assertTrue(any('SG' in r['cells'] for r in result['compare']['rows']))
        with self.assertRaises(UserError):
            self.facade.create_country_calendar(self.company.id, 'SG', 'QA Singapore', 'Asia/Singapore')
