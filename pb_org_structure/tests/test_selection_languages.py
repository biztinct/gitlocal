"""Job readers see linked requisitions in their own language."""

from odoo.tests import tagged

from odoo.addons.pb_hiring.tests.test_offer import OfferCase


@tagged('post_install', '-at_install', 'hiring_translations')
class TestJobRequestLanguage(OfferCase):

    def test_job_lists_open_role_status_in_reader_language(self):
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            with self.subTest(lang=lang):
                req = self.req.with_context(lang=lang)
                job = req.env['pb.org.structure'].sudo().get_job(self.job.id)
                row = next(item for item in job['requests'] if item['id'] == req.id)
                selections = dict(req.fields_get(['state'])['state']['selection'])
                self.assertEqual(row['state'], selections[req.state])
