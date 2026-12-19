"""A premature internal move explains the offer's state in the reader's language."""

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.pb_hiring.tests.test_offer import OfferCase


@tagged('post_install', '-at_install', 'hiring_translations')
class TestInternalOfferLanguage(OfferCase):

    def test_internal_move_reports_the_offer_state_in_reader_language(self):
        offer = self._offer()
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            with self.subTest(lang=lang):
                local = offer.with_context(lang=lang)
                states = dict(local.fields_get(['state'])['state']['selection'])
                with self.assertRaises(UserError) as caught:
                    local._pbhi_confirm_move()
                self.assertIn(states[local.state], str(caught.exception))
