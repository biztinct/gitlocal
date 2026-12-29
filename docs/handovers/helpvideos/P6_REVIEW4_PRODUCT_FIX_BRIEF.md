# P6 review 4 — product fixes (round 4)

Audience: the builder of rounds 1 to 3 (see `P6_REVIEW3_PRODUCT_FIX_BRIEF.md` for the standing rules; every rule there binds this round: no commit/push/database/service; the word "Odoo" never in a user-visible string; targeted guarded migrations only, never wholesale translation overwrite; no home-directory paths, passwords or customer data; easy English, natural Vietnamese and Indonesian; nothing customer-specific; bump versions when stored terms change; add offline tests).

Five fresh checkers confirmed 17 of the 19 round-3 items as fixed and found the items below. Fix every one. Do not touch `tools/help-video`. Append a `## Round 4` section to `docs/handovers/helpvideos/P6_REVIEW2_PRODUCT_FIX_REPORT.md` (per item: files, what you tested, what you could not test, and the final list of every module whose version changed since commit e01565cef).

Known limit accepted this round, do NOT fix: about 15 other modules ship a competing Vietnamese word for the shared pay-run model name; the pb_payruns migration repairs existing databases. Name this limit in your report.

## Items

### R4-1 — Full pay run figures print the word "false" (must-fix)

**Where:** `pb_payruns/static/src/js/payrun_screen.js`:291

**Fault:** Full pay run figures show the word "false" between digit groups ("₫50false200false000") for any language whose thousands mark is empty (pl_PL, pt_PT, bg_BG and five more base languages, or any language where an admin cleared the mark), because `localization.thousandsSep ?? ","` lets the server's false through. Reproduced offline with the real class.

**Proposed fix:** Use `localization.thousandsSep || ""` and add a `false` case to the separator loop in pb_payruns/tests/js/board.test.mjs.

**Checker's evidence:** The reported fault is fixed: pb_payruns/static/src/js/payrun_screen.js:283-293 money()/moneyBare() now use localization.decimalPoint and thousandsSep, and pb_payruns/models/pb_payruns.py:866-882 uses res.lang decimal_point and thousands_sep for both short and full forms. Offline parity run (server _screen_money body vs the real screen class): full figures identical for en_US (₫50,200,000 / −$1,234.50), vi_VN and id_ID (₫50.200.000 / −$1.234,50), fr_FR (₫50 200 000 with the no-break space / −$1 234,50), de_DE, de_CH, en_IN; compact amounts use the same decimal mark on both sides (₫50,2 / ₫1,62 for vi, id, fr, de).

New fault 1 (payrun_screen.js:291): `localization.thousandsSep ?? ","`. For a language with an EMPTY thousands mark the server stores NULL, so the web client receives JSON false (base ir_http.py:423 sends lang_data.thousands_sep; core guards with `separator || ""` in strings.js intersperse). false is not nullish, so the replace callback returns false and the text "false" is inserted. Reproduced with the real class: pl_PL gives "₫50false200false000", "−$1false234,50", "$125false000,00" where the server gives "₫50200000". Eight base languages ship an empty mark (pl_PL, pt_PT, pt_AO, bg_BG, eu_ES, gl_ES, bn_IN, sr@Cyrl), and any tenant admin can clear the field on a language. Before this round the figure was always en-US grouped, never broken. The new JS test only tries "" (board.test.mjs:59), not false, so it does not catch this.

