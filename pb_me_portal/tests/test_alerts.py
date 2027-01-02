"""Employee-only reads, event boundaries and delivery without a push service."""
import ast
import base64
import json
import secrets
from contextlib import nullcontext
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import polib
import requests
from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import BaseCase, TransactionCase, tagged
from odoo.tools.translate import xml_translate

from ..models import alert_push
from ..models.alerts import EmployeeAlert
from ..models.alert_scan import BASELINE, SINCE, AlertScan
from .test_portal_accounts import _make_share


def subscription():
    def encode(raw):
        return base64.urlsafe_b64encode(raw).decode().rstrip('=')
    return dict(endpoint='https://fcm.googleapis.com/' + secrets.token_urlsafe(),
                p256dh=encode(bytes([4]) + secrets.token_bytes(64)), auth=encode(secrets.token_bytes(16)))


class TestAlertAssets(BaseCase):

    def test_undated_shift(self):
        for new in (True, False):
            row = Mock(kind='shift', date_from=False, label=False, new_shift=new)
            row.env._.side_effect = lambda text, *args: text % args
            self.assertEqual(EmployeeAlert._sentence(row, {}), 'Your shift changed')

    def test_validation(self):
        args = subscription()
        self.assertTrue(alert_push.valid_subscription(**args))
        for bad in [dict(endpoint=url) for url in (
                'http://fcm.googleapis.com/p', 'https://example.org/p', 'https://fcm.googleapis.com.example.org/p',
                'https://a..notify.windows.com/p',
                'https://user@fcm.googleapis.com/p', 'https://web.push.apple.com/', None)] + [
                {'auth': args['p256dh']}, {'p256dh': args['auth']}, {'auth': 1}]:
            self.assertFalse(alert_push.valid_subscription(**(args | bad)))

    def test_only_create_keys_when_both_missing(self):
        params, core = Mock(), Mock()
        env = {'ir.config_parameter': params, 'mail.push.device': core}
        creator = core.sudo.return_value.get_web_push_vapid_public_key
        public, private = secrets.token_urlsafe(), secrets.token_urlsafe()
        for a, b, expected in ((public, private, public), (public, False, False), (False, private, False)):
            params.sudo.return_value.get_param.side_effect = [a, b]
            self.assertEqual(alert_push.PushDevice._public_key(SimpleNamespace(env=env)), expected)
            creator.assert_not_called()
        params.sudo.return_value.get_param.side_effect = [False, False]
        self.assertEqual(alert_push.PushDevice._public_key(SimpleNamespace(env=env)), creator.return_value)
        creator.assert_called_once_with()

    def test_response_handling(self):
        with alert_push.DeliverySession() as session:
            for code in (201, 404, 410, 500):
                with patch.object(requests.Session, 'post', return_value=SimpleNamespace(status_code=code)) as send:
                    if code == 201:
                        self.assertEqual(session.post('https://example.org').status_code, 201)
                    else:
                        error = alert_push.DeviceUnreachableError if code in (404, 410) else requests.RequestException
                        with self.assertRaises(error):
                            session.post('https://example.org')
                    self.assertFalse(send.call_args.kwargs['allow_redirects'])
                    self.assertEqual(send.call_args.kwargs['headers']['TTL'], str(8 * 3600))

    def test_words(self):
        root = Path(__file__).resolve().parents[1]
        terms = {"You have a new alert.", "Alerts turned on"}
        for template in etree.parse(str(root / 'views/alerts.xml')).findall('template'):
            xml_translate(lambda s: terms.add(s) or s, etree.tostring(template, encoding='unicode'))
        for call in ast.walk(ast.parse((root / 'models/alerts.py').read_text())):
            if isinstance(call, ast.Call) and (getattr(call.func, 'id', '') == '_' or getattr(call.func, 'attr', '') == '_'):
                terms.add(call.args[0].value)
        self.assertGreaterEqual(len(terms), 30)
        for locale in ('vi_VN', 'id_ID'):
            entries = {e.msgid: e.msgstr for e in polib.pofile(str(root / f'i18n/{locale}.po')) if e.msgstr}
            self.assertFalse(terms - entries.keys(), terms - entries.keys())
            for term in terms:
                self.assertEqual(term.count('%s'), entries[term].count('%s'))
                self.assertNotRegex(term + entries[term], r'(?i)\b(odoo|payobook|amount|salary|wage)\b|%[df]')

    def test_leave_sent_back_and_notice_subject(self):
        today = fields.Date.today()
        leave = SimpleNamespace(id=1, state='refuse', request_date_from=today, request_date_to=today)
        refused = AlertScan._event(None, 'leave', leave, None, None)
        leave.pb_sent_back = True
        returned = AlertScan._event(None, 'leave', leave, None, None)
        self.assertEqual((refused['kind'], returned['kind']), ('leave_no', 'leave_back'))
        self.assertNotEqual(refused['key'], returned['key'])
        post = SimpleNamespace(id=2, active=True, state='sent', subject='New hours', body_html='Private body')
        notice = AlertScan._event(None, 'notice', SimpleNamespace(id=3, post_id=post), None, None)
        self.assertEqual(notice['label'], post.subject)
        self.assertNotIn(post.body_html, str(notice))

    def test_full_batches_are_revisited_in_the_same_run(self):
        class Env(dict):
            context = {'ir_cron_progress_id': 1}
            cr = SimpleNamespace(savepoint=nullcontext)

        params, cron = Mock(), Mock()
        params.sudo.return_value.get_param.return_value = fields.Datetime.to_string(fields.Datetime.now())
        cron._commit_progress.return_value = 60
        env = Env({'ir.config_parameter': params, 'ir.cron': cron, 'hr.leave': True, 'hr.payslip': True})
        left = {'payslip': 4500, 'leave': 1}

        def scan(source, model, stamp, src, since, limit, position):
            count = min(limit, left[source])
            left[source] -= count
            return count, (since, (position[1] if position else 0) + count)

        scanner = Mock(env=env, _scan_source=scan)
        scanner._sources.return_value = [('payslip', 'hr.payslip', 'write_date', None),
                                         ('leave', 'hr.leave', 'write_date', None)]
        AlertScan._cron_scan(scanner)
        self.assertEqual(left, {'payslip': 0, 'leave': 0})
        progress = cron._commit_progress.call_args_list
        self.assertEqual(sum(call.args[0] for call in progress), 4501)
        self.assertTrue(all(call.kwargs['remaining'] for call in progress[:-1]))
        self.assertEqual(progress[-1].kwargs['remaining'], 0)

    def test_scan_window_and_empty_source(self):
        class Env(dict):
            context = {}
            cr = Mock(savepoint=nullcontext)

        params = Mock()
        now = fields.Datetime.now()
        params.sudo.return_value.get_param.return_value = fields.Datetime.to_string(now - timedelta(days=120))
        model = Mock()
        env = Env({'ir.config_parameter': params, 'hr.shift.planning': model})
        scanner = Mock(env=env)
        source = ('shift', 'hr.shift.planning', 'write_date', None)
        scanner._sources.return_value = [source]
        scanner._scan_source.return_value = (0, None)
        with patch.object(fields.Datetime, 'now', return_value=now):
            for daily, window in [(True, timedelta(days=90)), (False, timedelta(hours=1))]:
                scanner._cleanup_alerts.return_value = daily
                AlertScan._cron_scan(scanner)
                scanner._scan_source.assert_called_with(*source, now - window, 200, None)
        table = model.sudo.return_value.with_context.return_value
        table._table = 'hr_shift_planning'
        env.cr.fetchone.return_value = None
        self.assertEqual(AlertScan._scan_source(scanner, *source, now, 200), (0, None))
        self.assertIn('"write_date" >= %s LIMIT 1', env.cr.execute.call_args.args[0].code)
        table._search.assert_not_called()

    def test_decision_boundaries_and_return_attempts(self):
        scanner = Mock()
        scanner.with_context.return_value._event.side_effect = lambda *args: AlertScan._event(None, *args)
        now = fields.Datetime.now()
        since = now - timedelta(days=2)
        company = SimpleNamespace(id=1, pbme_alerts_on=True, pbme_alerts_since=False)
        user = SimpleNamespace(id=2, active=True, lang='en_US', create_date=now)
        employee = SimpleNamespace(active=True, company_id=company, user_id=user)
        rec = SourceRow(id=3, _name='hr.leave', employee_id=employee, state='refuse', pb_sent_back=True,
                        request_date_from=now.date(), request_date_to=now.date(), write_date=now - timedelta(hours=1))

        def prepare(previous=None, attempt=10):
            return AlertScan._prepare_alert(scanner, 'leave', rec, 'write_date', None, since,
                                            previous, {}, {rec.id: attempt})

        self.assertEqual(prepare(), (3, 'sent_back:10', None))
        rec.write_date = now
        self.assertEqual(prepare(), (3, 'sent_back:10', None))
        user.create_date = since
        company.pbme_alerts_since = now
        self.assertEqual(prepare(), (3, 'sent_back:10', None))
        rec.write_date = now + timedelta(minutes=1)
        self.assertIsNone(prepare('sent_back:10'))
        first = prepare()
        second = prepare(first[1], 11)
        self.assertNotEqual(first[2]['key'], second[2]['key'])
        self.assertIsNone(prepare(second[1], 11))
        rec.state = 'confirm'
        waiting = prepare(second[1])
        self.assertIsNone(waiting[2])
        rec.state = 'refuse'
        self.assertNotEqual(prepare(waiting[1], 11)[2]['key'], second[2]['key'])

    def test_lock_screen_has_no_inbox_details(self):
        company = SimpleNamespace(id=1, _fields={}, name='Example')
        for kind, label in [('notice', 'Budget 999999'), ('approval', 'Another Person'), ('payslip', 'December')]:
            row = SimpleNamespace(company_id=company, user_id=SimpleNamespace(id=2, lang='en_US'),
                                  kind=kind, label=label, id=3, url='/my/alerts',
                                  env=SimpleNamespace(_=lambda text: text), search_count=lambda domain: 1)
            row.with_context = lambda **kwargs: row
            payload = alert_push.AlertDelivery._payload(row, None)
            self.assertEqual(payload['title'], company.name)
            self.assertEqual(payload['body'], 'You have a new alert.')
            self.assertNotIn(label, str(payload))

    def test_event_filters(self):
        rec = SimpleNamespace(id=1, state='done', date_to=fields.Date.today(), _ess_visible=lambda: False)
        self.assertIsNone(AlertScan._event(None, 'payslip', rec, None, None))
        rec._ess_visible = lambda: True
        event = AlertScan._event(None, 'payslip', rec, None, None)
        self.assertEqual(event['url'], '/my/payslips/1')
        rec.state = 'cancel'
        self.assertIsNone(AlertScan._event(None, 'payslip', rec, None, None))
        rec.state = 'validate1'
        self.assertIsNone(AlertScan._event(None, 'leave', rec, None, None))
        rec.kind = 'completed'
        rec.request_id = SimpleNamespace(id=1)
        self.assertIsNone(AlertScan._event(None, 'outbox', rec, None, None))


