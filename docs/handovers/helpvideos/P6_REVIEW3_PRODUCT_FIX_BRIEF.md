# P6 review 3 — product fixes (round 3)

Audience: the builder who made the round 1 and round 2 product fixes (see `P6_REVIEW2_PRODUCT_FIX_BRIEF.md`, `P6_REVIEW2_PRODUCT_FIX_ROUND2.md`, `P6_REVIEW2_PRODUCT_FIX_REPORT.md`).

Six fresh reviewers read the whole uncommitted diff; a second checker confirmed every item below in the code. Fix every item. Report file: append a `## Round 3` section to `docs/handovers/helpvideos/P6_REVIEW2_PRODUCT_FIX_REPORT.md`.

## Rules (unchanged, they bind this round too)

- Work only in this worktree. Do not commit, push, deploy, or touch any database or running service. The orchestrator runs upgrades, tests and recordings and sends failures back.
- White-label rule: the word "Odoo" must never appear in anything an end user can see or hear (labels, help, messages, translation msgstr, video captions, voice lines). Technical identifiers stay as they are.
- Upgrades must not overwrite stored translations wholesale. Use targeted post-migrations only, guarded on the old shipped text. Never `_update_translations`, `_load_module_terms` or `overwrite=True`.
- No absolute paths under a home directory, no passwords, no customer data in any file.
- Customer-facing text: very easy English; natural Vietnamese and Indonesian.
- Nothing customer-specific hard-coded; every change must work for every tenant.
- When a module's stored (view/data) translation changes, bump its manifest version and add or extend the targeted migration. When only code/.po terms change, a version bump is enough.
- Add or extend an offline test for each behaviour change where one is practical.
- End with a short report appended to the report file named below: per item, what changed (files), what you tested, what you could not test.

## Items

### R3-1

**Where:** `pb_ess_workforce/i18n/id_ID.po`:1817

**Fault:** Two new Indonesian overtime names contain Vietnamese words: "Vietnam — Weekend Overtime" is translated "Vietnam — Lembur cuối tuần" (line 1817) and "Default — Weekend Overtime" is "Standar — Lembur cuối tuần" (line 1823). "cuối tuần" is Vietnamese; Indonesian is "akhir pekan". These are the strings the new _overtime_name() in pb_ess_workforce/models/ess_workforce.py returns for the shipped weekend rules.

**How it shows:** An employee on the Indonesian pages (/id/my/work/overtime) with a weekend overtime request sees the Type column read "Vietnam — Lembur cuối tuần" or "Standar — Lembur cuối tuần": half Indonesian, half Vietnamese. The new test only checks the weekday name, so it does not catch this.

**Checker's proposed fix:** In pb_ess_workforce/i18n/id_ID.po change line 1817 to msgstr "Vietnam — Lembur akhir pekan" and line 1823 to msgstr "Standar — Lembur akhir pekan". These are code terms read from the .po file, so no migration is needed. Optionally extend test_p8_portal.py to assert the id_ID weekend name for ot_config_vn_weekend.

**Orchestrator decision:** Fix as proposed.

### R3-2

**Where:** `pb_lifecycle/tests/data/wf2p5b_english_baseline.json`:4

**Fault:** The pb_me_expense claim status label changed from "Waiting approval" to "Waiting for approval" (models/expense_claim.py CLAIM_STATES), but the stored English baseline that pb_lifecycle compares against still holds the old label in five sections (contracts, strip, progress, home_strip, home_strip_page). The stage names in those sections are read from that selection label (pb_me_expense/models/workflow_contract.py line 22). tools/workflow_studio/chrome_test_p3a.cjs lines 38, 104 and 125 also still assert the old words.

**How it shows:** Running pb_lifecycle's test_wf2p5b_p1_english_is_byte_identical on the database the baseline was written on (am_wf2p5b) now fails on those five sections; on every other database those sections are skipped, so the stale baseline goes unnoticed until someone re-runs it there. The Chrome script fails on its first heading assertion for the expense workflow.

**Checker's proposed fix:** Replace "Waiting approval" with "Waiting for approval" in the seven places of the five own sections of pb_lifecycle/tests/data/wf2p5b_english_baseline.json (or re-write the file with WF2P5B_WRITE_GOLDEN=1 on am_wf2p5b), and update chrome_test_p3a.cjs lines 38, 104, 125 and chrome_test_p6c.cjs line 32 to the new words. Leave test_workflow_studio.py line 1227 alone: that is a stage name the test chooses itself.

