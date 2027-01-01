"""From this directory run python3 -m unittest pay_reader_cases."""
import json
from itertools import count
import unittest
from unittest.mock import patch
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def load(path):
    spec = spec_from_file_location(path.stem, Path(__file__).resolve().parents[2] / path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = load(Path("pb_client_setup/models/pay_reader.py"))
_ticks = count()
reader.monotonic = lambda: next(_ticks) / 10_000_000
read = reader.read_pay_file
make_sample = load(Path("docs/handovers/clientsetup/make_pay_samples.py")).make_sample


class PayReaderCases(unittest.TestCase):
    def sample(self, case, state="read", **kwargs):
        result = read(*make_sample(case), **kwargs)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(result["state"], state, result["problems"])
        self.cols = {c["column"]: c for c in result["columns"]}
        return result

    def test_excluded_preview_only_uses_person_columns(self):
        data = b"Staff number,Name,Pay,Bank account\nA,May,51,97462183514\nB,Bea,62,87161234234\nTotal,,113,78615921345\n"
        result = read(data, "pay.csv")
        self.assertEqual(result["review"]["row_labels"], {"4": "Total"})
        self.assertNotIn("78615921345", json.dumps(result))

    def test_csv_with_zero_byte_is_not_safe_to_store(self):
        result = read(b"Name,Pay\nAlex\x00Cole,510\nBea,410\n", "pay.csv")
        self.assertEqual(result["state"], "problems")
        self.assertIn("UTF-8", result["problems"][0])
        self.assertFalse(result["rows"] or result["review"])

    def test_dense_sheet_stops_before_cell_loading(self):
        from io import BytesIO
        from zipfile import ZipFile, ZIP_DEFLATED
        data = BytesIO()
        with ZipFile(data, "w", ZIP_DEFLATED) as book:
            book.writestr("xl/worksheets/sheet1.xml", b"<worksheet><sheetData>" +
                          b"<row><c><v>1</v></c><c><v>51</v></c></row>" * 50000 +
                          b"</sheetData></worksheet>")
        with patch.object(reader, "load_workbook", side_effect=AssertionError):
            r = read(data.getvalue(), "pay.xlsx")
        self.assertIn("5,000", r["problems"][0])

    def test_total_evidence_even_when_equal_and_no_false_total_note(self):
        r = read(b"Staff number,Name,Gross pay,Tax,Net pay\nA,May,100,10,90\n,Bea,120,5,115\nTotal,,220,15,205\n", "pay.csv")
        self.assertEqual(r["review"]["file_totals"]["C"], {"rows": [4], "value": 220})
        self.assertFalse(any("may be a total" in w for w in r["warnings"]))

    def test_net_difference_only_gives_the_row_and_column(self):
        data = (b"Staff number,Name,Gross pay,Total deductions,Net pay\n"
                b"A,May,9831,1181,7416\nB,Bea,6243,1232,5011\n")
        result = read(data, "pay.csv")
        self.assertEqual(result["review"]["net_differences"], [{"row": 2, "column": "E"}])
        self.assertIn("row 2", " ".join(result["warnings"]))
        for amount in (9831, 1181, 8650, 7416, 6243, 1232, 5011):
            self.assertNotIn(str(amount), json.dumps([result["review"], result["warnings"]]).replace(",", ""))

    def test_one_contributor_is_not_a_public_total(self):
        for second in (b"", b"B,Bea,0\n", b"B,Bea,\n"):
            result = read(b"Staff number,Name,Pay\nA,May,5137\n" + second + b"Total,,5137\n", "pay.csv")
            self.assertEqual(result["state"], "read")
            self.assertNotIn("5137", json.dumps([result["review"], result["warnings"]]).replace(",", ""))

    def test_one_heading_and_kinds(self):
        r = self.sample("plain")
        self.assertEqual(r["heading_rows"], [1])
        self.assertEqual(r["counts"], dict(detail=2, typed=1, same=1, text=1, empty=1))
        self.assertEqual(self.cols["D"]["value"], 26)
        self.assertEqual([p["key"] for p in r["rows"]], ["001", "002"])
        self.assertEqual(r["rows"][0]["values"], {"C": 3200, "D": 26})

    def test_titles_merged_groups_totals_and_second_table(self):
        for case, headings, label in (("grouped", [3, 4], "Earnings / Basic"),
                                      ("third", [3, 4, 5], "Earnings / Monthly / Basic")):
            with self.subTest(case=case):
                r = self.sample(case, "problems")
                self.assertEqual(r["heading_rows"], headings)
                self.assertEqual(self.cols["C"]["label"], label)
                self.assertIn("table", r["problems"][0])
                self.assertEqual([p["key"] for p in r["rows"]], ["001", "002"])

    def test_vertical_merge_and_private_group(self):
        r = self.sample("vertical")
        self.assertEqual(r["heading_rows"], [1, 2])
        self.assertEqual(r["rows"][0]["key"], "007")
        self.assertEqual(self.cols["C"]["label"], "Earnings / Travel")
        self.assertNotIn("98765432101", json.dumps(r))

    def test_defined_header_wins(self):
        r = self.sample("named")
        self.assertEqual(r["heading_rows"], [3])
        self.assertEqual(r["people"], 1)
        self.assertEqual(r["rows"][0]["row"], 4)

    def test_subheadings_department_subtotals_and_arithmetic_totals(self):
        r = self.sample("departments")
        self.assertEqual([p["key"] for p in r["rows"]], ["A1", "A2", "B1", "B2"])

    def test_blanks_hidden_text_numbers_and_signatures(self):
        r = self.sample("messy")
        self.assertNotIn("B", self.cols)
        self.assertTrue(self.cols["D"]["hidden"])
        self.assertEqual(r["people"], 2)
        self.assertEqual(r["rows"][0]["values"], dict(C=2405236, D=-1250.25, E=2500, F=0.08))
        self.assertEqual(r["rows"][1]["values"], dict(C=2405237, D=1234.56, E=100, F=0.09))

    def test_formatted_badges_and_people_with_blank_pay(self):
        r = self.sample("badges")
        self.assertEqual([p["key"] for p in r["rows"]], ["0001", "0002", "0003", "0004"])
        self.assertEqual(r["rows"][-1]["values"], {})
        self.assertEqual(r["rows"][2]["values"]["C"], 3000)

    def test_private_formulas_and_fixed_references(self):
        r = self.sample("private")
        self.assertNotIn("8765432", json.dumps(r))
        self.assertEqual(r["counts"]["private"], 3)
        self.assertIsNone(self.cols["F"]["fixed"]["FIXED_B2"]["value"])
        self.assertNotIn("formula", self.cols["B"])

    def test_unlabelled_amount_is_flagged_not_guessed(self):
        r = self.sample("unlabelled")
        self.assertEqual(r["rows"][0]["values"]["B"], 87654321)
        self.assertEqual(self.cols["B"]["label"], "Column B (no heading)")
        self.assertIn("heading", " ".join(r["warnings"]))

    def test_sixty_percent_and_relative_references(self):
        self.sample("boundary")
        self.assertEqual(self.cols["C"]["kind"], "mixed")
        self.assertEqual(self.cols["C"]["typed_rows"], [5, 6])
        self.assertEqual(self.cols["D"]["relative"], '=IF("B2"="B2",B-B[-1],0)')
        self.assertEqual(self.cols["D"]["different_rows"], [2])

    def test_sheet_score_and_manual_choice(self):
        r = self.sample("months")
        self.assertEqual(r["sheet"], "April")
        self.assertEqual([c["score"] for c in r["candidates"]], [4, 6])
        march = self.sample("months", sheet="March")
        self.assertEqual(march["people"], 4)
        self.assertEqual(march["candidates"], r["candidates"][:1])
        self.assertFalse(self.sample("months", "problems", sheet="June")["rows"])

    def test_languages_totals_and_private_values(self):
        for lang in ("en", "vi", "id"):
            with self.subTest(lang=lang):
                r = self.sample(lang)
                self.assertEqual(r["totals"], dict(gross="E", deductions="F", net="G", employer_cost="H"))
                self.assertEqual([c["identity"] for c in r["columns"] if "identity" in c],
                                 ["staff", "name", "department", "job", "bank", "tax_id", "id"])
                self.assertEqual(r["counts"]["private"], 3)
                self.assertNotIn("987654321", json.dumps(r))
                self.assertEqual(set(r["rows"][0]["values"]), set("EFGH"))

    def test_net_within_one_in_95_percent(self):
        self.assertEqual(self.sample("arithmetic")["totals"]["net"], "D")
        self.assertEqual(self.cols["D"]["total"], "net")

    def test_original_relative_fixed_lookup_and_names(self):
        r = self.sample("formulas")
        self.assertEqual(r["counts"]["formula"], 7)
        self.assertEqual(r["rows"][0]["values"]["E"], 1200)
        self.assertEqual(self.cols["E"]["relative"], "=SUM(C:D)")
        insurance = self.cols["F"]
        self.assertEqual(insurance["formula"], "=MIN(B3,$D$1)*$B$1")
        self.assertEqual(insurance["relative"], "=MIN(B,FIXED_D1)*FIXED_B1")
        self.assertEqual(insurance["fixed"]["FIXED_B1"], dict(cell="B1", label="Rate", value=0.08))
        self.assertEqual(insurance["fixed"]["FIXED_D1"]["value"], 36000)
        self.assertEqual(self.cols["G"]["relative"], "=IF(B<20000,0,IF(B<40000,B*10%,B*20%))")
        self.assertEqual(self.cols["H"]["relative"], "=ROUND(B,-3)")
        self.assertEqual(self.cols["I"]["relative"], "=VLOOKUP(B,'Rate sheet'!$A$2:$B$3,2,TRUE)")
        self.assertEqual(self.cols["I"]["functions"], ["VLOOKUP"])
        self.assertEqual(self.cols["J"]["relative"], "=B*FIXED_B1")
        self.assertEqual(self.cols["J"]["names"]["BonusRate"], "'March'!$B$1")
        self.assertEqual(self.cols["K"]["relative"], self.cols["I"]["relative"])
        self.assertTrue(all(c["shape_count"] == 1 for c in r["columns"][4:]))

    def test_main_shape_is_not_first(self):
        self.sample("different")
        col = self.cols["E"]
        self.assertEqual((col["formula"], col["formula_row"]), ("=SUM(C4:D4)", 4))
        self.assertEqual((col["shape_count"], col["different_rows"]), (2, [3, 9]))

    def test_typed_over_formula(self):
        r = self.sample("mixed")
        self.assertEqual(self.cols["G"]["kind"], "mixed")
        self.assertEqual(self.cols["G"]["typed_rows"], [4, 7, 12])
        self.assertEqual(self.cols["G"]["different_rows"], [])
        self.assertEqual(r["rows"][1]["values"]["G"], 999)

    def test_missing_saved_results_are_not_zero(self):
        r = self.sample("uncalculated", "problems")
        self.assertEqual(r["problems"], ["Open this file in Excel, save it, and upload it again."])
        self.assertNotIn("E", r["rows"][0]["values"])
        self.assertEqual(self.cols["E"]["formula"], "=SUM(C3:D3)")

    def test_csv_is_values_only(self):
        r = self.sample("csv")
        self.assertEqual(r["rows"][0]["key"], "001")
        self.assertEqual(r["rows"][0]["values"], {"C": 1234.5})
        self.assertEqual(self.cols["D"]["kind"], "text")
        self.assertNotIn("formula", self.cols["D"])

    def test_limits_and_no_key(self):
        for case, word in (("many", "5,000"), ("sheets", "20"), ("wide", "300"), ("no_key", "Staff")):
            with self.subTest(case=case):
                r = self.sample(case, "problems")
                self.assertFalse(r["rows"])
                self.assertIn(word, r["problems"][0])
        self.assertIn("too long", self.sample("plain", "problems", seconds=0)["problems"][0])

    def test_bad_inputs_and_kept_files(self):
        for data, name in [(None, None), (b"secret", "secret.xlsx"), (b"\xff", "secret.csv"), (b"", "empty.csv")]:
            result = read(data, name)
            self.assertTrue(result["problems"])
            self.assertNotIn("secret", json.dumps(result))
        for name in ("pay.xls", "pay.PDF"):
            self.assertEqual(read(b"", name)["state"], "not_read")

    def test_a1_bilingual_headings_and_keys(self):
        r = self.sample("bilingual")
        self.assertEqual(r["rows"][0]["details"], dict(staff="OW1", name="Demo One", job="Packer"))
        self.assertEqual(r["totals"], {"gross": "F"})
        self.assertNotIn("A", r["rows"][0]["values"])
        for label in ("Code", "Mã số", "MSNV", "Emp. Code", "NIP", "No. Karyawan", "Mã NV", "Staff No"):
            with self.subTest(label=label):
                self.assertEqual(self.sample("alias:"+label)["rows"][0]["details"]["staff"], "OW0")

    def test_a2_export(self):
        r = self.sample("export")
        self.assertEqual((r["people"], r["counts"]["typed"]), (100, 79))

    def test_a3_deep_titles(self):
        for row in (6, 12, 29, 60):
            self.assertEqual(self.sample("titles:"+str(row))["heading_rows"], [row])

    def test_a4_choose_main_table_and_explain(self):
        for case in ("legend", "side_legend", "two_blocks"):
            with self.subTest(case=case):
                r = self.sample(case)
                self.assertEqual(r["people"], 68)
                self.assertTrue(r["warnings"])
                self.assertEqual(len(r["columns"]), 3)
        self.assertIn("table", " ".join(self.sample("similar", "problems")["problems"]))

    def test_a5_filled_width_not_styles(self):
        self.assertEqual(self.sample("inflated")["people"], 2)
        self.assertEqual(self.sample("sparse_columns")["rows"][0]["values"]["LM"], 450)

    def test_a6_retry_plain_loader(self):
        original = reader.load_workbook

        def fail_fast(*args, **kwargs):
            if kwargs.get("read_only"):
                raise ValueError("synthetic failure")
            return original(*args, **kwargs)

        with patch.object(reader, "load_workbook", fail_fast):
            r = self.sample("fallback")
        self.assertEqual(len(r["candidates"]), 8)
        self.assertTrue(r["warnings"])

    def test_a7_totals(self):
        for names in ("Lương gross|Các khoản khấu trừ|Thực lĩnh|Tổng chi phí",
                      "Total income|Total deductions|Take home|Total cost",
                      "Penghasilan bruto|Jumlah potongan|Gaji bersih|Company cost"):
            self.assertEqual(self.sample("totals:"+names)["totals"],
                             dict(gross="B", deductions="C", net="D", employer_cost="E"))

    def test_a8_function_prefixes(self):
        self.sample("functions")
        for letter in "CD":
            self.assertEqual(self.cols[letter]["functions"], ["IFS"])

    def test_a9_explain_other_files(self):
        for case, word in (("empty_pay", "no people yet"), ("annual", "one person"),
                           ("vertical_pay", "one person"), ("payment", "bank payment file")):
            with self.subTest(case=case):
                self.assertIn(word, self.sample(case, "problems")["problems"][0])

    def test_a10_select_each_month(self):
        r = self.sample("eight_months")
        self.assertEqual(len(r["candidates"]), 8)
        for i, candidate in enumerate(r["candidates"]):
            month = self.sample("eight_months", sheet=candidate["sheet"])
            self.assertEqual(month["rows"][0]["values"], {"F": 3000+i})

    def test_b1_people_are_not_total_labels(self):
        self.assertEqual(self.sample("real_people")["people"], 4)

    def test_b2_sequences_group_sums_and_signers(self):
        r = self.sample("false_people")
        self.assertEqual([p["row"] for p in r["rows"]], [4, 5, 7])
        self.assertTrue(r["warnings"])

    def test_b3_coincidence(self):
        r = self.sample("coincidence")
        self.assertEqual(r["people"], 3)
        self.assertTrue(r["warnings"])

    def test_b4_neutral_groups_first_identity_and_side_by_side(self):
        r = self.sample("context")
        self.assertEqual(r["rows"][0]["details"], {"staff": "OW1", "name": "Demo One"})
        self.assertEqual(r["rows"][0]["values"], {"C": 80, "D": 100, "G": 3500})
        r = self.sample("duplicate_details")
        self.assertEqual(r["rows"][0]["details"], {"staff": "OW1", "name": "Demo One"})
        self.assertTrue(r["warnings"])
        r = self.sample("side", "problems")
        self.assertEqual(r["rows"][0]["key"], "A1")
        self.assertEqual(r["rows"][0]["values"], {"B": 100})

    def test_b5_private_word_boundaries(self):
        r = self.sample("safe_words")
        self.assertEqual(r["rows"][0]["key"], "OW1")
        self.assertEqual(len(r["rows"][0]["values"]), 5)

    def test_b6_no_secret_in_any_metadata_or_values(self):
        r = self.sample("secrets")
        self.assertEqual(r["counts"]["private"], 13)
        self.assertNotIn("87654321", json.dumps(r))
        self.assertTrue(r["warnings"])

    def test_b7_column_then_file_separators(self):
        r = self.sample("separators")
        self.assertEqual(r["rows"][0]["values"], dict(B=5000000, C=1.125, D=500000))
        self.assertEqual(r["rows"][1]["values"], dict(B=500000, C=2.5, D=125000))
        ambiguous = self.sample("ambiguous")
        self.assertTrue(ambiguous["warnings"])
        self.assertEqual(ambiguous["rows"][0]["values"]["B"], 1.125)

    def test_b8_sparse_and_half(self):
        self.sample("sparse")
        self.assertEqual((self.cols["C"]["kind"], self.cols["C"]["filled"]), ("typed", 4))
        self.assertEqual(self.cols["D"]["kind"], "mixed")

    def test_b9_plain_two_row_headings(self):
        r = self.sample("two_headings")
        self.assertEqual(r["heading_rows"], [1, 2])
        self.assertEqual(self.cols["D"]["label"], "Deductions / Tax")
        self.assertEqual(self.cols["E"]["label"], "Deductions / Loan")
        self.assertNotIn("deductions", r["totals"])

    def test_b10_validate_totals_and_preserve_alternatives(self):
        r = self.sample("two_nets")
        self.assertEqual(r["total_candidates"]["net"], ["D", "E"])
        self.assertNotIn("net", r["totals"])
        self.assertTrue(r["warnings"])
        self.assertTrue(self.sample("bad_total")["warnings"])
        self.assertEqual(self.sample("relief")["totals"]["deductions"], "C")

    def test_b11_b12_prefixed_and_whole_ranges(self):
        self.sample("addresses")
        self.assertEqual(self.cols["C"]["relative"], "=Att!B")
        self.assertEqual(self.cols["C"]["shape_count"], 1)
        self.assertEqual(self.cols["D"]["shape_count"], 2)
        self.assertIn("COLUMNS", self.cols["D"]["relative"])
        self.assertIn("ROWS", self.cols["E"]["relative"])

    def test_b13_fixed_rates_above_and_below(self):
        r = self.sample("parameters")
        self.assertEqual(r["people"], 2)
        self.assertEqual(self.cols["C"]["fixed"]["FIXED_C2"]["value"], 0.08)
        self.assertEqual(self.cols["D"]["fixed"]["FIXED_B7"]["value"], 0.05)
        self.assertIn("B7", " ".join(self.sample("missing_fixed", "problems")["problems"]))

    def test_b14_formula_details(self):
        self.sample("formula_details")
        self.assertEqual(self.cols["C"]["shape_count"], 1)
        self.assertEqual(self.cols["D"]["formula"], "=B2*2")
        self.assertEqual(self.cols["D"]["relative"], "=B*2")
        self.assertEqual(self.cols["E"]["names"]["SIRATE"], 0.08)
        self.assertEqual(self.cols["F"]["ranges"]["$I$7:$J$9"], [[0, .01], [3000, .02], [6000, .03]])
        self.assertEqual(self.cols["G"]["kind"], "typed")

    def test_b14_empty_and_error_results(self):
        self.assertFalse(self.sample("empty_result")["problems"])
        r = self.sample("errors", "problems")
        self.assertIn("C2", " ".join(r["problems"]))
        self.assertNotIn("save it", " ".join(r["problems"]))

    def test_skip_bad_sheet(self):
        r = self.sample("bad_neighbour")
        self.assertEqual(r["people"], 2)
        self.assertIn("5,000", " ".join(r["warnings"]))

    def test_partial_timeout(self):
        ticks = iter([0]*100)
        with patch.object(reader, "monotonic", lambda: next(ticks, 10)):
            r = self.sample("partial", "problems", seconds=1)
        self.assertGreater(r["people"], 0)
        self.assertLess(r["people"], 250)
        self.assertIn("too long", " ".join(r["problems"]))

    def test_duplicate_missing_hidden_and_elapsed_hours(self):
        r = self.sample("row_issues")
        self.assertEqual(r["rows"][0]["values"]["C"], 27.5)
        self.assertEqual(r["unassigned"][0]["values"]["B"], 100)
        self.assertEqual(r["people"], 2)
        for word in ("hidden", "more than once", "no person"):
            self.assertIn(word, " ".join(r["warnings"]).lower())

    def test_four_headings_and_split_names(self):
        r = self.sample("four_headings")
        self.assertEqual(r["heading_rows"], [1, 2, 3, 4])
        self.assertTrue(r["warnings"])
        self.assertEqual(self.sample("split_name")["rows"][0]["key"], "Demo One")

    def test_currency_and_untidy_csv(self):
        self.assertEqual(self.sample("money")["rows"][0]["values"]["B"], 5000000)
        self.assertEqual(self.sample("tab")["people"], 2)
        for case in ("quotes", "unclosed"):
            r = self.sample(case)
            self.assertEqual(r["people"], 2)
            self.assertEqual(r["rows"][0]["values"]["C"], 1200)
            self.assertTrue(r["warnings"])

    def test_shared_formula_and_sum_across_columns(self):
        r = self.sample("shared")
        self.assertEqual(self.cols["D"]["relative"], "=SUM(B:C)")
        self.assertEqual(self.cols["D"]["shape_count"], 1)
        self.assertEqual(r["rows"][2]["values"]["D"], 2054)

    def test_long_digit_strings_used_as_money(self):
        r = self.sample("linked_amounts")
        self.assertEqual(r["rows"][0]["values"]["B"], 1200000002)
        self.assertEqual(r["rows"][0]["values"]["C"], 1300000002)

    def test_sum_of_one_person_is_still_a_subtotal(self):
        self.assertEqual(self.sample("vertical_one")["people"], 1)

    def test_p1_corrections_override_rules_and_round_trip(self):
        choices = {"heading_rows": [2], "key_column": "A", "name_column": "B",
                   "columns": {"C": {"use": "pay", "label": "Basic pay", "show_private": True}, "D": {"use": "private"},
                               "E": {"use": "detail"}, "F": {"use": "leave_out"}},
                   "rows": {"4": {"person": True}, "5": {"person": False}},
                   "totals": {"net": "G", "deductions": None}}
        r = self.sample("corrections", corrections=choices)
        self.assertEqual(r["corrections"], choices)
        self.assertTrue(r["corrected"])
        self.assertEqual(r["totals"], {"net": "G"})
        self.assertEqual([p["key"] for p in r["rows"]], ["OW1", "Total"])
        self.assertEqual(r["rows"][0]["values"], {"C": 100, "G": 150})
        self.assertEqual(r["rows"][0]["details"]["E"], "Team A")
        self.assertTrue(r["rows"][1]["corrected"])
        self.assertTrue(r["review"]["excluded_rows"][0]["corrected"])
        self.assertEqual(self.cols["C"]["label"], "Basic pay")
        self.assertTrue(all(c["corrected"] for c in r["review"]["columns"]))
        self.assertEqual(self.sample("corrections", corrections=r["corrections"]), r)

    def test_p1_impossible_and_unknown_choices(self):
        for c in ({"x": 1}, {"heading_rows": [999]}, {"heading_rows": []}, {"key_column": "ZZ"},
                  {"name_column": 2}, {"totals": {"gross": "ZZ"}}, {"totals": {"tax": "C"}},
                  {"columns": {"B": {"use": "other"}}}, {"rows": {999: {"person": True}}},
                  {"rows": {2: {"person": "no"}}}, {"rows": {1: {"person": True}}},
                  {"columns": {"C": {"use": "private"}}, "totals": {"gross": "C"}}):
            with self.subTest(c=c):
                self.assertTrue(self.sample("plain", "problems", corrections=c)["problems"])

    def test_p1_null_total_and_reinstate_side_column(self):
        r = self.sample("arithmetic", corrections={"totals": {"net": None}})
        self.assertNotIn("net", r["totals"])
        r = self.sample("side_cost", corrections={"columns": {"E": {"use": "pay"}}})
        self.assertEqual(r["rows"][0]["values"]["E"], 500)
        r = self.sample("audit_ok", corrections={"rows": {4: {"person": False}}})
        self.assertEqual(r["people"], 7)
        self.assertEqual(r["review"]["cross_foot"][0]["people_total"], 3300)

    def test_p2_review_accounts_for_rows_and_columns(self):
        r = self.sample("audit_ok")
        review = r["review"]
        self.assertEqual((review["heading_rows"], review["key_column"], review["name_column"]), ([1], "B", "C"))
        self.assertEqual([p["row"] for p in review["first_people"]], [2, 3, 4])
        self.assertEqual([p["row"] for p in review["last_people"]], [7, 8, 9])
        self.assertEqual(review["first_people"][0]["name"], "Demo 1")
        self.assertEqual({x["row"]: x["reason"] for x in review["excluded_rows"]},
                         {10: "blank", 11: "total", 12: "headcount", 13: "signature", 14: "after the table"})
        self.assertEqual(len(review["columns"]), 5)
        self.assertEqual(review["columns"][-1]["reason"], "private by its heading")
        self.assertNotIn("90000000", json.dumps(r))
        self.assertEqual(sum("Tax number" in w for w in r["warnings"]), 1)
        self.assertFalse(review["cross_foot"])

    def test_p3_checks(self):
        r = self.sample("audit")
        self.assertEqual(r["review"]["cross_foot"], [
            {"row": 11, "column": "D", "sheet_total": 3900, "people_total": 3600}])
        self.assertEqual({h["expected"] for h in r["review"]["headcounts"]}, {9, 10})
        self.assertTrue(any("3,900" in w and "3,600" in w for w in r["warnings"]))
        self.assertIn("name", " ".join(self.sample("amount_name")["warnings"]).lower())
        self.assertNotIn("look like amounts", " ".join(self.sample("amount_key")["warnings"]))
        self.assertEqual(self.sample("bad_total")["totals"], dict(gross="B", deductions="C", net="D"))

    def test_m1_pay_is_not_a_name(self):
        for case in ("cpf", "insurance"):
            r = self.sample(case)
            self.assertEqual(set(r["rows"][0]["values"]) & set("CDEFGHI"), set("CDEFGHI"))
            self.assertEqual(r["rows"][0]["details"].get("name"), "Demo 0" if case=="insurance" else None)
        r = self.sample("amount_name")
        self.assertIn("B", r["rows"][0]["values"])
        self.assertIsNone(r["review"]["name_column"])

    def test_m2_money_with_private_words(self):
        r = self.sample("private_pay")
        self.assertEqual(set(r["rows"][0]["values"]), set("BCDEFGHIJK"))
        self.assertTrue(r["warnings"])

    def test_m3_private_numbers_and_groups(self):
        for case in ("more_ids", "bank_groups"):
            r = self.sample(case)
            self.assertEqual(set(r["rows"][0]["values"]), {"B"} if case=="more_ids" else {"G"})
            self.assertNotIn("8123456", json.dumps(r))
            for col in r["columns"]:
                if col["kind"] == "private":
                    self.assertEqual(sum(f"'{col['label']}'" in w for w in r["warnings"]), 1)

    def test_m4_keep_cumulative_formulas(self):
        for case in ("ytd", "whole_sum", "running"):
            self.assertEqual(self.sample(case)["people"], 5)

    def test_m5_keep_unpaid_people(self):
        for case in ("unpaid", "unpaid_last"):
            r = self.sample(case)
            self.assertEqual(r["people"], 2)
            self.assertEqual(r["rows"][1]["values"], {})
            self.assertTrue(r["warnings"])

    def test_m6_numbering_and_summaries(self):
        r = self.sample("numbering")
        self.assertEqual([p["row"] for p in r["rows"]], [5])
        self.assertEqual([p["reason"] for p in r["review"]["excluded_rows"]], ["column numbers"]*3)
        r = self.sample("before_group")
        self.assertEqual([p["row"] for p in r["rows"]], [3, 4])

    def test_m7_review_side_columns(self):
        for case in ("side_cost", "side_gross"):
            r = self.sample(case)
            self.assertEqual(r["rows"][0]["details"], {"staff": "OW1"})
            self.assertEqual(r["rows"][0]["values"], {"B": 1234})
            self.assertNotIn("gross", r["totals"])
            self.assertEqual([c["reason"] for c in r["review"]["columns"][-2:]], ["side table"]*2)
            self.assertTrue(any("beside" in w for w in r["warnings"]))

    def test_m8_pivot(self):
        self.assertIn("across the top", self.sample("pivot", "problems")["problems"][0])

    def test_m9_neutral_groups(self):
        for case in ["company_line"] + ["group2:"+s for s in
                ("Staff details", "Thông tin cá nhân", "Thông tin chung", "Nhân viên", "Orchid Works")]:
            with self.subTest(case=case):
                r = self.sample(case)
                self.assertEqual(r["totals"], dict(gross="C", deductions="D", net="E"))
                self.assertEqual(r["rows"][0]["key"], "OW1")

    def test_dates_and_number_headings(self):
        self.assertEqual(len(self.sample("dated_headers")["rows"][0]["values"]), 5)
        for case in ("date_months", "text_months"):
            r = self.sample(case)
            self.assertEqual(r["heading_rows"], [1, 2])
            self.assertNotEqual(self.cols["B"]["label"], self.cols["D"]["label"])
            self.assertTrue(r["warnings"])

    def test_fixed_date_and_text(self):
        r = self.sample("fixed_text")
        self.assertEqual(self.cols["C"]["fixed"]["FIXED_B1"]["value"], "2026-03-01")
        self.assertEqual(self.cols["D"]["fixed"]["FIXED_D1"]["value"], "USD")
        self.assertTrue(r["warnings"])

    def test_displayed_keys_names_and_merged_department(self):
        r = self.sample("ids_and_masks")
        self.assertEqual([p["key"] for p in r["rows"]], ["NV0011", "NV0012"])
        self.assertEqual(r["rows"][1]["details"]["department"], "Packing")
        self.assertEqual(r["rows"][0]["details"]["name"], "Demo 2")
        self.assertEqual(self.cols["D"]["formula"], "=C2*1+8")

    def test_bank_hidden_or_broken_sheet(self):
        self.assertIn("bank payment", self.sample("named_bank", "problems")["problems"][0])
        r = self.sample("hidden_tab")
        self.assertEqual(r["sheet"], "March")
        self.assertTrue(any("hidden" in w for w in r["warnings"]))
        self.assertEqual(self.sample("hidden_tab", sheet="Sheet 1")["people"], 3)
        original = reader._load_sheet

        def broken(ws, *args):
            if ws.title == "Sheet 2":
                raise ValueError("invented damage")
            return original(ws, *args)

        with patch.object(reader, "_load_sheet", broken):
            r = self.sample("broken_tab")
        self.assertEqual(len(r["candidates"]), 7)
        self.assertTrue(any("Sheet 2" in w for w in r["warnings"]))

    def test_error_list_is_bounded(self):
        r = self.sample("few_errors")
        self.assertNotIn("C", r["rows"][0]["values"])
        self.assertEqual(r["review"]["error_count"], 12)
        self.assertEqual(len(r["review"]["error_cells"]), 10)
        self.assertIn("C2", " ".join(r["warnings"]))
        self.assertNotIn("C13", " ".join(r["warnings"]))

    def test_protected_filtered_percent_and_negative_deductions(self):
        r = self.sample("protected")
        self.assertEqual(r["people"], 4)
        self.assertEqual(r["rows"][0]["key"], "002")
        self.assertEqual(r["rows"][0]["values"]["C"], .08)
        self.assertEqual(r["totals"], dict(gross="F", deductions="E", net="G"))
        self.assertEqual(len(self.sample("wide_ok")["columns"]), 300)
        self.assertEqual(self.sample("formula_heading")["columns"][1]["label"], "Basic")

    def test_total_in_sequence_column_and_large_component(self):
        r = self.sample("edge_total")
        self.assertEqual(r["rows"][0]["values"]["D"], 123000000)
        self.assertEqual(r["review"]["cross_foot"][0]["column"], "C")
        self.assertEqual(r["review"]["excluded_rows"][0]["reason"], "total")

    def test_sequence_checks_final_excluded_person(self):
        r = self.sample("sequence_only", corrections={"rows": {3: {"person": False}}})
        self.assertEqual(r["review"]["headcounts"], [dict(source="sequence", row=3, expected=2, people=1)])

    def test_unconfirmed_summary_with_two_keys_stays(self):
        r = self.sample("roman_staff")
        self.assertEqual(r["people"], 3)
        self.assertTrue(r["warnings"])

    def test_damaged_xml_isolated_before_sheet_iteration(self):
        r = self.sample("damaged_xml")
        self.assertEqual(len(r["candidates"]), 7)
        self.assertTrue(any("Sheet 2" in note for note in r["warnings"]))

    def test_currencies_nested_lookup_and_non_workbooks(self):
        self.sample("exchange")
        self.assertEqual(self.cols["C"]["fixed"]["FIXED_B1"]["value"], 25000)
        self.assertEqual(self.cols["D"]["functions"], ["IFERROR", "VLOOKUP"])
        for data in (b"<html><body>Pay</body></html>", bytes.fromhex("d0cf11e0a1b11ae1"), b"EncryptedPackage"):
            self.assertEqual(read(data, "renamed.xlsx")["state"], "problems")

    def test_third_summary_rows_and_doubt(self):
        for label in ("Marketing", "OPS", "numbers", "Total staff cost", "Totals", "Total (6 pax)", "TOTAL SGD",
                      "Tổng cộng (VND)", "Total Payroll", "Sum", "รวม", "Subtotal Operations", "Operations total",
                      "Finance", "Number of employees: 7", "Headcount: 7", "Tổng số nhân viên"):
            with self.subTest(label=label):
                r = self.sample("line:"+label)
                self.assertEqual(r["people"], 4 if label=="Marketing" else 2)
                if label=="Totals":
                    self.assertEqual(r["review"]["cross_foot"][0]["sheet_total"], 3300)
                if ": 7" in label:
                    self.assertEqual(r["review"]["headcounts"][0]["expected"], 7)
        r = self.sample("line:Adjustment")
        self.assertTrue(any("Row 4" in w and "Adjustment" in w for w in r["warnings"]))
        self.assertEqual(r["rows"][-1]["values"]["C"], -50)

    def test_third_names_with_accents(self):
        r = self.sample("accented")
        self.assertEqual([p["row"] for p in r["rows"]], [2, 3, 4, 5, 6])
        self.assertFalse(r["warnings"])

    def test_third_money_and_formats(self):
        r = self.sample("money_strings")
        self.assertEqual([p["values"]["D"] for p in r["rows"]],
                         [1200, 1200, 950, 1200000, 2000000, -500, -500, 120000])
        r = self.sample("marks")
        self.assertEqual(self.cols["E"]["kind"], "text")
        self.assertIn("stored as text", " ".join(r["warnings"]))
        choices = {"decimal_mark": ",", "columns": {"D": {"decimal_mark": "."},
                   "E": {"use": "pay", "number_format": "hours"}}}
        r = self.sample("marks", corrections=choices)
        self.assertEqual(r["corrections"], choices)
        self.assertEqual(r["rows"][0]["values"], dict(C=950000, D=3.75, E=7.5))
        self.assertEqual(r["rows"][1]["values"]["E"], 1.75)
        choices["columns"]["D"]["number_format"] = "percentage"
        rate = self.sample("marks", corrections=choices)
        self.assertEqual(rate["corrections"], choices)
        self.assertEqual(rate["rows"][0]["values"]["D"], 3.75)
        for choice in ({"decimal_mark": ":"}, {"columns": {"E": {"number_format": "?"}}},
                       {"columns": {"C": {"show_private": 1}}}):
            self.sample("marks", "problems", corrections=choice)

    def test_third_private_headings_and_groups(self):
        r = self.sample("personal")
        self.assertEqual(r["counts"]["private"], 12)
        self.assertEqual(len(r["warnings"]), 1)
        self.assertEqual(len(r["review"]["warnings"]), 12)
        for value in ("73519260", "0912", "@orchid.test", "Lane 27", "1984", "073519"):
            self.assertNotIn(value, json.dumps(r))
        for name in ("Payment details", "Banking information", "Chuyển khoản", "Rekening", "CCCD", "Insurance", "BHXH", "Tax"):
            with self.subTest(name=name):
                r = self.sample("sensitive:"+name)
                self.assertEqual(self.cols["E"]["kind"], "private")
                self.assertNotIn("73519260", json.dumps(r))

    def test_third_private_consent_per_column(self):
        for choice in ({"columns": {"E": {"use": "pay"}}}, {"columns": {"E": {"use": "detail"}}},
                       {"key_column": "E"}, {"totals": {"net": "E"}}, {"name_column": "E"},
                       {"columns": {"P": {"use": "pay"}}}):
            with self.subTest(choice=choice):
                r = self.sample("personal", "problems", corrections=choice)
                self.assertIn("private", " ".join(r["problems"]))
                letter = "P" if "P" in choice.get("columns", {}) else "E"
                choice.setdefault("columns", {}).setdefault(letter, {})["show_private"] = True
                r = self.sample("personal", corrections=choice)
                self.assertTrue(any("show private" in w and letter in w for w in r["warnings"]))
                self.assertNotEqual(self.cols[letter]["kind"], "private")

    def test_third_private_formula_and_other_sheet(self):
        for case in ("literals", "other_rates"):
            r = self.sample(case, sheet="March")
            for secret in ("@orchid.test", "73519260"):
                self.assertNotIn(secret, json.dumps(r))
        for k in "EF":
            self.assertEqual(list(self.cols[k]["fixed"].values()),
                             [dict(sheet="Params", cell="B1", value=.1, label="Rate")])
        self.assertIn("$C$2", " ".join(r["warnings"]))
        self.assertIn("Z3", " ".join(r["warnings"]))
        self.assertEqual(r["review"]["columns"][-1]["different_rows"], [5])
        self.assertIn("row 5", " ".join(r["warnings"]))

    def test_third_total_choices_and_arithmetic(self):
        totals = dict(gross="E", deductions="F", net="G")
        for case in ("units", "unpaid", "reimburse", "four", "cents", "Net wages", "Net Payable", "LƯƠNG THỰC LĨNH", "Còn lại"):
            with self.subTest(case=case):
                r = self.sample("check:"+case)
                self.assertEqual(r["totals"], totals)
                n = {"four": 4, "reimburse": 6, "cents": 6}.get(case, 0)
                self.assertEqual(len(r["review"]["net_differences"]), n)
                if n:
                    self.assertIn(f"{n} people", " ".join(r["warnings"]))
        r = self.sample("check:reimburse", corrections={"totals": totals})
        self.assertEqual(r["totals"], totals)
        self.assertIn("6 people", " ".join(r["warnings"]))
        self.assertIn("net pay column", " ".join(self.sample("missing_net")["warnings"]))

    def test_third_job_allowance(self):
        for label in ("Chức vụ", "Position", "Job", "Department"):
            r = self.sample("job:"+label)
            self.assertEqual(r["rows"][0]["values"]["E"], 300)
            self.assertIn(label, " ".join(r["warnings"]))

    def test_third_sheet_choice_and_one_pass(self):
        self.assertEqual(self.sample("compete")["sheet"], "March")
        w = " ".join(self.sample("close_months")["warnings"])
        self.assertIn("March", w)
        self.assertIn("Month 1", w)
        with patch.object(reader, "_load_sheet", wraps=reader._load_sheet) as load_sheet, \
             patch.object(reader, "_table", wraps=reader._table) as table:
            r = self.sample("twelve", sheet="Month 11", corrections={"key_column": "A"})
            self.assertEqual((load_sheet.call_count, table.call_count, r["people"]), (1, 1, 800))

    def test_third_join_names_and_aliases(self):
        for names in ("Staff no|Họ|Tên", "Staff no|Given name|Family name", "Staff no|Surname",
                      "Staff no|Name of the employee", "Mã|Tên NV", "EE ID|EE Name",
                      "Worker ID|Emp Name", "Staff no|Name of Employee", "Staff no|Full Name (English)"):
            with self.subTest(names=names):
                p = self.sample("names:"+names)["rows"][0]
                self.assertEqual(p["key"], "E1")
                self.assertEqual(p["details"]["name"], "Trần Lan" if names.count("|")==2 else "Demo One")
        self.assertIn("name column", " ".join(self.sample("coincidence")["warnings"]))

    def test_third_stray_cell(self):
        r = self.sample("stray")
        self.assertLess(len(json.dumps(r)), 10000)
        self.assertIn("B1048000", " ".join(r["warnings"]))
        self.assertEqual(r["review"]["excluded_rows"][0], dict(row=4, end_row=1047999, reason="blank"))

    def test_third_calmer_cross_checks(self):
        for case in ("dept_only", "company", "rates", "restarts"):
            with self.subTest(case=case):
                r = self.sample(case)
                self.assertFalse(r["review"]["cross_foot"] or r["review"]["headcounts"])
        r = self.sample("many_gaps")
        self.assertEqual(len(r["review"]["cross_foot"]), 2)
        self.assertEqual(len(r["warnings"]), 1)
        for word in ("2 columns", "1,100.33", "2,100", "rows we read as people"):
            self.assertIn(word, r["warnings"][0])
        self.assertEqual(self.sample("small_gap")["review"]["cross_foot"][0]["column"], "D")

    def test_third_nearby_layouts(self):
        r = self.sample("repeat_head")
        self.assertEqual(r["people"], 4)
        self.assertEqual(r["review"]["excluded_rows"], [{"row": 4, "reason": "repeated heading"}])
        self.assertEqual(len(self.sample("adjoining")["columns"]), 4)
        self.sample("centred")
        self.assertNotIn("Earnings", self.cols["E"]["label"])

    def test_third_saved_values_and_formulas_share_a_parser(self):
        from openpyxl.worksheet._reader import WorkSheetParser
        original = WorkSheetParser.parse
        with patch.object(WorkSheetParser, "parse", autospec=True, side_effect=original) as parse:
            r = self.sample("formulas", sheet="March", corrections={"key_column": "A"})
            self.assertEqual(parse.call_count, 1)
            self.assertEqual(self.cols["E"]["formula"], "=SUM(C3:D3)")
            self.assertEqual(r["rows"][0]["values"]["E"], 1200)

    def test_fourth_blank_totals_do_not_lose_a_month(self):
        for case in ("blank_total_month", "blank_total_names", "blank_total_csv"):
            with self.subTest(case=case):
                r = self.sample(case)
                self.assertEqual(r["people"], 2 if case.endswith("csv") else 4)
                self.assertEqual(r["sheet"], "CSV" if case.endswith("csv") else "March")
                self.assertEqual(r["review"]["excluded_rows"][-1]["reason"], "total")
                self.assertFalse(r["unassigned"])

    def test_fourth_row_failure_keeps_partial_review(self):
        original = reader._summary_formula

        def broken(fx, pay, i):
            if i == 4:
                raise ValueError("internal error")
            return original(fx, pay, i)

        with patch.object(reader, "_summary_formula", broken):
            r = self.sample("row_failure", "problems")
        self.assertEqual(r["people"], 2)
        self.assertEqual(r["review"]["heading_rows"], [1])
        self.assertEqual(len(r["review"]["columns"]), 4)
        self.assertEqual(r["review"]["excluded_rows"][0], dict(row=4, reason="could not read"))
        self.assertIn("row 4", r["problems"][0])

    def test_fourth_arithmetic_and_private_text(self):
        r = self.sample("limits")
        self.assertEqual(self.cols["E"]["fixed"]["FIXED_D1"]["value"], 46800000)
        self.assertEqual(self.cols["F"]["formula"], "=MAX(0,C6-11000000)*5%")
        self.assertIn("11000000", self.cols["F"]["relative"])
        self.assertEqual(self.cols["G"]["ranges"]["$A$2:$B$4"], [[0,.05],[10000000,.1],[30000000,.15]])
        self.assertIn(">=11000000,ROUND(C/100000000", self.cols["H"]["relative"])
        self.assertNotIn("78123901", json.dumps(r))
        r = self.sample("quoted_codes")
        self.assertEqual(self.cols["E"]["shape_count"], 1)
        self.assertIn("[private]", self.cols["E"]["formula"])
        self.assertNotIn("0912", json.dumps(r))

    def test_fourth_names_are_not_headings_or_total_labels(self):
        r = self.sample("surname_headings")
        self.assertEqual([p["details"]["last"] for p in r["rows"]], ["Lee", "Ma", "Hồ", "Mã", "Ho"])
        for name in ("Tống Thị Hoa", "Công Văn Minh", "Tong Ah Kow", "Sum Wai Keung", "All Bright"):
            for mode in ("name", "staff", "sequence"):
                with self.subTest(name=name, mode=mode):
                    r = self.sample(f"person:{mode}:{name}")
                    self.assertEqual([p["row"] for p in r["rows"]], [2,3,4])
                    self.assertEqual(r["rows"][1]["details"]["name"], name)

    def test_fourth_majority_and_coded_group(self):
        for case, expected in (("coinciding_names", 4), ("coded_group", 2), ("half_paid", 3), ("one_equal", 3)):
            with self.subTest(case=case):
                r = self.sample(case)
                self.assertEqual(r["people"], expected)
                if case=="coded_group":
                    self.assertEqual([p["key"] for p in r["rows"]], ["E1","E2"])

    def test_fourth_source_beats_linked_copy(self):
        for case in ("bank_copy", "full_copy"):
            r = self.sample(case)
            self.assertEqual(r["sheet"], "Payroll")
            self.assertEqual(r["people"], 40)
            self.assertEqual(len(r["totals"]), 3)

    def test_fourth_currency_words_and_signs(self):
        for label in ("Incentive", "Phụ cấp", "Thưởng", "Hoa hồng", "Lembur", "Claims"):
            with self.subTest(label=label):
                r = self.sample("cash:"+label)
                self.assertEqual([p["values"]["D"] for p in r["rows"]], [1250.5]*13+[-500,-500,400])

    def test_fourth_forced_numbers_list_failures(self):
        r = self.sample("force_numbers", corrections={"columns":{"D":{"number_format":"number"}}})
        self.assertEqual(r["rows"][1]["values"]["D"], 1250.5)
        self.assertEqual(r["review"]["number_errors"], ["D2","D4","D5","D7"])
        self.assertTrue(any("D2" in w for w in r["warnings"]))

    def test_fourth_private_by_heading_and_number_evidence(self):
        r = self.sample("number_words")
        self.assertEqual(r["counts"]["private"], 19)
        self.assertNotIn("7351926", json.dumps(r))
        self.sample("number_words", "problems", corrections={"columns":{"T":{"use":"pay"}}})
        r = self.sample("number_words", corrections={"columns":{"T":{"use":"pay","show_private":True}}})
        self.assertEqual(r["rows"][0]["values"]["T"], 7351926)
        for group in ("CPF", "EPF", "Thuế", "Bảo hiểm", "Contact"):
            with self.subTest(group=group):
                r = self.sample("merged_id:"+group)
                self.assertEqual(self.cols["E"]["kind"], "private")
                self.assertNotIn("73519260", json.dumps(r))
        r = self.sample("id_evidence")
        self.assertEqual(set(r["rows"][0]["values"]), set("CDEFGHIJK"))

    def test_fourth_name_parts_and_override_order(self):
        for labels in ("Họ và tên đệm|Tên", "Họ đệm|Tên", "Họ lót|Tên", "Surname|Given names",
                       "Family name|Given name(s)", "Surname|Middle name|First name"):
            with self.subTest(labels=labels):
                r = self.sample("parts:"+labels)
                self.assertEqual(r["rows"][0]["details"]["name"], "Trần Văn Lan")
        r = self.sample("parts:Left|Centre|Right", corrections={"name_column": ["d","b","c"]})
        self.assertEqual(r["rows"][0]["details"]["name"], "Lan Trần Văn")
        self.assertEqual(r["review"]["name_column"], ["D","B","C"])
        self.assertEqual(r["corrections"], {"name_column":["D","B","C"]})
        for bad in ([], ["A","A"], ["B", None], ["B","Z"]):
            self.sample("plain", "problems", corrections={"name_column":bad})

    def test_fourth_linked_inputs_and_alignment(self):
        r = self.sample("linked", sheet="March")
        linked = self.cols["Work hours!B"]
        self.assertEqual((linked["source_sheet"], linked["source_column"], linked["kind"], linked["label"]),
                         ("Work hours","B","typed","Hours"))
        self.assertEqual([p["values"]["Work hours!B"] for p in r["rows"]], [152,153,154,155])
        self.assertEqual(self.cols["F"]["inputs"], ["Work hours!B"])
        self.assertEqual(self.cols["E"]["inputs"], self.cols["F"]["inputs"])
        self.assertFalse(r["warnings"])
        r = self.sample("misaligned", sheet="March")
        self.assertNotIn("Work hours!B", r["rows"][1]["values"])
        self.assertIn("Work hours!B3", " ".join(r["warnings"]))
        r = self.sample("private_link", sheet="March")
        self.assertNotIn("Work hours!B", self.cols)
        self.assertNotIn("735192", json.dumps(r))

    def test_fourth_dashes_and_units(self):
        r = self.sample("dashes")
        self.assertEqual([p["values"].get("D") for p in r["rows"]], [2000,3000,None,None,None,None])
        for unit in ("Rp", "MYR", "S$", "THB", "USD", "hours", "XZY", "mixed"):
            with self.subTest(unit=unit):
                r = self.sample("units:"+unit)
                self.assertEqual(r["totals"], dict(gross="C", deductions="D", net="E"))

    def test_fourth_ten_clean_sheets(self):
        for mode in ("rounded", "Phone allowance", "Rates", "Notes", "Gross pay", "signature",
                     "Allowance", "currency", "threshold", "blank_total"):
            with self.subTest(mode=mode):
                r = self.sample("ordinary:"+mode)
                self.assertEqual(r["people"], 4)
                self.assertEqual(r["warnings"], [])
                self.assertEqual(r["review"]["warnings"], [])

    def test_fourth_bounded_signed_adjustments(self):
        r = self.sample("mixed_signs", seconds=12)
        self.assertEqual(r["people"], 5000)
        with patch.object(reader, "monotonic", return_value=2):
            with self.assertRaises(reader._Problem):
                reader._nearby([], 0, {"B":1}, {}, 1)