class SourceRow(SimpleNamespace):
    """Optional sources can be absent on the database running these tests."""
    def __getitem__(self, name):
        return getattr(self, name)

    def with_context(self, **kwargs):
        return self


@tagged('post_install', '-at_install')
class TestEmployeeAlerts(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user, cls.employee = _make_share(cls.env, 'test_alerts_one', 'First Person')
        cls.other, cls.second = _make_share(cls.env, 'test_alerts_two', 'Second Person')
        cls.env.company.sudo().pbme_alerts_on = True
        cls.user.lang = 'en_US'
        cls.alerts = cls.env['pb.me.alert'].sudo()
        cls.devices = cls.env['pb.me.push.device'].sudo()
        # TransactionCase uses one timestamp for every create and write.
        # Model an existing account separately from the new-login test.
        cls.env.cr.execute("UPDATE res_users SET create_date=create_date - interval '1 day' WHERE id=%s",
                           (cls.user.id,))
        cls.user.invalidate_recordset(['create_date'])
        cls.now = cls.env.cr.now() + timedelta(seconds=1)
        cls.since = cls.now - timedelta(minutes=1)

    def _own(self):
        return self.alerts.search([('user_id', '=', self.user.id)])

    def test_sources_and_signatures(self):
        today = self.now.date()
        req = SimpleNamespace(id=4, submitter_uid=self.other, company_id=self.env.company,
                              res_model='hr.leave', amount=999999)
        post = SimpleNamespace(id=7, active=True, state='sent', subject='Office hours', body_html='999999')
        rows = [
            ('leave', 'hr.leave', 'write_date', 'leave_ok', dict(
                state='validate', request_date_from=today, request_date_to=today, name='999999')),
            ('outbox', 'biz.approval.outbox', 'create_date', 'approval', dict(
                user_id=self.user, request_id=req, kind='your_turn')),
            ('notice', 'pb.hr.comm.delivery', 'sent_on', 'notice', dict(post_id=post)),
            ('shift', 'hr.shift.planning', 'write_date', 'shift', dict(
                date=today, start_datetime=self.now, end_datetime=self.now + timedelta(hours=8), state='published')),
        ]
        for index, (source, model, stamp, kind, values) in enumerate(rows, 1):
            rec = SourceRow(id=2000000000 + index, _name=model, employee_id=self.employee, **values, **{stamp: self.now})
            self.alerts._scan_one(source, rec, stamp, None, self.now + timedelta(seconds=1))
            self.assertEqual(len(self._own()), index - 1)
            for _ in range(2):
                self.alerts._scan_one(source, rec, stamp, None, self.since)
            self.assertEqual(len(self._own()), index)
            alert = self._own().filtered(lambda a: a.kind == kind)
            self.assertEqual(len(alert), 1)
            self.assertEqual(alert._payload(self.employee)['body'], 'You have a new alert.')
            if kind == 'approval':
                self.assertIn(self.other.name, alert._sentence({}))
            if kind == 'notice':
                self.assertIn('Office hours', alert._sentence({}))
            self.assertTrue(alert.url.startswith('/my/'))
        self.assertTrue(alert.new_shift)
        rec.write_date += timedelta(minutes=1)
        self.alerts._scan_one('shift', rec, stamp, None, self.since)
        self.assertEqual(len(self._own()), 4)  # acknowledgement
        rec.end_datetime += timedelta(hours=1)
        self.alerts._scan_one('shift', rec, stamp, None, self.since)
        self.assertEqual(len(self._own()), 5)
        self.assertFalse(self._own()[0].new_shift)
        self.assertEqual(self.alerts.with_user(self.other)._state(), {'unread': 0})

    def test_cross_company_approver(self):
        company = self.env['res.company'].sudo().create({'name': 'Another office'})
        req = SimpleNamespace(id=4, submitter_uid=self.other, company_id=company, res_model='hr.leave')
        rec = SourceRow(id=2000000011, _name='biz.approval.outbox', user_id=self.user,
                        kind='your_turn', request_id=req, create_date=self.now)
        self.alerts._scan_one('outbox', rec, 'create_date', None, self.since)
        self.assertEqual(self._own().kind, 'approval')
        self.assertEqual(self._own().company_id, self.employee.company_id)

    def test_two_company_approver_bell_inbox_and_phone(self):
        company = self.env['res.company'].sudo().create({'name': 'Second office'})
        self.user.sudo().write({'company_ids': [(4, company.id)]})
        self.env['hr.employee'].sudo().with_company(company).create({
            'user_id': self.user.id, 'company_id': company.id, 'name': self.user.name})
        self.assertTrue(self.devices.with_user(self.user)._operation('subscribe', **subscription())['ok'])
        req = SimpleNamespace(id=7, submitter_uid=self.other, company_id=company, res_model='hr.leave')
        rec = SourceRow(id=2000000012, _name='biz.approval.outbox', user_id=self.user,
                        kind='your_turn', request_id=req, create_date=self.now)
        self.alerts._scan_one('outbox', rec, 'create_date', None, self.since)
        row = self._own()
        self.assertEqual(row.company_id, self.employee.company_id)
        self.assertEqual(row.push_state, 'queued')
        self.assertEqual(row._payload(self.employee)['unread'], 1)
        owner = self.alerts.with_user(self.user)
        self.assertEqual(owner._state()['unread'], 1)
        self.assertEqual([a['url'] for a in owner._open_inbox()['new']], [row.url])
        self.assertEqual(owner._state()['unread'], 0)
        self.assertEqual(self.alerts.with_user(self.other)._state()['unread'], 0)

    def test_leave_sent_back_twice(self):
        rec = SourceRow(id=2000000013, _name='hr.leave', employee_id=self.employee, pb_sent_back=True,
                        request_date_from=self.now.date(), request_date_to=self.now.date(), write_date=self.now)
        for state, count in [('refuse', 1), ('confirm', 1), ('validate1', 1), ('refuse', 2)]:
            rec.state = state
            for _ in range(2):
                rec.write_date += timedelta(seconds=1)
                self.alerts._scan_one('leave', rec, 'write_date', None, self.since)
                self.assertEqual(self._own().mapped('kind'), ['leave_back'] * count)

    def _assert_silent(self, user):
        rows = self.alerts.search([('user_id', '=', user.id)])
        self.assertFalse(rows.filtered(lambda row: row.push_state == 'queued'))
        self.assertFalse(rows)

    def _decision(self, employee, when):
        request = self.env['pb.profile.change.request'].sudo().create({
            'employee_id': employee.id, 'company_id': employee.company_id.id})
        request._chain_state_write('approved')
        self._stamp(request, when)
        return request

    def _stamp(self, records, when):
        records.flush_recordset()
        self.env.cr.execute('UPDATE pb_profile_change_request SET write_date=%s WHERE id IN %s',
                            (when, tuple(records.ids)))
        records.invalidate_recordset()

    def test_switch_off_then_on(self):
        company = self.employee.company_id.sudo()
        self.assertTrue(self.devices.with_user(self.user)._operation('subscribe', **subscription())['ok'])
        src = next(s for s in self.alerts._sources() if s[0] == 'request.profile')
        company.pbme_alerts_on = False
        old = self._decision(self.employee, self.env.cr.now())
        self.alerts._scan_source(*src, self.since, 200)
        self._assert_silent(self.user)
        missed = self._decision(self.employee, self.env.cr.now())
        company.pbme_alerts_on = True
        self.assertEqual(company.pbme_alerts_since, self.env.cr.now())
        self.alerts._scan_source(*src, self.since, 200)
        self._assert_silent(self.user)
        self.assertEqual(self.env['pb.me.alert.snapshot'].sudo().search_count([
            ('source', '=', src[0]), ('row_id', 'in', (old | missed).ids)]), 2)
        self._stamp(old | missed, self.now)
        self.alerts._scan_source(*src, self.since, 200)
        self._assert_silent(self.user)
        fresh = self._decision(self.employee, self.now)
        self.alerts._scan_source(*src, self.since, 200)
        self.assertEqual(self._own().res_id, fresh.id)
        self.assertEqual(self._own().push_state, 'queued')

    def test_new_login_does_not_receive_history(self):
        employee = self.env['hr.employee'].sudo().create({'name': 'New login'})
        src = next(s for s in self.alerts._sources() if s[0] == 'request.profile')
        before = self.env.cr.now() - timedelta(minutes=10)
        since = before - timedelta(minutes=1)
        old = self._decision(employee, before)
        self.alerts._scan_source(*src, since, 200)
        missed = self._decision(employee, before)
        user, _ = _make_share(self.env, 'test_alerts_new_login', employee.name, employee=False)
        employee.user_id = user
        self.assertTrue(self.devices.with_user(user)._operation('subscribe', **subscription())['ok'])
        self.alerts._scan_source(*src, since, 200)
        self._assert_silent(user)
        self.assertEqual(self.env['pb.me.alert.snapshot'].sudo().search_count([
            ('source', '=', src[0]), ('row_id', 'in', (old | missed).ids)]), 2)
        self._stamp(old | missed, self.now)
        self.alerts._scan_source(*src, since, 200)
        self._assert_silent(user)
        fresh = self._decision(employee, self.now)
        self.alerts._scan_source(*src, since, 200)
        row = self.alerts.search([('user_id', '=', user.id)])
        self.assertEqual(row.res_id, fresh.id)
        self.assertEqual(row.push_state, 'queued')

    def test_source_indexes(self):
        for _, model, stamp, _ in self.alerts._sources():
            if model in self.env:
                self.env.cr.execute("""
                    SELECT 1 FROM pg_indexes WHERE tablename=%s AND indexdef LIKE %s
                """, (self.env[model]._table, '% USING btree (' + stamp + '%'))
                self.assertTrue(self.env.cr.fetchone(), model)

    def test_late_source_and_backlog(self):
        self.assertTrue(self.devices.with_user(self.user)._operation('subscribe', **subscription())['ok'])
        params = self.env['ir.config_parameter'].sudo()
        src = next(s for s in self.alerts._sources() if s[0] == 'request.profile')
        params.set_param(BASELINE + src[0], False)
        params.set_param(SINCE, False)
        Request = self.env['pb.profile.change.request'].sudo()
        vals = {'employee_id': self.employee.id, 'company_id': self.env.company.id}
        old = self._decision(self.employee, self.now - timedelta(hours=2))
        with patch.object(type(self.alerts), '_sources', return_value=[]):
            self.alerts._set_alert_start()  # the extension was not loaded yet
        self.assertFalse(params.get_param(BASELINE + src[0]))
        with patch.object(type(self.alerts), '_sources', return_value=[src]):
            self.alerts._register_hook()  # registry complete
            self.assertTrue(params.get_param(BASELINE + src[0]))
            old.write({'note': 'Later edit'})
            self._stamp(old, fields.Datetime.now() + timedelta(seconds=1))
            self.alerts._cron_scan()
            self._assert_silent(self.user)
            pending = Request.create([dict(vals) for _ in range(5)])
            pending._chain_state_write('approved')
            # A test transaction has a fixed write timestamp. Put all changes
            # explicitly after the start line, including the old row's edit.
            stamp = max(fields.Datetime.now(), self.now) + timedelta(seconds=1)
            self._stamp(old | pending, stamp)
            for _ in range(2):
                self.alerts._cron_scan(limit=2)
                self.assertCountEqual(self._own().mapped('res_id'), pending.ids)

    def test_actual_scans(self):
        params = self.env['ir.config_parameter'].sudo()
        params.set_param(SINCE, fields.Datetime.to_string(self.since))
        src = next(s for s in self.alerts._sources() if s[0] == 'request.profile')
        slip_src = next(s for s in self.alerts._sources() if s[0] == 'payslip')
        slip = self.env['hr.payslip'].sudo().create({
            'name': 'Sample', 'employee_id': self.employee.id, 'company_id': self.env.company.id,
            'date_from': '2031-01-01', 'date_to': '2031-01-28'})
        slip.write({'state': 'done'})
        if 'pb_pay_hold' in slip._fields:
            slip.write({'pb_pay_hold': True, 'pb_hold_reason': 'Check before sending'})
            self.alerts._scan_one('payslip', slip, 'write_date', None, self.since)
            self.assertFalse(self._own())
            slip.write({'pb_pay_hold': False})
        Request = self.env['pb.profile.change.request'].sudo()
        for state in ('draft', 'approved', 'refused'):
            record = Request.create({'employee_id': self.employee.id, 'company_id': self.env.company.id})
            if state != 'draft':
                record._chain_state_write(state)
        sources = [('absent', 'pb.missing.source', 'write_date', None), src, slip_src]
        with patch.object(type(self.alerts), '_sources', return_value=sources):
            for _ in range(2):
                self.alerts._cron_scan()
                self.assertCountEqual(self._own().mapped('kind'), ['request_ok', 'request_no', 'payslip'])
        self.assertEqual(self.alerts.with_user(self.other)._state()['unread'], 0)

    def test_upgrade_baseline_and_retention(self):
        params = self.env['ir.config_parameter'].sudo()
        record = self.env['pb.profile.change.request'].sudo().create({
            'employee_id': self.employee.id, 'company_id': self.env.company.id})
        record._chain_state_write('approved')
        params.set_param(SINCE, False)
        src = next(s for s in self.alerts._sources() if s[0] == 'request.profile')
        with patch.object(type(self.alerts), '_sources', return_value=[src]):
            self.alerts._start_alerts()
            self.assertTrue(params.get_param(SINCE))
            self.alerts._scan_one(src[0], record, src[2], src[3], self.since)
            self.assertFalse(self._own())
        self.alerts.create({'user_id': self.user.id, 'company_id': self.env.company.id, 'key': 'old',
                            'kind': 'notice', 'url': '/my/notices/1', 'happened_at': self.now - timedelta(days=91)})
        own = self.devices.with_user(self.user)
        own._operation('subscribe', **subscription())
        own._own(self.employee).last_ok_at = self.now - timedelta(days=61)
        params.set_param('pb_me_portal.alerts_cleaned', False)
        self.alerts._cleanup_alerts()
        self.assertFalse(self._own())
        self.assertFalse(own._own(self.employee))

    def test_company_and_access(self):
        args = subscription()
        own = self.devices.with_user(self.user)
        other = self.devices.with_user(self.other)
        self.assertTrue(own._operation('subscribe', **args)['ok'])
        self.assertFalse(other._operation('subscribe', **args)['ok'])
        self.assertFalse(other._operation('test')['ok'])
        other._operation('unsubscribe', args['endpoint'])
        device = own._own(self.employee)
        self.assertEqual(len(device), 1)
        self.assertTrue(self.alerts.with_user(self.user)._state(args['endpoint'], device.id)['subscribed'])
        self.assertFalse(self.alerts.with_user(self.other)._state(args['endpoint'], device.id)['subscribed'])
        self.assertFalse(self.alerts.with_user(self.user)._state(args['endpoint'], device.id + 1)['subscribed'])
        self.assertTrue(own._operation('test')['ok'])
        self.assertEqual(self.alerts.with_user(self.user)._state()['unread'], 0)
        for model in (device, self._own()):
            for user in (self.user, self.other):
                with self.assertRaises(AccessError):
                    model.with_user(user).read()
                with self.assertRaises(AccessError):
                    model.with_user(user).unlink()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._own().url = '//example.org'
        self.env.company.sudo().pbme_alerts_on = False
        self.assertFalse(self.alerts.with_user(self.user)._open_inbox())
        self.assertTrue(own._operation('test')['off'])
        rec = SourceRow(id=1, write_date=self.now, employee_id=self.employee, state='done',
                        date_to=self.now.date(), _ess_visible=lambda: True)
        self.alerts._scan_one('payslip', rec, 'write_date', None, self.since)
        self._own()._deliver()
        self.assertEqual(self._own().push_state, 'none')

    def test_limits_and_preview(self):
        own = self.devices.with_user(self.user)
        args = subscription()
        for op, data in [('subscribe', args), ('test', {})]:
            for _ in range(5):
                self.assertTrue(own._operation(op, **data)['ok'])
            self.assertTrue(own._operation(op, **data)['limited'])
        self.assertEqual(len(self._own()), 5)
        self.assertEqual(self.alerts.with_user(self.user)._open_inbox(), {'new': [], 'earlier': []})

    def test_delivery(self):
        own = self.devices.with_user(self.user)
        self.assertTrue(own._operation('subscribe', **subscription())['ok'])
        params = self.env['ir.config_parameter'].sudo()
        for key in (alert_push.PUBLIC_KEY, alert_push.PRIVATE_KEY):
            params.set_param(key, secrets.token_urlsafe())
        row = self.alerts.create({'user_id': self.user.id, 'company_id': self.env.company.id,
                                  'kind': 'notice', 'key': 'sample', 'label': '999999',
                                  'url': '/my/notices/1', 'push_state': 'queued'})
        for code in (500, 201, 410):
            row.write({'attempts': 0, 'push_state': 'queued', 'delivered_device_ids': [(5, 0, 0)]})

            def send(base, device, payload, private, public, session):
                session.post(device['endpoint'])

            with patch.object(requests.Session, 'post', return_value=SimpleNamespace(status_code=code)), \
                    patch.object(alert_push, 'push_to_end_point', side_effect=send) as sender:
                for _ in range(3 if code == 500 else 1):
                    row._deliver()
                self.assertEqual(sender.call_count, 3 if code == 500 else 1)
                payload = json.loads(sender.call_args.args[2])
                self.assertEqual(payload['body'], 'You have a new alert.')
                mine = self.alerts.with_user(self.user)._state(device=payload['device'])
                other = self.alerts.with_user(self.other)._state(device=payload['device'])
                self.assertEqual(payload['recipient'], mine['recipient'])
                self.assertNotEqual(payload['recipient'], other['recipient'])
                self.assertTrue(payload['url'].startswith('/my/'))
                self.assertEqual(payload['unread'], 1)
            self.assertEqual(row.push_state, {500: 'failed', 201: 'sent', 410: 'none'}[code])
        self.assertFalse(own._own(self.employee))


@tagged('post_install', '-at_install')
class TestLateAlertCommit(BaseCase):
    """Use real PostgreSQL transactions. A test savepoint cannot reproduce this race."""

    def test_earlier_decision_commits_last(self):
        from odoo import SUPERUSER_ID, api
        from odoo.modules.registry import Registry
        from odoo.orm.environments import Transaction
        from odoo.sql_db import db_connect
        from odoo.tests.common import get_db_name

        db = get_db_name()
        registry = Registry(db)
        source = 'request.test_' + secrets.token_hex(8)

        def environment(cr):
            cr.transaction = Transaction(registry)
            return api.Environment(cr, SUPERUSER_ID, {'tracking_disable': True})

        with db_connect(db).cursor() as cr:
            env = environment(cr)
            user, employee = _make_share(env, source, 'Sample Employee')
            vals = {'employee_id': employee.id, 'company_id': employee.company_id.id}
            records = env['pb.profile.change.request'].create([dict(vals), dict(vals)])
            uid, emp_id, partner_id = user.id, employee.id, user.partner_id.id
            ids = records.ids
        try:
            with db_connect(db).cursor() as slow, db_connect(db).cursor() as fast:
                earlier = environment(slow)
                later = environment(fast)
                since = slow.now().replace(microsecond=0)
                earlier['pb.profile.change.request'].browse(ids[0])._chain_state_write('approved')
                earlier.flush_all()
                later['pb.profile.change.request'].browse(ids[1])._chain_state_write('approved')
                later.flush_all()
                fast.commit()

                def scan():
                    alerts = later['pb.me.alert']
                    _, model, stamp, src = next(s for s in alerts._sources() if s[0] == 'request.profile')
                    alerts._scan_source(source, model, stamp, src, since, 200)
                    result = alerts.search([('user_id', '=', uid)]).mapped('res_id')
                    fast.commit()
                    return result

                self.assertEqual(scan(), [ids[1]])
                slow.commit()
                self.assertCountEqual(scan(), ids)
                self.assertCountEqual(scan(), ids)
        finally:
            with db_connect(db).cursor() as cr:
                env = environment(cr)
                env['pb.me.alert'].search([('key', '=like', source + ':%')]).unlink()
                env['pb.me.alert.snapshot'].search([('source', '=', source)]).unlink()
                env['pb.profile.change.request'].browse(ids).unlink()
                env['hr.employee'].browse(emp_id).unlink()
                env['res.users'].browse(uid).unlink()
                env['res.partner'].browse(partner_id).exists().unlink()
