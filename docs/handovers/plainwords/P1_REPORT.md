# PLAINWORDS — P1 report (the hover card, the example line, the pin)

Branch `plainwords`, worktree `gitlocal-worktrees/plainwords`, base `06ce8299e` (the P1 handover commit on
`origin/19.1` = `60ffe0885`, which is also what the live server runs). Built, tested and walked by Opus
2026-12-06. Not pushed, not deployed, no manifest versions bumped, no rebase.

## 1. Scope

| Item | Result | Notes |
|---|---|---|
| S1 New content keys | done | `_field_cards` passes `plain`, `example`, `example_short`, `note` (+ `note_kind` only with a note and only one of mistake / know / do), `fill`, and `values[].when` from `values_when`; absent keys stay absent (`_help_keys`, learn_guide.py). Truth gate: `help_key_errors` (guide_truth.py) fails a one-language key, a plain-string key, "Odoo", a bad or missing `note_kind`, `values_when` on a field with choices or naming an unknown value, a non-string `fill`; wired into `check_files`. Non-failing coverage line: `gt.coverage()` logged by `TestGuideTruth.test_02` and printed by `truth_offline.py`. |
| S2 The 21 sample fields | done, 1 addition | Tone B English unchanged from sample_text.json (checked by script: 0 differences); Vietnamese written new (appendix). `example_short` for scheme, batch_name, date_from, date_to, pay_data_mode. **Addition:** `fill` for the two date boxes (`2026-12-01`, `2026-12-31`) so "Use the example" exists somewhere to walk; batch_name has none (a made-up name would overwrite the real scheme's name), scheme and pay_data_mode are custom widgets. Data only. |
| S3 The card | done, 2 deviations | One renderer, order name (+ Keep open / Close when floating) · plain paragraphs (else today's lead) · amber Example · tabs · actions (Use the example · Show me · Ask PayAI · thumbs); every part absent when empty; one tab's worth = its heading, no strip. Fields row: same renderer without pin / close / Ask PayAI. Look per mock-up `.hc` (white, 1 px #E4E1F2, radius 16, padding 14, soft shadow, 160 ms fade-up, ≤ 372 px, ≤ viewport − 24 px). **Deviation (walk W1):** tabs are soft segmented pills that wrap to a second line instead of an underlined strip — three English labels need ~390 px in a ~340 px card ("Common m…" was clipped) and the Vietnamese is longer. **Deviation:** `gOpenInGuide` is not retired; it is now the tooltip of "Ask PayAI" ("See all fields in PayAI", accurate) because calm2 T7 and `test_payaicalm_p2` pin the key. |
| S4 Hover, focus, tap | done, 2 deviations | 320 ms open, 80 ms switch, 320 ms grace, leave closes unless pinned; one delegated mouseover / mouseout pair on `document` (capture); nothing on `(hover: none)`; blocked while a walkthrough plays, a lesson is in front or the glossary card shows. Click / Enter / Space / tap as before; a click on a card the pointer opened keeps it open, a second click toggles it shut. Placement under the labelled control, else below → above → beside (beside now clears the label AND its box); never under docked PayAI. **Deviation (walk, ledger W9):** the marker class is `.lrn-fhl` / `.lrn-fhl-on` (+ `data-lrn-fhl`), not `lrn-hl` — `.lrn-hl` is already the lesson spotlight's flash class (it drew a box round every label and the spotlight would strip it). **Deviation (walk, ledger W10):** hover counts only after a real pointer move — a label sliding under a resting pointer (the line under a box pushes the form down) opened a card nobody pointed at. **Addition (ledger W5):** `findHeader` also accepts the heading written right above an anchor, so "What should these values do?" can carry help (no template edit). |
| S5 Line + Use the example | done | Pure `controlFor` (label-for, wrapped, next sibling; radiogroup / combobox / picker button count, but only real boxes can be filled). One `.lrn-egline` after the control on focus, removed on blur unless the pointer is on it or its card is open; "What is this?" opens the card below the box and line. Use the example: only with `fill` + an editable input / textarea / select that is empty or still as first drawn; native value setter + `input` + `change`; toast "Filled in: …". |
| S6 The pin | done, 1 addition | Keeps the card open (no close on outside click, scroll, hover-out), follows hover and focus with a content swap (no fade replay), Escape or the pin again releases it. `helpDockMode` (pure) docks a pinned card at ≥ 1280 px when PayAI is not docked: 360 px panel under the top bar, page padding like `lrn-docked` (`body.lrn-help-docked`), Previous / Next field in manifest order of fields on the page, the label highlighted. PayAI docking → floats; PayAI leaving → docks again. Screen change releases it. **Addition (walk W3, ledger W12):** the PayAI button moves left of the docked panel instead of being hidden. |
| S7 Show all help + words | done, 1 decision for Fable | `?` (not typing, no Ctrl / Cmd / Alt, Guide on, help on the page) toggles `body.lrn-help-all`; PayAI's "…" menu item Show / Hide field help (`c-helpall`, Guide on and help on the page only); screen change turns it off. 17 new words EN + VI (`fh*`), regenerated (`gen_learn_data.py --check` clean; `pb_learn/i18n/vi_VN.po` byte-identical, md5 60b5c8a5…). **Decision needed:** see open item 1 (`?` used to open PayAI). |

Commits: the hover, line, fill and pin share one commit (all in field_info.js + guide.scss; interactive
staging is not available), and show-all is split between field_info (the body class) and coach.js — the same
kind of deviation PAYAI CALM P1/P2 reported.

## 2. Tests

Node (local, node 24; the same files run on the server through the Python wrappers, node 18):

| Suite | Before (base) | After |
|---|---|---|
| `field_help.test.mjs` (new, T1–T9) + `mini_dom.mjs` (a small node DOM) | crashes (missing exports) | **145 passed, 0 failed** |
| `guide_panel.test.mjs` | 127 / 0 | 127 / 0 (3 assertions changed, §3) |
| `calm.test.mjs` | 95 / 0 | 95 / 0 (4 assertions changed, §3) |
| `calm2.test.mjs` | 109 / 0 | 109 / 0 |
| `lesson_panel.test.mjs` | 118 / 0 | 118 / 0 |
| `library.test.mjs` | 107 / 0 | 107 / 0 |
| PayAI `client_fix` | 67 / 1 failed | 67 / 1 failed (the known `arrivalSuite crashed`) |
| PayAI `gaps_doors` / `onechat_oc2` / `onechat_oc3` / `onechat_rich` | 10 / 167 / 266 / 90 | same, 0 failed |

Python `pb_learn/tests/test_plainwords_p1.py` (new): test_00 (node suite), T10 `_field_cards` EN + VI and
absent keys, T11 gate rules + coverage, T12 the 21 fields, rails (words, white-label, Guide gate, `c-helpall`,
screen change). Offline stub run: 5 passed (T10 needs the database). On the base code the five offline tests
fail (2 fail, 3 error) and the node suite crashes — every new test fails before P1.

### 2b. On a throwaway clone (server `Payobook19v2`)

Clone `pwords_p1`: `pg_dump payobook --exclude-table-data=hr_payslip_line` into a TEMPLATE database; jobs,
mail and the AI connection off and every `*api_key*` blank before odoo-bin ran (checked 0 / 0 / 0 / 0;
employees 4,585 = live; Guide switch True). Staged from `git archive` (pb_learn, pb_payruns, pb_payrun_wizard,
pb_people first in a private addons path; manifest-less JS copies of six neighbours for the node suites);
the three product modules on the server were hash-identical to the base before staging. `-u pb_learn`: exit
0, 0 errors. Own ports 8431–8436. No release ran during the work (last deploy-notes line DONE 06:38 UTC).

| Chunk | Branch | Base (`06ce8299e`), same clone |
|---|---|---|
| pb_learn part 1 (20 classes) | 294 · 1 failed · 1 error | 294 · 1 · 1 |
| pb_learn part 2 (19 classes incl. TestPlainwordsP1) | 145 · 4 · 2 | 139 · 4 · 2 |
| pb_learn part 2 again with the final walk-fixed code | 145 · 4 · 2 (part 1: 294 · 1 · 1) | — |
| /pb_payruns, /pb_payrun_wizard, /pb_people | **NOT RUN** — 0 tests loaded: only pb_learn is upgraded on the clone, so those modules' suites never start. Their only change is `learn_manifest.py` (plain data read by pb_learn); it is covered by the truth gate and T12. | — |

**The failing tests are exactly the same set on base and branch: 0 new, 0 fixed.** The 6 extra are
TestPlainwordsP1, all passing (its node run included). The shared failures, none in code this phase touched:
`TestComposer.test_03b`, `TestAnchorRegistry.test_05` (anchors drift), `TestImportRightNow.test_06` and
`TestStatutoryRightNow.test_08` (modules absent from a partial stage), `TestGuideTruth.test_02` / `test_02b` and
`TestLearnrevP4.test_c1` (manifest drift vs live neighbours), and `TestPayaiCalmP2.test_09` — a stale pin: the
last PAYAI CALM commit `60ffe0885` changed `this._movedHTML()` to `this._movedHTML(opts || {})` in coach.js
and the test still looks for the old text (fails on base too).

Truth gate `test_02`: **12 errors on base, 12 on the branch, identical list** — the 21 new texts add none.
Offline `truth_offline.py`: 13 / 13, identical. Coverage line (clone and offline):
`coverage payruns 7 of 7 · runpayroll 7 of 7 · employees 7 of 7 · ALL 21 of 99 fields have plain + example (21%)`.

## 3. Old assertions changed (with reason)

All seven named the card's retired section headings; each now names the tab that carries the same content (S3):
- `guide_panel.test.mjs` cardSuite: "How it is filled + the set-by chips" → Where it comes from + the chips;
  "If you change it" → the What it changes tab with the same sentence; "a derived card: What it can say, not
  Choices" → a worked-out field's values are listed under Choices, and "What it can say" is gone.
- `calm.test.mjs` T8 (open Fields row): Choices / How it is filled / Used by / If you change it → Choices /
  Where it comes from / What it changes / the `lrn-fc-if` sentence; "a worked-out field: What it can say" →
  its values under Choices.

## 4. Browser walk (clone `pwords_p1` on 127.0.0.1:8433 via ssh tunnel; Guide on unless stated)

Logins: two throwaway users made on the clone with the QA user's groups (Ash Mehta, English; Nguyễn Văn An,
Vietnamese), logged in through `/web/session/authenticate` (C20). Screenshots:
`/private/tmp/claude-502/-Users-adity-Documents-GitHub-gitlocal/d53aec4a-cf8e-47c4-9d80-f526912cb449/scratchpad/pw/walk/`.

| # | Result | Evidence |
|---|---|---|
| W1 Pay runs: hover Net pay | **pass after fix** — real pointer resting on "Net pay" opened the card (meaning, example, tabs, Show me / Ask PayAI), focus stayed on the page; into the card it stayed; leaving both closed it. Found and fixed: the third tab was clipped ("Common m…") → wrapping pills | pw1_w1_netpay_hover.png (before), pw1_w1_netpay_tabs_fixed.png |
| W2 Header still acts | **pass** — People: a press on the words "Not payroll-ready" still pressed the tile (list 60 → 20 rows) and opened no card; a press on its (i) opened the card and left the tile alone. (Pay runs has no sortable header; T4 covers a sortable `th`.) | evaluate results |
| W3 Pin at 1440 | **pass after fix** — pinned "Not payroll-ready" docked as a 360 px right panel, page padded 360 px, Previous off at the first field, Next → Payroll-ready (label highlighted), real hover on Headcount swapped the docked card; PayAI opened docked → help became a floating pinned card beside it (no overlap); PayAI closed → docked again; Escape released and closed it, padding back to 0. Found and fixed: docked help hid PayAI's button | pw1_w3_docked.png (before the class fix), pw1_w3_docked_follow.png, pw1_w3_payai_docked_help_floats.png |
| W4 Run payroll | **pass after fix** — focus From → one line "Example: 1 Dec 2026, the first day you are paying for. What is this?" under the box (box stayed 163 × 38); What is this? → the card, clear of the box; with the box emptied, Use the example set 2026-12-01, toast "Filled in: 2026-12-01", and the wizard reacted (it renamed the run "… · December 2026" and called `pb.payrun.wizard.scheme_preview`); not offered once the person had typed a date; the scheme picker gets the line but never Use the example. Found and fixed: focusing the scheme box opened the From card by itself (hover from a still pointer) | pw1_w4_line_from.png, pw1_w4_whatisthis_card.png, pw1_w4_hover_batchname.png |
| W5 Show all help | **pass after fix** — `?` lit all 6 labels on People, all 4 on Run payroll (through PayAI's "…" › Show field help, which then read Hide field help) and the 1 on Pay runs; `?` again put them out; PayAI did not open. Fixed: form labels lit as full-width bars → pills | pw1_w5_people_showall.png, pw1_w5_run_menu_showall.png |
| W6 PayAI Fields card | **pass** — "What do the fields mean?" → From row: same plain text, example and tabs, no pin / close / Ask PayAI; the row summary is the plain first sentence; a tab press switched panes in place. Also reached through a card's Ask PayAI (Headcount row open) | pw1_w6_fields_row_from.png |
| W7 Vietnamese | **pass** — W1 (Thực nhận: Ví dụ, Nó ảnh hưởng đến gì · Lấy từ đâu · Lỗi hay gặp, Chỉ cho tôi, Hỏi PayAI, Giữ mở; tabs fit one line), W4 (Từ: "Ví dụ: Ngày 1/12/2026, ngày đầu tiên của kỳ bạn trả lương. Đây là gì?", card with Dùng ví dụ này), W6 (Fields rows in Vietnamese) | pw1_w7_vi_netpay.png, pw1_w7_vi_run_line_card.png, pw1_w7_vi_fields_row.png |
| W8 390 px touch | **pass** — `(hover: none)`; (i) at full strength; hover did nothing; a tap opened the card at 12–378 px; page scroll width 390; the line fitted its 158 px cell and the box kept its size. (The wizard's own right edge is cut at 390 px — unchanged by this phase.) | pw1_w8_390_tap_card.png, pw1_w8_390_line.png |
| W9 Guide off | **pass** — switch off on the clone + walk-server restart (C15): no marks, no (i), no underline, no hover, no line, `?` opened PayAI as before | pw1_w9_guide_off.png |
| W10 Walkthrough / lesson in front | **pass** — "Show me" on From started the walkthrough at its step; hovering Batch name did nothing; Escape left the walkthrough; a lesson started from the Screen guide card: hover did nothing. Escape order with PayAI open and a card: the card first, then PayAI. Console: no errors or warnings on the final page loads; the only earlier errors were "connection reset" from my own walk-server restarts | pw1_w10_walkthrough_no_hover.png, pw1_w10_lesson_no_hover.png |

White-label: no "Odoo" in the card's text, titles or labels (checked on the page) or in any new word or the
21 texts (T1, T12, test_20).

Clean-up (checked after): clone database dropped (0 `pwords%` databases), file folder gone, `/tmp/pwords`
(confs, stage tars, logs, the login file) removed, 0 `pwords*` units, ports 8431–8436 closed, the only
`odoo-bin` on the box is the live service, local tunnel stopped (port 8433 free), browser pages closed, local
copy of the logins deleted. The walk logins lived only in the dropped clone. Nothing live was touched.

## 5. Changed modules and release tier

| Module | What changed |
|---|---|
| pb_learn | models/learn_guide.py (`_help_keys`, `values[].when`), coach field_info.js / guide_panel.js / coach.js / guide.scss, journey/icons.xml (Lucide pin), static/content/learn_content.json (17 words), tests (guide_truth.py, test_guide_truth.py, test_plainwords_p1.py, js/field_help.test.mjs, js/mini_dom.mjs, two old suites, `__init__`) |
| pb_payruns, pb_payrun_wizard, pb_people | `learn_manifest.py` only (plain data) |
| docs | data.js (words), truth_offline.py (coverage line), PLAINWORDS ledger |

Suggested tier: **normal** — JS / SCSS / XML / static content plus one Python method in an AbstractModel; no
schema, no data files. The manifests are imported at registry load, so the three product modules need their
files copied and the service restarted (an `-u` is harmless but not needed for them); `-u pb_learn` for the
assets. Rebase onto `origin/19.1` first if it has moved.

## 6. Design bar (1–5)

Hero moment **4** — point at "Net pay" and in a third of a second a calm card says what it is in everyday words
with a worked example. Zero dead ends **4** — every empty part absent, one tab is just a heading, Use the example
only where it can act, Show me only where the field is on the page. Plain words **4** — tone B English as
written; the Vietnamese aims for the same plainness (Fable to review, appendix). Motion **4** — 160 ms fade-up,
swaps without a replayed fade, one pulse for Show me, all off under Reduce motion. Concision of the chrome **5**.
**Weakest point:** on a short screen a long card has no room below or above, so it goes beside the form and
covers its other half (the box being typed in stays visible); a "compact" card for forms could fix it.

## 7. New ledger rows

W4 (`?` belongs to Show all help where there is help), W5 (heading above its anchor), W6 (module state in
tests), W7 (`controlFor` rules), W8 (clone folder permissions), W9 (`.lrn-hl` class clash → `.lrn-fhl`),
W10 (hover from a still pointer), W11 (tabs wrap), W12 (PayAI button beside the docked help).

## 8. Commits (no push)

| Commit | What |
|---|---|
| `d51a20731` | Content keys end to end + truth gate + coverage line (S1) |
| `3763e7ee7` | The 21 sample fields, EN + VI (S2, data only) |
| `460dd81c6` | The card renderer, the line's renderer, the 17 words, the pin icon (S3, S7 words) |
| `0b1fb9048` | Hover intent, line, Use the example, pin and dock (S4–S6) |
| `756962d7d` | Drawer: `?`, the More menu item, screen change, dock sync (S7 + wiring) |
| `ae9abd5f6` | Tests (T1–T13) |
| `a56307263` | Walk fixes |
| (this report) | P1 report + ledger W4–W12 |

## 9. Open items / for Fable

1. **`?` now has two meanings.** Before P1, `?` opened PayAI on every screen, and PayAI's button still shows a
   "?" badge with the tooltip "PayAI: help for this screen. Press ? on any screen." With P1, on the screens whose
   labels have help (Guide on), `?` lights the labels instead (as the handover says); elsewhere it still opens
   PayAI. Owner question: keep this (and reword the PayAI tooltip / badge), or give "Show all help" another key?
2. Vietnamese review: every text is in the appendix. Amounts use Vietnamese grouping (12.000.000 ₫), dates
   1/12/2026; people's names kept; example scheme names translated ("Nhân viên văn phòng Việt Nam").
3. `fill` dates (`2026-12-01` / `2026-12-31`) are literal and will read as stale after December; P2 may want a
   relative fill, or none. The toast prints the ISO date ("Filled in: 2026-12-01").
4. Fields with no visible header get nothing (W1): on Pay runs only "Net pay" is marked (Gross, People and the
   warnings sit inside sentences); "Contract" on People and "What should these values do?" (shown only once a
   file is added) were not seen marked in the walk. The disabled KPI tiles on People (Monthly wage,
   Payroll-ready) hold their (i) inside a disabled button, which a browser does not let anyone press (before and
   after P1); hover works on them.
5. "Ask PayAI" on a card closes the card, pin included (the existing `guide` action) — the pin does not survive
   a trip into PayAI.
6. Stale pin `TestPayaiCalmP2.test_09` (`_movedHTML()` vs `_movedHTML(opts || {})`), fails on 19.1 already.
7. Product-module suites (/pb_payruns, /pb_payrun_wizard, /pb_people) were not run on the clone (§2b).

## Appendix — every Vietnamese text written in P1

### Chrome words (data.js, `fh*`)

Example → Ví dụ · Choices → Các lựa chọn · What it changes → Nó ảnh hưởng đến gì · Where it comes from → Lấy
từ đâu · Common mistake → Lỗi hay gặp · Good to know → Nên biết · What to do → Cần làm gì · Use the example →
Dùng ví dụ này · Show me → Chỉ cho tôi · Ask PayAI → Hỏi PayAI · Keep open → Giữ mở · Previous field → Trường
trước · Next field → Trường sau · What is this? → Đây là gì? · Filled in: {v} → Đã điền: {v} · Show field help →
Hiện trợ giúp các trường · Hide field help → Ẩn trợ giúp các trường

### Field texts (¶ = paragraph break)

### A.1 Pay runs (`payruns`)

**stage — Where it is / Đang ở đâu** (note: know)

- plain: Một đợt lương là công việc trả lương cho một nhóm nhân viên trong một tháng. Nhãn này cho bạn biết công việc đó đã đi đến đâu. ¶ Hãy hình dung đó là ba trạm trên một chặng đường. Ở trạm đầu tiên, Nháp, bạn vẫn đang chuẩn bị lương. Ở trạm thứ hai, Đang chờ phê duyệt, bạn đã làm xong và chuyển cho những người kiểm tra lương trong công ty bạn, và bạn đang chờ họ đồng ý. Ở trạm cuối cùng, Hoàn tất, tất cả họ đã đồng ý, và giờ có thể trả lương cho nhân viên.
- example: Bạn chuẩn bị lương tháng 12 vào ngày 26. Thẻ ghi Nháp. Ngày 27 bạn bấm Gửi để phê duyệt, và thẻ chuyển thành Đang chờ phê duyệt. Ngày 28 trưởng phòng tài chính của bạn đồng ý, và thẻ ghi Hoàn tất.
- choice `draft` (Nháp): Bạn vẫn đang làm. Bạn vẫn có thể sửa lương của mọi người.
- choice `approval_pending` (Đang chờ phê duyệt): Bạn đã gửi đi để kiểm tra. Trong lúc đang được kiểm tra, không ai sửa được.
- choice `done` (Hoàn tất): Tất cả những người kiểm tra lương đã đồng ý. Có thể trả lương cho nhân viên.
- choice `cancel` (Đã từ chối): Đợt lương đã bị hủy bỏ, cùng với mọi phiếu lương trong đó. Bạn sẽ thấy nó trong một danh sách bên dưới bảng.
- note: Bạn không tự đổi được nhãn này. Nó tự thay đổi khi bạn bấm Gửi để phê duyệt, hoặc khi người kiểm tra đồng ý hay từ chối.

**net — Net pay / Thực nhận** (note: mistake)

- plain: Đây là số tiền nhân viên của bạn thực sự nhận được. Lương của mỗi người luôn bị trừ đi một số khoản trước khi đến tay họ, như thuế và bảo hiểm. Phần còn lại gọi là lương thực nhận, hay tiền mang về nhà. ¶ Con số trên thẻ là tiền thực nhận của mọi người trong đợt lương này, cộng lại với nhau. Đó là số tiền ngân hàng của công ty bạn sẽ chi ra. Hệ thống tự cộng cho bạn. Bạn không phải gõ con số này.
- example: Đợt lương có ba người. Họ sẽ nhận 12.000.000 ₫, 10.000.000 ₫ và 15.000.000 ₫. Thực nhận trên thẻ hiển thị 37.000.000 ₫.
- note: Bạn không sửa được con số này ở đây. Nếu nó có vẻ sai, tức là phiếu lương của một người nào đó bị sai. Hãy sửa phiếu lương đó, rồi tính lại đợt lương, và con số này sẽ tự đúng lại.

**gross — Gross / Tổng thu nhập** (note: know)

- plain: Đây là số lương nhân viên của bạn làm ra trước khi bị trừ bất cứ khoản nào. Nó gồm lương cộng với các khoản thêm, như phụ cấp ăn trưa, tiền làm thêm giờ hay tiền thưởng. Số này gọi là tổng thu nhập. ¶ Có một cách dễ nhớ: tổng thu nhập là số tiền một người làm ra, còn thực nhận là số tiền họ nhận được sau khi đã trừ thuế và bảo hiểm. Con số trên thẻ là tổng thu nhập của mọi người cộng lại.
- example: An có lương 15.000.000 ₫ và phụ cấp ăn trưa 1.000.000 ₫. Tổng thu nhập của An là 16.000.000 ₫. Nếu mười người đều có số tiền như vậy, Tổng thu nhập trên thẻ hiển thị 160.000.000 ₫.
- note: Không có khoản nào bị tính hai lần. Nếu một phiếu lương liệt kê ba khoản phụ cấp và thêm một dòng tổng của chúng, hệ thống chỉ tính dòng tổng.

**people — People / Nhân sự** (note: mistake)

- plain: Số người được trả lương trong đợt lương này. Mỗi người có một phiếu lương, là trang ghi lương của họ. Hệ thống đếm các phiếu lương.
- example: Bạn chuẩn bị lương tháng 12 cho 48 nhân viên. Một người đã nghỉ việc từ tháng 11, nên bạn từ chối phiếu lương của người đó. Nhân sự hiển thị 47.
- note: Con số này có thể không phải là toàn bộ công ty bạn. Một đợt lương trả cho một nhóm nhân viên. Nếu công ty bạn có hai nhóm, ví dụ nhân viên văn phòng và công nhân nhà máy, mỗi nhóm có đợt lương riêng và con số riêng.

**balance — Figures do not add up / Số liệu không khớp** (note: do)

- plain: Đây là một cảnh báo. Nó cho bạn biết ba con số tổng của đợt lương này không khớp với nhau, nên có chỗ nào đó đã được thiết lập sai. ¶ Đây là quy tắc hệ thống kiểm tra. Lấy số nhân viên làm ra (tổng thu nhập). Trừ đi các khoản đã khấu trừ (thuế, bảo hiểm và các khoản khác). Phần còn lại phải đúng bằng số họ nhận được (thực nhận). Nếu phép tính này không đúng, bạn sẽ thấy cảnh báo này. ¶ Không ai bị mất tiền cả. Cảnh báo chỉ có nghĩa là một loại khoản tiền đã bị xếp nhầm nhóm khi cộng các con số tổng.
- example: Nhân viên làm ra 100.000.000 ₫. Đã khấu trừ 12.000.000 ₫. Vậy họ phải nhận 88.000.000 ₫. Nhưng thẻ lại ghi họ nhận 90.000.000 ₫. Các con số không khớp, nên cảnh báo hiện lên. Lý do thường là một khoản tiền thêm, như phụ cấp điện thoại, mà nhân viên được nhận nhưng chưa được tính vào số họ làm ra.
- note: Vào Ánh xạ › Xử lý thành phần. Tìm khoản tiền bị xếp nhầm nhóm và chuyển nó sang đúng nhóm. Sau đó tính lại đợt lương. Hãy làm việc này trước khi gửi đợt lương đi kiểm tra.

**unsourced — payslips have no source data / phiếu lương không có dữ liệu nguồn** (note: mistake)

- plain: Đây là một cảnh báo kèm một con số, ví dụ "3 phiếu lương không có dữ liệu nguồn". ¶ Mỗi tháng, hệ thống cần một số thông tin về từng người trước khi tính được lương của họ, như họ đã làm bao nhiêu ngày hay làm thêm bao nhiêu giờ. Những thông tin này lấy từ bảng tính bạn thêm vào, hoặc từ một hệ thống khác được kết nối với Payobook. ¶ Với những người này, hệ thống không tìm thấy thông tin nào cả. Vì vậy nó đã dùng một tháng bình thường để thay. Phiếu lương của họ đã được tạo, nhưng có thể bị sai.
- example: Đợt lương có 48 người. Bảng tính tháng 12 của bạn chỉ có 45 tên. Thẻ ghi "3 phiếu lương không có dữ liệu nguồn". 3 người bị thiếu đã được trả lương như thể họ làm một tháng bình thường, không làm thêm giờ.
- note: Đừng bỏ qua cảnh báo này chỉ vì các phiếu lương trông vẫn ổn. Chúng trông ổn chỉ vì hệ thống đã dùng các giá trị bình thường. Hãy kiểm tra xem bảng tính đã được thêm vào chưa và có đủ mọi người không. Nếu thông tin lấy từ một hệ thống được kết nối, hãy kiểm tra Ánh xạ › Liên kết. Sau đó tính lại đợt lương.

**waiting_on_you — Waiting on you / Đang chờ bạn** (note: know)

- plain: Nghĩa là đến lượt bạn. Đợt lương không đi tiếp được cho đến khi bạn xem và đồng ý hay từ chối. ¶ Bạn thấy dòng này khi công ty đã giao bạn là một trong những người kiểm tra lương, và đợt lương đã đến tay bạn. Bạn cũng thấy nó nếu bạn đang làm thay cho một đồng nghiệp vắng mặt.
- example: Bạn là trưởng phòng tài chính, và là người kiểm tra lương cuối cùng. Trưởng nhóm nhân sự đồng ý với đợt lương tháng 12. Giờ thẻ của nó ghi Đang chờ bạn. Bạn mở ra, xem các con số tổng, rồi đồng ý, hoặc gửi trả lại kèm một ghi chú nói cần sửa gì.
- note: Bạn không quyết định trên bảng này. Hãy mở Phê duyệt để đồng ý hay từ chối. Sau đó đợt lương tự đi tiếp.

### A.2 Run payroll (`runpayroll`)

**scheme — Payroll scheme / Chương trình lương** (note: mistake)

- plain: Trước tiên, hãy chọn nhóm nhân viên bạn muốn trả lương. Trong Payobook, mỗi nhóm được gọi là một chương trình lương. ¶ Một chương trình lương chứa các quy tắc cho nhóm đó: ai thuộc nhóm, lương của họ được tính thế nào, và họ được trả bằng loại tiền nào (ví dụ đồng hay đô la). Khi bạn chọn một chương trình lương, hệ thống chỉ tạo phiếu lương cho những người trong nhóm đó. Nếu công ty bạn chỉ có một chương trình lương, hệ thống chọn sẵn cho bạn.
- example: Công ty bạn có hai chương trình lương. "Nhân viên văn phòng Việt Nam" được trả bằng đồng. "Kinh doanh Singapore" được trả bằng đô la Singapore. Để trả lương tháng 12 cho văn phòng Việt Nam, hãy chọn Nhân viên văn phòng Việt Nam. Sau đó, làm lại như vậy cho Kinh doanh Singapore.
- example_short: Nhân viên văn phòng Việt Nam, nhóm bạn trả lương lần này.  _(EN: Vietnam office staff, the group you are paying this time.)_
- note: Hãy kiểm tra bạn đã chọn đúng nhóm trước khi đi tiếp. Sau khi lương đã được tính, bạn không đổi được chương trình lương nữa. Bạn sẽ phải bắt đầu một đợt lương mới.

**batch_name — Batch name / Tên đợt** (note: know)

- plain: Đây là tên của đợt lương. Mọi người sẽ thấy tên này trên bảng Các đợt lương, và người kiểm tra lương cũng sẽ thấy nó. ¶ Hệ thống viết sẵn một cái tên cho bạn, dựa trên nhóm nhân viên và tháng. Bạn có thể đổi nếu muốn.
- example: Hệ thống viết "Nhân viên văn phòng Việt Nam · Tháng 12 năm 2026". Tháng này bạn còn trả một khoản thưởng riêng. Với đợt lương thứ hai đó, hãy đổi tên thành "Nhân viên văn phòng Việt Nam · Thưởng tháng 12 năm 2026", để không ai nhầm hai đợt với nhau.
- example_short: Nhân viên văn phòng Việt Nam · Tháng 12 năm 2026, tên hệ thống viết sẵn cho bạn.  _(EN: Vietnam office staff · December 2026, the name the system writes for you.)_
- note: Tên chỉ là một cái nhãn. Đổi tên không làm thay đổi lương của ai cả.

**date_from — From / Từ** (note: mistake)

- plain: Ngày đầu tiên mà bạn trả lương cho nhân viên. Hầu hết các công ty trả lương theo trọn một tháng dương lịch, nên đây là ngày mùng 1 của tháng. ¶ Một số công ty tính tháng theo cách khác, ví dụ từ ngày 26 tháng này đến ngày 25 tháng sau. Khi đó, đây là ngày 26. Hệ thống điền sẵn cho bạn.
- example: Bạn đang trả lương tháng 12. Từ là ngày 1/12/2026. Nếu công ty bạn tính từ ngày 26, Từ là ngày 26/11/2026.
- example_short: Ngày 1/12/2026, ngày đầu tiên của kỳ bạn trả lương.  _(EN: 1 Dec 2026, the first day you are paying for.)_
- note: Hãy kiểm tra ngày này trước khi tính lương, vì sau đó bạn không đổi được nữa. Nếu ngày bị sai, nhân viên sẽ được trả lương cho sai ngày. Ví dụ, một người bắt đầu đi làm giữa tháng có thể được trả cả những ngày trước khi họ vào làm.
- fill (same both languages): `2026-12-01`

**date_to — To / Đến** (note: mistake)

- plain: Ngày cuối cùng mà bạn trả lương cho nhân viên. Với trọn một tháng dương lịch, đây là ngày cuối cùng của tháng. ¶ Ngày này còn cho hệ thống biết đợt lương thuộc về tháng nào. Nhờ vậy hệ thống biết phải xếp nó vào tháng 12 chứ không phải tháng 11.
- example: Bạn đang trả lương tháng 12. Đến là ngày 31/12/2026. Nếu công ty bạn tính từ ngày 26 đến ngày 25, Đến là ngày 25/12/2026, và đợt lương vẫn được tính là tháng 12.
- example_short: Ngày 31/12/2026, ngày cuối cùng của kỳ bạn trả lương.  _(EN: 31 Dec 2026, the last day you are paying for.)_
- note: Đừng để nguyên ngày của tháng trước ở đây. Khi đó đợt lương sẽ bị xếp vào sai tháng, và những ai tìm lương tháng 12 sẽ không thấy nó.
- fill (same both languages): `2026-12-31`

**pay_data_mode — What should these values do? / Các giá trị này dùng để làm gì?** (note: mistake)

- plain: Bạn đã thêm một bảng tính có các số liệu lương của tháng này. Giờ hệ thống hỏi bạn một câu: nó nên ghi nhớ các số liệu này cho cả tháng sau, hay chỉ dùng chúng cho tháng này thôi? ¶ Điều này quan trọng vì có những số liệu tháng nào cũng giữ nguyên, như lương của một người, và có những số liệu chỉ có một lần, như một khoản thưởng.
- example: Lương của An tăng từ 15.000.000 ₫ lên 16.000.000 ₫ vào tháng 12, và giữ ở mức 16.000.000 ₫ từ nay về sau. Hãy chọn Cập nhật Payobook. Hệ thống lưu mức lương mới, và tháng 1 cũng dùng mức đó. Nhưng nếu bảng tính chỉ có một khoản thưởng tháng 12 sẽ không trả lại nữa, hãy chọn Chỉ đợt này.
- example_short: Cập nhật Payobook cho một lần tăng lương lâu dài; Chỉ đợt này cho một khoản thưởng một lần.  _(EN: Update Payobook for a pay rise that stays; This run only for a one-off bonus.)_
- choice `update` (Cập nhật Payobook): Dùng các số liệu cho tháng này và ghi nhớ chúng. Chúng được lưu vào hồ sơ của từng người, nên tháng sau bắt đầu với chúng.
- choice `once` (Chỉ đợt này): Dùng các số liệu cho tháng này rồi bỏ đi. Không có gì được lưu vào hồ sơ của ai.
- note: Chọn Chỉ đợt này cho một lần tăng lương. Tháng sau hệ thống sẽ quay lại mức lương cũ. Nếu bạn đã chọn nhầm, hãy thêm lại bảng tính và chọn câu trả lời kia.

**coverage — Coverage / Mức bao phủ** (note: know)

- plain: Phần này cho bạn biết bảng tính của bạn đã có đủ mọi người chưa. Nó so sánh những người được trả lương trong đợt lương này với các tên trong bảng tính của bạn. ¶ Nếu có ai đó được trả lương nhưng không có trong bảng tính, hệ thống sẽ hiện tên họ, kèm một nút để thêm họ.
- example: Có 48 người được trả lương. Bảng tính của bạn có 45 tên. Mức bao phủ hiển thị 45 trên 48, và liệt kê 3 người bị thiếu. Bạn có thể thêm họ vào bảng tính. Hoặc, nếu bạn cố ý để họ ra ngoài, bạn có thể đi tiếp.
- note: Hãy dừng lại và quyết định ở đây. Nếu bạn đi tiếp, hệ thống sẽ không có số liệu của những người đó trong tháng này.

**need_review — Need review / Cần xem xét** (note: know)

- plain: Sau khi hệ thống tính xong lương của mọi người, nó kiểm tra xem có gì bất thường không, và cho bạn xem những phiếu lương đó để bạn xem lại. ¶ Hệ thống thấy một phiếu lương là bất thường vì một trong hai lý do. Hoặc người đó sẽ không nhận được đồng nào, thậm chí bị âm. Hoặc lương của họ khác rất nhiều so với tháng trước: cao hơn hoặc thấp hơn quá 30%. (Công ty bạn có thể đổi mức 30% này trong cài đặt bảng lương.)
- example: Bình nhận 10.000.000 ₫ vào tháng 11 và 15.000.000 ₫ vào tháng 12. Tức là tăng thêm một nửa, nên hệ thống cho bạn xem phiếu lương của Bình. Bạn mở ra và thấy một khoản thưởng cuối năm. Vậy là có lý do, nên bạn đi tiếp.
- note: Đây không phải là thông báo lỗi. Phần lớn trường hợp, phiếu lương vẫn đúng. Hệ thống chỉ hỏi: bạn có biết vì sao nó thay đổi không?

### A.3 People › Employees (`employees`)

**not_ready — Not payroll-ready / Chưa sẵn sàng tính lương** (note: mistake)

- plain: Số nhân viên bạn chưa trả lương được, vì còn thiếu một thứ gì đó. ¶ Cần có đủ hai thứ trước khi trả lương cho một người. Thứ nhất, một hợp đồng đã bắt đầu, vì hợp đồng ghi mức lương của họ. Thứ hai, thông tin ngân hàng của họ, vì tiền sẽ được chuyển vào đó. Nếu thiếu một trong hai, người đó được đếm ở đây. ¶ Bấm vào con số để xem đó là những ai. Bấm lần nữa để xem lại mọi người.
- example: Con số là 4. Bạn bấm vào. Bạn thấy Chi, người chưa có thông tin ngân hàng, và Dũng, Giang, Hà, những người có hợp đồng chưa bắt đầu. Bạn thêm tài khoản ngân hàng cho Chi, và con số giảm xuống 3.
- note: Đừng chạy lương trước khi xem danh sách này. Một người có hợp đồng chưa bắt đầu sẽ bị bỏ ra ngoài, và sẽ không được trả lương.

**ready_share — Payroll-ready / Sẵn sàng tính lương** (note: know)

- plain: Phần này cho thấy bao nhiêu phần trăm nhân viên của bạn đã lưu thông tin ngân hàng. 100% nghĩa là ai cũng có.
- example: Bạn có 50 nhân viên. 46 người trong số đó đã lưu tài khoản ngân hàng. 46 trên 50 là 92%, nên Sẵn sàng tính lương hiển thị 92%.
- note: Con số này chỉ xét thông tin ngân hàng. Dấu tích cạnh tên mỗi người kiểm tra hai thứ: thông tin ngân hàng và một hợp đồng đã bắt đầu. Vì vậy bạn có thể thấy 92% ở đây nhưng ít dấu tích hơn trong danh sách.

**headcount — Headcount / Số lượng nhân sự** (note: know)

- plain: Số người đang làm việc cho bạn hiện nay. Nó đếm mọi người trong tất cả các công ty của bạn trên Payobook. ¶ Danh sách bên dưới chỉ hiện 240 người đầu tiên, để trang chạy nhanh. Con số vẫn đếm đủ mọi người.
- example: 180 người làm ở văn phòng chính và 95 người ở nhà kho. Số lượng nhân sự hiển thị 275. Danh sách hiện 240 người trong số đó. Hãy dùng ô tìm kiếm để tìm những người còn lại.
- note: Con số tăng lên khi bạn thêm một nhân viên mới. Nó giảm xuống khi bạn lưu trữ một người đã nghỉ việc.

**running — Running contracts / Hợp đồng đang hiệu lực** (note: mistake)

- plain: Hợp đồng là thỏa thuận giữa công ty bạn và một nhân viên. Nó ghi khi nào họ bắt đầu, khi nào họ kết thúc, và họ được trả bao nhiêu. ¶ Một hợp đồng đang hiệu lực là hợp đồng đã bắt đầu và chưa kết thúc. Nói cách khác, nó đang được dùng hôm nay. Con số này đếm các hợp đồng đó. Bấm vào để xem những người có hợp đồng. ¶ Điều này quan trọng: khi bạn chạy lương, hệ thống chỉ trả lương cho những người có hợp đồng đang hiệu lực.
- example: Bạn có 275 nhân viên. 268 người có hợp đồng đang dùng hôm nay. 5 người mới vào và hợp đồng của họ bắt đầu từ tháng sau. 2 người có hợp đồng đã kết thúc tuần trước. Hợp đồng đang hiệu lực hiển thị 268.
- note: Đừng nghĩ rằng ai có trong danh sách cũng sẽ được trả lương. 7 người còn lại sẽ không được trả lương cho đến khi hợp đồng của họ bắt đầu hoặc bạn gia hạn nó.

**expiring — Expiring within 30 days / Hết hạn trong 30 ngày** (note: mistake)

- plain: Số hợp đồng sẽ kết thúc trong 30 ngày tới. Dòng của mỗi người này còn có một ghi chú cho biết còn bao nhiêu ngày. ¶ Đây là lời nhắc, để bạn có thời gian gia hạn hợp đồng trước khi nó kết thúc.
- example: Hôm nay là ngày 6/12. Hợp đồng của Lan kết thúc ngày 20/12. Tức là còn 14 ngày, nên Lan được đếm. Hợp đồng của Minh kết thúc ngày 2/1, còn 27 ngày, nên Minh cũng được đếm. Một hợp đồng kết thúc ngày 15/1 thì chưa được đếm.
- note: Quên gia hạn. Khi hợp đồng kết thúc, người đó không còn hợp đồng đang hiệu lực, nên họ bị bỏ ra khỏi đợt lương tiếp theo.

**wage — Monthly wage / Lương hàng tháng** (note: know)

- plain: Tổng lương của tất cả nhân viên có hợp đồng đang hiệu lực, cộng lại với nhau. Nó cho bạn biết nhanh công ty trả bao nhiêu tiền lương mỗi tháng. ¶ Những số lớn được viết gọn cho vừa chỗ. M nghĩa là triệu và B nghĩa là tỷ. Vậy 55M là 55.000.000 và 1,2B là 1.200.000.000.
- example: Ba người có lương 15.000.000 ₫, 20.000.000 ₫ và 20.000.000 ₫. Cộng lại là 55.000.000 ₫. Lương hàng tháng hiển thị 55M.
- note: Đây chỉ là lương. Nó không gồm các khoản thêm như phụ cấp và làm thêm giờ, hay tiền bảo hiểm công ty đóng cho nhân viên. Vì vậy chi phí lương thực tế cao hơn.

**contract_button — Contract / Hợp đồng** (note: know)

- plain: Một nút cạnh tên một người. Bấm vào để xem hợp đồng của người đó. ¶ Hợp đồng mở ra ở một bên màn hình. Danh sách vẫn ở nguyên chỗ, nên bạn không bị mất chỗ đang xem. Bạn chỉ thấy nút này nếu người đó có hợp đồng và bạn được phép xem hợp đồng.
- example: Bạn muốn kiểm tra lương của An trước khi chạy lương. Bạn bấm Hợp đồng cạnh tên An. Hợp đồng mở ra ở bên cạnh và cho thấy mức lương, ngày bắt đầu và chương trình lương. Bạn đóng lại, và bạn quay về danh sách.
- note: Nếu bạn đổi gì đó trong hợp đồng, hãy bấm Lưu ở đó. Không có gì được lưu cho đến khi bạn bấm.

