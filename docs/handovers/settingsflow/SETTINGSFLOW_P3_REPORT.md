# SETTINGSFLOW P3 — report (small settings answered on the Settings step)

Built from `SETTINGSFLOW_P3_HANDOVER.md` in worktree `gitlocal-worktrees/settingsflow` (branch `settingsflow`).
Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF24–SF30).

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `830bdd5aa` | handover, ledger SF-R11..R12 (the architect's commit) |
| `3ab4633f3` | SETTINGSFLOW P3: small settings answered on the Settings step — **released** |
| this commit | this report, ledger SF24–SF30, programme state |

`origin/19.1` did not move during the build (no Codex push), so no rebase was needed; pushed fast-forward
(`1343156e0..3ab4633f3`), nothing rewritten.

## 2. Tests (local, `~/odoo19`, fresh copies of `sf_base`)

Same command each side: `-u <suites> --test-enable --test-tags /<suite>,… --stop-after-init`. Before = `git archive`
of `830bdd5aa` (the handover commit = `origin/19.1` for these modules); after = a snapshot of this branch.
Suites: P2's eleven + `pb_payroll_ai_insights`, `pb_payai_actions`, `pb_timesheet_approval`, `pb_ask_hr`,
`pb_payslip_review`, `pb_training` (Learning settings).

| Suite (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 136 | **159** (15 new tests; the counter moves by 23) |
| pb_guided_studio | 9 | 9 |
| pb_payslip_review | 11 | 11 |
| pb_ask_hr | 45 | 45 |
| pb_timesheet_approval | 51 | 51 |
| pb_payai_actions | 323 | 323 |
| pb_payroll_ai_insights | 173 | 173 |
| pb_learn | 532 | 532 |
| pb_training | 728 | 728 |
| pb_hiring | 803 | 803 |
| pb_new_hire | 223 | 223 |
| pb_leave_setup | 100 | 100 |
| pb_workforce_setup | 122 | 122 |
| pb_workforce_workspace | 24 | 24 |
| pb_pay_delivery | 145 | 145 |
| pb_me_portal_comm | 22 | 22 |
| pb_hub | 44 | 44 |
| **total** | 2683 run — 44 failed, 55 errors | 2698 run — 44 failed, 55 errors, **the same 98 test names** (diffed) |

The 98 baseline failures are all pre-existing and identical on both sides: P2's list (pb_hiring 13, pb_hub 3, pb_learn 10,
pb_leave_setup 2, pb_me_portal_comm 3, pb_new_hire 1, pb_pay_delivery 4, pb_payroll_ai_insights 3), plus in the suites
P3 added: pb_payai_actions (≈50: `TestPayaiP2/P3/P4`, `TestPayaiFix*`, `TestOneChat*` — "PayAI is not configured" on a
local copy with no AI provider), pb_ask_hr (`TestAskHrBoardP3d` ×2, `TestAskHrPages` ×4), pb_timesheet_approval
(`TimesheetPacketCase.test_s02…`), pb_hub `TestT5CommandBar.test_t5_the_numbers_row_is_unchanged`. None is new; none
disappeared.

New tests (`pb_settings/tests/test_settings_inline.py`, 15 tests):
- **T1** (`test_t1…t1f`) `pb_read_section` returns what `pb_save_section` just wrote for each of the five sections, for
  the current company only (a second company's values untouched); Zoho single sign-on and Branding are never read back.
- **T2** a basic internal user gets `AccessError` from `pb_read_section`, `pb_save_section('payai_can_act', …)`,
  `askhr_people`, `email_test`; the page's one call simply carries no values for them.
- **T3** `payai_can_act` refuses any field outside its four and writes only the current company.
- **T4** `askhr_people` = active internal users of this company, at most 8, two letters minimum; an owner from another
  company is refused by the existing validation.
- **T5** `email_test`: no server → "no mail server is set up here"; `SMTPConnectError` → "the mail server did not
  answer"; `SMTPAuthenticationError` → "the mail server refused the sign-in"; `SMTPSenderRefused` → "the mail server
  refused the sender address"; a working session → `ok: True`; no address → "Add an email address to your user first."
  with nothing tried. The server's password string is in neither the answer nor the captured log.
- **T6** no active server row and `smtp_server` localhost / empty → the email fact is "Not set up here", tone `off`, no
  warning even with a failed email; a server in the configuration or an active server row → the warning returns.
- **T7** static: no "Odoo", `_t` literals only, every `_t` and template word in the `.pot`, icons exist, no emoji;
  all eight INLINE refs are real step refs and every section a real `SECTIONS` key; Zoho / Branding / Demo data are
  not inline; every save goes through `pb_save_section` with Undo; no `smtp_pass` anywhere in the client.
- Also: `review_preview` shape; `pb_review_pct` in the context answers without saving (and ignores bad values); SF21
  (a menu with no step for the reader gets no tile; without `menus` the P2 answer is unchanged).

Amended P2 tests (deviation 4): `TestStepFacts.test_t2` accepts the new neutral tone `off`; `test_t3` now names an
outgoing server in the configuration before it expects the amber row (SF-R12 makes failures amber only where a server
exists).

## 3. Each inline step

All saves: `res.config.settings.pb_save_section(section, changes)` the moment the tile or switch is pressed → a quiet
"Saved" tick by the control (2.6 s) → toast "<Setting> changed" with **Undo** (saves the previous value back; then
"Changed back") → the step's facts and values are read again (one `step_facts` call). A refused save puts the control
back and shows the server's message on the step. The step's Open button becomes the outline "More options".

| Step | What it saves, where | Words (EN / VI) |
|---|---|---|
| Pay run review (main › Payroll) | `pb_review_change_pct` → system parameter `pb_payslip_review.net_change_pct` (database-wide) | Heading "Mark a payslip when take-home pay moves more than" / "Gắn cờ phiếu lương khi thực nhận thay đổi hơn". Tiles 10% "Catches small changes. More payslips to check." / "Bắt cả thay đổi nhỏ. Nhiều phiếu lương phải xem hơn."; 20% "Catches most unusual changes." / "Bắt được hầu hết thay đổi bất thường."; 30% "Big changes only." / "Chỉ thay đổi lớn." (Usual choice); 50% "Only very large changes." / "Chỉ thay đổi rất lớn."; Off "Only zero pay and holds are marked." / "Chỉ gắn cờ lương bằng không và lương bị giữ."; "Your own: N%" "A limit you typed." / "Mức riêng: N%" "Mức bạn tự nhập."; "Other… % 0 = off" / "Khác… % 0 = tắt"; bad input "Type a whole number, 0 or more." Rail: "30%" / "Off". Right: "Payslips marked Need review" + the run's name, counted by `pb_review_flags` itself (asked once with limit 0) — shown only when the reader can see a pay run with payslips. |
| Attendance approvals (main › Payroll) | `pb_timesheet_payroll`, `pb_timesheet_block_run` → this company (`company.write`) | Card heading = company name. "Pay reads approved weeks only" / "Lương chỉ đọc tuần đã duyệt" ("Hours, days and overtime from approved weeks."); "Stop a pay run while weeks wait" / "Dừng đợt lương khi còn tuần chờ duyệt" ("A pay run cannot start while any week waits."). Turning the second on asks "Stop pay runs until weeks are approved?" / "A pay run cannot start while any week waits." / "Turn on" (Cancel is the safe button). Rail: "Approved weeks only" / "Every recorded hour". Right: "Unapproved weeks are left out of pay" / "Pay reads every recorded hour". |
| Employee self-service (Workforce › Settings) | `pb_ess_portal_clock`, `pb_me_project_time_enabled` → per-company parameters | "Clock in and out" (From phone or computer) / "Chấm công vào và ra" (Từ điện thoại hoặc máy tính); "Record project time" (Hours against projects each week) / "Ghi giờ theo dự án" (Giờ làm cho từng dự án mỗi tuần). Rail: "Clock in · Project time" / "Both off". Right: "My Payobook" with two chips (greyed and struck through when off) + "Buttons staff see on their own page" / "Staff see neither button". |
| Ask HR (Home › Settings) | `pb_ask_hr_owner_id` → per-company parameter (validated: active internal user of this company) | Heading "New questions go to" / "Câu hỏi mới chuyển đến". Tiles "The HR team queue" (Anyone in HR can pick it up, Usual choice) / "Hàng chờ của Nhân sự"; "One named person" (They get every new question first) / "Một người cụ thể". The picker: "Type a name" (two letters, 8 results, avatar + name), "Pick a person, or choose the HR team queue" (nothing is saved until a person is picked), current person + "Change". Rail: "HR team queue" / the person's name. Right: "When is my contract renewed?" → "Goes to the HR team queue / <name>". The Open questions fact stays. |
| PayAI can act (main › System) | `payai_tier_look`, `payai_tier_prepare`, `payai_tier_decide`, `payai_voice_go_ahead` → this company (new `payai_can_act` section, `company.write`; the settings fields are `related='company_id.…'`) | "Look" (Open screens and show figures. Changes nothing.) / "Xem"; "Prepare" (Draft work after the person taps Do it.) / "Chuẩn bị"; "Decide" (Record an approver's decision once they type it.) / "Quyết định"; "Spoken \"go ahead\" counts" (For prepare requests only. Decisions need typing.). Decide on asks "Let PayAI decide for people?" / "It can finish tasks without a second check." / "Turn on". Rail: "Look · Prepare · Decide" / "Nothing yet". Right, labelled "Example": "Book Friday off for me" → the answer for the highest tier on ("Here is how many days you have left. Book it from Time." / "I have prepared the request. Send it?" / "Booked and sent to your manager." / "PayAI will only answer questions."). |
| Outgoing email (main › System) | nothing (server and password stay in their pop-up, "More options") | Facts "Sends with" (company server's name / "Payobook's mail" / "Not set up here") and "Emails come from" (the server's allowed sender, else the system's default sender). Button "Send a test email to me" / "Gửi email thử cho tôi" → "Sent to <address>. Check your inbox." / "Could not send: <reason>. Open the server settings to fix it." (reasons: the mail server did not answer · refused the sign-in · refused the sender address · refused your address · no mail server is set up here · there is no sender address · did not take the email); "Add an email address to your user first." Right: "From <sender>" / "Subject: Test email from <company>". |

## 4. Email rule per database (SF-R12)

Read on the live server (read only, 2026-12-07): `/etc/odoo-server.conf` names no `smtp_server` (the system then
tries `localhost`); active `ir.mail_server` rows and failed emails of the last 7 days per database:

| Database | Outgoing server | Failed this week | Outgoing email step now |
|---|---|---|---|
| payobook | none (no row; config default localhost) | 71 ("Connection refused") | **neutral** "Sends with: Not set up here" — was amber "70 failed this week" (seen live, below) |
| payobook_template | none | 0 | neutral "Not set up here" |
| p0clone | none | 1 | neutral "Not set up here" — was amber |
| sudima | none | 13 | neutral "Not set up here" — was amber |
| rize | **its own company server** "Rize — support@payobook.com (Zoho)", active | 0 | names it: "Sends with: Rize — support@payobook.com (Zoho)", "Emails come from: support@payobook.com"; no amber (0 failures) |

So 4 databases are neutral, 0 amber today; an amber can now only appear on rize (the one database with a server) when
something fails there. This is the rule as written (SF-R12); it does not match the handover's expectation — see
deviation 1 and open question 1.

## 5. Ways back (SF20)

| Screen | Before | After |
|---|---|---|
| Calendar providers (`pb_calendar_admin`, pb_hiring) | its own "← Settings" button went to the main Settings › Integrations | the standard back chip "Back to Calendar settings" (opened from Calendar › Settings); opened with no way back it shows "← Calendar settings", which opens Calendar › Settings |
| Learning settings (`pb_training_settings`) | no back chip | "Back to Learning settings" |
| Kinds of leave (`pb_leave_kinds`, pb_leave_setup) | no back chip | "Back to Workforce settings" (not drawn when the screen is embedded) |

Each returns to the same step it was opened from (W7).

## 6. Lessons, guide and PayAI (EN + VI)

| Where | Old | New |
|---|---|---|
| Lesson tip (Need review, L-pay-run check) | "…The limit is 30% unless your company changed it in Settings › Pay run review, under \"Flag a big change in take-home pay\"." / "…Ngưỡng được đặt ở Cài đặt › Soát xét đợt lương." | "…The limit is 30% unless your company changed it. You change it right on the Settings › Pay run review step." / "…Bạn đổi ngưỡng ngay tại bước Cài đặt › Soát xét đợt lương." |
| Lesson block (Need review explained) | "…Your company can change it in Settings › Pay run review." / "…trừ khi được đổi ở Cài đặt › Soát xét đợt lương." | "…Your company can change it right on the Settings › Pay run review step." / "…trừ khi được đổi ngay tại bước Cài đặt › Soát xét đợt lương." |
| Settings screen guide, "what next" | "Start at At a glance, or type in Find a setting. Each step shows what is set now; Open changes it, and Back brings you here." | "Start at At a glance, or type in Find a setting. Small settings change right on their step, with Undo. Open shows the full screen, and Back brings you here." / "Bắt đầu ở Tổng quan, hoặc gõ vào Tìm một cài đặt. Cài đặt nhỏ đổi ngay tại bước của nó, có Hoàn tác. Mở để xem toàn màn hình, và Quay lại đưa bạn về đây." |
| PayAI's Settings paragraph (`payroll_ai_engine.py`) | groups and places only | + "Settings opens on At a glance (what works, what needs you, and a tile for each menu's own Settings); type in Find a setting to jump to any step. Small settings change right on their step, with Undo: Pay run review, Attendance approvals, Employee self-service, Ask HR (who answers staff questions), PayAI can act. Outgoing email shows who sends and has Send a test email to me; its server and password stay in its own window." |

No lesson described Ask HR's old settings form. Regenerated, `--check` clean.

## 7. Release

Deploy notes read first: the last release before mine was SETTINGSFLOW P2 (`657d94b0d`, 15:02 UTC); no Codex release
since, so I released (SF11). Line written by the script:

`2026-12-06 17:03 UTC | Opus SETTINGSFLOW P3 | START … 17:12 UTC | DONE | pb_guided_studio,pb_settings,pb_payslip_review,pb_hiring,pb_leave_setup,pb_training,pb_learn,pb_payroll_ai_insights | payobook,payobook_template,p0clone,rize,sudima | 499s down, 974s total | tier=normal commit=3ab4633f3 backup=nightly` — **RESULT: OK**.

**Versions** (all five databases, installed = manifest): pb_guided_studio 19.0.1.5.0 · pb_settings 19.0.1.12.0 ·
pb_payslip_review 19.0.1.6.3 · pb_hiring 19.0.2.31.3 · pb_leave_setup 19.0.1.3.2 · pb_training 19.0.1.15.2 ·
pb_learn 19.0.20.13.17 · pb_payroll_ai_insights 19.0.3.14.6.

**Content**: the eight module trees on the server hash byte-identical to `3ab4633f3` (skipping `__pycache__`, `*.pyc`,
`.DS_Store`). Server log since 16:56 UTC: 0 ERROR / CRITICAL / Traceback. `PoFileReader` on the box: pb_settings vi_VN
494 code rows with a translation (was 416), pb_hiring vi_VN / id_ID read clean. payobook.com, rize, sudima, p0clone →
200 on `/web/login`.

**Live look on payobook.com** (QA login, headless browser, password read at run time and never written; only rail
steps clicked — no switch, no tile, no test email):
- At a glance: **20 settings working · 0 need attention · 11 menus** (the email step is neutral now, see §4).
- Pay run review: tile **30%** selected (Usual choice); rail "30%"; right: "0 · Payslips marked Need review ·
  Payobook Construction — End-Month Payroll · December 2026" (its biggest change is under 1%).
- Attendance approvals: card "PAYOBOOK VIETNAM JSC", rail "Approved weeks only".
- PayAI can act: rail "Look · Prepare · Decide"; example answer "Booked and sent to your manager.".
- Outgoing email: "Sends with: Not set up here", no amber (SF-R12, §4); "Send a test email to me" shown, not pressed.
- Home › Settings › Ask HR: **The HR team queue** selected; "Open questions 0"; right "Goes to the HR team queue".
- rize: no QA login there; its email step follows from the server facts in §4 (a server exists → it is named, 0
  failures → no amber), NOT "Not set up here" as the handover expected.
- Console: 0 errors.

### Browser walk (local `sf_p3_ui` = `sf_base` + this branch, assets purged, headless shell over CDP; 0 console errors on every walk)

| # | Result |
|---|---|
| W1 | Pay run review: 30% selected; 20% → "Saved" tick, toast "Pay run review changed · Undo", rail "20%"; Undo → 30%, toast "Changed back"; Other… 15 + Enter → "Your own: 15%", rail "15%"; -4 → "Type a whole number, 0 or more." (nothing saved); reload → still "Your own: 15%"; 30% again. No picture locally (no pay runs on `sf_base`, SF26) — seen live instead. |
| W2 | Attendance approvals: "Stop a pay run while weeks wait" on → the dialog "Stop pay runs until weeks are approved? · A pay run cannot start while any week waits. · Turn on · Cancel"; Cancel → still off; on → Turn on → on, Saved, toast; Undo → off. Switch 1 off → rail "Every recorded hour", right "Pay reads every recorded hour"; Undo. |
| W3 | Workforce › Settings (from the At a glance tile) › Employee self-service: both switches off → right chips struck through, "Staff see neither button", rail "Both off"; reopened in a fresh page → both still off; both back on → "Clock in · Project time". |
| W4 | Home › Settings › Ask HR: One named person with nobody → picker + "Pick a person, or choose the HR team queue", nothing saved (rail still "HR team queue", no toast); "an" → 5 people with avatars; pick → Saved, toast, right "Goes to Budi Santoso", rail "Budi Santoso"; The HR team queue → saved, "Goes to the HR team queue". |
| W5 | PayAI can act: Look on → answer "Here is how many days you have left. Book it from Time."; Prepare → "I have prepared the request. Send it?", rail "Look · Prepare"; Decide → dialog "Let PayAI decide for people?"; Cancel keeps it off; Turn on → "Booked and sent to your manager."; all off → "PayAI will only answer questions.", rail "Nothing yet". |
| W6 | With the local server row archived: rail "Sends with: Not set up here", not amber; At a glance "19 working · 0 need attention" (the email step counted in neither). Send a test → "Add an email address to your user first." (walk user has none), then with an address → "Could not send: no mail server is set up here. Open the server settings to fix it." The client code carries no `smtp_pass` (T7); `email_test` answers only `{ok, to, reason}` (T5). With the row active: "Sends with: Payobook's mail · Emails come from: Not set · 3 failed this week" amber. |
| W7 | Calendar › Settings › Calendar providers → chip "Back to Calendar settings" → back on the Calendar providers step; Learning › Settings › Reminders → "Back to Learning settings" → back on Reminders; Workforce › Settings › Kinds of leave → "Back to Workforce settings" → back on Kinds of leave. |
| W8 | At a glance offers 10 tiles locally (Insights left out: no Report definitions there, SF21); live payobook offers all 11. |
| W9 | Base code (port 8070) vs this branch (8069), same database copy: the shell's outerHTML for Add employee (9,688 chars), Leave policies and Workforce setup is byte-identical (same hash). |
| W10 | 1000 px: tiles three across, switches full width of the middle column (632 px); 700 px: one column, tiles one per row, switches 578 px; nothing scrolls sideways. |
| vi | Walk user switched to Vietnamese: "Soát xét đợt lương" with "Gắn cờ phiếu lương khi thực nhận thay đổi hơn", tiles, "Lựa chọn thường dùng", "Thêm tùy chọn", "PayAI được làm" with "Xem / Chuẩn bị / Quyết định", "Gửi email thử cho tôi", "Ví dụ". |

## 8. Deviations

1. **Email rule result differs from the handover's expectation (§7 live check).** The rule is applied exactly as
   written (SF-R12), but the live facts are not what the handover assumed (SF25): payobook has NO outgoing server
   (no active server row; the configuration names none, so the system tries `localhost` — its 71 failures this week are
   "Connection refused" there), so payobook is now neutral "Not set up here", not amber; rize HAS an active server
   (its own, Zoho) with 0 failures, so it names that server rather than "Not set up here". See §4 and open question 1.
2. **"Not counted on At a glance"** = neither in "settings working" nor in "need attention" (a new neutral tone `off`).
3. **Pay run review picture** is asked once per visit to the step (`review_preview`, a separate call — it walks one pay
   run) rather than inside the page's one facts call. It reads `pb_review_flags` with a new context key
   `pb_review_pct` (pb_payslip_review, reading only), so the count for every tile comes from one call.
4. Two P2 tests amended for SF-R12 (see §2).
5. **Undo does not ask again**: undoing a switch that was turned OFF puts Decide / "Stop a pay run" back ON without the
   confirm (it restores what the person had a moment ago).
6. **SF21** is answered on the server from a description the main page builds of each menu's Settings page
   (`menuProbe`, registered by `workspace_settings.js` because it imports `settings_hub.js`): category cards (gates +
   presence), shortcuts (presence + groups) and the lens card (Calendar's Connect; Insights' Build a report with its
   groups and its `can_open` probe — the only probe the server will ask).
7. "Sends with" now shows the company server's NAME and a new row "Emails come from" its allowed sender (P2 showed the
   sender as "Sends with").
8. Calendar providers opened with no way back (a direct link) shows "← Calendar settings" instead of the chip.

## 9. Open questions for P4

1. **Email warning on payobook (owner decision).** payobook has no outgoing server at all, so under SF-R12 its
   Outgoing email step is now calm ("Not set up here") although 71 emails failed there this week — welcome links,
   password resets and payslip emails from payobook.com are not leaving. Keep it calm (the rule), or treat payobook
   (the master site) as a place where failures must show amber? Separately, the memory note that rize's email is off
   on purpose is out of date: rize has its own working server (support@payobook.com via Zoho).
2. The Outgoing email step's lead line "Works already. Use your own server if you prefer." is untrue on the four
   databases with no server; P4's "Needed first" could say "Emails are off here" instead.
3. Inline steps show no "done" mark yet; P4's First time mode needs a per-step "done" rule (P2 question 6 still open).
4. Pay run review's picture reads the LATEST pay run by end date (a December run on payobook today); P4 may prefer the
   latest COMPUTED run, or the last finished one.
5. Undo restores a switch without asking again (deviation 5) — confirm that is wanted for Decide / Stop a pay run.
6. Learn's practice copy of Settings still draws the P1 card page (P2 question 4, P4 non-goal here).

## 10. New gotchas

SF24–SF30 in the ledger: test-mode mail sending (SF24), the live email facts (SF25), the `sf_base` walk user and no pay
runs (SF26), language changes need the ORM (SF27), the CDP fallback when the browser is held (SF28), a menu Settings
page is a context lens (SF29), `default_get` returns every module's values (SF30).
