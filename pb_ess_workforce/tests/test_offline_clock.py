"""Offline clock boundaries, employee isolation and manager visibility."""
import ast
from contextlib import nullcontext
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import polib
from lxml import etree

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import BaseCase, HttpCase, TransactionCase, tagged
from odoo.addons.pb_me_portal.tests.test_portal_accounts import _make_share, _pin_dbfilter

from ..models.ess_workforce import CLOCK_PARAM
from ..models.offline_clock import EPOCH, OfflineClock, _tap_time
from .test_t3b_clock import PASSWORD, _flexible


def punch(uid, action, when, **extra):
    return dict(uid=uid, action=action, captured_ms=round((when - EPOCH).total_seconds() * 1000), **extra)


class TestOfflineRules(BaseCase):

    def test_tap_times(self):
        now = datetime(2026, 12, 1, 12)
        for lag in (-121, -120, 0, 120, 121, 86400, 86401):
            captured = now - timedelta(seconds=lag)
            tap, used, delay = _tap_time(punch('x', 'in', captured)['captured_ms'], now)
            self.assertEqual(tap, captured)
            self.assertEqual(used, now if lag < -120 else captured)
            self.assertEqual(delay, lag if lag < -120 else max(lag, 0))
        for bad in (None, {}, True, '1', -1, 253402300799000, 10**100, float('nan')):
            with self.assertRaises(ValueError):
                _tap_time(bad, now)

    def test_batch_order_and_failure_isolation(self):
        class Env(dict):
            cr = SimpleNamespace(savepoint=nullcontext)
            _ = staticmethod(lambda value: value)

        facade = Mock(env=Env({'pb.ess.clock.rate': Mock()}))
        facade._apply_saved_punch.side_effect = [ValidationError('internal details'), ('done', '')]
        now = fields.Datetime.now()
        batch = [punch('second', 'out', now), punch('first', 'in', now - timedelta(hours=1))]
        response = OfflineClock._offline_clock(facade, batch)
        self.assertEqual([(r['uid'], r['result']) for r in response['results']],
                         [('first', 'conflict'), ('second', 'done')])
        self.assertNotIn('internal details', response['results'][0]['message'])
        self.assertTrue(OfflineClock._offline_clock(facade, batch * 11)['error'])
        self.assertEqual(facade._apply_saved_punch.call_count, 2)

    def test_late_views_and_words(self):
        root = Path(__file__).resolve().parents[1]
        xml = etree.parse(str(root / 'views/late_clock.xml'))
        self.assertEqual(len(xml.xpath('//filter[@name="pb_sent_late"]')), 2)
        self.assertEqual(len(xml.xpath('//field[@widget="pb_late_clock"]')), 3)
        chips = etree.parse(str(root / 'static/src/late_clock/late_clock.xml'))
        self.assertEqual(len(chips.xpath('//span[@t-att-title]')), 3)
        terms = {'Sent late', 'Saved clock requests'}
        for source in ('models/offline_clock.py', 'models/hr_attendance.py'):
            for node in ast.walk(ast.parse((root / source).read_text())):
                if isinstance(node, ast.Call):
                    if getattr(node.func, 'id', '') == '_' or getattr(node.func, 'attr', '') == '_':
                        terms.add(node.args[0].value)
                    elif getattr(node.func, 'attr', '') in ('Char', 'Datetime', 'Integer', 'Boolean'):
                        terms.add(node.args[0].value)
        for locale in ('vi_VN', 'id_ID'):
            entries = {e.msgid: e.msgstr for e in polib.pofile(str(root / f'i18n/{locale}.po')) if e.msgstr}
            self.assertFalse(terms - entries.keys(), terms - entries.keys())
            for term in terms:
                self.assertNotRegex(term + entries[term], r'(?i)\b(odoo|payobook)\b')
                self.assertEqual(term.count('%('), entries[term].count('%('))


