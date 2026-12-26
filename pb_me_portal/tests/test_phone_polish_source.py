"""Source checks for phone pay privacy and employee page titles."""
from pathlib import Path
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
