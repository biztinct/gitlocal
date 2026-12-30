"""Check the review document against the product catalogue, without a database."""

import ast
import json
import re
import runpy
import subprocess
import unittest
from pathlib import Path
from xml.etree import ElementTree

from render_question_bank import STAGE_EIGHT_HIDDEN, STAGE_EIGHT_MERGED
from render_question_bank import GUIDE, CLAIM_HISTORY, COMPANY_HISTORY, HISTORY_ONLY, PAY_HISTORY, OVERTIME_HISTORY, ROSTER_HISTORY, PROTOTYPE, questions, render, update_prototype

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BANK = (HERE / "CLIENTSETUP_QUESTION_BANK.md").read_text()
QUESTIONS = [line.strip("|").split("|") for line in BANK.splitlines()
             if re.match(r"^\| [A-Z]{2}-\d+ \|", line)]
IDS = {row[0].strip() for row in QUESTIONS}


class QuestionBankCoverage(unittest.TestCase):
    def test_no_question_codes_in_visible_words(self):
        module = ROOT / 'pb_client_setup'
        code = re.compile(r'[A-Z]{2}-\d{2}')

        def check(source, words):
            self.assertNotRegex(words or '', code, str(source))

        for _, key, name, example, detail in questions(BANK):
            check(key, ' '.join((name, example, detail)))
        for path in (module / 'data').glob('*.xml'):
            for field in ElementTree.parse(path).iter('field'):
                if field.get('name') != 'bank_key':
                    check(path, field.text)
        # Earlier versions are migration inputs only. Check each live translation.
        history = json.loads((module / 'migrations/question_wording.json').read_text())
        for key, fields in history.items():
            for languages in fields.values():
                for versions in languages.values():
                    check(key, versions[-1])
        for path in (module / 'i18n').glob('*.po'):
            for match in re.finditer(r'^(?:msgid|msgstr)(?:\[\d+\])? (".*"(?:\n".*")*)', path.read_text(), re.M):
                check(path, ast.literal_eval('(' + match[1] + ')'))
        for directory in ('models', 'controllers'):
            for path in (module / directory).glob('*.py'):
                for call in ast.walk(ast.parse(path.read_text())):
                    if (isinstance(call, ast.Call) and call.args
                            and (getattr(call.func, 'id', '') == '_' or getattr(call.func, 'attr', '') == '_')
                            and isinstance(call.args[0], ast.Constant)):
                        check(path, call.args[0].value)
        for directory in ('views', 'static/src'):
            for path in (module / directory).rglob('*.js'):
                for message in re.finditer(r'''_t\(\s*(["'`])(.*?)\1''', path.read_text(), re.S):
                    check(path, message[2])
            for path in (module / directory).rglob('*.xml'):
                for node in ElementTree.parse(path).iter():
                    check(path, node.text)
                    check(path, node.tail)
                    for attr in ('string', 'title', 'placeholder', 'aria-label', 'help'):
                        check(path, node.get(attr))

    def test_translation_occurrences(self):
        # The importer ignores bare file paths even when msgfmt accepts them.
        for path in (ROOT / 'pb_client_setup' / 'i18n').glob('*.po'):
            for entry in path.read_text(encoding='utf-8').split('\n\n'):
                for refs in re.findall(r'^#: (.+)$', entry, re.M):
                    for ref in refs.split():
                        if ref.startswith(('model:', 'model_terms:')):
                            continue
                        with self.subTest(file=path.name, reference=ref):
                            self.assertRegex(ref, r'^code:addons/pb_client_setup/[^:]+:0$')
                            marker = 'odoo-python' if ref.endswith('.py:0') else 'odoo-javascript'
                            self.assertIn('#. ' + marker, entry.splitlines())

    def test_rows(self):
        self.assertEqual(len(QUESTIONS), len(IDS))
        for row in QUESTIONS:
            with self.subTest(question=row[0]):
                self.assertEqual(len(row), 4 if row[0].strip().startswith("AP-") else 5)
                self.assertTrue(all(cell.strip() for cell in row))
                self.assertTrue(row[1].partition("<br>")[0].strip().endswith("?"))
                self.assertNotRegex(row[1], r"(?i)odoo|\b(?:hr|pb|res)\.\w")

    def test_question_help(self):
        rows = list(questions(BANK))
        self.assertCountEqual(IDS, [key for _, key, _, _, _ in rows])
        self.assertEqual(len({example for *_, example, detail in rows}), len(rows))
        self.assertEqual(len({detail for *_, detail in rows}), len(rows))
        for _, key, question, example, detail in rows:
            with self.subTest(key=key):
                self.assertGreaterEqual(len(example.split()), 6)
                self.assertGreaterEqual(len(detail.split()), 6)
                self.assertNotIn(example, (question, detail))
                self.assertNotRegex(example + " " + detail, r"(?i)\bodoo\b|\b(?:pb|res)\.\w")
        self.assertEqual(GUIDE.read_text(), render(BANK))
        prototype = PROTOTYPE.read_text()
        self.assertEqual(prototype, update_prototype(BANK, prototype))

    def test_settings_steps_and_shortcuts(self):
        folder = ROOT / "pb_settings/static/src/js"
        words = (folder / "settings_studio.js").read_text()
        refs = set(re.findall(r'^\s*["\']?([\w./]+)["\']?: W\(_t\(', words, re.M))
        refs.update(re.findall(r'actionCard\("([^"]+)"', (folder / "workspace_settings.js").read_text()))
        for ref in refs | {"work_overtime/work_rules"}:
            self.assertIn(f"| `{ref}` |", BANK, ref)
        for prefix, start, end in re.findall(r"\b([A-Z]{2})-(\d+)(?:–(\d+))?", BANK):
            for i in range(int(start), int(end or start) + 1):
                self.assertIn(f"{prefix}-{i:02}", IDS)

    def test_original_settings_controls(self):
        table = BANK.split("### Original settings controls", 1)[1].split("### Sources", 1)[0]
        inventory = {}
        for mod, disposition, controls in re.findall(r"^\| `([\w]+)` \| ([^|]+) \| ([^|]+) \|$", table, re.M):
            entries = re.findall(r"`(\w+)`", controls)
            self.assertTrue(entries)
            known = inventory.setdefault(mod, set())
            self.assertFalse(known.intersection(entries), mod)
            known.update(entries)
            if disposition not in IDS:
                self.assertRegex(disposition, r"^(Outside payroll onboarding|Read-only context|Operations|System-generated) · ")
        # These modules own original configuration controls in the product checkout.
        # Built-in views also differ by server edition. Compare their installed
        # names-only inventory separately when updating the bank.
        for mod in sorted(name for name in inventory if name.startswith(("pb_", "biz_"))):
            fields = set()
            for source in (ROOT / mod / "views").rglob("*.xml"):
                for record in ElementTree.parse(source).findall(".//record"):
                    if record.findtext("field[@name='model']") == "res.config.settings":
                        fields.update(el.attrib["name"] for el in record.findall("field[@name='arch']//field")
                                      if "name" in el.attrib and "position" not in el.attrib)
            self.assertEqual(inventory[mod], fields, mod)

    def test_approval_processes(self):
        files = subprocess.check_output(["git", "grep", "-l", 'model="biz.approval.process"',
                                         "--", "*.xml"], cwd=ROOT, text=True)
        keys = set()
        for name in files.splitlines():
            for rec in ElementTree.parse(ROOT / name).findall(".//record[@model='biz.approval.process']"):
                key = rec.findtext("field[@name='key']")
                if key:
                    keys.add(key)
        rows = [r[2].strip().strip("`") for r in QUESTIONS if r[0].strip().startswith("AP-")]
        self.assertCountEqual(sorted(keys), rows)

    def test_approval_help_and_history(self):
        records = ElementTree.parse(ROOT / "pb_client_setup/data/questions.xml")
        bank = {key: (name, example, detail) for _, key, name, example, detail in questions(BANK)
                if key.startswith(("AP-", "AR-"))}
        keys, history = set(), set()
        for record in records.findall("record"):
            def field(name):
                return record.findtext(f"field[@name='{name}']")
            key = field("bank_key")
            if not key or not key.startswith(("AP-", "AR-")):
                continue
            keys.add(key)
            if field("retired_into") is not None or field("hidden_from_client") is not None:
                history.add(key)
            if key.startswith("AP-"):
                self.assertEqual(bank[key], (field("name"), field("example"), field("detail")), key)
                row = next(row for row in QUESTIONS if row[0].strip() == key)
                self.assertEqual(row[2].strip().strip("`"), field("process_key"), key)
        self.assertEqual(keys, set(bank))
        self.assertEqual(history, HISTORY_ONLY)
        self.assertIn("AP-66", keys)
        self.assertEqual(keys - history, set(re.findall(r'<article id="(A[PR]-[0-9]+)"', GUIDE.read_text())))

    def test_time_questions(self):
        records = ElementTree.parse(ROOT / "pb_client_setup/data/questions.xml")
        for topic, key, name, example, detail in questions(BANK):
            if key.startswith("WF-") or key in ("AT-01", "AT-07", "AT-08", "OP-13", "OP-15", "NS-06"):
                record = records.find(f"record[@id='q_{key.lower().replace('-', '_')}']")
                self.assertEqual([name, example, detail],
                                 [record.findtext(f"field[@name='{k}']") for k in ("name", "example", "detail")])
        self.assertEqual(records.find("record[@id='q_op_14']/field[@name='retired_into']").get("ref"), "q_wf_23")
        self.assertNotIn('<article id="OP-14"', GUIDE.read_text())

        for key in ROSTER_HISTORY:
            record = records.find(f"record[@id='q_{key.lower().replace('-', '_')}']")
            if key == "WF-25":
                self.assertEqual(record.find("field[@name='retired_into']").get("ref"), "q_ap_09")
            else:
                self.assertEqual(record.find("field[@name='hidden_from_client']").get("eval"), "True")
            self.assertNotIn(f'<article id="{key}"', GUIDE.read_text())
        for key in OVERTIME_HISTORY:
            record = records.find(f"record[@id='q_{key.lower().replace('-', '_')}']")
            self.assertEqual(record.find("field[@name='retired_into']").get("ref"), "q_wf_13")
            self.assertNotIn(f'<article id="{key}"', GUIDE.read_text())
        self.assertIn('<article id="WF-13"', GUIDE.read_text())
        prototype = PROTOTYPE.read_text()
        for key in OVERTIME_HISTORY | ROSTER_HISTORY | {"OP-14"}:
            self.assertNotIn(f'"{key}"', prototype)

    def test_pay_questions(self):
        records = {record.findtext("field[@name='bank_key']"): record
                   for path in (ROOT / "pb_client_setup/data").glob("*questions.xml")
                   for record in ElementTree.parse(path).findall("record")}
        history = {"NS-12": "q_py_13", "OP-17": "q_py_20", "OP-19": "q_py_20", "OP-23": "q_py_28"}
        self.assertEqual(PAY_HISTORY, set(history) | {"PY-23", "NS-20"})
        for code, adapter in (("PY-19", "tax_year_start"), ("AT-06", "normal_days"), ("PY-04", "pay_month_dates")):
            self.assertEqual(records[code].findtext("field[@name='adapter_key']"), adapter)
        self.assertEqual(records["PY-19"].findtext("field[@name='name']"), "Which month does your tax year start?")
        for topic, key, name, example, detail in questions(BANK):
            if key not in PAY_HISTORY and key != "AT-06" and not key.startswith("PY-") and key != "OP-16":
                continue
            record = records[key]
            self.assertEqual([name, example, detail],
                             [record.findtext(f"field[@name='{k}']") for k in ("name", "example", "detail")], key)
            self.assertEqual(record.find("field[@name='area_id']").get("ref"), "area_pay")
            self.assertEqual(f'<article id="{key}"' in GUIDE.read_text(), key not in PAY_HISTORY)
            if key in history:
                self.assertEqual(record.find("field[@name='retired_into']").get("ref"), history[key])
            elif key in PAY_HISTORY:
                self.assertEqual(record.find("field[@name='hidden_from_client']").get("eval"), "True")

    def test_company_and_people(self):
        records = {r.findtext("field[@name='bank_key']"): r
                   for path in (ROOT / "pb_client_setup/data").glob("*questions.xml")
                   for r in ElementTree.parse(path).findall("record")}
        packs = {**{f"CO-0{i}": "company_details" for i in range(1, 5)},
                 "CO-05": "site_brand", "CO-09": "people_scope", "PE-03": "job_levels",
                 "PE-04": "cost_centres", "PE-15": "joiner_note"}
        self.assertEqual(COMPANY_HISTORY, {"NS-19", "NS-30"})
        for topic, key, name, example, detail in questions(BANK):
            if not key.startswith(("CO-", "PE-")) and key not in COMPANY_HISTORY | {"NS-03"}:
                continue
            record = records[key]
            if key in packs:
                self.assertEqual(record.findtext("field[@name='adapter_key']"), packs[key])
            self.assertEqual([name, example, detail], [
                record.findtext(f"field[@name='{field}']") for field in ("name", "example", "detail")], key)
            self.assertEqual(f'<article id="{key}"' in GUIDE.read_text(), key not in COMPANY_HISTORY)
            if key in COMPANY_HISTORY:
                self.assertEqual(record.find("field[@name='hidden_from_client']").get("eval"), "True")

    def test_stage_eight_catalogue_and_history(self):
        module = ROOT / "pb_client_setup"
        records = {r.findtext("field[@name='bank_key']"): r for path in (module / 'data').glob('*questions.xml')
                   for r in ElementTree.parse(path).findall("record")}
        hidden = set("IN-13 IN-14 NS-16 NS-17 NS-21 NS-23 NS-28 WS-14 WS-15 WS-18 WS-20 WS-23 WS-25 "
                     "NS-13 NS-14 NS-15 NS-22 NS-24 NS-26 NS-27 NS-31 HI-12 HI-18 NS-11 NS-18 NS-29".split())
        self.assertEqual(STAGE_EIGHT_HIDDEN, hidden)
        self.assertEqual(STAGE_EIGHT_MERGED, dict(zip(
            "IN-05 IN-10 IN-15 CM-07 CM-08 HI-19 OP-04 OP-10".split(),
            "PY-13 PY-12 PY-17 CM-06 CM-06 AP-23 HI-14 LE-10".split())))
        guide = GUIDE.read_text()
        for _, key, name, example, detail in questions(BANK):
            record = records.get(key)
            if record is None or record.find("field[@name='area_id']").get('ref') not in (
                    'area_plat', 'area_hire', 'area_talent', 'area_learn', 'area_connected'):
                continue
            with self.subTest(key=key):
                self.assertEqual([name, example, detail], [record.findtext(f"field[@name='{field}']")
                                                         for field in ("name", "example", "detail")])
                self.assertEqual(f'<article id="{key}"' in guide, key not in hidden and key not in STAGE_EIGHT_MERGED)
                if key in hidden:
                    self.assertEqual(record.find("field[@name='hidden_from_client']").get("eval"), "True")
                if key in STAGE_EIGHT_MERGED:
                    self.assertEqual(record.find("field[@name='retired_into']").get("ref"),
                                     records[STAGE_EIGHT_MERGED[key]].get("id"))
        roles = next(row for row in QUESTIONS if row[0].strip() == "WS-19")
        self.assertIn("Settings › Roles", roles[3])
        self.assertNotIn("pb.access.grant", BANK)
        self.assertNotIn("payroll.analytics.settings", BANK)
        self.assertNotIn("pb.support.access", BANK)

    def test_private_text(self):
        private = runpy.run_path(str(ROOT / "pb_client_setup/credentials.py"))['looks_private']
        refused = (
            "Bearer abc123456", "sk-proj-abcdefghijklmnop", "https://user:sample@example.invalid",
            "-----BEGIN PRIVATE KEY-----", "ghp_abcdefgh12345678", "eyJabc.eyJdef.sig",
            "0123456789Abcdefghijklmnopqr", "password - hunter2", "password-hunter2",
            "The password for admin is hunter2", "password (admin): hunter2",
            "Password for the payroll mail account is hunter2", "Mật khẩu đăng nhập: abc123x",
            "PIN: 1234", "https://user:pass@host/path", "https://user:pass123@host/path",
            "Password - hunter2.pdf", "kata sandi adalah contoh9", "API key=sample!", "pwd: ab12cd",
            "secret key=example9", "Passcode is access9", "API token: abc12!", "PIN = 12345678",
            "Password: P@ssw0rd", "The password is Admin@123", "Mật khẩu: Admin@123",
            "access token: abc123", "password one two three four five six: abc123",
        )
        allowed = (
            # No separator is an accepted miss, even with a plausible value.
            "Password hunter2", "Password hunter2.pdf", "client_secret=example9", "token: abc12!",
            "Set up laptop password and follow step-by-step guide", "Give password and explain on-the-job training",
            "Password reset: self-service", "Send door PIN - 6-digit code",
            "The password policy is ISO27001 compliant", "Cấp mật khẩu Microsoft365 cho nhân viên mới",
            "Buat kata sandi Office365", "Token listrik: Rp200.000 per bulan",
            "password one two three four five six seven: abc123", "password: self_service",
            "password: self/service", "password: self.service", "Password: hr@company.com",
            "password: sample", "client_secret=example", "API key is sample", "Sample!23",
            "Mật khẩu: mẫu", "Sign-in details\nSample!23", "kata sandi = contoh",
            "user:pass@host", "Email password | hunter2x", "0123456789abcdefghijklmnopqrstuv",
            "Create email password", "Set a password", "Give the new joiner a door PIN", "Buat kata sandi",
            "Tạo mật khẩu", "Email:hr@company.com", "Email: hr@company.com", "mailto:hr@company.com",
            "Password policy.pdf", "Hiring_Plan_v2_2026_final_copy.xlsx", "Password (optional)",
            "Staff need a password/PIN", "Change your password (every 90 days)", "PIN 560001",
            "Address: High Street, PIN: 560001", "PIN: 123", "PIN: 123456789", "password: 123456",
            "Password: abc1", "Change the password. The team is payroll9", "Password = sample",
            "Use a work password", "Password reset email", "Basic training", "The key contact is HR",
            "2027-04-01", "Team1@example.invalid", "10% of monthly pay",
            "The key is to arrive on time", "The password is set by each person",
            "Password: at least 12 characters", "mật khẩu là do nhân viên tự đặt",
            "https://drive.google.com/file/d/1aB234cd567890efGH12345ijklmnop67890/view",
            "https://example.sharepoint.com/sites/Training/1aB234cd567890efGH12345ijklmnop67890",
            "Employee_Handbook_Vietnam_2026_final", "SALES-VIETNAM-NORTH-REGION-01", "Payroll&HR2026", "Payroll&HR2026.xlsx",
            "Employee/Handbook/Vietnam/2026/final", "The secret is teamwork", "The token is optional",
        )
        for text in refused:
            self.assertTrue(private({"rows": [{"0": text}]}), text)
        for text in allowed:
            self.assertFalse(private({"rows": [{"0": text}]}), text)
        for row in ({"0": "Email password:", "1": "hunter2x"}, {"label": "Email password:", "value": "hunter2x"},
                    ["Email password:", "hunter2x"]):
            self.assertFalse(private({"rows": [row]}), row)
        for title in allowed:
            row = dict(title=title, kind="todo", owner="hr", days=-5, id=23)
            self.assertFalse(private({"rows": [row]}), row)
        self.assertFalse(private({"rows": [dict.fromkeys(("kind", "owner", "days", "id"), "Password: hunter2")]}))
        self.assertFalse(private({"rows": [{"0": "Email password"}, {"0": "hunter2x"}]}))

    def test_claims_and_travel(self):
        records = {r.findtext("field[@name='bank_key']"): r for r in
                   ElementTree.parse(ROOT / "pb_client_setup/data/more_questions.xml").findall("record")}
        packs = {"EX-02": "claim_year_limits", "EX-03": "claim_over_limit",
                 "EX-05": "trip_cost_types", "EX-07": "claim_payment"}
        self.assertEqual(CLAIM_HISTORY, {"EX-08", "NS-09", "NS-10"})
        for topic, key, name, example, detail in questions(BANK):
            if not key.startswith("EX-") and key not in CLAIM_HISTORY:
                continue
            record = records[key]
            self.assertEqual([name, example, detail], [
                record.findtext(f"field[@name='{field}']") for field in ("name", "example", "detail")], key)
            self.assertEqual(f'<article id="{key}"' in GUIDE.read_text(), key not in CLAIM_HISTORY)
            if key in packs:
                self.assertEqual(record.findtext("field[@name='adapter_key']"), packs[key])
            if key == "EX-08":
                self.assertEqual(record.find("field[@name='retired_into']").get("ref"), "q_ap_62")
            elif key in CLAIM_HISTORY:
                self.assertEqual(record.find("field[@name='hidden_from_client']").get("eval"), "True")

    def test_unknown_claim_shapes_are_never_empty_answers(self):
        # Exercise the actual validators without loading the application or a database.
        from types import SimpleNamespace

        models = ROOT / "pb_client_setup/models"
        import runpy
        namespace = {"numbered": runpy.run_path(str(models.parent / "released.py"))["numbered"],
                     "UserError": ValueError, "_": lambda text: text,
                     "_row_error": lambda index, field, error: ValueError(str(error))}
        for filename, classes in [
                ("packs", {"Pack": []}),
                ("people_packs", {"PeopleTable": ["Pack"]}),
                ("claim_packs", {"ClaimChoice": ["Pack"], "ClaimOverLimit": ["ClaimChoice"],
                                 "ClaimPayment": ["ClaimChoice"], "ExpenseRows": ["PeopleTable"],
                                 "ClaimYearLimits": ["ExpenseRows"], "TripCostTypes": ["ExpenseRows"]})]:
            path = models / (filename + ".py")
            nodes = []
            for node in ast.parse(path.read_text()).body:
                if isinstance(node, ast.FunctionDef) and node.name == "_keys":
                    nodes.append(node)
                if isinstance(node, ast.ClassDef) and node.name in classes:
                    node.bases = [ast.Name(id=name, ctx=ast.Load()) for name in classes[node.name]]
                    node.body = [part for part in node.body if isinstance(part, (ast.Assign, ast.FunctionDef))
                                 and getattr(part, "name", "") not in ("__init_subclass__", "__init__")]
                    nodes.append(node)
            tree = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
            exec(compile(tree, str(path), "exec"), namespace)
        for name in ("ClaimPayment", "ClaimOverLimit", "TripCostTypes", "ClaimYearLimits"):
            pack = namespace[name]()
            pack.env = SimpleNamespace(company=None)
            pack.blocked = lambda company: False
            pack._ready = lambda: True
            pack._validation_choices = lambda company: {}
            for raw in ({"unknown": "Earlier"}, {"rows": [{"0": "Train"}]},
                        {"rows": [{"name": "Train", "unknown": "Earlier"}]}):
                for method in (pack.clean, pack.from_answer):
                    with self.subTest(pack=name, raw=raw, method=method.__name__):
                        with self.assertRaises(ValueError):
                            method(raw)
                if name == "TripCostTypes":
                    self.assertFalse(pack.no_change(raw))
                    self.assertEqual(pack.read_answer(raw), {})
                    self.assertEqual(pack.comparison_value(raw), raw)

    def test_yearly_limit_examples_can_be_typed(self):
        from types import SimpleNamespace

        env = SimpleNamespace(_=lambda text: text)
        path = ROOT / "pb_client_setup/models/money.py"
        namespace = {"UserError": ValueError}
        nodes = [n for n in ast.parse(path.read_text()).body
                 if not isinstance(n, ast.ImportFrom) or n.module != "odoo.exceptions"]
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
        history = json.loads((ROOT / "pb_client_setup/migrations/question_wording.json").read_text())
        examples = history["q_ex_02"]["example"]
        for lang, versions in examples.items():
            if lang == "en_US":
                self.assertIn(versions[-1], BANK)
            else:
                catalog = (ROOT / "pb_client_setup/i18n" / (lang + ".po")).read_text()
                self.assertIn('msgid "' + examples["en_US"][-1] + '"\nmsgstr "' + versions[-1] + '"', catalog)
            amount = re.findall(r"[0-9]+(?:[.,][0-9]+)*", versions[-1])[-1]
            for digits in (0, 2, 3):
                self.assertEqual(namespace["parse_money"](env, amount, digits), 1200, lang)

    def test_expense_paths_match_settings_and_menu(self):
        def words(module, lang, key):
            catalog = (ROOT / module / "i18n" / (lang + ".po")).read_text()
            match = re.search(r'^msgid "' + re.escape(key) + r'"\nmsgstr "(.+)"$', catalog, re.M)
            self.assertIsNotNone(match, (module, lang, key))
            return match[1]

        for lang in ("vi_VN", "id_ID"):
            menu = words("hr_expense", lang[:2], "Expenses")
            self.assertEqual(words("pb_settings", lang, "Expenses"), menu)
            self.assertEqual(words("pb_client_setup", lang, "Expenses"), menu)
            start = menu + " › " + words("pb_settings", lang, "Settings")
            self.assertEqual(words("pb_client_setup", lang, "Expenses › Settings"), start)
            script = (ROOT / "pb_settings/static/src/js/workspace_settings.js").read_text()
            for card, action, source in [
                    ("Yearly claim limits", "pb_expense_allowance.action_pb_expense_allowance", "Yearly claim limits"),
                    ("Trip expense categories", "pb_business_trip.action_pb_trip_expense_category", "Trip Expense Categories"),
                    ("Per-diem policies", "pb_business_trip.action_pb_trip_policy", "Per-Diem Policies"),
                    ("How claims are paid", "pb_expense_payroll.action_pb_expense_pay_setup", "How claims are paid")]:
                self.assertIn(f'actionCard("{action}", _t("{card}")', script)
                title = words("pb_settings", lang, card)
                self.assertEqual(words("pb_client_setup", lang, "Expenses › Settings › " + card), start + " › " + title)
                self.assertEqual(words(action.split(".")[0], lang, source), title)
                if card == "Trip expense categories":
                    self.assertEqual(words("pb_business_trip", lang, "Expense Categories"), title)
                if card == "Yearly claim limits":
                    for module in ("pb_client_setup", "pb_expense_allowance"):
                        self.assertEqual(words(module, lang, card), title)
                        self.assertIn(title, words(module, lang, "Check %(kind)s for %(year)s in Yearly claim limits."))

    def test_stored_expense_titles_only_replace_the_old_words(self):
        from types import SimpleNamespace

        for module, version, lang, old, old_view, new in [
                ("pb_expense_payroll", "19.0.1.0.2", "vi_VN", "Cách trả yêu cầu hoàn tiền", None, "Cách chi trả"),
                ("pb_expense_payroll", "19.0.1.0.2", "id_ID", "Cara klaim dibayar", None, "Cara pembayaran klaim"),
                ("pb_expense_allowance", "19.0.1.0.5", "vi_VN", "Hạn mức hoàn tiền năm", None, "Hạn mức chi trả hằng năm"),
                ("pb_business_trip", "19.0.1.7.7", "vi_VN", "Hạng mục chi phí chuyến đi",
                 "Danh mục chi phí", "Danh mục chi phí công tác")]:
            path = ROOT / module / "migrations" / version / "post-migrate.py"
            migrate = next(node for node in ast.parse(path.read_text()).body if isinstance(node, ast.FunctionDef))
            for custom in (False, True):
                writes = {}
                record = SimpleNamespace(name="Custom" if custom else old,
                    arch_db='<form string="%s"/>' % ("Custom" if custom else old_view or old),
                    with_context=lambda **kwargs: record,
                    update_field_translations=lambda field, values: writes.update({field: values[lang]}))

                class Database(dict):
                    def ref(self, key):
                        return record

                database = Database({"res.lang": SimpleNamespace(get_installed=lambda: [(lang, lang)])})
                namespace = dict(api=SimpleNamespace(Environment=lambda *args: database),
                                 SUPERUSER_ID=1, ElementTree=ElementTree)
                exec(compile(ast.Module(body=[migrate], type_ignores=[]), str(path), "exec"), namespace)
                namespace["migrate"](None, "previous")
                if custom:
                    self.assertFalse(writes)
                else:
                    self.assertEqual(writes["name"], new)
                    self.assertEqual(list(writes["arch_db"].values()), [new])

    def test_upgrade_keeps_english_fallback_with_only_vietnamese_active(self):
        from types import SimpleNamespace

        for version in ("16.0.0", "16.5.0", "17.0.0", "17.1.5", "17.1.8", "17.1.9", "18.0.0"):
            path = ROOT / "pb_client_setup/migrations" / ("19.0." + version) / "post-migrate.py"
            function = next(node for node in ast.parse(path.read_text()).body if isinstance(node, ast.FunctionDef))
            # Exercise the actual restore loop without changing installed languages.
            begin = next(i for i, node in enumerate(function.body)
                         if isinstance(node, ast.Assign) and node.targets[0].id == "active")
            restore = next(node for node in function.body[begin:] if isinstance(node, ast.If))
            writes = []
            class Database(dict):
                def ref(self, key):
                    return SimpleNamespace(update_field_translations=lambda field, values: writes.append(values))

            database = Database({"res.lang": SimpleNamespace(get_installed=lambda: [("vi_VN", "Vietnamese")])})
            cursor = SimpleNamespace(execute=lambda statement: None, fetchone=lambda: [True],
                                     dictfetchall=lambda: [dict(key="sample", name=dict(
                                         en_US="Custom", vi_VN="Stock", id_ID="Inactive"))])
            code = compile(ast.Module(body=[function.body[begin], restore], type_ignores=[]), str(path), "exec")
            for attempt in range(2):
                exec(code, dict(database=database, cr=cursor,
                                stock_wording=lambda: {"sample": {"name": {"vi_VN": ["Stock"]}}}))
            self.assertEqual(writes, [{"en_US": "Custom"}] * 2, version)

    def test_known_limits(self):
        overtime = next(row for row in QUESTIONS if row[0].strip() == "WF-13")
        self.assertIn("pb.work.rules.save_settings", overtime[3])
        self.assertIn("administrator reviews", overtime[3])
        for key in ("CO-06", "EX-04", "PE-01"):
            row = next(row for row in QUESTIONS if row[0].strip() == key)
            self.assertRegex(row[3], "(?i)no setting|no department creation|to-do")


if __name__ == "__main__":
    unittest.main(verbosity=2)
