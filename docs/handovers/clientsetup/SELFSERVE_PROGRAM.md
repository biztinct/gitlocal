# SELFSERVE — client self-service set-up (programme)

Started 1 January 2027. Designed by Claude (Fable) with the owner. Built by Codex, stage by stage,
checked by independent Claude agents. Route: Fable + Codex (owner's choice, 1 Jan 2027).

Read with: `SELFSERVE_S1_FACTS.md` (verified plumbing, do not work it out again),
`SELFSERVE_S1_HANDOVER.md` (the first brief), `selfserve_question_bands.json` (band and source of
every question), the mock-up `docs/design/client-setup-selfserve-poc.html` (open it in a browser;
tab "3 Start pack and replay" is the chosen design), `CLIENTSETUP_LEDGER.md` (rulings and traps of
the earlier programme: append new rows there, prefix `SS`), and `CLIENTSETUP_GUIDED_RUNLOG.md`
(section "Self-service revamp": the run log).

## 1. The goal

A new tenant's own people finish Client set-up with minimal help from Payobook support. Today the
client types an answer to each of 278 visible questions; the choices offered do not know their
company (a new site's Team list shows a left-over "Administration" department); 151 of those
questions only keep a note. The new design is "files first, questions second":

1. **Start pack.** One short form and four uploads (people, calendar and shifts, past pay months,
   handbook). For each upload the client may use our ready-made template or their own file.
2. **Check your answers.** Questions arrive already filled from those files. Inside each topic they
   are ordered in bands: From your files → Usual choice ready → Your answer → Can wait.
3. **Payroll replay.** The pay scheme is built from three clues (country rules, the formulas in the
   client's workbook, their real numbers) and proven by re-running past pay months.
4. Go-live as today, under the control in SS-R2.

## 2. Owner rulings (binding)

SS-R1. **Option 3 "Start pack and replay"** of the mock-up is the design (1 Jan 2027).
SS-R2. **Who turns answers into settings is a setting per client.** Choices: "Our team checks
everything" (DEFAULT, today's behaviour) · "Client applies everyday settings; our team checks pay,
who approves what and who can see what" · "Client applies everything". Stage 2.
SS-R3. **What PayAI may read in pay files is a setting.** "Formulas and headings only" (DEFAULT) ·
"Whole workbook with names, ID numbers, emails, bank accounts and other private details hidden".
Stage 3 and 4. Until then pay files are never sent to the AI service (today's rule stays).
SS-R4. **The people file creates records directly.** On a site that is NOT live, after ONE confirm
screen that shows the totals, departments, jobs, job levels, cost centres, workplaces and people
are created straight away. No per-person hiring approval in this path. (Owner chose this over "our
team confirms" and over "follow the control".)
SS-R5. **Plans are renamed** Essential / Professional / Enterprise (today Starter / Growth /
Enterprise in `pb_tenants`), and each plan has a question set. The administrator applies a set with
one press, can build a custom set by mixing topics and questions, and can save it. Stage 2.
SS-R6. **Questions that do not help configuration go last** inside their topic, folded away, and
can be answered after go-live. On screen this band is called **"Can wait"** (not "Later": the
product already uses "Later" for a question whose prerequisite is missing).
SS-R7. **Every filled value can be kept, changed or discarded** by the client ("Looks right",
edit, "Start empty instead"). A new file never overwrites an answer the client has checked.
SS-R8. **Templates for list-like questions** (holidays were the owner's example): download as
Excel, fill in, upload, instead of row by row.
SS-R9. **PayAI helps inside onboarding**: explains a question, fills it from the client's files
with the page or cell as proof, says what most companies choose, hands over to the Payobook team.
It fills drafts only, never a setting. Stage 4.
SS-R10. Earlier rulings of CLIENTSETUP still bind where not replaced: onboarding only; the client
sees no menus; plain easy English; never the word "Odoo" in anything a user can see; EN + vi_VN +
id_ID; shared screens carry no customer names; demo data uses invented names; Guided Studio look.
SS-R11. Remaining open points use Claude's suggestions until the owner says otherwise (owner,
1 Jan 2027, "Start now, use your suggestions"): the replay must match every person in at least one
past month before pay goes live; a client without usable pay files starts from the country's
standard scheme and our team reviews it whatever SS-R2 says; PayAI's read limit is 200 a day while
a site is being set up and 20 after go-live; our team still creates the site; templates and the
start pack ship in en / vi / id; sites already live are out of scope for this round.

## 3. Stages

| Stage | Contents | Main risk |
|---|---|---|
| S1 Start pack and question order | Bands on every question and the new left-list order; Start pack step; People, Calendar and Shifts templates and uploads; one-confirm creation of master data (SS-R4); answers filled from files with the "not checked yet" mark. | A client contact triggers record creation: the service must be narrow, audited and company-scoped. |
| S2 Question sets and controls | Usual choices ("Keep the usual choice") for the second band; question sets per plan and custom sets; plan rename; the SS-R2 control wired into review and apply. | Letting a client apply settings: every pack's ticks and refusals must still hold. |
| S3 Payroll replay | Past pay files → pay scheme draft (existing workbook import, layout detection, number fitting) → replay of past months → difference clusters with fixes → sign-off. | Correctness of pay. Exact-match mode; exceptions per person. |
| S4 PayAI beside every question | Explain, fill from files, usual choice, hand-over; pay-file reading under SS-R3; read limits. | Privacy of pay data; AI never writes settings. |
| S5 Client's administrator applies answers | The signed-in client administrator, chosen by our team, checks and applies answers; the contact-person path is removed. Switch `pb_client_setup.client_apply`, off everywhere. | A client login changes settings: one narrow elevation, re-checked at every press. |

Each stage is built on its own branch line, checked (independent code review + browser walk +
local tests), parked on `parked/selfserve-s<n>`, then released under the project's release rules.

## 4. Architecture decisions (Claude's calls: challenge them in your report if wrong)

SS-A1. **Bands are data on the question**: `band` (files / usual / own / later) and `fill_source`
(basics / people / calendar / shifts / pay / handbook), loaded from the question XML. A per-client
override arrives with question sets in S2. The stored value stays `later`; the on-screen label is
"Can wait".
SS-A2. **"Can wait" questions never block.** They are not counted in "left to answer", they sit
folded at the end of their topic, and they stay answerable.
SS-A3. **One record per upload** (`pb.cs.upload`): the file, what was read, the problems, the
column matching, who confirmed, what was created. Reading creates nothing. Confirming creates
master data (SS-R4). Set-up questions are then filled as unchecked answers.
SS-A4. **Filled answers reuse the existing "from the client's file" mark** (`sheet_revision` ==
`revision`, `sheet_filename`): the administrator sees "From the client's file — the client has
not checked this", guided answers stay unconfirmed until the client confirms. No second mechanism.
SS-A5. **Master data vs settings.** Records named in the people file (departments, jobs, levels,
cost centres, workplaces, people) are master data and follow SS-R4. Everything else an upload
implies (holidays, shifts, who follows which week, late-rule groups, approvals) is a set-up ANSWER
and follows the normal path: client confirms, then apply per SS-R2 (administrator until S2).
SS-A6. **Templates are generated per company at download time**, in the reader's language, with a
hidden machine key per column so translated headings still import, drop-down lists from the
company's real records, one help row and one example row. A client's own file is matched by a
synonym table (en / vi / id) and the client confirms the matching. No AI in S1.
SS-A7. **No emails, invitations, sign-ins or contracts** are created by the start pack. People
arrive without a contract and without a user. Pay data never enters through the people file.
SS-A8. **Re-upload is safe**: people are matched by staff number; changed cells update; nobody is
removed; people missing from the new file are listed only.

## 5. Non-goals of the whole programme

- No change to how existing Settings pages edit their own values.
- No cross-database writes; tenant provisioning unchanged (except the plan names, S2).
- No public (no sign-in) client link.
- Nothing for sites already marked live.
- Never deploy to `abm`.

## 6. Report back (every stage)

`docs/handovers/clientsetup/SELFSERVE_S<n>_REPORT.md`, at most 300 words plus lists: what was
built, files changed, what was run and the result, deviations from the brief and why, new ledger
rows, anything open. Long output goes in a file, not in the report.

## 7. Stage 1 — built, checked, RELEASED (1 January 2027, 11:09 pm Sydney)

Built by Codex (gpt-6.3-astra, high; one session), checked by five independent Claude reviews
(Opus) and three browser walks (Sonnet), tested by the orchestrator on a local copy. Module
version 19.0.19.2.0. Released to the six databases on 1 January 2027, 11:06–11:09 pm Sydney (owner approved
"Server check, then tonight"; commit 5c9c55b50, released at 4fc081c8c; 132 s down). Before the
release: full local suite 773/773 on the final tree, server clone upgrade 0 errors in 27 s,
`TestStartPack` + `TestStartFill` 104/104 on the server's base, a browser walk on the clone
(upload, confirm, remove). Open item 5 below is closed: the server's generator has the same
signature. Owner, 1 Jan 2027 about 10:23 pm: carry on through the remaining stages without
asking before each one. Stage 2 brief: `SELFSERVE_S2_HANDOVER.md`, `SELFSERVE_S2_FACTS.md`.

What a client now sees: a Start pack step (company basics, People file, Calendar and shifts, past
pay months, handbook) with our templates or their own file; one confirm that creates departments,
job levels, jobs, cost centres, workplaces and people; answers filled from the files with "Looks
right" / edit / "Start empty instead"; questions ordered "From your files", "Your answers", and a
folded "Can wait". What our team sees: a Start pack block on Configure with every file, who
confirmed it, what it created, and "Remove what this file created".

Changes to the brief decided during the build (all in the ledger, SS-L1…SS-L13): staff number
kept as written with the badge in letters-and-digits form; Remove boxes never pre-ticked; Undo
newest-first; holiday timesheet lines are system-owned; an unchecked filled answer is not
"answered"; a corrected file refreshes untouched answers; over-long answers never block a confirm.

### Open items (first task of stage 2, unless the owner re-orders)

1. A pending file that turns to "problems" after an Undo can keep ids of removed departments in
   its unchecked late-rules answer (`start_fill.py:246`, reached from `start_pack.py:272`).
2. A failure while deleting holiday lines at Undo is reported as "A record is still in use", not
   as timesheets (`start_changes.py`, holiday block in `undo_people`).
3. No test uses an old-format Undo log; the restore after Undo is all-or-nothing when the earlier
   file now has problems; a restored late-rules answer can be wrong if a department was moved;
   more than ten own columns added to our template show raw keys on the matching screen.
4. Not measured: confirm and Undo time at 5,000 people (the confirm writes holiday lines: people
   × future public holidays). Measure on the server clone before the first large client.
5. The live server's `_generate_public_time_off_timesheets` signature was not compared with the
   local base. The call is guarded (own savepoint, logged), so a mismatch only skips the lines.
6. Not run locally: `static/tests/review.test.js` (browser unit test), `check_answer_queue.cjs`
   (needs jsdom). Two older browser tests fail on unchanged main on the local copy
   (`test_browser_sixty_requests_filter_copy_money_and_durable_preview_at_386`,
   `test_pay_client_browser_table_layout`).
7. Screens: 780 and 390 px were measured in a same-site frame, not a real phone window; the
   administrator's screens were not checked at 390 px.
8. Until stage 2 the second band ("Usual choice ready") shows under "Your answers".

## 8. Stage 2 — built, checked, RELEASED (2 January 2027, 3:49 am Sydney)

Built by Codex (gpt-6.3-astra, high; the same session for the whole stage, ten send-backs),
checked by seven independent Claude reviews (Opus; five of them security reviews of "client
applies") and two browser walks (Sonnet), tested by the orchestrator on a local copy.
`pb_client_setup` 19.0.20.0.12, `pb_tenants` 19.0.2.5.7.

What our team now sees on the set-up plan: a **Question set** control — Essential, Professional
or Enterprise in one press, a hand-made mix that can be saved as a set and applied again, and a
line that says what is in use ("Enterprise is in use: 148 questions in 12 topics."). What a
client now sees: **usual choices** — "Keep the usual choice" on a question, "Keep all usual
choices (N)" for a topic, each choice written as a sentence, and a plain line after keeping
("Saved as your answer. Our team checks it before changing anything."). The commercial plans are
named Essential, Professional and Enterprise.

**SS-R2 ("who applies the answers") is built but switched off** (ledger SS-L15, SS-L16). Four
security reviews each found another way for staff of the client company to reach the set-up
contact's sign-in, so the feature ships behind the site parameter
`pb_client_setup.client_apply` (OFF everywhere) and was redesigned to be safe by construction:
a one-time confirmation link where the contact sets a new password, the password asked at every
Apply, and any other new password ending the permission. The fifth review found the OFF state
safe to release and the ON design two fixes short. Until `SELFSERVE_S2_SENDBACK_11.md` is closed
and a sixth review says SOUND, every site behaves as "Our team checks everything" — the owner's
default.

Decisions taken during the build (Claude's calls; ledger SS-L14…SS-L20): a client who applies
acts with the rights of the administrator who switched it on, and both names are recorded;
private settings and routes where nobody checks always stay with our team; only the main contact
may apply; built-in sets — Essential = Payroll, Shifts and attendance, Time off, Claims and
travel, Who approves what; Professional adds Hiring, Reviews and goals, Learning; Enterprise is
everything; a kept usual choice is an answer, never a setting; the question list moves by the
smallest amount when the opened question is only just out of sight.

### Open items

1. `SELFSERVE_S2_SENDBACK_11.md`: the ON design's two must-fix items, its should-fix list and
   the five failing tests of the ON path; then a sixth security review; only then may the
   parameter be set on a site, with the owner's yes.
2. After the release a tenant shows the new plan name only once its plan is saved again on the
   Plans screen of the main site (ledger SS-L20).
3. Table-style questions have no "Use the usual choice instead" after a different answer is
   saved. One question (tax years) lists thirteen near-identical usual lines.
4. Not run locally: `static/tests/review.test.js` and `check_answer_queue.cjs` (no jsdom).
5. The Plans screen of the main site was not walked in a browser (the walk's administrator
   could not see it); the names were checked in the data and in the upgrade.
6. Stage 3 (pay from the client's files): the reader and number matcher exist in their own
   worktree (139 tests, four stress tests); `SELFSERVE_S3_ADDENDUM_1.md` adds the "Check what we
   read" step and the person match. Stage 4: `SELFSERVE_S4_FACTS.md`, `SELFSERVE_S4_HANDOVER.md`.

### 8.x Release record (2 January 2027)

- Server clone check 03:37–03:46 Sydney (clone of p0clone at `8e008aeda`, removed by hand after the
  check; the clean-up tool's register/finish steps refused it again, deploy note written): upgrade
  zero errors, 122 tests passed there, `web.assets_backend` and `pb_client_setup.assets_welcome`
  build with no style error. (`pb_client_setup.assets_editor` reports an undefined `$zindex-modal`
  when its CSS is built; the page loads that bundle with `t-css="false"`, so the CSS is never
  built for a user. Unchanged by stage 2.)
- Released 03:46–03:49 Sydney, risky tier, `pbrel-20270101-164640-93370` at `cf09dd45a`, RESULT OK
  on six databases, 156 s down, 172 s total. Versions `pb_client_setup` 19.0.20.0.12 (six),
  `pb_tenants` 19.0.2.5.7 (payobook).
- `pb_client_setup.client_apply` is set on no database. Stage 2b (the switched-on design) is
  `SELFSERVE_S2_SENDBACK_11.md`; it needs a sixth security review and the owner's yes before the
  parameter is set anywhere.
- Stage 3 continues on branch `selfserve-s3b` (worktree `selfserve-s2`), which starts from the
  released stage 2 code plus the stand-alone pay-file reader (`ac11ec642`).

## 9. Stage 3 — built, checked, RELEASED (2 January 2027, 11:09–11:12 am Sydney)

Built by Codex (gpt-6.3-astra, high; one session, eleven send-backs), checked by independent
Claude reviews after each round and by five browser walks; the last faults were fixed by the
orchestrator (see "Checker's fixes after send-back 11" in `SELFSERVE_S3_REPORT.md`).
`pb_client_setup` 19.0.21.0.0, `pb_hr_fullandfinal` 19.0.1.4.3 (files only: code and code translations, no upgrade).

**Pay from your files.** The client uploads past pay months. The site reads them, our
administrator confirms which column is what, pay rules are proposed in plain words, and every
person in every month is calculated again and compared with the client's own number. Differences
are fixed or noted as exceptions; sign-off saves one new pay scheme in DRAFT. The client sees a
card with counts and the questions meant for them.

Design rule: until sign-off nothing about the draft exists in any pay-engine table. Nothing on
this page switches a pay scheme on. No file, name or amount goes to the AI service; the setting
"what PayAI may read" is stored but nothing acts on it yet (stage 4, task 3).

**New owner decision, 2 January 2027 (replaces the switched-off design of section 8):** answers
are applied by the client's own administrator, signed in to the site, not by the contact. Brief:
`SELFSERVE_S5_HANDOVER.md`. `pb_client_setup.client_apply` stays off everywhere until that build
has its own security review and the owner's yes.

### Open items

1. Three old test failures, all in the switched-off path and present in stage 2 as released:
   `TestClientApply.test_agency_invite_cannot_send_contact_link`,
   `TestClientApply.test_manager_cannot_strip_or_restore_group_or_switch_account_type`,
   `TestGuidedClient.test_forced_password_page_reachable_for_client`. Stage 5 removes that path.
2. The faults found in walk 5 were fixed and tested, but the page was not walked again after.
3. "Open the pay scheme" after sign-off was not followed in a browser.
4. Removing an exception and adding it again brings back the earlier sign-off.
5. No signed-in walk on a live site.

### 9.x Release record

- Server clone (from p0clone), same code: upgrade zero errors; 907 wider tests, 4 failures: the
  three of open item 1, and `TestClientApply.test_confirmation_private_once_no_message_no_password_reuse`,
  a test-tool difference (the server's framework names level 25 "INFO", so `assertLogs(level='INFO')`
  misses level 20). 86 pay tests and 19 usual-choice tests pass on the local copy. Clone removed by
  hand, deploy note written.
- Upgrading `pb_hr_fullandfinal` re-checks about 100 dependants (114 s a database on the clone, 12 to
  24 minutes in all). Its change needs no upgrade, so its version stayed 19.0.1.4.3, its files were
  copied and only `pb_client_setup` was upgraded (24 s a database).
- Released 11:09–11:12 am Sydney, risky tier, `pbrel-20270102-000915-19037` at `82a8f0e51`, RESULT
  OK on six databases, 154 s down, 169 s total. Owner approved on the question card about 10:15 am.
- After: `pb_client_setup.client_apply` is set on no database, scheduled-job counts unchanged, sign-in
  pages 200, the pay page sends a visitor to sign-in, no errors in the log since the start.

## 10. Stages 4 and 5 — built, checked, RELEASED (2 January 2027, 3:55–4:08 pm Sydney), `pb_client_setup` 19.0.22.0.0

Briefs: `SELFSERVE_S4_HANDOVER.md`, `SELFSERVE_S4_TASK3.md`, `SELFSERVE_S4_SENDBACK_1.md`,
`SELFSERVE_S5_HANDOVER.md`. Reports: `SELFSERVE_S4_REPORT.md`, `SELFSERVE_S5_REPORT.md`.
Built by Codex (gpt-6.3-astra, high; three sessions, joined on one branch), checked by three
independent Claude reviewers and two browser walkers; last faults fixed by the orchestrator.

**Stage 4, "Ask PayAI".** On a question, the client can ask for an explanation or a suggestion
from their own files. A suggestion only fills the form; the client still saves it and our team
still checks it. Names, IDs, emails and bank details are hidden before anything is sent. On the
pay pages, administrators only, PayAI reads headings and formulas by default ("What PayAI may
read"). Reads are limited to 200 a day during set-up and 20 after go-live.

**Stage 5, the client's administrator applies answers.** Our team chooses who turns answers into
settings and names one person. That person checks each answer and presses "Use this on our
site". The permission ends by itself when the person, role, company or plan changes. The
contact-person path of stage 2 is gone. The switch is OFF on every site.

**Also fixed:** a contact with a temporary password can reach the choose-password page (a live
fault before this release), cannot keep the temporary password, and can sign out from it; the
plan page's "Review application" marks; every page counts the same questions.

### Checks

- Server clone: upgrade 34 s, no errors, switch not set, no active jobs.
- Page tests: 134 of 134. Before this, 21 of 131 failed on the released version, all from
  matchers the framework lacks, old selectors or presses faster than a person's; none was a
  product fault.
- Server clone, whole module minus browser tests: 1,007 tests, 2 failures, both fixed after it:
  two performance-review questions counted on the plan but not on the client's page, and a test
  written in a form the server's framework refuses. Re-run on the final version
  (the eight classes the fixes touch): 219 tests, 0 failures. Clone removed by hand.
- 16 browser tests pass on the local copy. Two timed out on a loaded computer and passed alone.
- The eight `check_*.py` scripts pass.
- Browser walk of the administrator path with the switch off (no trace, direct calls refused) and
  on (all earlier faults fixed, 148 questions on the plan, the review and the welcome page).

### Open items

1. **Before the switch is turned on anywhere** (needs the owner's yes): a real sign-in test and a
   simultaneous-press test; and the approval log and change log name our team member where the
   client's administrator pressed. Correct that first.
2. The staff choose-password page (`biz_access`) still accepts the temporary password again.
3. Table questions have no "Use the usual choice instead". The tax-year question lists 13 nearly
   identical usual lines.
4. Short staff names hide the same ordinary words from PayAI; suggestions are a little weaker, never less safe.
5. Removing an exception and adding it again brings back the earlier sign-off (stage 3).
6. One person may be both the contact and the client's administrator.
7. No signed-in walk on a live site.
8. Our team cannot give a contact a fresh sign-in link from the plan. Fixed in the follow-up,
   `pb_client_setup` 19.0.22.1.0 (section 10.2).
9. After a password is changed by someone else, the first sign-in failed when the browser still
   held the old session. Fixed in the follow-up (`biz_access`, section 10.2).
10. Small: one old date style in the review ("01/02/2027"); "Keep as it is"/"Remove" in the
    administrator's After column where our team sees "Not set yet"; person lists under "People
    and topics" have no arrow.

### 10.1 Release record

- One combined release with the PayAI window and help videos batch 7, run by the PayAI window
  session after the owner approved all three: `pbrel-20270102-045553-9304` at `4642b3b1d`, risky
  tier, RESULT OK on six databases, 714 s down, 746 s total.
- After: version 19.0.22.0.0 on six databases, all 185 files identical to the commit,
  `pb_client_setup.client_apply` set nowhere, no plan with a client administrator, scheduled-job
  counts unchanged (71, 49, 58, 102, 99, 101), set-up pages send a visitor to sign-in, no client
  set-up errors in the log. No signed-in walk on a live site.

### 10.2 Follow-up — RELEASED (2 January 2027, 6:59–7:02 pm Sydney)

- **New sign-in link.** A full administrator presses "New sign-in link" next to an invited
  contact. The link lasts 24 hours, ends at the next sign-in and ends an unused invitation; it is
  emailed where the site has a mail server and can always be copied. "Send" now says when
  everyone is already invited.
- **First sign-in after an ended session** (`biz_access/models/ir_http.py`): the framework renews
  an ended session after the page is drawn, so the sign-in form carried a key for the old one. It
  is now renewed before, for page loads only. Affects every sign-in.
- Server clone: 293 tests, 1 failure (`TestQf5TwoStep.test_07_setup_post`, the log-level name
  difference of section 9.x). `pbrel-20270102-075933-96961` at `239e48b43`, 147 s down, six databases,
  `pb_client_setup` 19.0.22.1.0, `biz_access` files only.