**Orchestrator decision:** Update the baseline file and the Chrome script to the new words.

### R3-3

**Where:** `pb_me_trip/models/me_trip.py`:58

**Fault:** The change moves leave, overtime and expenses to "Waiting for approval" (brief P6: same words as the Requests page), but business trips were left on "Waiting approval" (STATE_LABELS['submitted'], also fed to the Requests page through pb_me_trip/models/pb_me_home.py and asserted in pb_me_trip/tests/test_me_trip.py lines 315, 510, 626).

**How it shows:** An employee with a submitted trip and a submitted expense claim opens My requests in English and sees "Waiting approval" on the trip row and "Waiting for approval" on the expense and leave rows: two wordings for the same status on one page.

**Checker's proposed fix:** In pb_me_trip/models/me_trip.py line 58 use _lt('Waiting for approval'); change the msgid to "Waiting for approval" in pb_me_trip/i18n/vi_VN.po (line 844) and id_ID.po (line 891), keeping the existing msgstr; update the three assertions in pb_me_trip/tests/test_me_trip.py (lines 315, 510, 626); bump the pb_me_trip manifest version. These are code terms read from the .po files, so no migration is needed.

**Orchestrator decision:** Fix: business trips use "Waiting for approval" too, with vi/id translations and tests updated. Bump pb_me_trip.

### R3-4

**Where:** `pb_me_portal_website/views/pbme_chrome.xml`:19

**Fault:** The new sign-in view (pbme_login_words) replaces the base placeholders and the button text with its own terms for EVERY language, but the module only ships vi_VN and id_ID translations. The button gets t-out="pbme_login_label" and the inputs get t-att-placeholder, so the base system's own translated wording is never shown again in any other language.

**How it shows:** A tenant with Thai, Chinese, French, Japanese or Korean active opens /th/web/login (or picks that language). Before this change the base translation showed (th: button "เข้าสู่ระบบ"; zh_CN: "输入您的电邮" / "输入密码" / "登录"; fr: "Saisir votre adresse e-mail" / "Se connecter"). After the change the page shows English "Enter your email", "Enter your password", "Log in", because pb_me_portal_website has no .po for those languages and the non-empty English t-set value always wins over the button's translated body. Checked against the base web i18n files in the local 19.0 checkout. Fix idea: only override when the module has its own wording (vi/id), otherwise leave the base placeholder/body; or fix the two languages with a targeted stored-translation update on web.login instead of replacing the nodes. Note: the xpaths themselves are sound (they match the local 19.0 web.login of 11 Sep 2026 and the older o_login_auth layout; auth_signup / auth_passkey / pb_login_language do not disturb them).