New fault 2 (payrun_screen.js:319, caused by the server full form now using the language's group mark): the bolding pattern for the money sentence still only accepts digits, '.' and ','. With a space, no-break space or apostrophe group mark (fr_FR, ru_RU, nb_NO, de_CH and about 20 base languages) an amount under one million in the sentence is only half bold: "$125 000,00" bolds "$125" and leaves " 000,00" plain (reproduced with sentenceParts). Before, the server always sent commas so the whole figure matched.

**What to change:** payrun_screen.js:291: use a falsy-safe mark, e.g. `const sep = localization.thousandsSep || "";` (the server sends false for an empty mark; undefined only happens in tests), and add a `thousandsSep: false` row to the loop in pb_payruns/tests/js/board.test.mjs expecting no group mark. payrun_screen.js:319: let the amount pattern accept the reader's group mark as well, e.g. build the character class from digits plus the escaped localization.thousandsSep and decimalPoint (or `[\d.,'\s\u00a0\u202f]*\d` after the first digit) so the whole figure is bold.

### R4-2 — Money sentence bolds only the first digit group

**Where:** `pb_payruns/static/src/js/payrun_screen.js`:319

**Fault:** The money sentence bolds only the first digit group ("$125" of "$125 000,00") for languages with a space, no-break space or apostrophe group mark, because the server full form now uses the language's group mark (pb_payruns/models/pb_payruns.py:880-882) but the bolding pattern still allows only digits, '.' and ','.

**Proposed fix:** Include the reader's group mark (escaped localization.thousandsSep, plus no-break and narrow no-break space and apostrophe) in the amount character class.

### R4-3 — Gap sentence still uses comma groups

**Where:** `pb_payruns/models/pb_payruns.py`:2563

**Fault:** _money_words() still formats with a hard-coded '{:,.0f}' (comma groups). It builds the 'Figures do not add up (gap %s)' line and the balance check shown on the same pay run screen (_screen_checks line 1497, _run_checks line 2628). After R3-7/R3-17 a Vietnamese or Indonesian reader sees '₫1,200,000' in that sentence next to '₫1.200.000' everywhere else on the screen whenever a run does not balance: the mixed marks R3-17 set out to remove.

**Proposed fix:** Format the gap with the same language separators as _screen_money (for example call self._screen_money(abs(gap), currency) or reuse its maketrans on the '{:,.0f}' text).

### R4-4 — Greeting uses the FAMILY name for Vietnamese names not in the list

**Where:** `pb_me_portal/models/pb_me_home.py`:487

**Fault:** Vietnamese names whose family name is not in the 40-name list fall through to `return words[0]` and are greeted by FAMILY name: "Đoàn Văn Hùng" -> "Đoàn", "Lương Thị Hoa" -> "Lương", "Quách Thị Lan" -> "Quách", "Châu Minh Khoa" -> "Châu". Same for a listed name stored in decomposed Unicode (NFD "Nguyễn Văn An" -> "Nguyễn"). At e01565cef a Vietnamese page always showed the full name for these, so on Vietnamese pages this is a regression from this uncommitted work (the `lang.startswith('vi')` rule was removed in an earlier round; round 3 rebuilt the function and left the gap).

**Proposed fix:** Normalise the name to NFC first, compute looks_vn (Văn/Thị middle word or Vietnamese-only letters) for every name, and when looks_vn is true but the first word is not in the list apply the same rule as the listed branch (last word if plain and not a family name, else full name) instead of words[0]. Add Đoàn/Lương/NFD cases to the tests.

Also apply the optional tightening in the next note where it is cheap: The 'looks Vietnamese' test still mis-shortens a few rare shapes: a job word with no punctuation ("Nguyễn Văn An Sales" -> "Sales", "Nguyen Van An Intern" -> "Intern"; only 'hr' and jr/sr/ii/iii/iv are caught), the Dutch particle 'van' ("Mai van der Berg" -> "Berg"), and â/ê/ô, which French and Portuguese also use ("Mai Forêt" -> "Forêt"). Proposed: Optional: count only letters used by Vietnamese alone (ă đ ơ ư and the tone-marked vowels) as proof, and treat 'van'/'thi' as proof only when it is the second word of a name with at least three words and no 'der/den/de' after it. Otherwise accept as known limits.
Rule of thumb for the owner's product: when in doubt, show the FULL name. A full name is never wrong; a family name or a job word as a greeting is.

### R4-5 — Sign-in test carries a language cookie between sub-tests (R3-9 partial)

**Checker's evidence:** pb_me_portal_website/tests/test_phone_app.py:197-214. The reported fault is fixed: the test no longer calls _activate_lang; each language is looked up as active and, when it is not, that sub-test is skipped with a clear reason ('<code> is not installed. Enable it before the test upgrade.'). The base test runner (odoo/tests/case.py testPartExecutor) records a skip raised inside subTest and the loop carries on, so the other languages are still checked. English and French cases were added for R3-4. Still dependent on database state in a new way: the four pages are fetched with one HTTP session in the fixed order en_US, fr_FR, vi_VN, id_ID, and line 209 fetches the site's default language without a prefix ('/web/login'). Every frontend page sets the frontend_lang cookie (http_routing ir_http.py:515-518), and a later prefix-less request with a cookie for a non-default language is redirected (ir_http.py:431-435), so _get() fails on 'status 200' (it gets a redirect). On a site whose default language is en_US this cannot happen (English is fetched first). On a site whose default is vi_VN, id_ID or fr_FR, with English active, the default-language sub-test fails although the product is right. Before this round only an Indonesian-default site was exposed; adding en_US and fr_FR in front widened it to Vietnamese-default sites. Smaller risk: the French expectations ('Saisir votre adresse e-mail', 'Saisir votre mot de passe', 'Se connecter') are copied from the base system's fr file; they match both the local base checkout and the vendored web/i18n/fr.po, but a server base with different French wording would fail this sub-test, and the report asks the operator to enable French.

**What to change:** At the top of each sub-test, drop the carried-over language cookie before fetching the page, e.g. `self.opener.cookies.clear()` (or pass `cookies={'frontend_lang': lang.code}` to the request). Optionally read the expected French words from the base view's stored fr_FR translation instead of hard-coding them.

### R4-6 — Lessons text and a dead migration row (R3-11 partial)

**Checker's evidence:** The .po work is correct and complete. pb_payruns/i18n/vi_VN.po now has only 4 "kỳ lương" left, all pay PERIOD msgids: line 477 `Period`, 2600 `Latest period first`, 2684 `Oldest period first`, 2690 `Pay period ends`. No pay-run msgid uses it (checked every msgid containing run/runs/batch: none has "kỳ" in its msgstr). `Pay run` (1010) = "Đợt lương", `Pay runs` (395) = "Các đợt lương", `Kind of run` (2594) = "Loại đợt lương", `Loading pay runs…` (281) fixed; these now match pb_payhub (Runs/Pay Runs = "Các đợt lương") and the video captions in tools/help-video/cases/office.run-a-pay-run.js. msgfmt --check passes (rc 0), 813 entries, no duplicate msgid, no empty or fuzzy entry, no placeholder mismatch. Migration pb_payruns/migrations/19.0.3.6.7/post-migrate.py: every stored (view/field/model/action) term whose .po text differs from HEAD has a row, each guarded on the old text; I traced each msgid through the file's git history and across all other modules' vi .po files and the guard lists cover every value ever shipped (e.g. model name: 7 values from 8 modules). It uses update_field_translations only, no wholesale overwrite; compiles. Manifest bumped to 19.0.3.6.7.

Still wrong, inside pb_payruns: pb_payruns/learn_manifest.py was not updated to follow the reworded screen. Line 1062 still says 'Những người trong kỳ lương này' for `People on this run` (screen now: "Những người trong đợt lương này"), line 448 says 'Lương thực nhận kỳ này' for `Take-home pay this run` (screen now: "Lương thực nhận trong đợt lương này"), and line 973 says 'Phương án lương' for `Payroll scheme` (screen now: "Chế độ lương"). These are the Vietnamese titles of the in-product Guide cards for the open pay run, so the Guide shows the old word beside a heading that shows the new one. Running the repo's own check (pb_learn/tests/guide_truth.py check_files) offline against HEAD and against the worktree gives exactly these 3 new errors ("column vi ... is not what the screen shows"); 10 other mismatches were already there at HEAD.

Minor: the migration row for 'Reject this pay run? All payslips in it will be cancelled.' on view_hr_payslip_run_kanban_pb can never fire. That text was removed from the kanban view in commit 822e18243 (the .po entry at line 499 is stale), so the row is dead weight, against "only carries rows that still change". Harmless.

**What to change:** In pb_payruns/learn_manifest.py set the 'vi' column text to match the screen: line 448 -> 'Lương thực nhận trong đợt lương này', line 973 -> 'Chế độ lương', line 1062 -> 'Những người trong đợt lương này'. Optionally drop the dead kanban-confirm row from pb_payruns/migrations/19.0.3.6.7/post-migrate.py (lines 22-25).

### R4-7 — Two pay-run messages use a third Vietnamese wording

**Where:** `pb_payruns/i18n/vi_VN.po`:377

**Fault:** Two live pay-run messages in the same file use a third wording, "tính lương" (payroll calculation), instead of "đợt lương": line 377 `Pay run rejected` -> "Tính lương bị từ chối" (toast from payruns.js:1088 after Reject on the board) and line 4963 `The pay run was rejected.` -> "Việc tính lương đã bị từ chối." (hr_payslip_run.py:1368). Pre-existing, but the round reworded the neighbouring stale entry at line 356 and left these. Lines 363, 370, 384 have the same wording but their msgids are no longer in the code.

**Proposed fix:** Line 377 -> "Đã từ chối đợt lương"; line 4963 -> "Đợt lương đã bị từ chối." Both are code terms, no migration needed.

### R4-8 — Indonesian "SDM" left in two neighbouring files

**Where:** `pb_me_trip/i18n/id_ID.po`:954

**Fault:** Same mix R3-14 fixed, in a neighbouring file this change also edited: the employee's trip status `With HR` reads "Di bagian SDM" while every other string in the file (lines 59, 96, 131, 300, 316 ...) and the other employee pages say "HR". Also pb_me_portal_comm/i18n/id_ID.po line 566 `HR access is required.` -> "Akses SDM diperlukan." Pre-existing lines.

**Proposed fix:** pb_me_trip id_ID.po:954 -> "Di HR" (or "Sedang di HR"); pb_me_portal_comm id_ID.po:566 -> "Perlu akses HR." Both are code terms, no migration needed.

### R4-9 — Stale expected text in a tool data file

**Where:** `tools/workflow_studio/data_p5b_scope.json`:14831

**Fault:** Two scope rows for pb_me_expense (lines 14831 and 14917) still carry the old source text "Waiting approval". pb_me_expense/i18n/id_ID.po no longer has that msgid, so a re-run of tools/workflow_studio/p5b_language_proof.py would report it as one Indonesian string left in English. Same kind of stale expectation as R3-2, in a file the brief did not list.

**Proposed fix:** Change both "src" values to "Waiting for approval".

### R4-10 — Office Claims screen still says "Waiting approval"

**Where:** `pb_expenses_hub/models/pb_expense_claims.py`:31

**Fault:** Outside the lines this round touched, noted because it is the same wording goal as R3-2/R3-3: the office Claims screen still labels the same expense claim status "Waiting approval" (lines 31, 95, 136; pb_expenses_hub/i18n/vi_VN.po:272), while employee pages and the workflow stage name now say "Waiting for approval".

**Proposed fix:** If one wording is wanted everywhere, change the three strings and the vi_VN msgid (keep the msgstr) and bump pb_expenses_hub; otherwise leave for the orchestrator to decide.

**Orchestrator decision:** one wording everywhere: change it, keep the msgstr, bump pb_expenses_hub, update its tests.

### R4-11 — Run payroll wizard: 23 Vietnamese pay-run strings still say "kỳ lương"

**Where:** `pb_payrun_wizard/i18n/vi_VN.po`:1115

**Fault:** The brief's premise that the Run payroll wizard already says "đợt lương" is only half true. The file is not part of this change, but 23 of its pay-run msgids still say "kỳ lương" (26 say "đợt"), several of them live: line 1115/1121 `This extra run keeps the ...` -> "Kỳ lương bổ sung này...", 1144 `People picked for this extra run`, 449 `payslip(s) in this run.`, 1185 `%(names)s and %(more)s other runs`, 1719 `Only a draft payroll run can be computed.`, 181/2157/2163 `This pay run ...` -> "kỳ lương này ..." (lower-case sentence start). The same wizard calls the same thing "Đợt lương thêm" (line 1002). So after pressing Run payroll a Vietnamese user still sees both words for a pay run. Pre-existing; not introduced by this round.

**Proposed fix:** In a follow-up, change the pay-run msgids in pb_payrun_wizard/i18n/vi_VN.po to "đợt lương" (keep "kỳ lương" for `Period`, `Select period` and the period-date messages), capitalise the sentence starts, bump the module version, and add guarded migration rows for any view-stored terms.

**Orchestrator decision:** do it now, not as a follow-up. Keep "kỳ lương" only for pay PERIOD msgids. Guarded migration rows for any view-stored term, accepting every shipped default; bump pb_payrun_wizard.

### R4-12 — Payslip field label is plural

**Where:** `pb_payruns/migrations/19.0.3.6.7/post-migrate.py`:14

**Fault:** The shared label `Payslip Batches` is now "Các đợt lương" (plural) both for the model name and for the single-run field on a payslip (hr.payslip.payslip_run_id), so a payslip form would label its one pay run in the plural. Both share one English msgid, so the .po cannot tell them apart.

**Proposed fix:** Acceptable as is. If wanted, give the field row its own replacement "Đợt lương" in the migration and accept that fresh installs get the .po plural.

**Orchestrator decision:** give the single-run field row its own replacement "Đợt lương" in the migration.