@tagged('post_install', '-at_install')
class TestOfflineClock(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user, cls.emp = _make_share(cls.env, 'offline_clock_a', 'Sample One')
        cls.other, cls.peer = _make_share(cls.env, 'offline_clock_b', 'Sample Two')
        _flexible(cls.emp)
        cls.ess = cls.env['pb.ess.workforce'].with_user(cls.user).with_context(lang='en_US')
        cls.att = cls.env['hr.attendance'].sudo()
        cls.now = fields.Datetime.now()
        cls.params = cls.env['ir.config_parameter'].sudo()
        cls.params.set_param(CLOCK_PARAM % cls.emp.company_id.id, '1')

    def send(self, *entries):
        with patch.object(fields.Datetime, 'now', return_value=self.now):
            return self.ess._offline_clock(list(entries))

    def rows(self):
        return self.att.search([('employee_id', 'in', [self.emp.id, self.peer.id])])

    def test_capture_and_retry(self):
        when = self.now - timedelta(minutes=43)
        item = punch('first', 'in', when, employee_id=self.peer.id, lat=12.5, lng=20)
        self.emp.company_id.sudo().attendance_device_tracking = True
        for _ in range(2):
            response = self.send(item)
            self.assertEqual(response['results'][0]['result'], 'done')
            self.assertEqual(response['clock']['state'], 'in')
        row = self.rows()
        self.assertEqual(len(row), 1)
        self.assertEqual(row.employee_id, self.emp)
        self.assertEqual((row.check_in, row.pb_in_captured_at), (when, when))
        self.assertEqual((row.pb_entry_source, row.pb_in_offline_uid), ('portal', 'first'))
        self.assertEqual((row.pb_in_late_seconds, row.pb_sent_late), (2580, True))
        self.assertEqual((row.in_latitude, row.in_longitude), (12.5, 20))
        note = row.with_context(tz='Asia/Ho_Chi_Minh', lang='en_US').pb_late_note
        for stamp in (when, self.now):
            self.assertIn((stamp + timedelta(hours=7)).strftime('%I:%M %p').lstrip('0').lower(), note)

    def test_order_and_location_off(self):
        start, end = self.now - timedelta(hours=3), self.now - timedelta(seconds=120)
        self.emp.company_id.sudo().attendance_device_tracking = False
        items = [punch('finish', 'out', end, lat=12, lng=30), punch('start', 'in', start, lat=11, lng=30)]
        for _ in range(2):
            result = self.send(*items)
            self.assertEqual([r['uid'] for r in result['results']], ['start', 'finish'])
            self.assertEqual([r['result'] for r in result['results']], ['done', 'done'])
            self.assertEqual(result['clock']['state'], 'out')
        row = self.rows()
        self.assertEqual((row.check_in, row.check_out), (start, end))
        self.assertEqual((row.pb_in_captured_at, row.pb_out_captured_at), (start, end))
        self.assertEqual((row.pb_out_offline_uid, row.pb_out_late_seconds), ('finish', 120))
        self.assertFalse(row._late_details('out'))
        self.assertFalse(row.in_latitude or row.out_latitude)
        self.assertTrue(row.pb_sent_late)

    def test_invalid_expired_switched_off_and_fast_phone(self):
        future = self.now + timedelta(minutes=3)
        item = punch('fast', 'in', future)
        self.params.set_param(CLOCK_PARAM % self.emp.company_id.id, '0')
        self.assertEqual(self.send(item)['results'][0]['result'], 'skipped')
        self.assertFalse(self.rows())
        self.params.set_param(CLOCK_PARAM % self.emp.company_id.id, '1')
        batch = self.send(item, None, punch('old', 'in', self.now - timedelta(hours=25)))
        self.assertEqual([r['result'] for r in batch['results']], ['skipped', 'expired', 'done'])
        row = self.rows()
        self.assertEqual((row.check_in, row.pb_in_captured_at), (self.now, future))
        self.assertTrue(row.pb_sent_late)

    def test_clash_and_skipped_do_not_block_following_punches(self):
        self.att.create({'employee_id': self.emp.id, 'check_in': self.now - timedelta(hours=6),
                         'check_out': self.now - timedelta(hours=4)})
        r = self.send(*[punch(str(i), action, self.now - timedelta(hours=i))
                        for i, action in [(5, 'in'), (3, 'in'), (2, 'in'), (1, 'out')]])['results']
        self.assertEqual([p['result'] for p in r], ['conflict', 'done', 'skipped', 'done'])
        self.assertEqual(r[0]['message'], "This clock time clashes with another one. Ask your manager to fix that day.")
        self.assertEqual(len(self.rows()), 2)

    def test_limits(self):
        item = punch('same', 'in', self.now)
        self.assertTrue(self.send(*([item] * 21))['error'])
        self.assertFalse(self.rows())
        for _ in range(9):
            self.assertEqual(self.send(item)['results'][0]['result'], 'done')
        self.assertTrue(self.send(item)['limited'])
        self.assertEqual(len(self.rows()), 1)


@tagged('post_install', '-at_install')
class TestOfflineClockRoute(HttpCase):
    def test_session_owner_only(self):
        _pin_dbfilter(type(self))
        user, emp = _make_share(self.env, 'test_clock_replay', 'Sample Clock', PASSWORD)
        other, peer = _make_share(self.env, 'test_clock_peer', 'Sample Peer')
        self.env['ir.config_parameter'].sudo().set_param(CLOCK_PARAM % emp.company_id.id, '1')
        self.authenticate(user.login, PASSWORD)
        path = '/my/work/clock/offline'
        args = {'punches': [punch('one', 'in', fields.Datetime.now(), employee_id=peer.id)],
                'employee_id': peer.id, 'uid': other.id}
        self.assertTrue(self.make_jsonrpc_request(path, dict(args, owner=other.id))['signed_out'])
        self.assertEqual(self.make_jsonrpc_request(path, args)['results'][0]['result'], 'done')
        rows = self.env['hr.attendance'].sudo().search([('employee_id', 'in', [emp.id, peer.id])])
        self.assertEqual(rows.employee_id, emp)