**Checker's proposed fix:** Apply the module's own words only for the languages it ships and leave the base nodes alone otherwise. Keep the three t-set lines, add `<t t-set="pbme_own_words" t-value="(request.env.lang or '')[:2] in ('vi', 'id')"/>`, do NOT remove the static `placeholder`, and replace the attribute overrides with `<attribute name="t-att">{'placeholder': pbme_email_hint} if pbme_own_words else {}</attribute>` (same for password; an empty dict leaves the static, base-translated placeholder in place) and `<attribute name="t-out">pbme_login_label if pbme_own_words else None</attribute>` on the button (a None value falls back to the button's base-translated body). Extend test_sign_in_words_in_the_page_language with one language the module does not ship.

**Orchestrator decision:** Fix as proposed: the module's own sign-in words apply only on Vietnamese and Indonesian pages (and English keeps the base English); any other language keeps the base system wording. Extend the test.

### R3-5

**Where:** `pb_me_portal/models/pb_me_home.py`:475

**Fault:** Greeting short name: when the first word is in VN_FAMILY_NAMES the code now returns the LAST word (it used to return the full name). The list holds many short words that are also non-Vietnamese surnames or given names (Ho, Lam, Chu, To, Cao, Ha, Le, Do, Mai, Thai...), and the last word is not always a name.

**How it shows:** Simulated offline with the shipped list: "Lam Kok Wai" -> "Wai", "Ho Siew Ling" -> "Ling", "Chu Wei Jie" -> "Jie" (half of a two-word Chinese given name; likely on Singapore/Malaysia tenants), "Mai Schmidt" -> "Schmidt", "Le Roux Pierre" -> "Pierre", and names with a suffix: "Nguyễn Văn An (Andy)" -> "(Andy)", "Tran Thi Hoa - HR" -> "HR", "Do Van Minh Jr." -> "Jr.". Home then greets "Morning, (Andy)" / "Morning, Schmidt". Before the change all of these showed the full name. Suggest: use the last word only when it is a plain word (letters only) and the name looks Vietnamese (e.g. has Vietnamese diacritics, or 3+ words with a known middle word such as Văn/Thị), otherwise keep the full name.

**Checker's proposed fix:** Only shorten when the name clearly reads as Vietnamese and the last word is a plain word; otherwise keep the full name (the previous behaviour). For example, inside the `words[0].casefold() in VN_FAMILY_NAMES` branch: `last = words[-1]; middle = {w.casefold() for w in words[1:-1]}; looks_vn = bool(middle & {'văn', 'van', 'thị', 'thi'}) or any(ch in VN_MARKS for ch in person.name)` (VN_MARKS = the Vietnamese-only letters such as ăâđêôơư and tone-marked vowels); `if last.casefold() in VN_FAMILY_NAMES or not last.isalpha() or not looks_vn: return ' '.join(words)`; `return last`. Existing new test names still pass ('Nguyễn Văn An' -> 'An', the Mai/Hà/Lâm/Thái cases stay full); add the cases above to the test.

**Orchestrator decision:** Fix as proposed: shorten only when the name clearly reads as Vietnamese; otherwise keep the full name.

### R3-6

**Where:** `pb_new_hire/models/studio_welcome.py`:138

**Fault:** The contract-letter language fix is hard-coded for vi_VN only (`if lang == 'vi_VN': language = _('Vietnamese')`). Every other letter language still shows the raw language record name, which is the same fault the brief reported for Vietnamese (S3).

**How it shows:** An Indonesian tenant opens Add employee with an Indonesian contract letter: the tile reads "Ditulis dalam Indonesian / Bahasa Indonesia" (English screen: "Written in Indonesian / Bahasa Indonesia"; Vietnamese screen with an English letter: "Bằng English (US)"). The new id_ID translation "Ditulis dalam %s" was added, so the Indonesian screen is clearly meant to work, but the language name is not cleaned. A general rule (for example, the part of the name before " / ", or a small translated map of the shipped languages) would cover every tenant.

**Checker's proposed fix:** Replace the single vi_VN branch with a small translated map of the shipped languages, e.g. `names = {'vi_VN': _('Vietnamese'), 'id_ID': _('Indonesian'), 'en_US': _('English')}; language = names.get(lang) or language.split(' / ')[0]`, and add the two new msgids to pb_new_hire.pot, vi_VN.po ('tiếng Indonesia', 'tiếng Anh') and id_ID.po ('bahasa Indonesia', 'bahasa Inggris').

**Orchestrator decision:** Fix as proposed (small translated map; fall back to the language record name).

### R3-7

**Where:** `pb_payruns/models/pb_payruns.py`:869

**Fault:** The short money formatter on the server swaps the decimal mark only for the hard-coded languages vi_VN and id_ID, while the three JS formatters changed in the same diff use the reader's own decimal mark (localization.decimalPoint).

**How it shows:** A user whose language uses a decimal comma other than vi/id (fr_FR, de_DE...) sees "₫50,2M" on the pay runs board (JS) and "₫50.2 million" in the run screen sentence built by _screen_money (Python). Before the change both showed a point. Reading decimal_point from the active res.lang record would keep both sides in step.

**Checker's proposed fix:** Read the mark from the active language instead of the two hard-coded codes: `mark = self.env['res.lang']._get_data(code=self.env.lang or 'en_US').decimal_point or '.'` and in trim `return text.replace('.', mark)`. The new test test_short_money_uses_the_readers_decimal_mark keeps passing (vi_VN and id_ID both use ',').

**Orchestrator decision:** Fix: the server short-money formatter follows the reader's language decimal mark (res.lang decimal_point) instead of a hard-coded pair.

### R3-8

**Where:** `pb_me_portal_website/models/website.py`:28

**Fault:** The Vietnamese footer fix ("Hợp pháp" -> "Pháp lý") runs only once: at install (post_init_hook) or in the 19.0.1.5.4 migration, and only when vi_VN is already active, and only on views keyed website.footer_custom.

**How it shows:** A tenant where Vietnamese is switched on after this module is installed/upgraded gets the base website translation "Hợp pháp" loaded at that moment and nothing re-runs the fix, so the sign-in page footer shows the wrong word again. Tenants using another footer template are not covered either. (The id_ID.po entry for "Legal" is unused: the function handles vi_VN only.)

**Checker's proposed fix:** Re-run the same targeted fix when a language is switched on: in pb_me_portal_website add `class BaseLanguageInstall(models.TransientModel): _inherit = 'base.language.install'` with `def lang_install(self): res = super().lang_install(); fix_footer_label(self.env); return res`. Either drop the unused id_ID 'Legal' entry or make fix_footer_label loop over ('vi_VN', 'id_ID') with the wrong base value per language.

**Orchestrator decision:** Leave the one-time repair as it is, but make it safe to run again and call it from this version's migration too. Do not add a recurring job.

### R3-9

**Where:** `pb_me_portal_website/tests/test_phone_app.py`:197

**Fault:** test_sign_in_words_in_the_page_language activates vi_VN / id_ID with _activate_lang, which does not load module translations. The test only passes on a database where both languages were already active when pb_me_portal_website was installed or upgraded. The builder's report says these tests were not run.

**How it shows:** On a test database or server clone that has only one of the two languages (for example an Indonesian-only tenant clone), the new view's terms were never loaded for the other language, so the placeholder assertion fails with the English text even though the product code is correct.

**Checker's proposed fix:** Make the test independent of what was active at install time: note whether the language was active before activating it, and for a language that was not, either skip that language (`continue` / subTest skip) or set the three terms inside the test transaction with a targeted `self.env.ref('pb_me_portal_website.pbme_login_words').update_field_translations('arch_db', {code: {'Enter your email': email, 'Enter your password': password, 'Log in': button}})` before opening the page (rolled back with the test; no module-wide term reload).

**Orchestrator decision:** Fix the test so it loads the module translations it needs (or skips with a clear reason when the language is not installed).

### R3-10

**Where:** `pb_payruns/migrations/19.0.3.6.7/post-migrate.py`:13

**Fault:** Four of the 13 Vietnamese pay-run rows guard on an old text that some databases probably never stored, so they will be skipped silently and the wording stays as it is. (a) Lines 13-20: the hr.payslip.run model name and the hr.payslip.payslip_run_id label are shared records. om_hr_payroll (a dependency, loaded first) ships 'Bảng lương' for the same two records (om_hr_payroll/i18n/vi.po:1011, vi_VN.po:1034) and a normal non-overwrite load keeps the first translation, so the stored value is likely 'Bảng lương', not the expected 'Phiếu lương Đợt'. (b) Lines 5-12: the 'Pay Runs' action names shipped as 'kỳ lương' from 2026-08-27 (3f8e2538b) and only became 'Các đợt lương' in the .po on 2026-10-14 (2fee3bf62) with no migration, so a database that loaded Vietnamese before 14 Oct still holds 'kỳ lương'. The builder report says these scripts were never run against a database.

**How it shows:** Upgrade pb_payruns on a database built by normal install order (or on payobook, which had Vietnamese before 14 Oct). current != old for these rows, so nothing is written and nothing is logged. Afterwards the Vietnamese model/field label still reads 'Bảng lương' (a third term for pay run, the fault the brief asked to remove) and the Pay Runs title reads 'kỳ lương' on older databases but 'Các kỳ lương' on newer ones. No crash and no data damage. Check with one query per database (ir_model.name->>'vi_VN' for hr.payslip.run, ir_act_client/ir_act_window name for the two actions) and, if confirmed, accept the other shipped old values in the guard.

**Checker's proposed fix:** Let each row accept every shipped default, not one: make the 'previous translation' a tuple and test `current in old` (and `words.get(source, {}).get(lang) in old` for arch_db). Use ('Các đợt lương', 'kỳ lương') for the two 'Pay Runs' actions; ('Phiếu lương Đợt', 'Bảng lương') for field_hr_payslip__payslip_run_id; and ('Phiếu lương Đợt', 'Bảng lương', 'Đợt lương', 'Kỳ trả lương', 'Các kỳ tính lương', 'Các đợt lập phiếu lương', 'Đợt phiếu lương') for model_hr_payslip_run. All are shipped defaults, so customer edits stay protected. Before release, confirm with one read-only query per database (ir_model.name->>'vi_VN' for hr.payslip.run, ir_model_fields.field_description->>'vi_VN' for hr.payslip.payslip_run_id, name->>'vi_VN' on the two actions).

**Orchestrator decision:** Fix as proposed (accept every shipped default). NOTE this interacts with the next item: after the term decision below the pay-run word is "đợt lương" again, so re-derive which rows are still needed.

### R3-11

**Where:** `pb_payruns/i18n/vi_VN.po`:334

**Fault:** S3 asked for one Vietnamese word for a pay run. The change rewrote all 118 "đợt lương" strings in pb_payruns to "kỳ lương", but everything around the board still says "đợt lương": the hub tab that sits above the board (pb_payhub/i18n/vi_VN.po:168 `Runs` -> "Các đợt lương", also `Pay Run`/`Pay Runs` there), the Run payroll wizard (pb_payrun_wizard: "Loại đợt lương", "Đợt lương thêm"), about 30 other modules, and the Vietnamese captions of the pay run video, edited in this same change (tools/help-video/cases/office.run-a-pay-run.js lines 32, 46, 67, 69, 73). The chosen word also means "pay period" and is already the translation of `Period` (line 475), `Pay period ends` and `Latest period first` in the same file.

**How it shows:** A Vietnamese payroll officer opens Payroll > Runs: the tab reads "Các đợt lương" while every heading, button and message on the board below reads "kỳ lương", so the mixed wording the reviewers reported is still on screen (now tab versus board). In the board's list view the two adjacent column headings `Pay run` and `Period` (pb_payruns/static/src/xml/payruns.xml:192-193) both read "Kỳ lương". The re-recorded video says "Bấm vào tên đợt lương" / "Đợt lương vẫn là bản nháp" over a screen that says "kỳ lương". Pressing Run payroll then opens a wizard that says "Loại đợt lương" where the board says "Loại kỳ lương".

**Checker's proposed fix:** Use "đợt lương" as the single word for a pay run, since the hub tab, the Run payroll wizard, 30+ other modules and the video captions already use it: in pb_payruns/i18n/vi_VN.po turn every pay-run "kỳ lương"/"Kỳ lương" back to "đợt lương"/"Đợt lương" (including `Pay run`, `Pay runs`, `Kind of run`, `Loading pay runs…`), and keep "kỳ lương" only for the period msgids (`Period`, `Pay period ends`, `Latest period first`, `Oldest period first`). Update the new targeted migration pb_payruns/migrations/19.0.3.6.7 to match for any view-stored terms. No change is then needed in pb_payhub, pb_payrun_wizard or the video case.

**Orchestrator decision:** DECISION: the single Vietnamese word for a pay run is "đợt lương". Revert the pay-run strings in pb_payruns to it; keep "kỳ lương" only for the pay PERIOD msgids. Re-derive the pb_payruns migration so it only carries rows that still change, and guard each on every shipped default.

### R3-12

**Where:** `pb_new_hire/i18n/vi_VN.po`:6340

**Fault:** S3 asked for one Vietnamese term for the pay scheme on Add employee ("Chế độ lương"). Thirty entries were changed, but two on the same pay scheme tile still use "chương trình": line 6340 `Use the usual one` -> "Dùng chương trình thường dùng" and line 6292 `Suggest who pays each team` -> "Gợi ý chương trình trả lương cho từng nhóm". They were missed because their English text does not contain the word "scheme".

**How it shows:** In Vietnamese, on Add employee, pick a pay scheme different from the team's usual one. The tile shows "Khác với chế độ lương thường dùng của nhóm, X." and, right beside it in the same line, the link "Dùng chương trình thường dùng" (new_hire_studio.xml:366-368). Two different words for the same thing appear in one sentence, which is the fault S3 reported.

**Checker's proposed fix:** In pb_new_hire/i18n/vi_VN.po set `Use the usual one` -> "Dùng chế độ lương thường dùng" and `Suggest who pays each team` -> "Gợi ý chế độ lương cho từng nhóm". Both are JS/XML template terms read from the .po file, so no migration is needed.

**Orchestrator decision:** Fix as proposed.

### R3-13

**Where:** `pb_new_hire/i18n/vi_VN.po`:580

**Fault:** The two new Vietnamese strings for the form link use "liên kết" (line 580 "%s, qua liên kết riêng đến biểu mẫu", line 814 "Biểu mẫu ngắn này có liên kết riêng."), while the rest of this file uses "đường dẫn" for link in about 35 strings, including every welcome-link message ("đường dẫn chào mừng"). The strings they replace used "đường dẫn".

**How it shows:** On the Add employee review step in Vietnamese, the task list says a step is answered "qua liên kết riêng đến biểu mẫu" while the line next to it says "không gửi đường dẫn chào mừng". The round 2 fix was meant to set the form link apart from the welcome link by the word "separate", but the reader now also sees two different words for "link" and may think they are different kinds of thing.

**Checker's proposed fix:** Line 580: msgstr "%s, qua đường dẫn riêng đến biểu mẫu". Line 814: msgstr "Biểu mẫu ngắn này có đường dẫn riêng." (Optionally also line 5097 "liên kết chào mừng" -> "đường dẫn chào mừng".)

**Orchestrator decision:** Fix: use "đường dẫn" to match the rest of the file.

### R3-14

**Where:** `pb_ess_workforce/i18n/id_ID.po`:281

**Fault:** Indonesian wording left mixed on employee pages in a file this change edited to make exactly these terms consistent. Line 281 still says "Minta bagian SDM menghubungkan akun Anda…" (the change moved every other employee string to "HR"). Line 531 labels the clock-fix field "Jam keluar (opsional)", while the re-worded error for the same form at line 1301 says "Periksa jam masuk dan pulang" and the clock page says "absen pulang".

**How it shows:** An Indonesian employee whose login is not linked to an employee record sees "bagian SDM" on the My Work pages while Ask HR, Home and My Requests all say "HR". On the timesheet fix form the field is labelled "Jam keluar", but entering a span over 16 hours shows an error that tells them to check "jam masuk dan pulang".

**Checker's proposed fix:** Line 281: msgstr "Minta HR menghubungkan akun Anda dengan data karyawan Anda." Line 1301: msgstr "Durasi melebihi 16 jam. Periksa jam masuk dan jam keluar." Both are odoo-python code terms read from the .po file, so no migration entry is needed.

**Orchestrator decision:** Fix as proposed.

### R3-15

**Where:** `pb_timeoff/static/src/js/timeoff_fix.js`:157

**Fault:** P1 is only half wired: the `pb:approvals-changed` event is triggered from `PbTimeoff._act` and the bulk approve, but the second refuse path on the same Time Off screen (`refuse(b)` in the stuck-request panel, which calls the same `act` method with `"refuse"`) does not trigger it, so the Needs you dock is not refreshed.

**How it shows:** HR refuses a blocked leave request from the fix panel (reason typed, Refuse pressed). The request is refused on the server and the panel reloads, but the right-hand Needs you dock keeps the old count and the request card with live Approve/Refuse buttons until the next 60-second poll (`POLL_MS = 60000`), and not at all while the tab is hidden. This is the same stale-panel fault P1 was raised for.

**Checker's proposed fix:** In `PbtoHolidayFix.refuse`, right after the `act` call succeeds, add `this.env.bus.trigger("pb:approvals-changed");` (the component shares the same env bus as the dock).

**Orchestrator decision:** Fix as proposed.

### R3-16

**Where:** `pb_ess_workforce/static/src/interactions/leave_form.js`:242

**Fault:** `num()` passes `document.documentElement.lang` straight to `Intl.NumberFormat` with no guard, and formats by the page language, while the server-side `_leave_number` switches to a comma only for `vi_VN` and `id_ID`.

**How it shows:** (a) On a page whose language code is not a valid BCP 47 tag (base language `sr@latin` renders `<html lang="sr@latin">`), `new Intl.NumberFormat("sr@latin")` throws RangeError inside `fill()`, so the live leave preview stops updating. (b) For any other decimal-comma language (French, German, Portuguese), the live preview shows "29,5" while the server-rendered balance cards on the same page show "29.5". Vietnamese, Indonesian and English are consistent.

**Checker's proposed fix:** Mirror the server rule instead of using Intl: `const lang = document.documentElement.lang || ""; const text = String(n); return /^(vi|id)([-_]|$)/.test(lang) ? text.replace(".", ",") : text;` This cannot throw and always matches `_leave_number`.

**Orchestrator decision:** Fix: guard the page language before Intl.NumberFormat and make the server and browser agree (both follow the page language's decimal mark).

### R3-17

**Where:** `pb_payruns/static/src/js/payrun_screen.js`:301

**Fault:** Only the compact amounts now follow the user's decimal mark; `money()` / `moneyBare()` on the same screen still hard-code `toLocaleString("en-US")`, and the server sentence (`_screen_money`) switches only for `vi_VN` / `id_ID` while the JS uses `localization.decimalPoint`.

**How it shows:** Vietnamese payroll officer opens a pay run: the team rows read "₫50,2 triệu" (comma = decimal) next to full figures such as "₫50,200,000" (comma = thousands) on the same screen. A French or German user gets "50,2" from the JS compact amounts but "50.2 million" in the server-built money sentence.

**Checker's proposed fix:** Use one rule on both sides. Smallest: in `_screen_money`, take the decimal mark from the active language (`self.env['res.lang']._get_data(code=self.env.lang).decimal_point or '.'`) instead of the vi_VN/id_ID list, so server and JS always agree. To remove the mixed marks, format the full figures in `money()` / `moneyBare()` (and the server full form) with the language's own separators (`localization.thousandsSep` / `decimalPoint`) rather than hard-coded en-US.

**Orchestrator decision:** Fix: money()/moneyBare() on the pay run screen follow the same decimal mark as the compact amounts.

### R3-18

**Where:** `pb_payruns/tests/js/board.test.mjs`:49

**Fault:** The added checks cover only `PbPayruns.money()` (the board). The rewritten `trim` in `PbPayrunScreen.short()` (the `includes(".")` guard was removed) and the changed `PbPayrunsKanbanController` formatter are not exercised, although the test already builds a `PbPayrunScreen`. In this harness `sprintf` is stubbed, so `screen.short()` returns null and cannot be asserted as is.

**How it shows:** A later edit that breaks the open pay run's compact amount (for example trimming zeros from a value without a decimal point, or dropping the decimal-mark swap) or the kanban cards would still pass this test; the report's claim that the test covers "pay run amounts" on the board, card and open run is only true for the board.

**Checker's proposed fix:** In the test's `pb.stub`, return a real `sprintf` for `@web/core/utils/strings` (named-placeholder version), set `screen.state.data.header = { symbol: "₫", decimals: 0 }`, and assert `screen.short(50200000)` contains "₫50.2" with a point and "₫50,2" with a comma, plus one whole-number case (`screen.short(2e9)` contains "₫2" with no trailing mark). Add the same pair for the kanban controller's formatter if it can be loaded in the harness.

**Orchestrator decision:** Add the missing test cases.

### R3-19

**Where:** `pb_ess_workforce/controllers/portal.py`:132

**Fault:** `data['fix_day'] = kw.get('fix_day')` is set unconditionally, so an empty week dict is no longer falsy and the template's `t-if="not wk"` empty state ("No week to show", portal_templates.xml line 260) can never render; the `t-else` branch then indexes `wk['prev_week']`.

**How it shows:** If `get_my_week` returns `{}` (its own `if not data: return {}` branch), the timesheet page raises KeyError and returns a 500 instead of the empty state. Today that branch is not reachable in practice because `_require_own_employee` raises first, so this is a latent regression of the guard rather than a live fault.

**Checker's proposed fix:** Guard the assignment: `if data: data['fix_day'] = kw.get('fix_day')` (or pass `fix_day` as its own render value and read `fix_day` in the template instead of `wk.get('fix_day')`).

**Orchestrator decision:** Fix as proposed.
