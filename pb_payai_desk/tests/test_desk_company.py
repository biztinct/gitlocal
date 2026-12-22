# -*- coding: utf-8 -*-
"""The company of the RECORD decides, not the companies ticked in the top bar."""
from unittest.mock import patch

from odoo.tests import tagged

from .common import REQUEST, DeskCase, FakeProvider

WAITING = 'Who is this waiting for?'


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskCompany(DeskCase):

    def setUp(self):
        super().setUp()
        self.env['payroll.ai.config'].search([]).unlink()
        self.alpha = self.connection(self.company, desk_enabled=False, desk_monthly_limit=1)
        self.other = self.connection(self.other_company, desk_monthly_limit=0)
        self.hr.company_ids = [(4, self.other_company.id)]
        self.request = self.waiting()                   # Alpha's
        # both companies are theirs, only Other is ticked
        self.ticked = self.env['payai.desk'].with_user(self.hr).with_context(
            allowed_company_ids=[self.other_company.id])
        self.provider = FakeProvider(*[{'pick': 'waiting_for', 'sure': True}] * 5)
        self.used_rows = used_rows = []

        def get_provider(config):
            used_rows.append(config.id)
            return self.provider
        patcher = patch.object(self.registry['payroll.ai.config'], 'get_provider', get_provider)
        patcher.start()
        self.addCleanup(patcher.stop)

    def connection(self, company, **values):
        return self.env['payroll.ai.config'].create(dict({
            'provider_type': 'openai', 'purpose': 'insights', 'api_key': 'example-only',
            'is_active': True, 'company_id': company.id}, **values))

    def test_off_in_the_records_company_is_off(self):
        self.age(self.request, 14)
        look = self.ticked.rpc_look(REQUEST, self.request.id)
        self.assertEqual((look['ok'], look.get('state'), look.get('text')),
                         (False, 'unknown', 'PayAI Desk is switched off.'))
        self.assertEqual(self.ticked.rpc_spot(REQUEST, [self.request.id]), {})
        # switched off between the look and the question
        self.alpha.desk_enabled = True
        case_id = self.ticked.rpc_look(REQUEST, self.request.id)['case_id']
        self.assertTrue(self.ticked.rpc_spot(REQUEST, [self.request.id]))
        self.alpha.desk_enabled = False
        answer = self.ticked.rpc_ask(case_id, WAITING)
        self.assertEqual((answer['state'], answer['headline'], answer['checks']),
                         ('other', 'PayAI Desk is switched off.', []))
        self.assertFalse(self.provider.calls)
        self.assertFalse(self.env['payai.desk.usage'].search([('user_id', '=', self.hr.id)]))
        # and off in the ticked company says nothing about this record
        self.alpha.desk_enabled, self.other.desk_enabled = True, False
        self.assertFalse(self.ticked.rpc_status()['enabled'])
        self.assertTrue(self.ticked.rpc_look(REQUEST, self.request.id)['ok'])

    def test_connection_limit_and_count_of_the_records_company(self):
        self.alpha.write({'desk_enabled': True, 'desk_model': 'gpt-6-sol'})
        look = self.ticked.rpc_look(REQUEST, self.request.id)
        self.assertEqual((look['used'], look['limit']), (0, 1))
        case = self.env['payai.desk.case'].browse(look['case_id'])
        self.assertEqual(case.company_id, self.company)
        answer = self.ticked.rpc_ask(case.id, 'who has it')
        self.assertEqual((answer['state'], answer['used'], answer['limit']), ('answer', 1, 1))
        self.assertEqual(set(self.used_rows), {self.alpha.id})
        self.assertEqual(self.provider.calls[0]['model'], 'gpt-6-sol')
        self.assertTrue(self.ticked.rpc_ask(case.id, 'who has it')['limit_hit'])
        self.assertEqual(len(self.provider.calls), 1)
        # nothing of it was counted in the ticked company
        status = self.ticked.rpc_status()
        self.assertEqual((status['used'], status['limit']), (0, 0))
        usage = self.env['payai.desk.usage'].search([('user_id', '=', self.hr.id)])
        self.assertEqual((usage.company_id, usage.used), (self.company, 1))

    def test_no_company_and_a_company_they_left(self):
        self.assertEqual(self.ticked._in(False).env.company, self.hr.company_id)
        self.assertIsNone(self.desk(self.bob)._in(self.other_company.id))
        self.alpha.desk_enabled = True
        case_id = self.ticked.rpc_look(REQUEST, self.request.id)['case_id']
        self.hr.write({'company_id': self.other_company.id,
                       'company_ids': [(6, 0, self.other_company.ids)]})
        answer = self.ticked.rpc_ask(case_id, WAITING)
        self.assertEqual((answer['state'], answer['checks']), ('no_access', []))
        self.assertFalse(self.provider.calls)
