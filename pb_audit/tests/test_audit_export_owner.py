# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PAYAIPRIVACY — an Audit console export belongs to the person who made it.

The export is a temporary record with the file on it. The platform does not
limit a temporary record to its creator, so every payroll manager could read
the file another manager had just exported.
"""
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'payaiprivacy')
class TestAuditExportOwner(TransactionCase):

    def test_an_export_is_read_by_the_person_who_made_it(self):
        Users = self.env['res.users'].with_context(no_reset_password=True)
        groups = [self.env.ref('base.group_user').id,
                  self.env.ref('om_hr_payroll.group_hr_payroll_manager').id]
        one, two = (Users.create({
            'name': 'Audit export %s' % n, 'login': 'audit.export.%s@test.invalid' % n,
            'group_ids': [(6, 0, groups)]}) for n in ('one', 'two'))
        mine = self.env['pb.audit.export'].with_user(one).create({})
        mine.sudo().write({'export_file': 'UEsDBA==', 'export_filename': 'audit.xlsx'})
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(mine.export_filename, 'audit.xlsx')
        Other = self.env['pb.audit.export'].with_user(two)
        self.assertFalse(Other.search([('id', '=', mine.id)]))
        for call in (lambda: Other.browse(mine.id).read(['export_file']),
                     lambda: Other.browse(mine.id).write({'export_filename': 'x'}),
                     lambda: Other.browse(mine.id).unlink()):
            with self.assertRaises(AccessError):
                with self.env.cr.savepoint():
                    call()
        with self.assertRaises(AccessError):
            self.env['ir.binary'].with_user(two)._find_record(
                res_model='pb.audit.export', res_id=mine.id)
