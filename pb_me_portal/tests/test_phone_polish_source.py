"""Source checks for phone pay privacy and employee page titles."""
from pathlib import Path
from unittest.mock import MagicMock, patch

from lxml import etree
import polib

from odoo.tests import BaseCase, tagged

ROOT = Path(__file__).resolve().parents[2]
FOLLOW_UP_MODULES = (
    "pb_ask_hr", "pb_onboarding", "pb_hiring", "pb_assets", "pb_comp_ben",
    "pb_goals", "pb_offboarding", "pb_pip", "pb_rnr",
)


@tagged("post_install", "-at_install")
class TestPhonePolishSource(BaseCase):

    def test_each_pay_amount_can_be_hidden(self):
        cases = (
            ("pb_me_portal/views/portal_templates.xml", "pbme_card_pay", 3),
            ("pb_me_portal/views/portal_templates.xml", "portal_my_payslips", 1),
            ("pb_me_portal/views/portal_templates.xml", "portal_payslip_page", 2),
            ("pb_comp_ben/views/portal_templates.xml", "portal_my_compensation", 6),
            ("pb_pay/views/pb_pay_portal.xml", "portal_my_pay", 5),
        )
        for path, name, count in cases:
            tree = etree.parse(str(ROOT / path))
            template, = tree.xpath(f"//template[@id='{name}']")
            if name == "portal_my_pay":
                expressions = {"pay_label", "band_low", "band_high",
                               "change['old']", "change['new']"}
                amounts = [value for value in template.xpath(".//*[@t-esc]")
                           if value.get("t-esc") in expressions]
                self.assertEqual({value.get("t-esc") for value in amounts}, expressions)
            else:
                amounts = template.xpath(".//*[@t-options and contains(@t-options, 'monetary')]")
            self.assertEqual(len(amounts), count, name)
            self.assertEqual(len(template.xpath(".//*[@data-pbme-amount]")), count, name)
            for value in amounts:
                self.assertEqual(value.get("class"), "pbme-amount-real")
                self.assertIn("data-pbme-amount", value.getparent().attrib)
                self.assertTrue(value.getparent().xpath(
                    "./t[@t-call='pb_me_portal.pbme_amount_mask']"))
            self.assertEqual(len(template.xpath(
                ".//*[@data-pbme-pay-page]")), 1)
            self.assertEqual(len(template.xpath(
                ".//t[@t-call='pb_me_portal.pbme_amount_toggle']")), 1)

    def test_employee_titles_have_no_jargon(self):
        modules = list(ROOT.glob("pb_me_*")) + [ROOT / "pb_ess_workforce"]
        modules += [ROOT / name for name in FOLLOW_UP_MODULES]
        for module in modules:
            for path in (module / "views").glob("*.xml"):
                tree = etree.parse(str(path))
                for view in tree.xpath("//template[.//t[@t-call='portal.portal_layout']]"):
                    self.assertNotRegex(view.get("name", ""), r"\bESS\b", str(path))
                for title in tree.xpath("//t[@t-set='additional_title' or @t-set='title']"
                                        " | //title"):
                    self.assertNotRegex("".join(title.itertext()) + title.get("t-value", ""),
                                        r"\bESS\b", str(path))

    def test_follow_up_titles_are_translated(self):
        views = {
            "pb_ask_hr": ("portal_ask_hr_list", "portal_ask_hr_new",
                          "portal_ask_hr_ticket", "portal_ask_hr_missing"),
            "pb_onboarding": ("portal_my_journey", "portal_my_buddy", "portal_my_orgchart"),
            "pb_hiring": ("portal_my_refer", "portal_my_hiring"),
            "pb_assets": ("portal_my_assets",),
            "pb_comp_ben": ("portal_my_compensation",),
            "pb_goals": ("portal_my_goals",),
            "pb_offboarding": ("portal_my_resignation",),
            "pb_pip": ("portal_my_growth",),
            "pb_rnr": ("portal_my_recognition",),
        }
        for module, ids in views.items():
            tree = etree.parse(str(ROOT / module / "views/portal_templates.xml"))
            catalogs = [polib.pofile(str(ROOT / module / "i18n" / (lang + ".po")))
                        for lang in ("vi_VN", "id_ID")]
            for xmlid in ids:
                view, = tree.xpath(f"//template[@id='{xmlid}']")
                title, = view.xpath("./t[@t-call='portal.portal_layout']/t[@t-set='additional_title']")
                self.assertEqual(title.text, view.get("name"))
                for catalog in catalogs:
                    entry = catalog.find(title.text)
                    self.assertTrue(entry and entry.translated(), (module, xmlid, catalog.metadata))
                    self.assertIn((f"model_terms:ir.ui.view,arch_db:{module}.{xmlid}", ""),
                                  entry.occurrences)

    def test_phone_words_have_the_right_sources(self):
        for lang, view, done in (("vi_VN", "Xem", "Đã xong"), ("id_ID", "Lihat", "Selesai")):
            def catalog(module):
                return polib.pofile(str(ROOT / module / "i18n" / (lang + ".po")))

            portal = catalog("pb_me_portal")
            workforce = catalog("pb_ess_workforce")
            ask = catalog("pb_ask_hr")
            self.assertEqual(portal.find("View payslip").msgstr, view)
            self.assertEqual(portal.find("Done").msgstr, done)
            if lang == "id_ID":
                for entry in portal:
                    self.assertNotIn("manajer", entry.msgstr.lower(), entry.msgid)
                    self.assertNotIn("SDM", entry.msgstr, entry.msgid)
                self.assertIn("atasan", portal.find("With your manager").msgstr)
                self.assertIn("HR", portal.find("HR Review").msgstr)
                for action, message in (("masuk", "You are clocked in. Have a good day."),
                                        ("pulang", "You are clocked out. Your hours are on your timesheet.")):
                    self.assertIn("sudah absen " + action, workforce.find(message).msgstr)
            for term in ("Clock in (optional)", "Clock out (optional)"):
                entry = workforce.find(term)
                self.assertIn(("model_terms:ir.ui.view,arch_db:pb_ess_workforce.portal_my_work_timesheet", ""),
                              entry.occurrences)
                self.assertNotEqual(entry.msgstr, term)
            for term, template in (("View payslip", "portal_my_payslips"),
                                   ("Year to date", "portal_my_taxsheet"),
                                   ("Clock-in", "pbme_clock_locations"),
                                   ("Clock-out", "pbme_clock_locations")):
                entry = portal.find(term)
                self.assertIn(("model_terms:ir.ui.view,arch_db:pb_me_portal." + template, ""), entry.occurrences)
                self.assertNotEqual(entry.msgstr, term)
            for po, path, terms in (
                (portal, "pb_me_portal/controllers/portal.py", ("Done", "Cancelled", "Gross")),
                (workforce, "pb_ess_workforce/models/ess_workforce.py",
                 ("Draft", "Waiting for approval", "Approved", "Refused", "Status unavailable")),
                (ask, "pb_ask_hr/controllers/portal.py",
                 ("Pay & payslips", "Leave & attendance", "Documents & letters",
                  "Benefits & insurance", "Equipment & access", "Something else")),
            ):
                for term in terms:
                    entry = po.find(term)
                    self.assertIn("odoo-python", entry.comment)
                    self.assertIn(("code:addons/" + path, "0"), entry.occurrences)
                    self.assertTrue(entry.msgstr and entry.msgstr != term)

    def test_payslip_badges_keep_the_key_and_show_the_page_language(self):
        from ..controllers import portal

        tree = etree.parse(str(ROOT / "pb_me_portal/views/portal_templates.xml"))
        badge, = tree.xpath("//template[@id='portal_my_payslips']//span[contains(@t-attf-class, 'pbme-badge')]")
        self.assertIn("c['state']", badge.get("t-attf-class"))
        self.assertEqual(badge.find("t").get("t-esc"), "c['state_label']")

        styles = (ROOT / "pb_me_portal/static/src/scss/me_portal.scss").read_text()
        self.assertRegex(styles, r"\.pbme-pay-top \.pbme-badge\s*\{[^}]*text-transform:\s*none")

        slips = MagicMock()
        slips.ids = [1, 2]
        slips.__iter__.return_value = [MagicMock(id=i, state=key, date_to=False)
                                       for i, key in enumerate(portal._PAYSLIP_STATES, 1)]
        controller = MagicMock()
        controller._prepare_my_payslips_values.side_effect = lambda *args: {
            'pager': {}, 'payslips': lambda offset: slips,
        }
        with patch.object(portal, 'request', new=MagicMock()) as request, \
                patch.object(portal, 'portal_pager', return_value={'offset': 0}):
            for lang, done, cancelled in (('vi_VN', 'Đã xong', 'Đã hủy'),
                                          ('id_ID', 'Selesai', 'Dibatalkan')):
                po = polib.pofile(str(ROOT / 'pb_me_portal/i18n' / (lang + '.po')))
                request.env._.side_effect = lambda source: po.find(source).msgstr
                # The route wrapper turns the return value into a Response; call the page method itself.
                page = portal.PbMePortal.portal_my_payslips
                getattr(page, '__wrapped__', page)(controller)
                cards = request.render.call_args.args[1]['cards']
                self.assertEqual({c['state']: c['state_label'] for c in cards},
                                 {'done': done, 'cancel': cancelled})

    def test_work_tables_only_offer_swiping_for_the_wide_overtime_table(self):
        tree = etree.parse(str(ROOT / "pb_ess_workforce/views/portal_templates.xml"))
        for name in ("timesheet", "overtime"):
            template, = tree.xpath(f"//template[@id='portal_my_work_{name}']")
            box, = template.xpath(".//div[@role='region' and @tabindex='0' and @aria-label][table]")
            self.assertIn("pbme-tablewrap", box.get("class").split())
            if name == "overtime":
                self.assertEqual(box.getprevious().get("class"), "pbew-scroll-hint")
            else:
                self.assertFalse(template.xpath(".//p[@class='pbew-scroll-hint']"))
                self.assertIn("pbew-timesheet", box.find("table").get("class").split())
                self.assertTrue(box.xpath(".//b[@t-esc=\"d['short_date']\"]"))
