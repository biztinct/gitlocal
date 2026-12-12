# -*- coding: utf-8 -*-
"""LEAVESETUP P1 — tests 4–6: a route another screen owns (`managed_by`).

The Matrix never shows one, never lets it be edited, and the seed never takes
one for "the" default route of its process (LS-G3). Built straight on the
engine models — this module may not depend on the leave module that makes
such routes.
"""

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.models.chain_shim import (
    manager_step, role_step, route,
)

from .common import MatrixCase

SET_ELSEWHERE = 'This route is set from Leave set-up.'


@tagged('post_install', '-at_install', 'leavesetup')
class TestManagedRoutes(MatrixCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.leave = cls.env['biz.approval.process']._by_key('leave')
        Binding = cls.env['biz.approval.binding'].sudo()
        Workflow = cls.env['biz.approval.workflow'].sudo()
        # the company's own leave route: the one a product seeded on create,
        # or one laid here when nothing did
        cls.legacy_binding = Binding.search([
            ('company_id', '=', cls.company.id),
            ('process_id', '=', cls.leave.id), ('scope_key', '=', ''),
            ('active', '=', True)], limit=1)
        if not cls.legacy_binding:
            cls.env['biz.approval.seed'].lay(
                cls.company, 'leave', 'Time off',
                route(manager_step('Their manager')), model_name='hr.leave')
            cls.legacy_binding = Binding.search([
                ('company_id', '=', cls.company.id),
                ('process_id', '=', cls.leave.id), ('scope_key', '=', ''),
                ('active', '=', True)], limit=1)
        cls.legacy = cls.legacy_binding.workflow_id
        # two routes another screen owns, bound under their own kinds
        cls.managed = Workflow.browse()
        cls.managed_versions = cls.env['biz.approval.workflow.version']
        for n in (1, 2):
            flow = Workflow.create({
                'name': 'Time off · DEMO path %s' % n,
                'company_id': cls.company.id, 'process_id': cls.leave.id,
                'owner_user_id': cls.boss.id, 'managed_by': 'leave_path'})
            version = cls.env['biz.approval.workflow.version'].sudo().create({
                'workflow_id': flow.id, 'revision': 1, 'status': 'draft',
                'definition': route(role_step('The HR team', 'hr_lead'))})
            cls.managed |= flow
            cls.managed_versions |= version
            Binding.create({
                'company_id': cls.company.id, 'process_id': cls.leave.id,
                'scope_key': '', 'scope_label': cls.company.name,
                'kind_key': 'lp:%s' % (9000 + n), 'workflow_id': flow.id,
                'mode': 'follow'})

    def _row(self, payload, key):
        for area in payload['areas']:
            for row in area['rows']:
                if row['process_key'] == key:
                    return row
        return None

    # ------------------------------------------------------------------ 4
    def test_04_the_matrix_never_shows_a_managed_route(self):
        Matrix = self.as_admin('pb.approval.matrix')
        payload = Matrix.get_matrix(self.company.id)
        row = self._row(payload, 'leave')
        self.assertTrue(row)
        self.assertEqual(row['workflow_id'], self.legacy.id,
                         'the Time off row keeps the company-wide route')
        self.assertEqual(row['exceptions'], 0)
        every = [r['workflow_id'] for a in payload['areas']
                 for r in a['rows']]
        self.assertFalse(set(every) & set(self.managed.ids))
        panel = Matrix.get_scheme_panel('leave', '', self.company.id)
        self.assertEqual(panel['workflow_id'], self.legacy.id)
        self.assertFalse({c['workflow_id'] for c in panel['choices']}
                         & set(self.managed.ids), 'no picker offers one')
        self.assertFalse([e for e in panel['exceptions']
                          if e['workflow_id'] in self.managed.ids])
        preview = Matrix.bulk_no_approval_preview(['leave'], self.company.id)
        self.assertEqual(preview['rows'][0]['exceptions'], 0)
        # opening one in the builder (which starts a draft) is refused
        with self.assertRaisesRegex(UserError, SET_ELSEWHERE):
            Matrix.get_workflow(self.managed[0].id)
        # and pointing a part of the business at one is refused
        with self.assertRaisesRegex(UserError, SET_ELSEWHERE):
            Matrix.set_scheme_binding('leave', 'division:999999', 'custom',
                                      self.managed[0].id, self.company.id)
        # switching the Time off row off from here would change nothing
        # anybody meets: it is left alone, and the managed bindings stay
        result = Matrix.set_no_approval_bulk(
            ['leave'], self.company.id, confirmations=['money_fast'])
        self.assertFalse(result['done'])
        self.assertEqual(result['skipped'][0]['why'], SET_ELSEWHERE)
        self.assertEqual(self.env['biz.approval.binding'].search_count([
            ('workflow_id', 'in', self.managed.ids), ('active', '=', True)]),
            2)

    # ------------------------------------------------------------------ 5
    def test_05_a_managed_route_cannot_be_saved_or_published_here(self):
        Matrix = self.as_admin('pb.approval.matrix')
        version = self.managed_versions[0]
        with self.assertRaisesRegex(UserError, SET_ELSEWHERE):
            Matrix.save_draft(version.id, version.draft_revision,
                              route(manager_step('Their manager')))
        with self.assertRaisesRegex(UserError, SET_ELSEWHERE):
            Matrix.publish(version.id, version.draft_revision, None, 'x', [])
        self.assertEqual(version.status, 'draft')

    # ------------------------------------------------------------------ 6
    def test_06_the_seed_still_finds_the_companys_own_route(self):
        Version = self.env['biz.approval.workflow.version'].sudo()
        before = Version.search_count([('workflow_id.company_id', '=',
                                        self.company.id)])
        published = self.legacy.published_version_id
        self.assertTrue(self.env['biz.approval.seed'].lay(
            self.company, 'leave', 'Time off',
            route(manager_step('Their manager')), model_name='hr.leave'))
        self.legacy.invalidate_recordset()
        self.assertEqual(self.legacy.published_version_id, published,
                         'nothing re-published')
        self.assertEqual(Version.search_count([
            ('workflow_id.company_id', '=', self.company.id)]), before,
            'nothing new made')
        self.assertEqual(self.env['biz.approval.binding'].search_count([
            ('company_id', '=', self.company.id),
            ('process_id', '=', self.leave.id), ('active', '=', True)]), 3)
        # the "no approval needed" switch ends only the company's own route
        self.env['biz.approval.seed'].set_no_approval_needed(
            self.company, 'leave')
        self.assertEqual(self.env['biz.approval.binding'].search_count([
            ('workflow_id', 'in', self.managed.ids), ('active', '=', True)]),
            2)
