"""Pay reading, private storage and company boundaries. All data is invented."""
from datetime import date, datetime
from unittest.mock import patch
from ..models import pay_draft, pay_replay, pay_sign
from io import BytesIO
import json
from secrets import token_urlsafe

from lxml import html
from openpyxl import Workbook

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL
from odoo.tests import HttpCase, tagged

START = '/client-setup/start'
CSV = (b'Staff number,Name,Gross pay,Bank account\n'
       b'A-1,May,12347,34561230429\nB-2,Bea,18109,59127823439\nTotal,,30456,76321452341\n')


def workbook():
    book = Workbook()
    book.active.title = 'May'
    for tab in (book.active, book.create_sheet('June')):
        tab.append(['Staff number', 'Name', 'Pay', 'Extra'])
        tab.append(['P1', 'Tim', 51, '=C2*2'])
        tab.append(['P2', 'Joe', 52, '=C3*2'])
    output = BytesIO()
    book.save(output)
    return output.getvalue()


@tagged('post_install', '-at_install')
class TestPayRead(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.env['ir.config_parameter'].sudo().set_param('pb_tenancy.seat_limit', '0')
        cls.company = cls.env['res.company'].create(dict(name='Orchid Works', country_id=cls.env.ref('base.vn').id))
        cls.plan = cls.env['pb.cs.plan'].with_company(cls.company)._admin_plan()
        cls.plan.mode = 'client'
        cls.plan.area_ids.write({'enabled': True})
        cls.password = token_urlsafe(28)

        def service(name, group, client=False):
            groups = [cls.env.ref(group).id]
            if not client:
                groups = list(set(groups + [cls.env.ref('base.group_user').id]))
            user = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
                name=name, login='pay-' + name + '@example.invalid', lang='en_US', password=cls.password,
                company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)],
                group_ids=[Command.set(groups)]))
            if client:
                contact = cls.env['pb.cs.contact'].create(dict(
                    plan_id=cls.plan.id, email=user.login, name=name, user_id=user.id))
                if name == 'main':
                    cls.plan.main_contact_id = contact
            return cls.env['pb.cs.plan'].with_user(user).with_context(allowed_company_ids=cls.company.ids)

        cls.client = service('main', 'pb_client_setup.group_cs_client', True)
        cls.helper = service('helper', 'pb_client_setup.group_cs_client', True)
        cls.setup_manager = service('setup', 'pb_client_setup.group_cs_manager')
        cls.ordinary = service('ordinary', 'base.group_user')
        cls.manager = service('payroll', 'pb_hr_payroll_base.group_payroll_base_manager')
        cls.admin = service('admin', 'base.group_system')

    def _save(self, data=CSV, name='Pay.csv', month='2026-05'):
        upload = self.client._start_upload('pay', name, data)
        self.client._start_pay_month(upload.id, upload.revision, month)
        record = self.env['pb.cs.pay.read'].sudo().search([('upload_id', '=', upload.id)])
        self.assertEqual(len(record), 1)
        return upload, record

    def _act(self, upload, action, **kw):
        return self.manager.pay_review(upload.id, upload.revision, action, **kw)['reading']

    def _employee(self, name, number=False, **extra):
        return self.env['hr.employee'].sudo().with_company(self.company).create(dict(
            name=name, employee_id=number, company_id=self.company.id, **extra))

    def test_month_revision_storage_and_removal(self):
        u, r = self._save()
        self.assertEqual(u.pay_month, date(2026, 5, 1))
        self.assertEqual((r.state, r.people, r.counts['typed']), ('read', 2, 1))
        self.assertEqual(r._rows()[0]['values'], {'C': 12347})
        self.assertFalse(u.rows or u.summary or r.confirmed_by or r.matches)
        attachment = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', r._name), ('res_id', '=', r.id), ('res_field', '=', 'row_data')])
        self.assertEqual(len(attachment), 1)
        self.assertFalse(attachment.public or attachment.index_content)
        self.assertEqual(attachment.company_id, self.company)
        self.assertNotIn(b'34561230429', attachment.raw)
        self.assertNotIn('59127823439', json.dumps([r.review, r.columns, r.warnings]))
        second = self.client._start_upload('pay', 'Another.csv', CSV)
        for month in ('2026-05', '2026-13', '2026-01-02', '', None):
            with self.assertRaises(UserError):
                self.client._start_pay_month(second.id, second.revision, month)
        with self.assertRaises(UserError):
            self.client._start_pay_month(u.id, u.revision - 1, '2026-07')
        original = u.attachment_id
        self.client.start_pack_action(u.id, u.revision, 'remove_pay')
        self.assertFalse(r.exists() or attachment.exists() or original.exists())
        self.client._start_pay_month(second.id, second.revision, '2026-05')
        reading = r.search([('upload_id', '=', second.id)])
        second.unlink()
        self.assertFalse(reading.exists())

    def test_review_scopes_and_live(self):
        u, r = self._save()
        for service in (self.client, self.helper, self.setup_manager):
            with self.assertRaises(AccessError):
                service.pay_review(u.id)
            with self.assertRaises(AccessError):
                service._start_download(u.id)
            with self.assertRaises(AccessError):
                r.with_user(service.env.user).read(['columns', 'row_data'])
        with self.assertRaises(AccessError):
            self.helper._start_pay_month(u.id, u.revision, '2026-06')
        with self.assertRaises(AccessError):
            self.manager.with_context(allowed_company_ids=self.env.company.ids).pay_review(u.id)
        page = self.admin.pay_review(u.id)['reading']
        self.assertEqual(page['first'][0]['name'], 'May')
        self.assertEqual(page['excluded'][0]['label'], 'Total')
        self.assertEqual(page['columns'][-1]['use'], 'private')
        self.assertNotIn('12347', json.dumps(page))
        for choices in ({'columns': {'D': {'use': 'pay', 'show_private': True}}},
                        {'key_column': 'D'}, {'columns': {'d': {'use': 'detail'}}}):
            with self.assertRaises(UserError):
                self._act(u, 'read', corrections=choices)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', '1')
        for service in (self.manager, self.admin):
            with self.assertRaises(UserError):
                service.pay_review(u.id)
        with self.assertRaises(UserError):
            self.client._start_pay_month(u.id, u.revision, '2026-07')

    def test_partial_sheet_choices_audit_and_reread(self):
        u, r = self._save(workbook(), 'Months.xlsx')
        page = self._act(u, 'open')
        self.assertEqual(page['state'], 'problems')
        self.assertTrue(page['problems'] and page['columns'])
        self.assertEqual(r.columns[-1]['formula'], '=C2*2')
        self.assertEqual(r.columns[-1]['relative'], '=C*2')
        self.assertEqual(len(page['candidates']), 2)
        with self.assertRaises(UserError):
            self._act(u, 'confirm')
        first = page['sheet']
        other = next(c['sheet'] for c in page['candidates'] if c['sheet'] != first)
        changes = dict(heading_rows=[1], key_column='A', name_column=['B'], decimal_mark='.',
                       columns={'C': {'use': 'pay', 'number_format': 'number', 'label': 'Base'},
                                'D': {'use': 'leave_out'}}, totals={'gross': 'C'}, rows={'3': {'person': False}})
        rev = u.revision
        page = self._act(u, 'read', corrections=changes)
        self.assertEqual((r.people, r.totals, r.state), (1, {'gross': 'C'}, 'read'))
        self.assertEqual(r.corrections, changes)
        self.assertEqual(r.corrected_by, self.manager.env.user)
        self.assertTrue(r.corrected_at)
        with self.assertRaises(UserError):
            self.manager.pay_review(u.id, rev, 'confirm')
        self._act(u, 'confirm')
        self.assertTrue(r.confirmed_at)
        self.assertEqual(r.confirmed_by, self.manager.env.user)
        self._act(u, 'read')
        self.assertFalse(r.confirmed_by or r.matches)
        self.assertEqual(r.corrections, changes)
        self.assertEqual(self._act(u, 'sheet', sheet=other)['state'], 'problems')
        self.assertFalse(r.corrections)
        self.assertEqual(self._act(u, 'sheet', sheet=first)['corrections'], changes)
        self.client._start_pay_month(u.id, u.revision, '2026-06')
        self.assertEqual(r.corrections, changes)
        self.assertEqual(r.people, 1)
        self.assertEqual(r.search_count([('upload_id', '=', u.id)]), 1)

    def test_exact_matches_unresolved_and_manual_decisions(self):
        a = self._employee('May', 'a1')
        b = self._employee('Bea', barcode='OW97531B')
        ada = self._employee('Ada Vale', 'AV')
        joe = self._employee('Joe Vale', 'JV')
        self._employee('Kim Snow', 'KS1')
        self._employee('Kim Snow', 'KS2')
        absent = self._employee('Another', 'A9')
        inactive = self._employee('Sue', 'T-3', active=False)
        foreign = self.env['hr.employee'].sudo().create(dict(
            name='Elsewhere', employee_id='T-3', company_id=self.env.company.id))
        u, r = self._save(b'Staff number,Name,Gross pay\nA 1,May,100\nOW-97531-B,Bea,105\n'
                          b',Ada Vale,151\nZ9,Joe Vale,211\n,Kim Snow,112\nT-3,Sue,431\n')
        self.assertFalse(r.confirmed_by)
        self.assertEqual(self._act(u, 'open')['matched'], 3)
        page = self._act(u, 'confirm')
        self.assertEqual(r.matches, {'2': a.id, '3': b.id, '4': ada.id})
        self.assertEqual([p['row'] for p in page['unmatched']], [5, 6, 7])
        self.assertEqual((r.matched_count, r.unmatched_count), (3, 3))
        self.assertIn(absent.id, [e['id'] for e in page['missing']])
        self.assertNotIn('Elsewhere', json.dumps(page))
        for choice in ({'5': foreign.id}, {'5': inactive.id}, {'5': a.id}, {'5': joe.id, '6': joe.id},
                       {'9': 0}, {'5': True}):
            with self.assertRaises(UserError):
                self._act(u, 'match', decisions=choice)
        page = self._act(u, 'match', decisions={'5': joe.id, '7': 0})
        self.assertEqual(r.matches['5'], joe.id)
        self.assertEqual((page['matched'], r.unmatched_count, len(page['chosen'])), (4, 1, 2))
        self.assertEqual(self._act(u, 'match', decisions={'7': None})['unmatched'][-1]['row'], 7)
        self._act(u, 'read')
        self.assertFalse(r.confirmed_by or r.matches or r.decisions)

    def test_duplicate_rows_never_double_match(self):
        self._employee('Blue', 'BL')
        u, r = self._save(b'Name,Pay\nBlue,123\nBlue,345\n')
        self._act(u, 'confirm')
        self.assertEqual((r.matched_count, r.unmatched_count), (0, 2))

    def test_unreadable_and_kept_status(self):
        for month, name, data, status in [
                ('2026-01', 'Old.xls', bytes.fromhex('d0cf11e0a1b11ae1'), 'not_read'),
                ('2026-02', 'Old.pdf', b'%PDF-1.4\n%%EOF', 'not_read'),
                ('2026-03', 'Bad.csv', b'Example', 'problems')]:
            u, r = self._save(data, name, month)
            self.assertEqual(r.state, status)
            self.assertIn('Kept for the Payobook team' if status == 'not_read' else 'We could not read',
                          u._start_status())
            with self.assertRaises(UserError):
                self._act(u, 'confirm')

    def test_contact_http_only_returns_counts_and_problems(self):
        u = self.client._start_upload('pay', 'Month.csv', CSV)
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(login=self.client.env.user.login, password=self.password,
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0], redirect='/client-setup'))
        page = html.fromstring(self.url_open(START).content)
        form = page.xpath('//section[@id="pay"]/form[.//input[@name="month"]]')[0]
        data = {i.get('name'): i.get('value') for i in form.xpath('.//input[@type="hidden"]')}
        data.update(action='pay_month', month='2026-05')
        self.assertEqual(self.url_open(START + '/check', data=data, allow_redirects=False).status_code, 303)
        response = self.url_open(START)
        self.assertIn('Read: 2 people, 1 pay column', response.text)
        self.assertIn('no-store', response.headers['Cache-Control'])
        for value in ('34561230429', '12347', 'Bea', 'Bank account', 'We hid the values'):
            self.assertNotIn(value, response.text)
        self.assertEqual(self.url_open(START + '/file', params=dict(item=u.id)).status_code, 403)
        self.assertEqual(self.url_open(START + '/check', data=data, allow_redirects=False).status_code, 409)

    def test_heading_correction_keeps_private_column_and_blocks_person_value(self):
        u, r = self._save(b'Orchid Works,,,\n,,,Bank details\nStaff number,Name,Pay,Account number\n'
                          b'A,May,100,34561230429\nB,Bea,120,34611987342\nC,Jim,112,34161123898\n')
        self.assertEqual(r.review['heading_rows'], [3])
        page = self._act(u, 'read', corrections={'heading_rows': [2, 3]})
        self.assertEqual(page['columns'][-1]['label'], 'Bank details / Account number')
        with self.assertRaises(UserError):
            self._act(u, 'read', corrections={'heading_rows': [3, 4], 'key_column': 'A'})
        self.assertNotIn('34561230429', json.dumps(self._act(u, 'open')))
        self.assertEqual(r.review['heading_rows'], [2, 3])

    def test_wrong_number_blocks_confirmation_and_all_pairs_are_correctable(self):
        bea = self._employee('Bea Le', 'A-1')
        may = self._employee('May Tran', 'M-3')
        u, r = self._save(CSV.replace(b'May', b'May Tran'))
        page = self._act(u, 'open')
        self.assertEqual(page['conflicts'][0]['name'], 'May Tran')
        self.assertEqual(page['conflicts'][0]['employee']['id'], bea.id)
        self.assertFalse(page['matched'])
        with self.assertRaises(UserError):
            self._act(u, 'confirm')
        self._act(u, 'match', decisions={'2': bea.id})
        self._act(u, 'confirm')
        self.assertEqual(r.matches['2'], bea.id)
        self._act(u, 'match', decisions={'2': None})
        self.assertFalse(r.confirmed_by or r.matches)
        self._act(u, 'match', decisions={'2': may.id})
        self._act(u, 'confirm')
        self.assertEqual(r.matches['2'], may.id)
        self._act(u, 'match', decisions={'2': 0})
        self.assertFalse(r.matches)

    def test_automatic_pair_can_be_replaced_left_out_and_restored(self):
        first = self._employee('May', 'A-1')
        other = self._employee('May Day', 'D-4')
        u, r = self._save()
        self._act(u, 'confirm')
        for choice, expected in [(other.id, other.id), (0, None), (None, first.id)]:
            self._act(u, 'match', decisions={'2': choice})
            self.assertEqual((r.matches or {}).get('2'), expected)

    def test_normalised_case_twins_archived_namesakes_and_accents(self):
        for i, name in enumerate(['Kim Snow', 'KIM   SNOW', 'Lee Oak', 'Lee Oak', 'Lê', 'Le', 'Ari Snow']):
            e = self._employee(name, 'NN%s' % i, active=i not in (3, 6))
            if i == 4:
                accented = e
        u, r = self._save('Name,Pay\nKim Snow,110\nLee Oak,124\nLe\u0302,138\nAri Snow,152\n'.encode())
        page = self._act(u, 'confirm')
        self.assertEqual(r.matches, {'4': accented.id})
        self.assertEqual(page['unmatched'][-1]['former']['id'], e.id)
        self._act(u, 'match', decisions={'5': e.id})
        self.assertEqual(r.matches['5'], e.id)

    def test_file_outside_current_company_even_with_both_companies_allowed(self):
        u, _ = self._save()
        other = self.env.company
        self.manager.env.user.sudo().write({'company_ids': [Command.link(other.id)]})
        service = self.manager.with_context(allowed_company_ids=[other.id, self.company.id])
        self.assertEqual(service.env.company, other)
        with self.assertRaises(AccessError):
            service.pay_review(u.id)

    def _content_denied(self, service):
        u, r = self._save()
        private = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', r._name), ('res_id', '=', r.id), ('res_field', '=', 'row_data')])
        self.assertEqual(len(private), 1)
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(login=service.env.user.login, password=self.password,
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0], redirect='/client-setup'))
        if service.env.user.share:
            self.assertIn('id="pay"', self.url_open(START).text)
        else:
            session = self.url_open('/web/session/get_session_info', data='{"jsonrpc":"2.0","params":{}}',
                                    headers={'Content-Type': 'application/json'}).json()
            self.assertEqual(session['result']['uid'], service.env.uid)
        for file in (u.attachment_id, private):
            response = self.url_open('/web/content/%s' % file.id, allow_redirects=False)
            if service.env.user.share:
                self.assertEqual(response.status_code, 303)
                self.assertTrue(response.headers['Location'].endswith('/client-setup'))
            else:
                self.assertIn(response.status_code, (403, 404))
            self.assertNotIn(b'34561230429', response.content)
            self.assertNotIn(b'12347', response.content)

    def test_web_content_employee_denied_original_and_reading(self):
        self._content_denied(self.ordinary)

    def test_web_content_payroll_manager_denied_original_and_reading_uses_review_only(self):
        self._content_denied(self.manager)

    def test_web_content_contact_denied_original_and_reading(self):
        self._content_denied(self.client)

    def test_review_totals_and_contact_status_without_person_data(self):
        u, r = self._save()
        page = self._act(u, 'open')
        gross = page['columns'][2]
        self.assertEqual((gross['sum'], gross['file']['value']), (30456, 30456))
        self.assertNotIn('sum', page['columns'][-1])
        self.assertIn('Waiting for a check', u._start_status())
        self._act(u, 'confirm')
        self.assertIn('Checked by', r.with_user(self.manager.env.user).sudo()._status())
        self.assertIn('Checked', u._start_status())
        for value in ['May', 'Bea', '12347', '30456', self.manager.env.user.name, '34561230429']:
            self.assertNotIn(value, u._start_status())
        bad, _ = self._save(workbook(), 'Unsaved.xlsx', '2026-07')
        self.assertIn('Needs a re-save', bad._start_status())
        self.assertIn('LibreOffice', bad._start_status())
        with self.assertRaisesRegex(UserError, 'We could not open this file'):
            self.client._start_upload('pay', 'Bad.xlsx', b'invalid')

    def _draft(self, u, action='open', **kwargs):
        if action != 'open' and 'token' not in kwargs:
            kwargs['token'] = self._draft(u)['token']
        return self.manager.pay_review(u.id, u.revision, action, **kwargs)['draft']

    def _engine_counts(self):
        # Count actual tables including archived rows, relation tables and
        # otherwise invisible records. Scheme mapping is an optional add-on.
        self.env.flush_all()
        self.env.cr.execute("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()")
        names = {name for name, in self.env.cr.fetchall() if name.startswith((
            'hr_formula_', 'hr_payslip', 'hr_payroll_import_', 'pb_formula_', 'pb_scheme_',
            'pb_person_scheme', 'pb_blueprint_', 'hr_salary_rule', 'hr_payroll_structure')) or name in (
            'ir_attachment', 'mail_message', 'mail_mail', 'mail_activity', 'mail_followers',
            'ir_cron_trigger', 'bus_bus', 'hr_contract', 'hr_employee', 'hr_version')}
        self.assertTrue({'hr_formula_config', 'hr_formula_rule', 'hr_formula_rule_version',
                         'hr_formula_rate_table', 'hr_formula_rate_bracket', 'hr_formula_rule_note',
                         'hr_formula_config_milestone', 'hr_formula_rule_source', 'hr_payslip',
                         'hr_payslip_run', 'hr_payroll_import_batch', 'pb_formula_blueprint'} <= names)
        counts = {}
        for name in sorted(names):
            self.env.cr.execute(SQL("SELECT count(*) FROM %s", SQL.identifier(name)))
            counts[name] = self.env.cr.fetchone()[0]
        return counts

    def _item(self, label):
        return next(i for i in self.plan.pay_draft_id.account.values() if i['label'] == label)

    def test_draft_only_checked_and_matched_rows_no_private_inputs(self):
        u, reading = self._save()
        self._employee('May', 'A-1')
        self._act(u, 'match', decisions={})
        self.assertEqual(reading.matched_count, 1)
        self.assertFalse(self._draft(u)['ready'])
        with self.assertRaises(UserError):
            self._draft(u, 'build')
        self._act(u, 'confirm')
        self._save(CSV.replace(b'Gross pay', b'Another bonus'), 'New.csv', '2026-06')
        summary = self._draft(u, 'build')
        self.assertEqual((summary['months'], summary['people']), (1, 1))
        self.assertEqual(summary['counts']['left'], 1)
        self.assertEqual(summary['counts']['detail'], 2)
        gross = self._item('Gross pay')
        self.assertEqual((gross['kind'], gross['column_type']), ('typed', 'input'))
        self.assertIn('10 people', next(i for i in summary['items'] if i['pay'])['note'])
        self.assertNotIn('config_id', self.plan.pay_draft_id._fields)
        for value in ('34561230429', '12347', '18109'):
            self.assertNotIn(value, json.dumps([self.plan.pay_draft_id.account, summary]))
        for service in (self.client, self.ordinary, self.setup_manager):
            with self.assertRaises(AccessError):
                service.pay_review(u.id, u.revision, 'build', token=summary['token'])
            with self.assertRaises(AccessError):
                self.plan.pay_draft_id.with_user(service.env.user).read(['account'])
        self._act(u, 'read')
        self.assertTrue(self._draft(u)['stale'])
        with self.assertRaises(UserError):
            self._draft(u, 'role', token=summary['token'], key='3', role='info')

    def test_rebuild_preserves_hand_edit_and_only_creates_second_draft_on_request(self):
        self._employee('May', 'A-1')
        self._employee('Bea', 'B-2')
        u, _ = self._save()
        self._act(u, 'confirm')
        first = self._draft(u, 'build')
        draft = self.plan.pay_draft_id
        rebuilt = self._draft(u, 'build')
        self.assertEqual(draft, self.plan.pay_draft_id)
        self.assertNotEqual(first['token'], rebuilt['token'])
        with self.assertRaises(UserError):
            self._draft(u, 'build', token=first['token'])
        self._draft(u, 'role', key=self._item('Gross pay')['key'], role='info')
        original = draft.account
        question = self._draft(u, 'build')
        self.assertTrue(question['ask'])
        self.assertEqual(draft, self.plan.pay_draft_id)
        self._draft(u, 'copy', token=question['token'])
        second = self.plan.pay_draft_id
        self.assertNotEqual(draft, second)
        self.assertEqual(draft.account, original)
        self.assertEqual(self._item('Gross pay')['role'], 'info')
        self.assertEqual(len(first['drafts']), 1)
        self.assertEqual(len(self._draft(u)['drafts']), 2)
        self._draft(u, 'switch', key=draft.id)
        self.assertEqual(self.plan.pay_draft_id, draft)
        self.assertTrue(self._item('Gross pay')['manual_role'])
        self._draft(u, 'switch', key=second.id)
        self.assertTrue(u._in_pay_draft())
        self.assertFalse(second.reviewed)
        self.client.start_pack_action(u.id, u.revision, 'remove_pay')
        self.assertFalse((draft | second).exists())
        self.assertFalse(self.plan.pay_draft_id)

    def test_formula_viewer_can_read_ordinary_schemes_only(self):
        self._employee('May', 'A-1')
        u, _ = self._save()
        self._act(u, 'confirm')
        self._draft(u, 'build')
        ordinary = self.env['hr.formula.config'].sudo().with_company(self.company).create(dict(
            name='Other scheme', country_code='VN', company_id=self.company.id))
        self.ordinary.env.user.sudo().write({'group_ids': [
            Command.link(self.env.ref('pb_hr_payroll_formula.group_formula_user').id)]})
        viewer = self.ordinary.env
        self.assertFalse(self.ordinary._can_review_pay())
        self.assertIn(ordinary.id, viewer['hr.formula.config'].search([]).ids)
        with self.assertRaises(AccessError):
            viewer['pb.cs.pay.draft'].search_read([], ['account'])

    def test_formula_manager_can_clone_branch_and_make_variant(self):
        self.ordinary.env.user.sudo().write({'group_ids': [
            Command.link(self.env.ref('pb_hr_payroll_formula.group_formula_manager').id)]})
        self.assertFalse(self.ordinary.env.user.has_group('base.group_system'))
        studio = self.ordinary.env['pb.formula.studio']
        cfg = self.env['hr.formula.config'].sudo().with_company(self.company).create(dict(
            name='Ordinary pay', country_code='VN', company_id=self.company.id, state='active'))
        self.env['hr.formula.rule'].sudo().create(dict(
            config_id=cfg.id, name='Basic pay', code='BASICPAY', column_type='input'))
        for method, key in ((studio.bureau_clone, 'config_id'), (studio.branch_create, 'branch_id'),
                            (studio.variant_create, 'variant_id')):
            result = method(cfg.id)
            self.assertTrue(result['ok'], result)
            copy = cfg.browse(result[key])
            self.assertEqual((copy.state, copy.rule_ids.code), ('draft', 'BASICPAY'))

    def test_two_checked_months_suggest_then_accept_and_choose_role(self):
        for n in range(1, 13):
            self._employee('Person %s' % n, 'OW%s' % n)
        for month in (4, 5):
            data = 'Staff number,Basic pay,Tax\n'
            for n in range(1, 13):
                amount = (n + month*14) * 2500
                data += 'OW%s,%s,%s\n' % (n, amount, amount*8//100)
            data += 'Unmatched,999999,12\n'
            u, _ = self._save(data.encode(), 'Pay%s.csv' % month, '2026-0%s' % month)
            self._act(u, 'confirm')
        before = self._engine_counts()
        summary = self._draft(u, 'build')
        tax = next(i for i in summary['items'] if i['label'] == 'Tax')
        self.assertFalse(any(i.get('suggestion') for i in summary['items'] if i['label'] == 'Basic pay'))
        self.assertEqual(tax['state'], 'waiting')
        s = tax['suggestion']
        self.assertEqual((s['months'], s['total'], s['matched'], s['rate']), (2, 24, 24, .08))
        self.assertEqual((s['matched_people'], s['people']), (12, 12))
        self.assertEqual(self._item('Tax')['column_type'], 'input')
        self.assertEqual(self._item('Tax')['role'], 'deduction')
        accepted = self._draft(u, 'accept', key=tax['key'])
        self.assertEqual(accepted['counts']['accepted'], 1)
        rule = self._item('Tax')
        self.assertEqual((rule['column_type'], rule['formula']), ('formula', '=(0.08)*A'))
        with self.assertRaises(UserError):
            self._draft(u, 'accept', key=tax['key'])
        self._draft(u, 'role', key=tax['key'], role='employer_cost')
        self.assertEqual(self._item('Tax')['role'], 'employer_cost')
        self.assertTrue(self._item('Tax')['manual_role'])
        self.assertTrue(self._draft(u, 'build')['ask'])
        self.assertEqual(self._engine_counts(), before)

    def test_saved_formulas_brackets_mixed_and_unsupported_fallback(self):
        from zipfile import ZIP_DEFLATED, ZipFile
        from lxml import etree

        book = Workbook()
        tab = book.active
        tab.append(['Rate', .08])
        tab.append(['Staff number', 'Basic', 'Meal', 'Gross pay', 'Insurance', 'Tax', 'Net pay', 'Other'])
        rates = book.create_sheet('Rates')
        rates.append(['From', 'Rate', 'Less'])
        rates.append([0, .1, 0])
        rates.append([2000, .2, 200])
        saved = {}
        for n in range(3, 16):
            self._employee('Person %s' % n, 'OW%s' % n)
            pay = n*500
            tax = max(.1*pay, .2*pay-200)
            tab.append(['OW%s' % n, pay, 120, '=SUM(B%s:C%s)' % (n,n),
                        '=B%s*$B$1' % n if n != 5 else 203,
                        f'=B{n}*VLOOKUP(B{n},Rates!$A$2:$C$3,2,TRUE)-VLOOKUP(B{n},Rates!$A$2:$C$3,3,TRUE)',
                        f'=D{n}-E{n}-F{n}', f'=UNSUPPORTED(B{n})'])
            for k, value in zip('DEFGH', [pay+120, pay*.08, tax, pay+120-tax-(203 if n==5 else pay*.08), n*n]):
                if k != 'E' or n != 5:
                    saved[k+str(n)] = value
        raw, output = BytesIO(), BytesIO()
        book.save(raw)
        with ZipFile(raw) as src, ZipFile(output, 'w', ZIP_DEFLATED) as dest:
            for path in src.namelist():
                data = src.read(path)
                if path == 'xl/worksheets/sheet1.xml':
                    xml = etree.fromstring(data)
                    for c in xml.iterfind('.//{*}c'):
                        if c.get('r') in saved:
                            c.find('{*}v').text = str(saved[c.get('r')])
                    data = etree.tostring(xml)
                dest.writestr(path, data)
        u, _ = self._save(output.getvalue(), 'Rules.xlsx')
        self._act(u, 'confirm')
        before = self._engine_counts()
        summary = self._draft(u, 'build')
        draft = self.plan.pay_draft_id
        self.assertEqual(self._engine_counts(), before)
        self.assertEqual(self._item('Rate')['value'], .08)
        self.assertEqual(self._item('Gross pay')['formula'], '=SUM(A,B)')
        self.assertEqual(self._item('Net pay')['role'], 'net')
        self.assertEqual(self._item('Insurance')['column_type'], 'formula')
        self.assertEqual([b[0] for b in self._item('Tax')['bands']], [0, 2000])
        self.assertIn('BRACKET(', self._item('Tax')['formula'])
        self.assertEqual(self._item('Other')['column_type'], 'input')
        self.assertTrue(next(i for i in summary['items'] if i['label'] == 'Other')['reason'])
        self.assertEqual(self._item('Insurance')['typed_rows'], {'2026-05': [5]})
        with draft._engine_scheme() as config:
            self.assertEqual((config.company_id, config.state), (self.company, 'draft'))
            self.assertEqual(config.rate_table_ids.line_ids.mapped('lower'), [0, 2000])
            tax = config.rule_ids.filtered(lambda r: r.name == 'Tax')
            self.assertTrue(tax.python_formula)
            self.assertFalse(tax.python_formula.startswith('#'))
            self.assertEqual(self._engine_counts()['hr_formula_config'], before['hr_formula_config'] + 1)
        self.assertFalse(config.exists() or tax.exists())
        self.assertEqual(self._engine_counts(), before)

    def test_engine_exception_always_rolls_back(self):
        self._employee('May', 'A-1')
        u, _ = self._save()
        self._act(u, 'confirm')
        self._draft(u, 'build')
        draft = self.plan.pay_draft_id
        before = self._engine_counts()
        with self.assertRaisesRegex(RuntimeError, 'stop check'):
            with draft._engine_scheme() as config:
                rule = config.rule_ids
                self.assertTrue(rule.exists())
                self.env.flush_all()
                raise RuntimeError('stop check')
        self.assertFalse(config.exists() or rule.exists())
        self.assertEqual(self._engine_counts(), before)
        self.assertTrue(draft.exists())

    def test_delete_plan_removes_drafts_and_both_attachments(self):
        self._employee('May', 'A-1')
        u, reading = self._save()
        original = u.attachment_id
        private = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', reading._name), ('res_id', '=', reading.id), ('res_field', '=', 'row_data')])
        self.assertEqual(len(private), 1)
        self._act(u, 'confirm')
        self._draft(u, 'build')
        draft = self.plan.pay_draft_id
        self.plan.unlink()
        self.assertFalse(draft.exists() or reading.exists() or u.exists())
        self.assertFalse(original.exists() or private.exists())

    def test_two_equal_people_are_inputs_and_ten_need_acceptance(self):
        lines = ['Staff number,Basic pay']
        for n in range(10):
            self._employee('Person %s' % n, 'OW%s' % n)
            lines.append('OW%s,5137' % n)
        u, _ = self._save(('\n'.join(lines[:3])+'\n').encode())
        self._act(u, 'confirm')
        self._draft(u, 'build')
        self.assertNotIn('5137', json.dumps(self.plan.pay_draft_id.account))
        self.assertEqual(self._item('Basic pay')['column_type'], 'input')
        u, _ = self._save(('\n'.join(lines)+'\n').encode(), 'Later.csv', '2026-06')
        self._act(u, 'confirm')
        self._draft(u, 'build')
        item = self._item('Basic pay')
        self.assertEqual((item['state'], item['column_type']), ('waiting', 'input'))
        self.assertEqual(item['suggestion']['people'], 10)
        self._draft(u, 'accept', key=item['key'])
        self.assertEqual(self._item('Basic pay')['value'], 5137)

    def test_personal_amounts_never_reach_warnings_review_or_page(self):
        data = (b'Staff number,Name,Gross pay,Total deductions,Net pay,Bonus\n'
                b'A,May,9831,1181,7416,5137\nB,Bea,6243,1232,5011,0\n')
        u, r = self._save(data)
        self.assertEqual(r.review['net_differences'], [dict(row=2, column='E')])
        page = self.manager.pay_review(u.id)
        payload = json.dumps([r.warnings, r.review, page]).replace(',', '')
        for value in (9831, 1181, 8650, 7416, 6243, 1232, 5011, 5137):
            self.assertNotIn(str(value), payload)
        self.assertIsNone(page['reading']['columns'][-1]['sum'])

    def _pay_book(self, case='clean', count=12, month='2026-05', matched=None, existing=False):
        from zipfile import ZipFile, ZIP_DEFLATED
        from lxml import etree
        book = Workbook()
        sheet = book.active
        sheet.append(['Staff number','Basic pay','Allowance','Gross pay','Tax','Insurance','Total deductions','Net pay'])
        other = book.create_sheet('Extra')
        other.append(['Name','Amount'])
        if case == 'fixed_salary':
            other['B1'] = 11000000
        if case == 'rate':
            other['B1'] = .08 if month == '2026-10' else .085
        if case == 'wide':
            for j in range(9,81):
                sheet.cell(1,j,'Extra %s' % j)
        saved = {}
        for i in range(2, count+2):
            if not existing and (matched is None or i < 2+matched):
                self._employee('Person %s' % i, 'PAY%s' % i)
            basic = 100 if case == 'equal' and i == 2 else i*1000+30
            if case == 'mix' and i == 4:
                basic = 4000  # The rounded rule still gives 410 for this person.
            if case == 'corrected' and i == 4:
                basic += 500
            if case == 'fixed_salary' and i == 2:
                basic = 11000000
            gross = basic+100
            expression = '=B%d+C%d' % (i,i)
            if case == 'fixed_salary':
                gross += other['B1'].value
                expression += '+Extra!$B$1'
            other.append(['Private person %s' % i, 1234567+i])
            if case == 'individual' or case == 'one' and i == 2:
                expression = '=B%d+%d' % (i,1234567+i)
                gross = basic+1234567+i
            if case == 'external':
                expression = '=B%d*0+Extra!$B$%d' % (i,i)
                gross = 1234567+i
            tax_rule, tax = '=D%d*10%%' % i, gross/10
            if case == 'pasted_small':
                tax += 2 if i % 2 else -1
            if case == 'pasted_diff' and i == 4:
                tax += 30
            if case in ('unsupported_tax','pasted_fit'):
                tax_rule, tax = '=SUBTOTAL(9,B%d)*10%%' % i, basic/10
            if case in ('round', 'mix', 'mix_changed'):
                tax = round(tax,-1)
            if case in ('typed','mix','mix_changed','two') and i == 4:
                tax_rule = tax = 4321
            if case == 'error':
                tax_rule, tax = '=D%d/0' % i, 0
            insurance = basic*.08
            insurance_rule = '=B%d*8%%' % i
            if case == 'rate':
                insurance = basic * other['B1'].value
                insurance_rule = '=B%d*Extra!$B$1' % i
            if case == 'inline' and month == '2026-12':
                insurance = basic*.085
                insurance_rule = '=B%d*8.5%%' % i
            if case == 'refund':
                tax_rule, tax = '=-D%d*10%%' % i, -gross/10
            sheet.append(['PAY%s' % i, basic, 100, expression, tax_rule, insurance_rule,
                          '=E%d+F%d' % (i,i), '=D%d-G%d' % (i,i)])
            if case == 'formats':
                sheet.cell(i,2).number_format = '0'
                sheet.cell(i,5).number_format = '0%' if i == 2 else '#,##0'
                sheet.cell(i,6).number_format = '0' if i == 2 else '#,##0'
            if case == 'wide':
                for j in range(9,81):
                    sheet.cell(i,j,i*j + j*j)
            for col, v in zip('DEFGH', [gross,tax,insurance,tax+insurance,gross-tax-insurance]):
                if case.startswith('pasted'):
                    sheet[col+str(i)] = v
                elif col != 'E' or isinstance(tax_rule,str):
                    saved[col+str(i)] = v + (880000 if case == "two" and i == 4 and col == "H" else 0)
        raw, output = BytesIO(), BytesIO()
        book.save(raw)
        with ZipFile(raw) as src, ZipFile(output,'w',ZIP_DEFLATED) as dst:
            for path in src.namelist():
                data = src.read(path)
                if path == 'xl/worksheets/sheet1.xml':
                    xml = etree.fromstring(data)
                    for cell in xml.iterfind('.//{*}c'):
                        if cell.get('r') in saved:
                            cell.find('{*}v').text = str(saved[cell.get('r')])
                    data = etree.tostring(xml)
                dst.writestr(path,data)
        u,r = self._save(output.getvalue(), 'Check.xlsx', month)
        self._act(u,'confirm')
        self.assertEqual(r.matched_count, count if matched is None else matched)
        return u

    def _piece(self, u, action='replay', **kwargs):
        page = self.manager.pay_review(u.id)
        return self.manager.pay_review(u.id, u.revision, action, token=page['draft']['token'],
            run=(page['replay'] or {}).get('id'), **kwargs)['replay']

    def _finish(self, u):
        for _ in range(50):
            summary = self._piece(u)
            if summary['done']:
                return summary
        self.fail('The check did not finish')

    def test_no_individual_formula_or_label(self):
        for n, case in enumerate(('one','individual','external')):
            u = self._pay_book(case, month='2026-0%d' % (n+1), matched=1 if not n else 12)
            summary = self._draft(u,'build')
            gross = self._item('Gross pay')
            self.assertEqual(gross['state'], 'needs')
            self.assertNotIn('formula', gross)
            raw = json.dumps([summary,self.plan.pay_draft_id.account])
            self.assertNotIn('123456', raw)
            self.assertNotIn('Private person', raw)
            self.client.start_pack_action(u.id, u.revision, 'remove_pay')
            self.env['hr.employee'].sudo().search([('company_id','=',self.company.id),
                ('employee_id','=like','PAY%')]).unlink()

    def test_unsupported_country_and_build_budget(self):
        u = self._pay_book()
        with patch.object(pay_draft, 'BUILD_SECONDS', 0), self.assertRaisesRegex(UserError,'taking too long'):
            self._draft(u,'build')
        self.assertFalse(self.plan.pay_draft_id)
        self.company.country_id = self.env.ref('base.au')
        summary = self._draft(u,'build')
        self.assertIn('Australia', summary['unsupported'])
        self._draft(u,'role', key=self._item('Insurance')['key'], role='employer_cost')
        self.assertEqual(self._item('Insurance')['role'], 'employer_cost')
        with self.assertRaises(UserError):
            self._piece(u)

    def test_rollback_on_interrupt_close_and_success_no_hooks_or_value_changes(self):
        u = self._pay_book()
        self._draft(u,'build')
        draft = self.plan.pay_draft_id
        self.env['hr.formula.config'].sudo().with_company(self.company).create(dict(
            company_id=self.company.id, name='Ordinary', country_code='VN', state='active'))

        def snapshot():
            counts = self._engine_counts()
            cr = self.env.cr
            cr.execute("SELECT to_jsonb(c) FROM res_company c WHERE id=%s", [self.company.id])
            company = cr.fetchone()
            cr.execute("SELECT to_jsonb(c) FROM hr_formula_config c ORDER BY id")
            return counts, company, cr.fetchall(), len(cr.postcommit._funcs)

        before = snapshot()
        with draft._engine_scheme() as config:
            self.assertTrue(config.rule_ids)
        self.assertEqual(before,snapshot())
        with self.assertRaises(KeyboardInterrupt):
            with draft._engine_scheme():
                raise KeyboardInterrupt()
        self.assertEqual(before,snapshot())

        def generate():
            with draft._engine_scheme() as temporary:
                yield temporary.id

        stream = generate()
        temporary_id = next(stream)
        stream.close()
        self.assertFalse(config.browse(temporary_id).exists())
        self.assertEqual(before,snapshot())

    def test_chunk_continue_restart_and_one_pass(self):
        u = self._pay_book()
        page = self._draft(u,'build')
        gross = next(i for i in page['items'] if i['label']=='Gross pay')
        self.assertEqual((gross['words'],gross['role']), ('Basic pay + Allowance','info'))
        self.assertEqual(gross['evidence']['matched_people'], 12)
        before = self._engine_counts()
        with patch.object(pay_replay,'CHUNK',4):
            first = self._piece(u)
            self.assertEqual(first['months'][0]['checked'],4)
            reopened = self.manager.pay_review(u.id)['replay']
            self.assertEqual(reopened['id'], first['id'])
            self.assertEqual(self._piece(u)['months'][0]['checked'],8)
            self._draft(u,'role',key=self._item('Basic pay')['key'], role='earning')
            self.assertTrue(self.manager.pay_review(u.id)['replay']['stale'])
            restart = self._piece(u)
            self.assertNotEqual(first['id'],restart['id'])
            self.assertTrue(restart['restarted'])
            self.assertEqual(restart['months'][0]['checked'],4)
            chunked = self._finish(u)
        self.assertTrue(chunked['checklist']['ready'], chunked)
        self.assertEqual(chunked['months'][0]['matched'],12)
        replay = self.env['pb.cs.pay.replay'].sudo().browse(chunked['id'])
        replay.unlink()
        once = self._finish(u)
        self.assertEqual(once['months'],chunked['months'])
        self.assertEqual(once['checklist'],chunked['checklist'])
        self.assertEqual(self._engine_counts(),before)
        replay = replay.browse(once['id'])
        lines = replay.line_ids
        self.client.start_pack_action(u.id,u.revision,'remove_pay')
        self.assertFalse(replay.exists() or lines.exists())

    def test_trial_changes_nothing_use_only_changes_draft(self):
        u = self._pay_book('round')
        self._draft(u,'build')
        draft = self.plan.pay_draft_id
        before = self._engine_counts()
        summary = self._finish(u)
        cause, = summary['causes']
        self.assertEqual((cause['kind'],cause['column']), ('round','Tax'))
        self.assertNotIn('details',summary)
        fields_before = draft.read(['account','revision','fingerprint','write_date'])
        with patch.object(type(draft),'write',side_effect=AssertionError('Unexpected write')):
            trial = self._piece(u,'try_fix',cause=cause['id'])['trial']
        self.assertEqual(trial['matched'],12)
        self.assertEqual(draft.read(['account','revision','fingerprint','write_date']),fields_before)
        self.assertEqual(self._engine_counts(),before)
        self.assertTrue(self._piece(u,'use_fix',cause=cause['id'])['stale'])
        self.assertIn('ROUND(', self._item('Tax')['formula'])
        self.assertTrue(self._finish(u)['checklist']['ready'])
        self.assertEqual(self._engine_counts(),before)

    def test_failed_rule_never_matches_fallback_zero(self):
        u = self._pay_book('error')
        self._draft(u,'build')
        summary = self._finish(u)
        self.assertIn('Tax',summary['errors'])
        self.assertFalse(summary['checklist']['ready'])
        self.assertFalse(summary['causes'])

    def test_typed_cause_note_and_private_line(self):
        u = self._pay_book('typed')
        self._draft(u,'build')
        summary = self._finish(u)
        cause, = summary['causes']
        self.assertEqual((cause['kind'], cause['typical']), ('typed',None))
        self.assertNotIn('4321',json.dumps(summary))
        opened = self._piece(u,'cause',cause=cause['id'])
        detail, = opened['details']
        self.assertEqual(detail['file'],4321)
        line = self.env['pb.cs.pay.replay.line'].sudo().browse(detail['id'])
        for service in (self.client,self.ordinary,self.manager):
            with self.assertRaises(AccessError):
                line.with_user(service.env.user).read(['numbers'])
        with self.assertRaises(AccessError):
            self.client.pay_review(u.id,u.revision,'cause',cause=cause['id'])
        with self.assertRaises(UserError):
            self._piece(u,'exception',cause=cause['id'],line=line.id,note='  ')
        result = self._piece(u,'exception',cause=cause['id'],line=line.id,note='Agreed adjustment')
        self.assertTrue(result['checklist']['ready'])
        self.assertEqual(line.noted_by,self.manager.env.user)
        self.authenticate(None,None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(login=self.client.env.user.login,password=self.password,
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0],redirect='/client-setup'))
        response = self.url_open('/web/content/pb.cs.pay.replay.line/%s/numbers' % line.id,allow_redirects=False)
        self.assertIn(response.status_code,(303,403,404))
        self.assertNotIn(b'4321',response.content)
        rpc = self.url_open('/web/dataset/call_kw/pb.cs.pay.replay.line/read',
            data=json.dumps(dict(jsonrpc='2.0', method='call', id=1, params=dict(
                model='pb.cs.pay.replay.line', method='read', args=[[line.id], ['numbers']], kwargs={}))),
            headers={'Content-Type':'application/json'}, allow_redirects=False)
        if rpc.status_code == 200:
            self.assertIn('error', rpc.json())
        else:
            self.assertIn(rpc.status_code,(303,403,404))
        self.assertNotIn(b'4321',rpc.content)
        self.plan.unlink()
        self.assertFalse(line.exists())

    def test_status_and_file_tabs_share_local_time(self):
        u = self._pay_book()
        r = self.env['pb.cs.pay.read'].sudo().search([('upload_id','=',u.id)])
        self.manager.env.user.sudo().tz = 'Australia/Sydney'
        r.confirmed_at = datetime(2027,1,1,18,44)
        page = self.manager.pay_review(u.id)
        self.assertTrue(page['files'][0]['checked'])
        self.assertIn('2 Jan 2027',page['reading']['confirmedAt'])
        self.assertIn(page['reading']['confirmedAt'],r.with_user(self.manager.env.user).sudo()._status())

    def test_unmatched_rows_and_omission_reason_are_checklist_gates(self):
        u = self._pay_book(matched=11)
        self._draft(u,'build')
        pending = self._finish(u)
        self.assertEqual(pending['months'][0]['unmatched'], 1)
        self.assertEqual(pending['checklist']['unreviewed'], 1)
        self.assertFalse(pending['checklist']['ready'])
        self._act(u,'match',decisions={'13':0},note='Supplier, not an employee')
        self._draft(u,'build')
        reviewed = self._finish(u)
        self.assertEqual(reviewed['months'][0]['omitted'], 1)
        self.assertTrue(reviewed['checklist']['ready'])

    def test_removal_warns_about_draft_and_confirms_result(self):
        u = self._pay_book()
        self._draft(u,'build')
        self.authenticate(None,None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(login=self.client.env.user.login,password=self.password,
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0],redirect='/client-setup'))
        page = html.fromstring(self.url_open(START).content)
        form = page.xpath('//form[contains(@class,"cs-pay-month")]')[0]
        self.assertIn('draft, its check results and its notes',form.text_content())
        self.assertIn('Notes to remove', form.text_content())
        self.assertIn('Changing the month clears',form.text_content())
        values = dict(form.fields)
        values.update(action='remove_pay',remove_check='file')
        self.assertEqual(self.url_open(START+'/check',data=values).status_code,409)
        self.assertTrue(self.plan.pay_draft_id)
        values['remove_check'] = 'draft'
        self.assertIn('We removed the file and the draft',self.url_open(START+'/check',data=values).text)
        self.assertFalse(self.plan.pay_draft_id)

    def _with_pasted_month(self, older='pasted', newest='clean'):
        self._pay_book(older, count=14, month='2026-10')
        u = self._pay_book(newest, count=14, month='2026-12', existing=True)
        self._draft(u,'build')
        return u

    def test_draft_format_is_saved_on_build(self):
        u = self._pay_book()
        self.assertFalse(self._draft(u,'build')['stale'])
        draft = self.plan.pay_draft_id
        self.assertGreater(draft.format_version,0)
        draft.format_version = 0
        self.assertTrue(self._draft(u)['stale'])
        self.assertFalse(self._draft(u,'build')['stale'])
        self.assertFalse(self._draft(u)['stale'])

    def test_bulk_note_only_for_small_pasted_differences_in_one_month(self):
        self._pay_book('pasted_small',count=14,month='2026-09')
        self._pay_book('pasted_diff',count=14,month='2026-10',existing=True)
        u = self._pay_book(count=14,month='2026-12',existing=True)
        self._draft(u,'build')
        causes = {c['months'][0]:c for c in self._finish(u)['causes']}
        small, large = causes['2026-09'], causes['2026-10']
        self.assertTrue(small['bulkAllowed'])
        self.assertFalse(large['bulkAllowed'])
        with self.assertRaises(UserError):
            self._piece(u,'bulk',cause=large['id'],note='One note')
        run = self._piece(u,'bulk',cause=small['id'],note='Checked this month')
        self.assertEqual(run['checklist']['exceptions'],14)
        self.assertEqual(run['checklist']['left'],1)

    def test_pasted_month_matches_newest_rules(self):
        u = self._with_pasted_month()
        result = self._finish(u)
        self.assertEqual([m['matched'] for m in result['months']], [14,14])
        self.assertTrue(result['checklist']['ready'])
        self.assertFalse(result['months'][0]['typedMatches'])
        self.assertEqual(result['months'][1]['typedMatches'].count('Tax'), 1)

    def test_pasted_month_matches_accepted_rule(self):
        u = self._with_pasted_month('pasted_fit','unsupported_tax')
        tax = self._item('Tax')
        self.assertEqual(tax['suggestion']['matched_people'],14)
        self._draft(u,'accept',key=tax['key'])
        result = self._finish(u)
        self.assertEqual([m['matched'] for m in result['months']], [14,14])
        self.assertIn('Tax',result['months'][1]['typedMatches'])
        self.assertTrue(result['checklist']['ready'])

    def test_pasted_difference_accepts_a_note(self):
        u = self._with_pasted_month('pasted_diff')
        result = self._finish(u)
        self.assertEqual([m['matched'] for m in result['months']], [14,13])
        self.assertNotIn('Tax',result['months'][1]['typedMatches'])
        cause, = result['causes']
        self.assertEqual(cause['reason'], 'Your file used typed amounts that month.')
        detail, = self._piece(u,'cause',cause=cause['id'])['details']
        self.assertFalse(detail['failed'])
        run = self._piece(u,'exception',cause=cause['id'],line=detail['id'],note='Checked separately')
        self.assertTrue(run['checklist']['ready'])

    def test_two_typed_months_replay_after_accepting_rules(self):
        for n in range(12):
            self._employee('Person %s' % n, 'PP%s' % n)
        for m in (4,5):
            lines = ['Staff number,Basic pay,Allowance,Gross pay,Tax,Net pay']
            for n in range(12):
                pay = 5000+(n+20*m)*1000
                bonus = (n*n+m)*200
                lines.append(f'PP{n},{pay},{bonus},{pay+bonus},{pay//10},{pay+bonus-pay//10}')
            u,_ = self._save(('\n'.join(lines)+'\n').encode(), 'Pay.csv', '2026-0%d' % m)
            self._act(u,'confirm')
        self._draft(u,'build')
        self.assertEqual(self._item('Tax')['role'], 'deduction')
        for label in ('Gross pay','Tax','Net pay'):
            self._draft(u,'accept',key=self._item(label)['key'])
        summary = self._finish(u)
        self.assertEqual([m['matched'] for m in summary['months']], [12,12])
        self.assertEqual(summary['checklist']['matched'],24)
        self.assertTrue(summary['checklist']['ready'])
        self.assertFalse(summary['causes'])

    def test_two_roots_need_two_notes(self):
        u = self._pay_book('two')
        self._draft(u, 'build')
        result = self._finish(u)
        causes = {c['column']:c['id'] for c in result['causes']}
        self.assertEqual(set(causes), {'Tax', 'Net pay'})
        for name in ('Tax', 'Net pay'):
            detail, = self._piece(u, 'cause', cause=causes[name])['details']
            result = self._piece(u, 'exception', cause=causes[name], line=detail['id'], note=name)
            self.assertEqual(result['checklist']['ready'], name == 'Net pay')
        self.assertEqual(result['months'][0]['notes'], 1)
        self.assertEqual(result['checklist']['exceptions'], 1)
        self.assertFalse(self._piece(u, 'recheck')['restarted'])
        self.assertTrue(self._finish(u)['checklist']['ready'])

    def test_note_survives_fix_and_role_change(self):
        u = self._pay_book('mix')
        self._draft(u, 'build')
        result = self._finish(u)
        causes = {c['kind']:c['id'] for c in result['causes']}
        self.assertEqual(set(causes), {'typed','round'})
        self._piece(u, 'bulk', cause=causes['typed'], note='Agreed with the team')
        self._piece(u, 'use_fix', cause=causes['round'])
        for change in (False, True):
            if change:
                self._draft(u,'role',key=self._item('Tax')['key'],role='deduction')
            result = self._finish(u)
            self.assertTrue(result['checklist']['ready'])
            self.assertEqual(result['checklist']['exceptions'], 1)
            cause, = result['causes']
            self.assertEqual(self._piece(u,'cause',cause=cause['id'])['details'][0]['note'],
                             'Agreed with the team')
        self._act(u,'match',decisions={'4':0},note='Not an employee')
        self._draft(u,'copy')
        warning = self._piece(u)
        self.assertEqual(warning['lost'], 1)
        self.assertTrue(self.env['pb.cs.pay.replay'].sudo().browse(warning['id']).exists())
        self.manager.pay_review(u.id,u.revision,'replay',token=self._draft(u)['token'],run=warning['id'],discard=1)
        # Copy builds from the file again. Its original rounding gap is back.
        fresh = self._finish(u)
        self.assertFalse(fresh['checklist']['ready'])
        cause, = fresh['causes']
        self.assertEqual(cause['kind'],'round')
        self._piece(u,'use_fix',cause=cause['id'])
        self.assertTrue(self._finish(u)['checklist']['ready'])

    def test_fix_changes_typed_difference_and_drops_the_note(self):
        u = self._pay_book('mix_changed')
        self._draft(u,'build')
        causes = {c['kind']:c['id'] for c in self._finish(u)['causes']}
        self._piece(u,'bulk',cause=causes['typed'],note='Check this amount')
        self._piece(u,'use_fix',cause=causes['round'])
        result = self._finish(u)
        self.assertEqual(result['dropped'],1)
        self.assertEqual(result['checklist']['left'],1)
        self.assertFalse(result['checklist']['ready'])
        self.assertFalse(result['causes'][0]['saved'])

    def test_role_change_drops_a_changed_deduction_gap(self):
        u = self._pay_book()
        self._draft(u,'build')
        self._draft(u,'role',key=self._item('Tax')['key'],role='employer_cost')
        cause = next(c for c in self._finish(u)['causes'] if c['column'] == 'Total deductions')
        detail = self._piece(u,'cause',cause=cause['id'])['details'][0]
        self._piece(u,'exception',cause=cause['id'],line=detail['id'],note='Old total')
        self._draft(u,'role',key=self._item('Tax')['key'],role='deduction')
        self._draft(u,'role',key=self._item('Insurance')['key'],role='employer_cost')
        result = self._finish(u)
        self.assertEqual(result['dropped'],1)
        self.assertFalse(result['checklist']['ready'])

    def test_saved_note_can_be_changed_and_removed(self):
        u = self._pay_book('typed')
        self._draft(u,'build')
        cause, = self._finish(u)['causes']
        result = self._piece(u,'bulk',cause=cause['id'],note='Checked')
        card, = result['causes']
        self.assertEqual(card['remaining'],0)
        self.assertNotIn('details',result)
        saved, = card['saved']
        self.assertEqual(saved['who'],self.manager.env.user.name)
        self.assertTrue(saved['when'])
        changed = self._piece(u,'edit_note',cause=cause['id'],line=saved['key'],note='Agreed')
        saved, = changed['causes'][0]['saved']
        self.assertEqual(saved['text'],'Agreed')
        result = self._piece(u,'remove_note',cause=cause['id'],line=saved['key'])
        self.assertEqual(result['causes'][0]['remaining'],1)
        self.assertFalse(result['checklist']['ready'])

    def test_note_no_longer_needed(self):
        u = self._pay_book('round')
        self._draft(u, 'build')
        cause, = self._finish(u)['causes']
        line = self._piece(u,'cause',cause=cause['id'])['details'][0]
        self._piece(u,'exception',cause=cause['id'],line=line['id'],note='Rounding')
        self._piece(u,'use_fix',cause=cause['id'])
        self.assertEqual(self._finish(u)['dropped'],0)

    def test_months_settled_separately_and_exclusion_needs_reason(self):
        self._pay_book(month='2026-10')
        u = self._pay_book('round', month='2026-12', existing=True)
        self._draft(u,'build')
        result = self._finish(u)
        self.assertEqual([m['matched'] for m in result['months']], [0,12])
        self.assertEqual((result['checklist']['leftPeople'], result['checklist']['leftMonths']), (12,1))
        self.assertFalse(result['checklist']['ready'])
        with self.assertRaises(UserError):
            self._piece(u,'exclude',month='2026-12',note=' ')
        self._piece(u,'exclude',month='2026-12',note='Older rules')
        result = self._finish(u)
        self.assertTrue(result['checklist']['ready'])
        self.assertFalse(result['causes'])
        with self.assertRaises(UserError):
            self._piece(u,'exclude',month='2026-10',note='Skip')
        self._piece(u,'restore',month='2026-12')
        self.assertFalse(self._finish(u)['checklist']['ready'])

    def test_rate_each_month_and_latest_at_signoff(self):
        self._pay_book('rate',month='2026-10')
        u = self._pay_book('rate',month='2026-12',existing=True)
        page = self._draft(u,'build')
        periods = next(i['periods'] for i in page['items'] if i['label']=='Insurance')
        self.assertEqual([p['words'] for p in periods], ['8% of Basic pay','8.5% of Basic pay'])
        self.assertEqual(self._finish(u)['checklist']['matched'],24)
        self._piece(u,'sign')
        constants = self.plan.pay_scheme_id.rule_ids.filtered(lambda r: r.column_type == 'constant')
        self.assertEqual(constants.mapped('constant_value'),[.085])

    def test_sign_uses_older_fixed_rate_and_rejects_a_stale_confirmation(self):
        self._pay_book('rate',month='2026-10')
        u = self._pay_book('rate',month='2026-12',existing=True)
        self._draft(u,'build')
        self._finish(u)
        self._piece(u,'exclude',month='2026-12',note='Leave out the new rates')
        self._finish(u)
        with self.assertRaises(UserError):
            self._piece(u,'sign',month='2026-12')
        self._piece(u,'sign',month='2026-10')
        config = self.plan.pay_scheme_id
        self.assertIn('October 2026',config.name)
        self.assertEqual(config.rule_ids.filtered(lambda r:r.column_type=='constant').mapped('constant_value'),[.08])

    def test_monthly_inline_rules_and_sign_older_month(self):
        self._pay_book('inline', month='2026-10')
        u = self._pay_book('inline', month='2026-12', existing=True)
        page = self._draft(u,'build')
        periods = next(i['periods'] for i in page['items'] if i['label']=='Insurance')
        self.assertEqual([p['words'] for p in periods],['8% of Basic pay','8.5% of Basic pay'])
        self.assertEqual(self._finish(u)['checklist']['matched'],24)
        self._piece(u,'exclude',month='2026-12',note='Old rates only')
        self._finish(u)
        self._piece(u,'sign')
        scheme = self.plan.pay_scheme_id
        self.assertIn('October 2026',scheme.name)
        self.assertIn('8%',scheme.rule_ids.filtered(lambda r:r.name=='Insurance').excel_formula)

    def test_round_only_from_december(self):
        self._pay_book(month='2026-10')
        u = self._pay_book('round', month='2026-12', existing=True)
        self._draft(u,'build')
        cause, = self._finish(u)['causes']
        self.assertEqual(cause['fromMonth'],'2026-12')
        self._piece(u,'use_fix',cause=cause['id'])
        self.assertEqual(self._finish(u)['checklist']['matched'],24)
        self._piece(u,'exclude',month='2026-12',note='Older check')
        self._finish(u)
        self._piece(u,'sign')
        self.assertNotIn('ROUND',self.plan.pay_scheme_id.rule_ids.filtered(lambda r:r.name=='Tax').excel_formula)

    def test_round_only_until_october(self):
        self._pay_book('round',month='2026-10')
        u = self._pay_book(month='2026-12',existing=True)
        self._draft(u,'build')
        cause, = self._finish(u)['causes']
        self.assertEqual(cause['untilMonth'],'2026-10')
        self.assertFalse(cause['fromMonth'])
        self._piece(u,'use_fix',cause=cause['id'])
        self.assertEqual(self._finish(u)['checklist']['matched'],24)
        self._piece(u,'sign')
        self.assertNotIn('ROUND',self.plan.pay_scheme_id.rule_ids.filtered(lambda r:r.name=='Tax').excel_formula)

    def test_signed_refund(self):
        u = self._pay_book('refund')
        self._draft(u,'build')
        result = self._finish(u)
        self.assertTrue(result['checklist']['ready'], result)
        self.assertLess(result['months'][0]['totals'][1]['rebuilt'],0)

    def test_no_plan_write_during_wide_piece_and_deadline(self):
        from time import monotonic
        u = self._pay_book('wide',count=40)
        self._draft(u,'build')
        with patch.object(type(self.plan),'_lock_for_change',side_effect=AssertionError('Locked plan')):
            with patch.object(pay_replay,'SECONDS',0):
                empty = self._piece(u)
                self.assertEqual(empty['months'][0]['checked'],1)
            start = monotonic()
            part = self._piece(u)
            self.assertLess(monotonic()-start,pay_replay.SECONDS)
            self.assertGreater(part['months'][0]['checked'],0)

    def test_trial_always_checks_one_after_build(self):
        u = self._pay_book('round')
        self._draft(u,'build')
        cause, = self._finish(u)['causes']
        with patch.object(pay_replay,'SECONDS',0):
            self.assertEqual(self._piece(u,'try_fix',cause=cause['id'])['trial']['next'],1)
        with patch.object(pay_replay,'BUILD_SECONDS',0), self.assertRaisesRegex(UserError,'too many columns'):
            self._piece(u,'try_fix',cause=cause['id'])
        self.assertEqual(self._piece(u,'try_fix',cause=cause['id'])['trial']['next'],12)

    def test_partial_first_start_last_end(self):
        class Employee(dict):
            @property
            def _fields(self):
                return self
        for first, end, partial in ((date(2026,5,1),date(2026,5,31),False),
                                    (date(2026,4,1),None,False),(date(2026,5,3),None,True),
                                    (date(2026,3,1),date(2026,5,30),True)):
            emp = Employee(first_contract_date=first,contract_date_start=date(2026,5,6),contract_date_end=end)
            self.assertEqual(pay_replay._partial(emp,'2026-05'), partial)

    def _same_import_choices(self, wizard, requested=None):
        original = super(pay_sign.PayrollImport, wizard).get_defaults()['configs']
        choices = wizard.get_defaults()['configs']
        self.assertCountEqual(choices, original)
        active = wizard.env['hr.formula.config'].search([('company_id','=',wizard.env.company.id),
                                                       ('state','=','active')])
        self.assertEqual(choices,sorted(original,key=lambda c:c['id'] not in active.ids))
        if requested:
            self.assertIn(requested, [c['id'] for c in choices])

    def test_import_keeps_both_companies_and_named_drafts(self):
        env = self.plan.sudo().with_context(allowed_company_ids=[self.company.id,self.env.company.id]).env
        env['hr.formula.config'].create(dict(
            company_id=self.company.id, name='In use', country_code='VN', state='active'))
        for company in (self.company, self.env.company):
            scheme = env['hr.formula.config'].with_company(company).create(dict(
                company_id=company.id, name='Sample pay', country_code='VN', sequence=1, cycle_type='regular'))
            self._same_import_choices(env['pb.import.wizard'], scheme.id)

    def _contact_card(self):
        contact = self.plan.main_contact_id.with_user(self.client.env.user).sudo().with_company(self.company)
        return contact.plan_id._pay_contact(contact)

    def test_corrected_file_refreshes_sign_off_without_another_scheme(self):
        u = self._pay_book(month='2026-12')
        self._draft(u,'build')
        self._finish(u)
        self._piece(u,'sign')
        scheme = self.plan.pay_scheme_id
        before = self.plan.pay_signed_summary
        self.client.start_pack_action(u.id,u.revision,'remove_pay')
        u = self._pay_book('corrected', month='2026-12', existing=True)
        page = self._draft(u,'build')
        run = self._finish(u)
        self.assertTrue(page['signed']['changed'])
        self.assertFalse(self._contact_card()['signed'])
        counts = self._engine_counts()
        result = self.manager.pay_review(u.id,u.revision,'sign_again',token=page['token'],run=run['id'])
        self.assertTrue(result['reused'])
        self.assertFalse(result['draft']['signed']['changed'])
        self.assertEqual(self.plan.pay_scheme_id,scheme)
        self.assertEqual(self._engine_counts(),counts)
        current = self.plan.pay_signed_summary
        self.assertNotEqual(current['sources'],before['sources'])
        self.assertEqual(current['history'][-1]['sources'],before['sources'])
        self.assertEqual(current['checklist'],run['checklist'])
        self.assertTrue(self._contact_card()['signed'])

    def test_different_rate_in_replacement_file_makes_a_new_draft(self):
        u = self._pay_book(month='2026-12')
        self._draft(u,'build')
        self._finish(u)
        self._piece(u,'sign')
        original = self.plan.pay_scheme_id
        self.client.start_pack_action(u.id,u.revision,'remove_pay')
        u = self._pay_book('inline',month='2026-12',existing=True)
        self._draft(u,'build')
        self._finish(u)
        self._piece(u,'sign_again')
        self.assertNotEqual(original,self.plan.pay_scheme_id)
        self.assertEqual((original.state,self.plan.pay_scheme_id.state), ('draft','draft'))
        self.assertIn('8.5%',self.plan.pay_scheme_id.rule_ids.filtered(lambda r:r.name=='Insurance').excel_formula)

    def test_removing_note_invalidates_sign_off(self):
        self._pay_book('typed',month='2026-04')
        u = self._pay_book('typed',existing=True)
        self._draft(u,'build')
        cause, = self._finish(u)['causes']
        result = self._piece(u,'bulk',cause=cause['id'],note='Checked')
        group, = result['causes'][0]['saved']
        self.assertEqual(result['checklist']['exceptions'],2)
        self.assertEqual(group['count'],1)
        self._piece(u,'sign')
        self.assertTrue(self._contact_card()['signed'])
        response = self.manager.pay_review(u.id,u.revision,'remove_note',token=self._draft(u)['token'],
            run=result['id'],cause=cause['id'],line=group['key'])
        self.assertTrue(response['draft']['signed']['changed'])
        self.assertFalse(response['replay']['checklist']['ready'])
        self.assertFalse(self._contact_card()['signed'])

    def test_including_another_clean_month_requires_signing_again(self):
        self._pay_book(month='2026-10')
        u = self._pay_book(month='2026-12',existing=True)
        self._draft(u,'build')
        self._finish(u)
        self._piece(u,'exclude',month='2026-10',note='Older month')
        self._finish(u)
        self._piece(u,'sign')
        self.assertTrue(self._contact_card()['signed'])
        self._piece(u,'restore',month='2026-10')
        self.assertTrue(self._finish(u)['checklist']['ready'])
        self.assertTrue(self._draft(u)['signed']['changed'])
        self.assertFalse(self._contact_card()['signed'])

    def test_sign_only_once_and_no_side_effects(self):
        u = self._pay_book('typed')
        page = self._draft(u,'build')
        result = self._finish(u)
        with self.assertRaises(UserError):
            self._piece(u,'sign')
        self._piece(u,'bulk',cause=result['causes'][0]['id'],note='Agreed adjustment')
        for actor in (self.client,self.helper,self.ordinary,self.setup_manager):
            with self.assertRaises(AccessError):
                actor.pay_review(u.id,u.revision,'sign',token=page['token'],run=result['id'])
        self.manager.env.user.sudo().write({'company_ids':[Command.link(self.env.company.id)]})
        other = self.manager.with_context(allowed_company_ids=[self.env.company.id,self.company.id])
        with self.assertRaises(AccessError):
            other.pay_review(u.id,u.revision,'sign',token=page['token'],run=result['id'])
        before = self._engine_counts()
        self._piece(u,'sign')
        scheme = self.plan.pay_scheme_id
        self.assertEqual((scheme.state,scheme.company_id),('draft',self.company))
        self.assertIn('May 2026', scheme.name)
        self.assertEqual(self.plan.pay_signed_by,self.manager.env.user)
        self.assertTrue(self.plan.pay_signed_at)
        self.assertIn('Agreed adjustment',json.dumps(self.plan.pay_signed_summary))
        self.assertNotIn(4321,scheme.rule_ids.mapped('constant_value'))
        after = self._engine_counts()
        self.assertEqual(after['hr_formula_config'], before['hr_formula_config']+1)
        for name in before.keys()-{'hr_formula_config','hr_formula_rule','hr_formula_rate_table','hr_formula_rate_bracket'}:
            self.assertEqual(after[name],before[name],name)
        for action in ('sign','sign_again'):
            with self.assertRaises(UserError):
                self._piece(u,action)
        service = self.plan.with_company(self.company).sudo().env
        from odoo.addons.pb_import_advanced.models.formula_wizard import PbFormulaWizard
        from odoo.addons.pb_import_advanced.models.multisheet_wizard import PbMultisheetWizard
        for parent in (PbFormulaWizard, PbMultisheetWizard):
            wizard = service[parent._name]
            self.assertEqual(wizard.get_defaults(), parent.get_defaults(wizard))
        formula = service['pb.import.formula.wizard']
        self.assertEqual(formula.get_defaults(scheme.id), PbFormulaWizard.get_defaults(formula,scheme.id))
        self._same_import_choices(service['pb.import.wizard'])
        if 'hr.full.final.generate.wizard' in service:
            self.assertNotEqual(service['hr.full.final.generate.wizard']._default_formula_config(),scheme)
        old = scheme.read(['write_date','state','rule_ids'])
        page = self._draft(u,'role',key=self._item('Tax')['key'],role='deduction')
        self.assertTrue(page['signed']['changed'])
        with self.assertRaises(UserError):
            self._piece(u,'sign_again')
        self._finish(u)
        # Confirming the role a column already had is not a rule change.
        def sign_again():
            page = self.manager.pay_review(u.id)
            return self.manager.pay_review(u.id,u.revision,'sign_again',token=page['draft']['token'],run=page['replay']['id'])
        self.assertTrue(sign_again()['reused'])
        self.assertEqual(self.plan.pay_scheme_id,scheme)
        self.assertEqual(scheme.read(['write_date','state','rule_ids']),old)
        # An edit by the formula team must never pass as the checked version.
        scheme.rule_ids.filtered(lambda r: r.name == 'Tax').name = 'Income tax'
        old = scheme.read(['write_date','state','rule_ids'])
        self._draft(u,'role',key=self._item('Net pay')['key'],role='net')
        self._finish(u)
        self.assertTrue(sign_again()['renewed'])
        second = self.plan.pay_scheme_id
        self.assertNotEqual(second,scheme)
        self.assertEqual(second.state,'draft')
        self.assertEqual(scheme.read(['write_date','state','rule_ids']),old)
        self.client.start_pack_action(u.id,u.revision,'remove_pay')
        self.plan.unlink()
        self.assertEqual(len((second|scheme).exists()),2)

    def test_second_sign_request_with_the_same_page_is_refused(self):
        # The test server serves one request at a time on one cursor, so two truly
        # simultaneous requests cannot be made here. pay_review locks the plan and the
        # draft row before _sign_pay reads the sign-off, so a second request waits and
        # then meets exactly this state: the same page sent again after a sign-off.
        u = self._pay_book()
        page = self._draft(u,'build')
        run = self._finish(u)
        self._pay_login(self.manager)
        before = self._engine_counts()['hr_formula_config']
        args = dict(item=u.id, revision=u.revision, token=page['token'], run=run['id'], action='sign')

        def send(n):
            body = json.dumps(dict(jsonrpc='2.0', method='call', id=n, params=dict(
                model='pb.cs.plan', method='pay_review', args=[], kwargs=args)))
            return self.url_open('/web/dataset/call_kw/pb.cs.plan/pay_review', data=body,
                                 headers={'Content-Type':'application/json'}).json()

        replies = [send(1), send(2)]
        self.assertIn('result', replies[0])
        self.assertIn('already signed off', replies[1]['error']['data']['message'])
        self.assertEqual(self._engine_counts()['hr_formula_config'],before+1)

    def test_formula_team_can_open_edit_and_version(self):
        u = self._pay_book()
        self._draft(u,'build')
        self._finish(u)
        self._piece(u,'sign')
        config = self.plan.pay_scheme_id
        actor = self.manager.env.user
        actor.sudo().write({'group_ids':[Command.link(self.env.ref('pb_hr_payroll_formula.group_formula_manager').id)]})
        self.assertEqual(self._draft(u)['signed']['id'],config.id)
        studio = self.manager.env['pb.formula.studio']
        self.assertFalse(studio.get_studio_data(config.id).get('empty'))
        rule = config.rule_ids.filtered(lambda r:r.name == 'Tax')
        old = rule.excel_formula
        revised = '=ROUND(%s,0)' % old[1:]
        self.assertTrue(studio.save_formula(rule.id,revised)['ok'])
        history = studio.get_rule_history(rule.id)
        self.assertEqual(history['current']['excel_formula'],revised)
        self.assertEqual(history['versions'][0]['excel_formula'],old)

    def test_live_sign_off_refused(self):
        u = self._pay_book()
        page = self._draft(u,'build')
        result = self._finish(u)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live','1')
        with self.assertRaises(UserError):
            self.admin.pay_review(u.id,u.revision,'sign',token=page['token'],run=result['id'])
        self.assertFalse(self.plan.pay_scheme_id)

    def _pay_login(self, actor):
        self.authenticate(None,None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(login=actor.env.user.login,password=self.password,
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0],redirect='/client-setup'))

    def test_money_stays_money_through_sign_off(self):
        u = self._pay_book('formats',count=40)
        self._draft(u,'build')
        self.assertEqual(self._finish(u)['checklist']['matched'],40)
        self._piece(u,'sign')
        for rule in self.plan.pay_scheme_id.rule_ids:
            self.assertEqual(rule.number_format,'currency',rule.name)

    def test_signed_scheme_product_totals(self):
        u = self._pay_book()
        self._draft(u,'build')
        self._finish(u)
        self._piece(u,'sign')
        config = self.plan.pay_scheme_id.with_company(self.company)
        inputs = {r.code: {'Basic pay':2030,'Allowance':100}[r.name]
                  for r in config.rule_ids if r.column_type == 'input'}
        values = pay_replay._evaluate_config_overlay(config, inputs, {}, {})
        self.assertTrue(all(config.rule_ids.mapped('component_type')))
        # Copy the pay engine's line fields into an in-memory slip only.
        slip = config.env['hr.payslip'].new(dict(company_id=self.company.id, line_ids=[
            Command.create(dict(code=r.code,name=r.name,amount=values[r.code],quantity=1,rate=100,
                component_type=r.component_type,component_detail=r.net_role_detail,pay_role=r.net_role))
            for r in config.rule_ids]))
        totals = slip.line_ids.pb_pay_totals()
        for key,amount in dict(gross=2130,deductions=375.4,net=1754.6).items():
            self.assertAlmostEqual(totals[key],amount,places=2)

    def test_fixed_allowance_can_equal_one_basic_salary(self):
        u = self._pay_book('fixed_salary')
        self._draft(u,'build')
        self.assertTrue(self._finish(u)['checklist']['ready'])
        self._piece(u,'sign')
        # The engine's eight-decimal field may keep binary noise.
        self.assertIn(11000000.0,[round(v,4) for v in self.plan.pay_scheme_id.rule_ids.mapped('constant_value')])

    def test_same_allowance_as_one_salary(self):
        u = self._pay_book('equal')
        self._draft(u,'build')
        if self._item('Allowance')['state'] == 'waiting':
            self._draft(u,'accept',key=self._item('Allowance')['key'])
        self.assertTrue(self._finish(u)['checklist']['ready'])
        self._piece(u,'sign')
        self.assertIn(100,self.plan.pay_scheme_id.rule_ids.mapped('constant_value'))

    def test_analyst_mode_removes_pay_owner_access(self):
        u = self._pay_book('typed')
        self._draft(u,'build')
        self._finish(u)
        owner = self.plan.area_ids.filtered(lambda a: a.area_id == self.env.ref('pb_client_setup.area_pay'))
        contact = self.env['pb.cs.contact'].search([('user_id','=',self.helper.env.uid)]).with_user(
            self.helper.env.user).sudo().with_company(self.company)
        owner.owner_id = contact
        plan = contact.plan_id
        question = plan._pay_contact(contact,people=True)['questions'][0]['id']
        self.plan.mode = 'analyst'
        self.assertFalse(plan._pay_contact(contact)['questions'])
        with self.assertRaises(AccessError):
            plan._pay_contact(contact,people=True)
        with self.assertRaisesRegex(AccessError,'Your analyst'):
            plan._pay_contact(contact,question=question,answer='yes')

    def test_contact_waits_for_the_team_until_a_check_exists(self):
        u = self._pay_book()
        self.assertTrue(self._contact_card()['reading'])
        self.assertNotIn('Check pay again', str(self._contact_card()))
        self._draft(u,'build')
        self.assertTrue(self._contact_card()['reading'])
        self._finish(u)
        card = self._contact_card()
        self.assertFalse(card['reading'])
        self.assertIn('12 of 12 people match',card['counts'][0])

    def test_contact_only_sees_unanimous_shared_amounts_with_ten_matches(self):
        lines = ['Staff number,Allowance']
        for n in range(20):
            self._employee('Person %s' % n, 'SH%s' % n)
            lines.append('SH%s,%s' % (n,800000 if n != 19 else 900000))
        for count, month in [(9,'2026-04'), (10,'2026-05'), (20,'2026-06')]:
            u, _ = self._save(('\n'.join(lines[:count+1])+'\n').encode(), 'Shared.csv', month)
            self._act(u,'confirm')
            self._draft(u,'build')
            card = self._contact_card()
            accepted = [q['choices']['accept'] for q in card['questions'] if 'accept' in q['choices']]
            if count == 10:
                self.assertEqual(self._item('Allowance')['suggestion']['matched_people'],10)
                self.assertIn('800,000',str(accepted))
            else:
                self.assertFalse(accepted)
                self.assertNotIn('800000',str(card).replace(',',''))
                self.assertNotIn('900000',str(card).replace(',',''))

    def test_contact_settlement_and_signed_file_removed(self):
        older = self._pay_book(month='2026-04')
        u = self._pay_book('typed',existing=True)
        self._draft(u,'build')
        result = self._finish(u)
        contact = self.plan.main_contact_id.with_user(self.client.env.user).sudo().with_company(self.company)
        plan = contact.plan_id
        question = next(q for q in plan._pay_contact(contact)['questions'] if 'yes' in q['choices'])
        self._piece(u,'bulk',cause=result['causes'][0]['id'],note='Private reason')
        card = plan._pay_contact(contact)
        self.assertIn(question['text'],card['settled'])
        self.assertNotIn('Private reason',json.dumps(card))
        self.assertIn('12 of 12 people match or have a note',card['counts'][0])
        with self.assertRaises(AccessError):
            plan._pay_contact(contact,question=question['id'],answer='yes')
        self._piece(u,'sign')
        scheme = self.plan.pay_scheme_id
        self.assertTrue(plan._pay_contact(contact)['signed'])
        signed = self.admin.pay_review(u.id)['draft']['signed']
        self.assertEqual(bool(signed['id']),scheme.with_user(self.admin.env.user).has_access('read'))
        self.assertEqual(signed['name'],scheme.name)
        self.client.start_pack_action(u.id,u.revision,'remove_pay')
        self.assertTrue(self._draft(older)['signed']['changed'])
        self.assertTrue(scheme.exists())
        card = plan._pay_contact(contact)
        self.assertFalse(card['signed'])
        self.assertEqual(len(card['counts']),1)
        self.assertIn('April 2026',card['counts'][0])

    def test_pay_card_people_scoped_and_answer_without_reload(self):
        u = self._pay_book('typed')
        self._draft(u,'build')
        self._finish(u)
        self._pay_login(self.helper)
        page = self.url_open('/client-setup')
        self.assertIn('11 of 12 people match for May 2026',page.text)
        self.assertIn('1 person has a typed amount',page.text)
        self.assertNotIn('4321',page.text)
        self.assertNotIn('Person 4',page.text)
        self.assertEqual(self.url_open('/client-setup/pay?people=1').status_code,403)
        ask = self.env['pb.cs.pay.ask'].sudo().search([('draft_id','=',self.plan.pay_draft_id.id),('kind','=','typed')])
        with self.assertRaises(AccessError):
            ask.with_user(self.helper.env.user).read(['text'])
        token = html.fromstring(page.content).xpath('//input[@name="csrf_token"]/@value')[0]
        reply = self.url_open('/client-setup/pay', data=dict(question=ask.id,answer='yes',csrf_token=token),
                              headers={'X-Pay-Card':'1'})
        self.assertEqual(reply.status_code,200)
        self.assertIn('id="client-pay"',reply.text)
        self.assertIn('Thanks. Your Payobook team can see your answer.',reply.text)
        self.assertNotIn('Person 4',reply.text)
        ask.invalidate_recordset()
        self.assertTrue(ask.answered_by and ask.answered_at)
        self.assertIn(ask.answer,self.manager.pay_review(u.id)['replay']['causes'][0]['replies'])
        self.plan.area_ids.filtered(lambda a: a.area_id == self.env.ref('pb_client_setup.area_pay')).owner_id = ask.answered_by
        for actor in (self.helper,self.client):
            self._pay_login(actor)
            response = self.url_open('/client-setup/pay?people=1')
            self.assertIn('Person 4',response.text)
            self.assertIn('Worked out by Payobook',response.text)
            self.assertEqual(response.headers['Cache-Control'],'no-store')
        self._pay_login(self.manager)
        self.assertEqual(self.url_open('/client-setup/pay?people=1').status_code,403)
        self.assertEqual(self.url_open('/bizapp/client-setup-pay').status_code,200)

    def test_contact_question_choices_and_unchecked_answers(self):
        for n in range(12):
            self._employee('Person %s' % n,'W%s' % n)
        lines = ['Staff number,Basic pay,Meal allowance,Tax,Fuel'] + [
            'W%d,%d,300,%d,%d' % (n,1000+n*100,100+n*10,n*n) for n in range(12)]
        u,_ = self._save(('\n'.join(lines)+'\n').encode())
        self._act(u,'confirm')
        self._draft(u,'build')
        contact = self.plan.main_contact_id.with_user(self.client.env.user).sudo().with_company(self.company)
        plan = contact.plan_id
        asks = self.env['pb.cs.pay.ask'].sudo()
        for label,kind,value in [('Meal allowance','rule','accept'),('Fuel','role','earning')]:
            q = asks.search([('draft_id','=',plan.pay_draft_id.id), ('component','=',self._item(label)['key']),
                             ('kind','=',kind), ('answer','=',False)])
            self.assertTrue(q)
            plan._pay_contact(contact,question=q.id,answer=value)
            self.assertTrue(q.answer)
            with self.assertRaises(AccessError):
                plan._pay_contact(contact,question=q.id,answer=value)
        changes = self._draft(u)['answers']
        self.assertEqual({a['change']['column'] for a in changes},{'Fuel','Meal allowance'})
        self.assertTrue(all(a['who'] and a['when'] and a['change']['old'] != a['change']['new'] for a in changes))
        self.assertEqual(self._item('Fuel')['role'],'earning')
        self.assertEqual(self._item('Meal allowance')['value'],300)
        saved = self.env['pb.cs.answer'].sudo().search([('plan_id','=',self.plan.id),('fill_upload_id','=',u.id)])
        retired = self.env.ref('pb_client_setup.q_ns_12')
        self.assertEqual(retired.retired_into.bank_key, 'PY-13')
        self.assertNotIn(retired, self.plan._plan_questions())
        self.assertEqual(set(saved.question_id.mapped('bank_key')),{'PY-06','PY-07','PY-08','PY-13'})
        self.assertTrue(all(a._start_unchecked() for a in saved))
        self.assertNotIn('Person ',json.dumps(saved.mapped('value')))
        kept = saved.filtered(lambda a: a.question_id.bank_key == 'PY-06')
        kept.sheet_revision = 0
        original = kept.value
        self.client.start_pack_action(u.id,u.revision,'remove_pay')
        self.assertEqual(kept.exists().value,original)
        self.assertFalse((saved-kept).exists())

    def test_answer_without_a_change_keeps_the_check(self):
        for n in range(12):
            self._employee('Person %s' % n,'X%s' % n)
        lines = ['Staff number,Basic pay,Paid leave days,Fuel'] + ['X%d,%d,%d,%d' % (n,1000+n*100,n%3,n*n) for n in range(12)]
        u,_ = self._save(('\n'.join(lines)+'\n').encode())
        self._act(u,'confirm')
        self._draft(u,'build')
        contact = self.plan.main_contact_id.with_user(self.client.env.user).sudo().with_company(self.company)
        draft = contact.plan_id.pay_draft_id
        asks = self.env['pb.cs.pay.ask'].sudo().search([('draft_id','=',draft.id),('kind','=','role')])
        # Days never add to pay, so nobody is asked about them.
        self.assertEqual(asks.component,self._item('Fuel')['key'])
        before = (draft.revision,draft.fingerprint)
        page = contact.plan_id._pay_contact(contact,question=asks.id,answer='info')
        self.assertTrue(asks.answer and page['saved'])
        self.assertEqual((draft.revision,draft.fingerprint),before)
        self.assertNotIn(asks.id,[q['id'] for q in page['questions']])

    def test_fixed_working_days_use_only_an_unambiguous_target(self):
        config = self.env['hr.formula.config'].sudo().with_company(self.company).create(dict(
            company_id=self.company.id, name='Monthly', country_code='VN', state='draft'))
        workspace = config.application_source_workspace()
        config.application_save_sources(workspace['stamp'], dict(application_data_enabled=True,
            application_effective_from='2026-01-01', fixed_standard_days=0), [])
        for n in range(12):
            self._employee('Person %s' % n,'WD%s' % n)
        rows = ['Staff number,Basic pay,Working days'] + [f'WD{n},{n*1000+3200},22' for n in range(12)]
        u,_ = self._save(('\n'.join(rows)+'\n').encode())
        self._act(u,'confirm')
        saved = self.env['pb.cs.answer'].sudo().search([('plan_id','=',self.plan.id),
            ('question_id.bank_key','=','AT-06')])
        self.assertTrue(saved._start_unchecked())
        self.assertEqual(saved.value['rows'], [dict(scheme_id=config.id,standard_day_basis='fixed',fixed_standard_days=22)])
        self.assertFalse(config.fixed_standard_days)
        rows[-1] = 'WD11,14200,20'
        next_month,_ = self._save(('\n'.join(rows)+'\n').encode(),month='2026-06')
        self._act(next_month,'confirm')
        self.assertFalse(saved.exists())

    def test_another_company_contact_cannot_read_or_answer(self):
        u = self._pay_book('typed')
        self._draft(u,'build')
        self._finish(u)
        other = self.env['res.company'].create(dict(name='Other Works'))
        plan = self.env['pb.cs.plan'].with_company(other)._admin_plan()
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Visitor', login='pay-visitor@example.invalid', lang='en_US', password=self.password,
            company_id=other.id, company_ids=[Command.set(other.ids)],
            group_ids=[Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]))
        plan.main_contact_id = self.env['pb.cs.contact'].create(dict(
            plan_id=plan.id, email=user.login,name=user.name,user_id=user.id))
        ask = self.env['pb.cs.pay.ask'].sudo().search([('draft_id','=',self.plan.pay_draft_id.id)],limit=1)
        self._pay_login(plan.with_user(user))
        page = self.url_open('/client-setup/pay?people=1')
        self.assertNotIn('Person 4',page.text)
        self.assertNotIn('id="client-pay"',page.text)
        token = html.fromstring(page.content).xpath('//input[@name="csrf_token"]/@value')[0]
        response = self.url_open('/client-setup/pay',data=dict(csrf_token=token,question=ask.id,answer='yes'))
        self.assertIn(response.status_code,(403,409))
        self.assertFalse(ask.answer)

    def test_contact_questions_follow_the_current_language(self):
        u = self._pay_book('typed')
        self._draft(u,'build')
        for lang in ('vi_VN','id_ID'):
            self.env['res.lang']._activate_lang(lang)
            contact = self.plan.main_contact_id.with_user(self.client.env.user).sudo().with_company(self.company)
            card = contact.plan_id.with_context(lang=lang)._pay_contact(contact)
            question = next(q for q in card['questions'] if 'yes' in q['choices'])
            self.assertNotIn('Is that on purpose?', question['text'])
            self.assertNotIn('4321',json.dumps(card))

    def test_pay_help_rejects_other_roles_before_opening_a_transaction(self):
        self.plan.analyst_id = self.ordinary.env.user
        model = type(self.plan)
        with patch.object(model, '_payai_transaction', side_effect=AssertionError('Unexpected read')):
            for service in (self.client, self.helper, self.ordinary, self.setup_manager, self.manager):
                for cause in (None, 1):
                    with self.assertRaises(AccessError):
                        service.pay_file_help(1, 1, 'test', cause=cause, run=1)
            with self.assertRaises(AccessError):
                self.admin.with_context(allowed_company_ids=self.env.company.ids).pay_file_help(1, 1, 'test')
            self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', '1')
            with self.assertRaises(AccessError):
                self.admin.pay_file_help(1, 1, 'test')

    def test_pay_help_off_only_checks_for_history(self):
        u, _ = self._save()
        self.admin.save_payai_settings(dict(self.plan._payai_settings(), enabled=False))
        self.assertTrue(self.plan.payai_off)
        self.admin.pay_review(u.id)

        def count():
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            self.assertFalse(self.admin.pay_review(u.id)['payai'])
            return self.env.cr.sql_log_count - before

        with patch.object(type(self.plan), '_pay_help_panel', return_value=None):
            baseline = count()
        with patch.object(type(self.plan), '_connection', side_effect=AssertionError('Unexpected connection')):
            self.assertEqual(count(), baseline + 1)

    def test_pay_help_preview_setting_reservation_and_explicit_role(self):
        for n in range(3):
            self._employee('Example %s' % n, 'X%s' % n)
        u, _ = self._save(b'Staff number,Basic pay,Fuel\nX0,700001,21\nX1,700002,23\nX2,700003,25\n')
        self._act(u, 'confirm')
        draft = self._draft(u, 'build')
        key = self._item('Fuel')['key']
        self.assertTrue(self._item('Fuel')['review_role'])
        args = (u.id, u.revision, draft['token'])
        reply = json.dumps(dict(columns=[dict(column='C', sentence='This may cover travel.',
                                              role='earning', item='allowance')]))
        model = type(self.plan)
        # Keep these fixtures on the test cursor. The separate reservation
        # and unlocked provider are exercised by the shared concurrency suite.
        with (patch.object(model, '_payai_transaction', lambda service, fn: fn(service)),
              patch.object(model, '_connection', return_value=True),
              patch.object(model, '_request_reading', return_value=reply) as provider):
            self.assertFalse(self.manager.pay_review(u.id)['payai'])
            first = self.admin.pay_file_help(*args)['preview']
            self.assertNotIn('700001', first['text'])
            self.admin.save_payai_settings(dict(self.plan._payai_settings(), mode='hidden', setup=2))
            next_preview = self.admin.pay_file_help(*args, approval=first['approval'])['preview']
            self.assertTrue(next_preview['changed'])
            self.assertNotIn('700001', next_preview['text'])
            self.assertIn('"rows": []', next_preview['text'])
            provider.assert_not_called()
            result = self.admin.pay_file_help(*args, approval=next_preview['approval'])
            self.assertEqual(result['suggestions'][key]['role'], 'earning')
            self.assertTrue(self._item('Fuel')['review_role'])
            self.assertEqual(result['left'], 1)
            messages = provider.call_args.args[-1].messages()
            self.assertEqual(next_preview['text'], '\n'.join(m['content'] for m in messages))
            audit = self.env['pb.cs.read'].sudo().browse(result['history'][0]['id'])
            self.assertEqual((audit.pay_file, audit.pay_mode, audit.pay_bytes, audit.requested_by),
                             (u.id, 'hidden', next_preview['size'], self.admin.env.user))
            self.assertTrue(audit.pay_digest and not audit.explanation)
            self.assertTrue(result['history'][0]['ok'])
            new = self.admin.pay_file_help(*args, approval=next_preview['approval'])['preview']
            provider.assert_called_once()
            provider.return_value = None
            failed = self.admin.pay_file_help(*args, approval=new['approval'])
            self.assertTrue(failed['error'])
            self.assertEqual(failed['left'], 1)
            self.assertFalse(failed['history'][0]['ok'])
            self.assertTrue(failed['history'][0]['unreachable'])
            provider.return_value = 'No valid columns here.'
            preview = self.admin.pay_file_help(*args)['preview']
            rejected = self.admin.pay_file_help(*args, approval=preview['approval'])
            self.assertIn('used one read', rejected['error'])
            self.assertEqual(rejected['left'], 0)
            self.assertFalse(rejected['history'][0]['ok'])
            self.assertFalse(rejected['history'][0]['unreachable'])
            self.admin.save_payai_settings(dict(self.plan._payai_settings(), enabled=False))
            self.assertEqual(self.admin.pay_review(u.id)['payai'], dict(left=0, history=rejected['history']))
            self.assertFalse(self.manager.pay_review(u.id)['payai'])
            self.admin.pay_review(u.id, u.revision, 'role', key=key, role='earning', token=draft['token'])
            self.assertFalse(self._item('Fuel')['review_role'])
            self.assertEqual(self._item('Fuel')['role'], 'earning')

    def test_pay_help_difference_is_text_only_and_uses_the_shared_limit(self):
        u = self._pay_book('round')
        draft = self._draft(u, 'build')
        summary = self._finish(u)
        cause, = summary['causes']
        args = dict(item=u.id, revision=u.revision, token=draft['token'], run=summary['id'], cause=cause['id'])
        before = self.plan.pay_draft_id.fingerprint
        model = type(self.plan)
        self.admin.save_payai_settings(dict(self.plan._payai_settings(), setup=1))
        with (patch.object(model, '_payai_transaction', lambda service, fn: fn(service)),
              patch.object(model, '_connection', return_value=True),
              patch.object(model, '_request_reading', return_value='{"reason":"round","fix":"limit"}') as provider):
            preview = self.admin.pay_file_help(**args)['preview']
            provider.assert_not_called()
            result = self.admin.pay_file_help(**args, approval=preview['approval'])
            self.assertIn('round', result['text'])
            self.assertNotIn('limit', result['text'])
            self.assertEqual(self.plan.pay_draft_id.fingerprint, before)
            self.assertEqual(result['left'], 0)
            self.assertTrue(self.admin.pay_file_help(**args)['error'])
            provider.assert_called_once()
