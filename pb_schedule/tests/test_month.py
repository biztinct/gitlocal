from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestScheduleMonth(TransactionCase):
    def test_month_bounds_and_fortnight_preserved(self):
        facade = self.env['hr.shift.planning.grid']
        month = facade.get_schedule_data('2028-02-14', False, 32)
        self.assertEqual(month['week_start'], '2028-02-01')
        self.assertEqual(month['week_end'], '2028-02-29')
        self.assertEqual(len(month['days']), 29)
        fortnight = facade.get_schedule_data('2028-02-14', False, 14)
        self.assertEqual(fortnight['week_start'], '2028-02-14')
        self.assertEqual(fortnight['week_end'], '2028-02-27')
        self.assertEqual(len(fortnight['days']), 14)
