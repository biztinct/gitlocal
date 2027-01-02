# -*- coding: utf-8 -*-
"""portal3 P1 — `/my/policies` as a REAL PORTAL USER over HTTP: who sees which
file, how files are served, and that the page needs neither PayAI nor words."""
import base64

from odoo.tests import HttpCase, tagged

from odoo.addons.pb_me_portal.tests.test_portal_accounts import _pin_dbfilter

from .common import PASSWORD, make_world

#: A tiny but real PDF (one empty page): it has no readable words.
SCANNED_PDF = (b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n'
               b'2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n'
               b'3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\n'
               b'trailer<</Root 1 0 R>>\n%%EOF\n')


@tagged('post_install', '-at_install', 'portal3_policies')
class TestPoliciesPage(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        _pin_dbfilter(cls)
        make_world(cls, 'p3pol', PASSWORD)
        cls.Doc = cls.env['pb.policy.document'].sudo()
        cls.other_company = cls.env['res.company'].sudo().create({'name': 'DEMO Other Co'})

    def _doc(self, name, data=b'DEMO words\nSome rule text here.', filename='x.txt', **vals):
        base = {'name': name, 'filename': filename, 'file': base64.b64encode(data),
                'company_id': self.company.id, 'published': True}
        base.update(vals)
        return self.Doc.create(base)

    def _login(self):
        self.authenticate(self.share.login, PASSWORD)

    # ---------------------------------------------------------- visibility
    def test_01_who_sees_what(self):
        mine = self._doc('DEMO Visible rules')
        hidden = {
            'unpublished': self._doc('DEMO Hidden unpublished', published=False),
            'archived': self._doc('DEMO Hidden archived', active=False),
            'other_dept': self._doc('DEMO Hidden dept', department_ids=[(6, 0, [self.dept_other.id])]),
            'other_co': self._doc('DEMO Hidden company', company_id=self.other_company.id),
        }
        own_dept = self._doc('DEMO Own dept rules', department_ids=[(6, 0, [self.dept.id])])
        self._login()
        page = self.url_open('/my/policies', timeout=60)
        self.assertEqual(page.status_code, 200)
        self.assertIn('DEMO Visible rules', page.text)
        self.assertIn('DEMO Own dept rules', page.text)
        self.assertIn('DEMO Staff handbook', page.text)
        for key, doc in hidden.items():
            self.assertNotIn(doc.name, page.text, key)
            res = self.url_open('/my/policies/%s/file' % doc.id, timeout=60)
            self.assertEqual(res.status_code, 404, key)
        for doc in (mine, own_dept):
            res = self.url_open('/my/policies/%s/file?download=1' % doc.id, timeout=60)
            self.assertEqual(res.status_code, 200)
            self.assertIn(b'DEMO words', res.content)
        self.assertEqual(self.url_open('/my/policies/999999/file', timeout=60).status_code, 404)

    def test_02_lists_with_payai_off_and_with_no_words(self):
        self.company.sudo().write({'pb_policy_ai_on': False})
        scanned = self._doc('DEMO Scanned form', data=SCANNED_PDF, filename='scan.pdf')
        self.assertFalse(scanned.section_ids)
        self._login()
        page = self.url_open('/my/policies', timeout=60)
        self.assertIn('DEMO Scanned form', page.text)
        self.assertNotIn('Ask about a policy', page.text)
        self.assertIn('/my/policies/%s/file' % scanned.id, page.text)

    def test_03_pdf_inline_text_never_inline(self):
        real = self._doc('DEMO Real pdf', data=SCANNED_PDF, filename='rules.pdf')
        fake = self._doc('DEMO Fake pdf', data=b'<html><script>alert(1)</script></html>',
                         filename='evil.pdf')
        self._login()
        res = self.url_open('/my/policies/%s/file' % real.id, timeout=60)
        self.assertEqual(res.headers['Content-Type'], 'application/pdf')
        self.assertTrue(res.headers['Content-Disposition'].startswith('inline'))
        self.assertEqual(res.headers['Cache-Control'], 'no-store')
        self.assertEqual(res.headers['X-Content-Type-Options'], 'nosniff')
        res = self.url_open('/my/policies/%s/file?download=1' % real.id, timeout=60)
        self.assertTrue(res.headers['Content-Disposition'].startswith('attachment'))
        for suffix in ('', '?download=1'):
            res = self.url_open('/my/policies/%s/file%s' % (fake.id, suffix), timeout=60)
            self.assertTrue(res.headers['Content-Disposition'].startswith('attachment'))
            self.assertNotIn('pdf', res.headers['Content-Type'])
            self.assertEqual(res.headers['X-Content-Type-Options'], 'nosniff')
        # the page offers "Read" only for the real PDF
        page = self.url_open('/my/policies', timeout=60).text
        self.assertEqual(page.count('target="_blank"'), 1)

    # -------------------------------------------------------- page details
    def test_04_search_only_when_many_and_filters_by_title(self):
        self._login()
        self.assertNotIn('data-pbpo-search', self.url_open('/my/policies', timeout=60).text)
        for i in range(7):
            self._doc('DEMO Rule number %s' % i)
        self._doc('DEMO Zebra guide')
        page = self.url_open('/my/policies', timeout=60).text
        self.assertIn('data-pbpo-search', page)
        found = self.url_open('/my/policies?q=zebra', timeout=60).text
        self.assertIn('DEMO Zebra guide', found)
        self.assertNotIn('DEMO Rule number 1', found)
        none = self.url_open('/my/policies?q=nothing-like-this', timeout=60).text
        self.assertIn('No policy has that title', none)

    def test_05_empty_state_and_ask_link(self):
        self.Doc.search([]).unlink()
        self._login()
        page = self.url_open('/my/policies', timeout=60).text
        self.assertIn('No policies yet', page)
        self.assertIn('When HR publishes a policy, it appears here.', page)
        self.assertNotIn('Ask about a policy', page)
        self._doc('DEMO Handbook again', data=b'DEMO\n1. Leave\nTwelve days of leave each year for all staff.')
        page = self.url_open('/my/policies', timeout=60).text
        self.assertIn('Ask about a policy', page)      # PayAI is on and ready
        self.assertIn('Twelve days of leave', page)    # the 2-line preview

    def test_06_no_employee_is_redirected(self):
        self.emp.sudo().write({'user_id': False})
        self._login()
        res = self.url_open('/my/policies', timeout=60, allow_redirects=False)
        self.assertIn(res.status_code, (301, 302, 303))
        res = self.url_open('/my/policies/%s/file' % self.doc.id, timeout=60,
                            allow_redirects=False)
        self.assertIn(res.status_code, (301, 302, 303))

    def test_07_home_tile_after_tax_certificates(self):
        from odoo.addons.pb_me_portal.models import pb_me_home
        tile = pb_me_home.TILES['/my/policies']
        self.assertEqual(tile['group'], 'me')
        self.assertEqual(tile['seq'], pb_me_home.GROUPS.index('me') * 100 + 13)
        if '/my/tax-certificates' in pb_me_home.TILES:
            self.assertEqual(pb_me_home.TILES['/my/tax-certificates']['seq'] + 1, tile['seq'])
        meta = self.env['pb.me.home'].tile_meta('/my/policies')
        self.assertEqual((meta['group'], meta['icon']), ('me', 'clipboard-list'))
