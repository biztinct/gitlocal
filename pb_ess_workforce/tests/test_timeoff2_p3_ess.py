# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P3 — ruling A16: the live panel on My Leave speaks the PAGE's
language (``/vi/``, ``/id/``), not the account's.

A JSON call carries no language in its address, so the page sends its own
``<html lang>``; the route takes it only when that language is installed.
"""

import json
import re
from datetime import date, timedelta

from odoo.tests import HttpCase, tagged
from odoo.tools import config

PASSWORD = 'tf2-p3-page-language-2026'


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P3EssLang(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        previous = config['dbfilter']
        config['dbfilter'] = '^%s$' % re.escape(cls.env.cr.dbname)
        cls.addClassCleanup(config.__setitem__, 'dbfilter', previous)
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'TF2P3 Page Language', 'login': 'tf2p3_page_lang',
            'password': PASSWORD, 'lang': 'en_US',
            'group_ids': [(6, 0, [cls.env.ref('base.group_portal').id])]})
        cls.emp = cls.env['hr.employee'].create({
            'name': 'TF2P3 Page Language', 'user_id': cls.user.id,
            'company_id': cls.env.company.id})
        cls.kind = cls.env['hr.leave.type'].sudo().create({
            'name': 'TF2P3 Study day', 'requires_allocation': False,
            'leave_validation_type': 'hr', 'request_unit': 'day',
            'company_id': cls.env.company.id})
        ahead = date.today() + timedelta(days=28)
        cls.mon = ahead - timedelta(days=ahead.weekday())
        cls.wed = cls.mon + timedelta(days=2)

    def _preview(self, lang):
        res = self.url_open(
            '/my/work/leave/preview', timeout=60,
            data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': {
                'type_id': self.kind.id, 'date_from': self.mon.isoformat(),
                'date_to': self.wed.isoformat(), 'lang': lang}}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(res.status_code, 200)
        result = res.json()['result']
        self.assertTrue(result['ok'], result)
        return result

    def _expected(self, code):
        TO = self.env['pb.timeoff'].sudo().with_context(lang=code).with_company(self.env.company)
        vals = TO._pb_request_vals(self.emp, self.kind, self.mon, self.wed)
        return TO._preview_numbers(self.emp, self.kind, vals)

    def test_a16_the_panel_follows_the_page_language(self):
        installed = dict(self.env['res.lang'].get_installed())
        if not {'vi_VN', 'id_ID'} <= set(installed):
            self.skipTest('Vietnamese and Indonesian are not installed on this database')
        self.authenticate(self.user.login, PASSWORD)
        en = self._preview('en-US')
        # no language from the page: the account's (English), as before
        self.assertEqual(self._preview('')['counted_title'], en['counted_title'])
        # a language that is not installed is ignored
        self.assertEqual(self._preview('xx-XX')['counted_title'], en['counted_title'])
        for page, code in (('vi-VN', 'vi_VN'), ('id-ID', 'id_ID'), ('vi', 'vi_VN')):
            got = self._preview(page)
            want = self._expected(code)
            self.assertEqual(got['counted_title'], want['counted_title'], page)
            self.assertEqual(got['range_label'], want['range_label'], page)
            self.assertNotEqual(got['counted_title'], en['counted_title'], page)
        # the account's own language is untouched by a page in another one
        self.assertEqual(self.user.lang, 'en_US')

    def test_stock_leave_names_and_custom_names(self):
        stock = self.env.ref('hr_holidays.leave_type_paid_time_off', raise_if_not_found=False)
        if not stock:
            self.skipTest('Standard paid time off is not installed')
        stock = stock.with_context(lang='en_US')
        stock.name = 'Paid Time Off'
        for code, title in [('vi_VN', 'Nghỉ hưởng lương'), ('id_ID', 'Cuti berbayar')]:
            service = self.env['pb.ess.workforce'].with_context(lang=code)
            self.assertEqual(service._portal_leave_name(stock), title)
            self.assertEqual(service._portal_leave_name(self.kind), 'TF2P3 Study day')
            self.assertEqual(service._portal_leave_name(
                self.env['hr.leave.type'].new({'name': 'Paid Time Off'})), 'Paid Time Off')
        stock.name = 'Company days'
        self.assertEqual(service._portal_leave_name(stock), 'Company days')
