# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3 P3 — the employee page over HTTP, as an employee login: the gate,
a send straight to the server without the preview, forged ids, the check
that writes nothing, and the home tile / pill only for covered people."""

from odoo import http
from odoo.tests import HttpCase, tagged

from .common import RemoteFixtures, pin_dbfilter


@tagged('post_install', '-at_install')
class TestRemotePages(RemoteFixtures, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        pin_dbfilter(cls)
        cls._rw_setup('http')

    def setUp(self):
        super().setUp()
        self._rw_today()

    def _post(self, url, data, allow_redirects=True):
        data = dict(data, csrf_token=http.Request.csrf_token(self))
        return self.url_open(url, data=data, timeout=60, allow_redirects=allow_redirects)

    def _form(self, **kw):
        data = {k: v for k, v in self.vals(**kw).items() if k != 'asset_ids'}
        data['cost_ack'] = '1' if data.pop('cost_ack') else ''
        data['action'] = 'send'
        return data

    def _text(self, response):
        return (response.text or '').replace('&#39;', "'").replace('&amp;', '&')

    def test_h01_the_page_and_a_send(self):
        self.authenticate(self.emp_user.login, self.emp_user.login)
        page = self.url_open('/my/work/remote', timeout=60)
        self.assertEqual(page.status_code, 200)
        text = self._text(page)
        self.assertIn('Working from home in DEMO City is normal.', text)
        self.assertIn('Left this year', text)
        self.assertIn('href="/my/work/remote"', text, 'the My Work pill')
        Work = self.env['pb.remote.work'].sudo()
        before = Work.search_count([])
        # "Check" writes nothing
        checked = self._post('/my/work/remote', dict(self._form(), action='check'))
        self.assertEqual(checked.status_code, 200)
        self.assertIn('You can send this.', self._text(checked))
        self.assertEqual(Work.search_count([]), before)
        sent = self._post('/my/work/remote', self._form())
        self.assertEqual(sent.status_code, 200)
        self.assertIn('done=sent', sent.url)
        rec = Work.search([('employee_id', '=', self.emp.id)])
        self.assertEqual(len(rec), 1)
        self.assertEqual(rec.state, 'submitted')
        listing = self._text(self.url_open('/my/work/remote', timeout=60))
        self.assertIn('Waiting for approval', listing)
        self.assertIn(self.mgr.name, listing)

    def test_h02_a_direct_post_over_the_limit_writes_nothing(self):
        self.authenticate(self.emp_user.login, self.emp_user.login)
        response = self._post('/my/work/remote', self._form(d1='2027-03-01', d2='2027-03-15'))
        self.assertEqual(response.status_code, 200)
        text = self._text(response)
        self.assertIn('One request can have at most 10.', text)
        self.assertIn('Apply for annual leave', text)
        self.assertFalse(self.env['pb.remote.work'].sudo().search([('employee_id', '=', self.emp.id)]))

    def test_h03_forged_ids(self):
        theirs = self.send(self.vals(), emp=self.other)
        self.authenticate(self.emp_user.login, self.emp_user.login)
        # someone else's request: 404, nothing changes
        response = self._post('/my/work/remote/%s/withdraw' % theirs.id, {})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(theirs.state, 'submitted')
        self.assertEqual(self.url_open('/my/work/remote?again=%s' % theirs.id, timeout=60).status_code, 404)
        # an employee and a rules record in the post are ignored
        self._post('/my/work/remote', dict(self._form(), employee_id=str(self.other.id),
                                           policy_id='0', state='approved'))
        mine = self.env['pb.remote.work'].sudo().search([('employee_id', '=', self.emp.id)])
        self.assertEqual(len(mine), 1)
        self.assertEqual((mine.policy_id, mine.state), (self.policy, 'submitted'))

    def test_h04_an_uncovered_person_is_sent_home(self):
        if 'payroll_country' not in self.env['hr.employee']._fields:
            self.skipTest('no country of work on this database')
        self.other.payroll_country = 'ID'
        self.authenticate(self.other_user.login, self.other_user.login)
        page = self.url_open('/my/work/remote', timeout=60, allow_redirects=False)
        self.assertIn(page.status_code, (302, 303))
        self.assertTrue(page.headers['Location'].rstrip('/').endswith('/my'), page.headers['Location'])
        page = self.url_open('/my/home', timeout=60)
        self.assertNotIn('href="/my/work/remote"', self._text(page))
        before = self.env['pb.remote.work'].sudo().search_count([])
        posted = self._post('/my/work/remote', self._form(), allow_redirects=False)
        self.assertTrue(posted.headers.get('Location', '').rstrip('/').endswith('/my'), posted.headers)
        self.assertEqual(self.env['pb.remote.work'].sudo().search_count([]), before)

    def test_h05_home_tile_and_withdraw(self):
        self.authenticate(self.emp_user.login, self.emp_user.login)
        home = self._text(self.url_open('/my/home', timeout=60))
        self.assertIn('/my/work/remote', home)
        rec = self.send(self.vals())
        response = self._post('/my/work/remote/%s/withdraw' % rec.id, {})
        self.assertIn('done=withdrawn', response.url)
        self.assertEqual((rec.state, rec.cancel_kind), ('cancelled', 'withdrawn'))
        requests_page = self._text(self.url_open('/my/requests', timeout=60))
        self.assertIn('Remote work · DEMO Town, Vietnam', requests_page)
