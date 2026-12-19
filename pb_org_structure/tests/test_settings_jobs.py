# -*- coding: utf-8 -*-
"""SETTINGSFLOW P6 — People › Settings › Job structure, edited row by row (T8).

The Settings page's list calls this facade directly: rename, change the level,
add a job, archive one (never delete), and the "Hiring now" column. Under the
reader's own rights: an HR officer reads, an HR manager changes.
"""
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSettingsJobs(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.co = env.company
        Users = env['res.users'].with_context(no_reset_password=True)

        def user(login, groups):
            return Users.create({'name': login, 'login': login, 'email': login + '@example.com',
                                 'company_id': cls.co.id, 'company_ids': [(6, 0, cls.co.ids)],
                                 'group_ids': [(6, 0, [env.ref(g).id for g in groups])]})
        cls.manager = user('sf_p6_jobs_hrm', ['base.group_user', 'hr.group_hr_manager'])
        cls.officer = user('sf_p6_jobs_hro', ['base.group_user', 'hr.group_hr_user'])
        cls.level = env['pb.job.level'].sudo().create({'name': 'SF P6 Lead', 'company_id': False})
        cls.other_co = env['res.company'].create({'name': 'SF P6 Jobs other'})
        cls.other_level = env['pb.job.level'].sudo().create({'name': 'SF P6 Other', 'company_id': cls.other_co.id})

    def test_t8_rename_level_add_and_archive(self):
        Board = self.env['pb.org.structure'].with_user(self.manager)
        row = Board.add_job({'name': '  SF P6 Warehouse lead  '})
        self.assertEqual(row['name'], 'SF P6 Warehouse lead')
        self.assertEqual(row['company_id'], self.co.id)
        with self.assertRaises(UserError):
            Board.add_job({'name': 'sf p6 warehouse LEAD'})          # the same name twice
        with self.assertRaises(UserError):
            Board.add_job({'name': '   '})
        job = Board.save_job(row['id'], {'name': 'SF P6 Warehouse head'})
        self.assertEqual(job['name'], 'SF P6 Warehouse head')
        job = Board.save_job(row['id'], {'level_id': self.level.id})
        self.assertEqual(job['level_id'], self.level.id)
        with self.assertRaises(UserError):
            Board.save_job(row['id'], {'level_id': self.other_level.id})   # another company's level
        page = Board.get_job_page({}, None, None, 0, 50)
        self.assertIn(row['id'], [r['id'] for r in page['rows']])
        self.assertEqual(Board.hiring_now([row['id']]).get(row['id'], 0), 0)
        levels = Board.job_levels()
        self.assertTrue(levels['can_manage'])
        self.assertIn(self.level.id, [lv['id'] for lv in levels['levels']])
        # archive (never delete), then Undo
        Board.set_job_active(row['id'], False)
        record = self.env['hr.job'].with_context(active_test=False).browse(row['id'])
        self.assertTrue(record.exists())
        self.assertFalse(record.active)
        Board.set_job_active(row['id'], True)
        self.assertTrue(record.active)
        # a job somebody holds is not archived
        self.env['hr.employee'].sudo().create({'name': 'SF P6 holder', 'job_id': record.id, 'company_id': self.co.id})
        record.invalidate_recordset()
        with self.assertRaises(UserError):
            Board.set_job_active(row['id'], False)

    def test_t8b_an_officer_reads_but_does_not_change(self):
        Board = self.env['pb.org.structure'].with_user(self.officer)
        job = self.env['hr.job'].sudo().create({'name': 'SF P6 Read only', 'company_id': self.co.id})
        self.assertFalse(Board.job_levels()['can_manage'])
        self.assertIn(job.id, [r['id'] for r in Board.get_job_page({}, None, None, 0, 50)['rows']])
        for call in (lambda: Board.save_job(job.id, {'name': 'x'}), lambda: Board.add_job({'name': 'x'}),
                     lambda: Board.set_job_active(job.id, False)):
            with self.assertRaises(AccessError):
                call()

    # ------------------------------------------------ fixes from the independent review (2026-12-08)
    def test_t8c_archiving_a_job_leaves_its_candidates_alone(self):
        """Archive, then Undo: the job's candidates are exactly as before (the
        hiring app's own job archive would have archived every one of them)."""
        if 'hr.applicant' not in self.env:
            self.skipTest('Hiring is not installed')
        Board = self.env['pb.org.structure'].with_user(self.manager)
        job = self.env['hr.job'].sudo().create({'name': 'SF fix candidates kept', 'company_id': self.co.id})
        Applicant = self.env['hr.applicant'].sudo()
        live = Applicant.create([{'partner_name': 'SF fix live %s' % i, 'job_id': job.id,
                                  'company_id': self.co.id} for i in range(3)])
        old = Applicant.create({'partner_name': 'SF fix refused', 'job_id': job.id, 'company_id': self.co.id})
        old.active = False
        Board.set_job_active(job.id, False)
        job.invalidate_recordset()
        (live | old).invalidate_recordset()
        self.assertFalse(job.with_context(active_test=False).active)
        self.assertTrue(all(live.with_context(active_test=False).mapped('active')))
        self.assertFalse(old.with_context(active_test=False).active)
        Board.set_job_active(job.id, True)
        (live | old).invalidate_recordset()
        self.assertTrue(job.active)
        self.assertTrue(all(live.mapped('active')))
        self.assertFalse(old.with_context(active_test=False).active)

    def test_t8d_leavers_do_not_hold_a_job(self):
        """The archive check counts what the list's People column shows: active
        employees only. A job held only by leavers is archived."""
        Board = self.env['pb.org.structure'].with_user(self.manager)
        job = self.env['hr.job'].sudo().create({'name': 'SF fix leavers only', 'company_id': self.co.id})
        leavers = self.env['hr.employee'].sudo().create([{'name': 'SF fix leaver %s' % i, 'job_id': job.id,
                                                          'company_id': self.co.id} for i in range(2)])
        leavers.write({'active': False})
        job.invalidate_recordset()
        self.assertEqual(Board._job_row(job, Board._band_of(job))['people'], 0)   # the list's People column
        # the archive is a request of its own: nothing the list worked out is remembered
        self.env.invalidate_all()
        Board.set_job_active(job.id, False)
        self.assertFalse(job.with_context(active_test=False).active)
        Board.set_job_active(job.id, True)
        self.env['hr.employee'].sudo().create({'name': 'SF fix holder', 'job_id': job.id, 'company_id': self.co.id})
        with self.assertRaises(UserError):
            Board.set_job_active(job.id, False)

    def test_t8e_underscore_and_percent_are_plain_letters_in_a_name(self):
        Board = self.env['pb.org.structure'].with_user(self.manager)
        Board.add_job({'name': 'SF fix Sales Lead'})
        Board.add_job({'name': '100 percent SF fix Remote'})
        row = Board.add_job({'name': 'SF fix Sales_Lead'})           # "_" is not "any letter"
        self.assertEqual(row['name'], 'SF fix Sales_Lead')
        other = Board.add_job({'name': 'SF fix Other'})
        renamed = Board.save_job(other['id'], {'name': '100% SF fix Remote'})   # "%" is not "anything"
        self.assertEqual(renamed['name'], '100% SF fix Remote')
        with self.assertRaises(UserError):
            Board.add_job({'name': 'sf FIX sales_lead'})              # the same name, any case, still refused
