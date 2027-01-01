"""Pay reading, private storage and company boundaries. All data is invented."""
from datetime import date, datetime
from unittest.mock import patch
from ..models import pay_draft, pay_replay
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
            'ir_cron_trigger', 'bus_bus', 'hr_contract')}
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

    def _pay_book(self, case='clean', count=12, month='2026-05', matched=None):
        from zipfile import ZipFile, ZIP_DEFLATED
        from lxml import etree
        book = Workbook()
        sheet = book.active
        sheet.append(['Staff number','Basic pay','Allowance','Gross pay','Tax','Insurance','Total deductions','Net pay'])
        other = book.create_sheet('Extra')
        other.append(['Name','Amount'])
        saved = {}
        for i in range(2, count+2):
            if matched is None or i < 2+matched:
                self._employee('Person %s' % i, 'PAY%s' % i)
            basic = i*1000+30
            gross = basic+100
            expression = '=B%d+C%d' % (i,i)
            other.append(['Private person %s' % i, 1234567+i])
            if case == 'individual' or case == 'one' and i == 2:
                expression = '=B%d+%d' % (i,1234567+i)
                gross = basic+1234567+i
            if case == 'external':
                expression = '=B%d*0+Extra!$B$%d' % (i,i)
                gross = 1234567+i
            tax_rule, tax = '=D%d*10%%' % i, gross/10
            if case == 'round':
                tax = round(tax,-1)
            if case == 'typed' and i == 4:
                tax_rule = tax = 4321
            if case == 'error':
                tax_rule, tax = '=D%d/0' % i, 0
            insurance = basic*.08
            sheet.append(['PAY%s' % i, basic, 100, expression, tax_rule, '=B%d*8%%' % i,
                          '=E%d+F%d' % (i,i), '=D%d-G%d' % (i,i)])
            for col, v in zip('DEFGH', [gross,tax,insurance,tax+insurance,gross-tax-insurance]):
                if col != 'E' or isinstance(tax_rule,str):
                    saved[col+str(i)] = v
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
        self.assertIn('draft pay scheme built from it',form.text_content())
        self.assertIn('Changing the month clears',form.text_content())
        values = dict(form.fields)
        values.update(action='remove_pay',remove_check='file')
        self.assertEqual(self.url_open(START+'/check',data=values).status_code,409)
        self.assertTrue(self.plan.pay_draft_id)
        values['remove_check'] = 'draft'
        self.assertIn('We removed the file and the draft',self.url_open(START+'/check',data=values).text)
        self.assertFalse(self.plan.pay_draft_id)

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
        self.assertEqual(summary['checklist']['matched'],12)
        self.assertTrue(summary['checklist']['ready'])
        self.assertFalse(summary['causes'])
