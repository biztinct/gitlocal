"""Employee resignation dates use the shared page format, except the date input."""
from pathlib import Path
from unittest import TestCase

from lxml import etree
import polib

ROOT = Path(__file__).resolve().parents[1]


class TestPortalDates(TestCase):
    def test_form_history_confirmation_and_checklist(self):
        tree = etree.parse(str(ROOT / 'views/portal_templates.xml'))
        page, = tree.xpath("//template[@id='portal_my_resignation']")
        days = page.xpath(".//@t-esc | .//@t-out")
        dates = [expr for expr in days if any(key in expr for key in ('lwd', 'submit_date', "['due']"))]
        self.assertCountEqual(dates, [
            "env['pb.me.home'].fmt_date(resignation.submit_date)",
            "env['pb.me.home'].fmt_date(suggested_lwd)",
            "env['pb.me.home'].fmt_date(lwd)",
            "env['pb.me.home'].fmt_date(resignation.submit_date) or '—'",
            "env['pb.me.home'].fmt_date(resignation.requested_lwd) or '—'",
            "env['pb.me.home'].fmt_date(resignation.approved_lwd)",
            "env['pb.me.home'].fmt_date(stp['due'])",
        ])
        picker, = page.xpath(".//input[@type='date' and @name='lwd']")
        self.assertEqual(picker.get('t-att-value'), 'suggested_lwd')
        self.assertEqual(picker.get('t-att-min'), 'today')

    def test_pending_day_has_a_translated_label(self):
        tree = etree.parse(str(ROOT / 'views/portal_templates.xml'))
        agreed, = tree.xpath("//b[@t-if='resignation.approved_lwd']")
        pending = agreed.getnext()
        self.assertIn('t-else', pending.attrib)
        for lang, label in [('vi_VN', 'Chưa'), ('id_ID', 'Belum')]:
            entry = polib.pofile(str(ROOT / 'i18n' / (lang + '.po'))).find(pending.text)
            self.assertEqual(entry.msgstr, label)
            self.assertIn(('model_terms:ir.ui.view,arch_db:pb_offboarding.portal_my_resignation', ''),
                          entry.occurrences)
