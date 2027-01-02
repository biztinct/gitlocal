# SELFSERVE S1 — Start pack and question order (brief for the builder)

Read first, in this order: `SELFSERVE_PROGRAM.md` (rulings SS-R1…R11, decisions SS-A1…A8),
`SELFSERVE_S1_FACTS.md` (verified facts with file:line — do not work them out again),
`selfserve_question_bands.json`, and the mock-up `docs/design/client-setup-selfserve-poc.html`
(tab "3 Start pack and replay", steps "Start pack" and "Check your answers"). Made-up company in
the mock-up: Orchid Works.

**This stage has three tasks. Do ONLY the task named in the message that started you, then stop
and write the report.** Later tasks are sent to the same session.

## Standing rules (they bind every line you write)

- Do not commit, push, deploy, or start other agents. Work only in the folder you were started in.
- Never the word "Odoo" in anything a user can see (labels, help, errors, file names, sheet names,
  template cells, translations). Technical identifiers stay as they are.
- Every user-visible string is very easy English: short sentences, familiar words, the words on
  the screen ("pay run", "the employee record"), no code words, no question codes (PE-04).
- Every new user-visible string ships in English, `vi_VN` and `id_ID` (FACTS 7.6: right reference
  comment, exact source string, or it silently does not load).
- Shared screens carry no customer name, no rollout notes. Examples use invented names.
- Payobook look: reuse the Guided Studio classes already on the Answers page (`pbgs-*`, `cs-*`),
  Lucide icons from `/biz_theme/static/src/img/lucide/`, no emoji, no gradients. Text contrast at
  least 4.5:1. Keyboard focus visible. No horizontal overflow at 390, 780 and 1280 px.
- Never put a password, key or customer data in code, tests, fixtures or the report.
- Only `pb_client_setup` may change, unless a task says otherwise. Ask in the report instead of
  widening the scope.
- The site-wide "live" rule stays: nothing in this stage writes on a site that is live.

## Task 1 — Bands and the new question order (routine)

**Goal.** Inside each topic of the left list the questions appear in bands, and questions that
can wait are folded at the end.

1.1 Fields on `pb.cs.question` (`models/plan.py`): `band` = Selection `files` / `usual` / `own` /
`later`, required, default `own`; `fill_source` = Selection `basics` / `people` / `calendar` /
`shifts` / `pay` / `handbook`, optional. Selection labels (shown only to administrators):
"From your files", "Usual choice ready", "Your answer", "Can wait".
1.2 Data: add both fields to every record of `data/questions.xml` and `data/more_questions.xml`
from `selfserve_question_bands.json` (key = `bank_key`; empty `source` = no `fill_source`). Add
`docs/handovers/clientsetup/check_question_bands.py`: fails when any XML record differs from the
JSON or a key is missing on either side. Run it.
1.3 Display bands in this stage (three, not four, until stage 2 adds usual choices):
  - **"From your files"**: `band == 'files'` and `fill_source` in (`people`, `calendar`, `shifts`).
  - **"Your answers"**: every other `files` question, plus `usual`, plus `own` — in that order,
    each in `sequence` order.
  - **"Can wait"**: `band == 'later'`.
  Put this mapping in ONE helper on the question model so Task 3 and stage 2 change one place.
1.4 Left list (`controllers/answers.py` rail, `views/answers.xml:94-109`) and the "View all
questions" dialog (`views/answers.xml:68-84`): inside each topic, a small band heading before each
band; no heading when the topic shows only "Your answers". The "Can wait" band is a nested
`<details>` inside the topic, closed unless it holds the current question, with the summary
"Can wait · N questions" (and "· M answered" when M > 0). Topic `<details>` stay direct children
of the `<nav>` (FACTS 2.5). The existing prerequisite "Later" entries (FACTS 2.3) keep their look
and stay in their band's position. The approvals topic keeps its table anchor first.
1.5 The list keeps its place: extend `keepListPlace` (`static/src/answers_page.js`) to remember
every `<details>` of the list (topics and the nested folds), keeping old saved data readable, and
extend `test_browser_question_list_keeps_its_place` to cover an opened "Can wait" fold.
1.6 Counting. "Can wait" questions are never counted in a topic's "x of y answered", in
"Question n of m", or in the welcome page's counts (`models/plan.py:_topics`). The welcome topic
card adds a quiet "· N can wait" when N > 0. For a "Can wait" question the position line reads
"Can wait · n of m".
1.7 Previous / Next and the first question opened follow the new order and **skip "Can wait"**:
after the last question of the last topic, Next continues through the "Can wait" questions in
topic order. A "Can wait" question opened from the list has Previous / Next within that tail.
1.8 Administrator's Plan screen (`static/src/plan.js`, `plan.xml`, `read_plan`): show each
question's band as a small chip ("From your files", "Can wait", …). No editing of bands here.
1.9 Leave alone: the Excel question workbook (`models/workbook.py`), the review / Configure
screen, the requirements document, the checks.
1.10 Version `19.0.19.0.0` (the page script stamp follows it).

**Checks for Task 1** (write tests for 1–6 in `tests/test_bands.py` or the existing files):
1. Every question has the JSON's band and source after an upgrade; `check_question_bands.py` passes.
2. Rail order inside a topic = files(people/calendar/shifts) → other → later, each by sequence.
3. A topic's count and "Question n of m" exclude "Can wait"; welcome shows "· N can wait".
4. Next from a topic's last counted question opens the next topic's first counted question; Next
   from the very last counted question opens the first "Can wait" question; Previous mirrors it.
5. A prerequisite-"Later" entry (for example payday with no pay scheme) is still not a link.
6. The list test passes with a nested fold opened; the fold is open again after the next question.
7. `check_question_bank.py` and `check_setup_packs.py` still pass (or fail exactly as on main —
   say which).
8. No user-visible string contains a question code or "Odoo"; vi and id entries load (show the
   translated band headings in a test with `lang='vi_VN'`).

## Task 2 — The Start pack step: uploads, templates, and creating master data (hard)

**Goal.** A new client step before Answers where the client hands over files. The people file,
after one confirm, creates the company's structure and people (SS-R4).

2.1 **Page.** Route `/client-setup/start` (add it to the fence allowlist, FACTS 7.5). Three
columns like the mock-up's step 1. Five cards:
  1. *Company basics* — no new form: "N of M answered" over the questions with
     `fill_source='basics'` and a button that opens the first unanswered one.
  2. *People file* — "Get the template", "Upload a file", then what was read (2.4), then confirm (2.5).
  3. *Calendar and shifts* — one workbook, sheets "Days off" and "Shifts" (2.7).
  4. *Past pay months* — keeps up to 6 files (xlsx, xls, csv, pdf; 10 MB each). Not read in this
     stage. Never sent to the AI service. Line under the card: "We will use these to build and
     check your pay set-up."
  5. *Handbook and policies* (optional) — hands the file to the existing shared library
     (`pb.cs.source`, FACTS 7.1) and shows how many files are there.
  Right column: "Your set-up so far" (filled from your files: x of y · need your answer: n · can
  wait: m) and a short dark card "Why files first".
  Step bar (`_journey`): "Start pack" becomes the first step for contacts and sits after Plan for
  administrators. The welcome page's Start button opens the Start pack while the plan has no
  upload, otherwise Answers.
2.2 **Model `pb.cs.upload`** (ACL `base.group_system` only; everyone else through service methods
that check scope, FACTS 7.4): `plan_id`, `kind` (people / calendar / pay), `attachment_id`,
`name`, `state` (read / problems / confirmed / applied / kept / removed), `uploaded_by`,
`columns` (JSON: their heading → our key), `rows` (JSON, normalised), `summary` (JSON),
`problems` (JSON list of `{row, column, message}`), `confirmed_by`, `confirmed_at`, `created`
(JSON: model → ids created, plus before-images of records it changed). One current upload per
plan and kind (pay: several); a newer file replaces an unconfirmed one.
2.3 **Templates** (SS-A6). openpyxl, like `models/workbook.py:216-276`. Generated at download
for the plan's company in the reader's language. Row 1 headings, row 2 a hidden machine key per
column, row 3 one grey example row that is ignored on upload, drop-down validation where the
company already has records (departments, jobs, levels, workplaces, cost centres) and for fixed
lists (late rule group, kind of day off). A first sheet "How to fill in" with five short lines.
  People columns (`*` = must be filled): staff number*, full name*, work email, department*, part
  of (the bigger department), job title, job level, manager's staff number, workplace, cost centre
  code, cost centre name, country of work, contract type, start date, clock number, late rule
  group (Worker or Manager). **No pay, bank, identity-number or birth-date columns.**
2.4 **Reading a people file** creates nothing. Limits: 10 MB, 5,000 people, first sheet with a
recognisable heading row in the first 15 rows. Our template is recognised by its key row. A
client's own file is matched by a synonym table for each column in en / vi / id (for example
"Dept", "Bộ phận", "Departemen"); the page shows "Your heading → our detail" and the client can
change any match before confirming. Columns we do not know are listed as "Not used" (never
guessed). Problems, each with its row: missing staff number / name / department; staff number
twice; manager's staff number not in the file and not an existing person; a manager chain that
loops; a date we cannot read; a country or late group we do not know; more people than the plan's
seat limit allows (FACTS 5.4 — say the limit). Also "look-alike" departments and jobs (same name
ignoring case, spaces and one typing slip) offered as "Merge these?". Summary: people,
departments, jobs, job levels, cost centres, workplaces, managers; and, against what the site
already holds: new / changed / unchanged people.
2.5 **Confirm and create** (SS-R4). Allowed for: the plan's main contact, the analyst in analyst
mode, an administrator or Manager. Refused when the site is live, when problems remain, or when
the upload is not the plan's current one. One confirm screen: the totals, the list of what will
be created, and "Already here and not in your file" — departments with no people after this file
(ticked "Remove", which archives them) and departments with people (kept, with the count).
  One transaction; on any error nothing is created and the page says why in one plain sentence.
  Company = the plan's company, always (`with_company`, explicit `company_id`; never
  `env.company` of the caller). Order: job levels (`save_level`) → departments, parents first →
  cost centres and their teams (`save_cost_centre`, `set_team_cost_centre`) → workplaces (address
  = the company's own address) → jobs, arriving closed (the `JobLevels._put` recipe, FACTS 5.6) →
  people (FACTS 5.2 fields) → managers in a second pass.
  Matching existing records inside the company: department by name under the same parent, job by
  name, level by name, cost centre by code, workplace by name, person by staff number (`barcode`,
  then `employee_id`, then `pb_source_ref`). A matched person is updated only in the columns the
  file fills; nobody is ever removed or archived by an upload (SS-A8).
  **No emails, no invitations, no sign-ins, no contracts** (SS-A7): create with tracking and
  subscriptions off, and prove in tests that `mail.mail`, `res.users` and contract counts do not
  change.
  The service runs with elevated rights on behalf of a client contact, so it must be narrow:
  one public method, every input taken from the stored upload (never from the request), scope
  checks first, and it records `confirmed_by`, `confirmed_at` and everything it created or changed
  in `created`. Do NOT use the Updates joiners path or the new-hire wizard (FACTS 5.1), and do not
  set `pb_newhire_approved_write`.
2.6 **Undo** (administrator or Manager only, site not live): "Remove what this file created".
Deletes records the upload created that nothing else uses and that were not changed since; puts
back the before-image of records it changed; refuses, naming what blocks it (for example "3 of
these people now have a contract"), and removes nothing in that case.
2.7 **Calendar and shifts.** Template sheet "Days off" arrives filled with the company country's
public days for this year and next from `pb_timeoff/data/standard_days.json` (FACTS 6.2): name*,
first day*, last day, kind (Public holiday / Company closure / Shared leave day). Sheet "Shifts":
shift name*, starts, ends, unpaid break in minutes. Reading creates nothing and is stored for
Task 3. Problems: a date or time we cannot read, last day before first day, a shift name twice.
2.8 The administrator's Configure / review screen gets a "Start pack" block: each upload, who
confirmed it and when, what it created (counts), a download link, and Undo (2.6).

**Checks for Task 2:** (1) a client contact who is not the main contact can upload and read but
gets a plain refusal on confirm; (2) a contact of another company's plan can neither read nor
confirm this plan's upload (crafted ids on every route); (3) confirm on a live site is refused;
(4) a 120-row sample creates exactly the summary's counts, all in the plan's company, managers
linked, jobs closed and not published; (5) a second confirm of the same file changes nothing; a
file with one changed cell changes one record; (6) mail, users and contracts unchanged; (7) a
loop in managers, a duplicate staff number and a missing department are each reported with the
row and block confirm; (8) own-file headings in Vietnamese and Indonesian are matched; an unknown
column is "Not used"; (9) the seat limit refusal names the limit; (10) Undo removes an untouched
upload's records and refuses once a created person has a contract; (11) templates open in Excel
without a repair prompt (openpyxl round trip in a test), carry the hidden key row, and contain no
"Odoo"; (12) every new route is in the fence allowlist and refuses the wrong method or a stale
token the same way existing routes do; (13) file names and cells that look like a password or
key are refused the way `credentials.py` refuses them elsewhere.

## Task 3 — Answers filled from the files (hard)

3.1 Field `fill_upload_id` on `pb.cs.answer` (the upload a value came from).
3.2 After a people file is confirmed (2.5) create these answers, only where the plan has no
answer yet, as **answered and checked** (the client confirmed them on the confirm screen; they
are already in the system): departments (PE-01), jobs and levels (PE-03, through the pack's
`clean`), cost centres per team (PE-04, through the pack), who reports to whom (PE-05), the
employee list (PE-06: attach the uploaded file), clock numbers (OP-15). In the administrator's
review these show "Created by the start pack" in place of to-do / manual (FACTS 4.2).
3.3 After reading, create these as **filled but not checked** — the existing mark of FACTS
3.4–3.5 (`sheet_revision == revision`, `sheet_filename` = the upload's name): default workplace
(PE-02: the most common workplace), contract types (PE-17), who is in which late-rule group
(WF-08, through the pack), holidays and closure days (WF-05, through the pack), shifts (WF-01).
3.4 Client page, for an answer with `fill_upload_id`: a line under the heading "From your People
file · not checked yet" (or "… Calendar file …"), a primary button **"Looks right"** (plain
question: a client save of the same value, which clears the mark; pack: `pack_confirm`), the
normal controls to change it, and **"Start empty instead"** (empties the answer; the upload
stays). After the check the line reads "From your People file · checked". Left-list status for a
filled, unchecked question: "Filled, please check".
3.5 Re-upload: refill an answer only while it is still unchecked and unchanged since it was
filled (same `current_value_key`). Never touch a checked or edited answer (SS-R7).
3.6 The display band "From your files" (Task 1, 1.3) narrows to the questions this stage can
fill (3.2 and 3.3); keep that list in one place.
3.7 Start pack page: the right column's "filled from your files: x of y" uses these answers.

**Checks for Task 3:** filled values pass the same cleaning as typed ones (an invalid row becomes
a problem on the upload, never a broken answer); "Looks right" clears the administrator's "the
client has not checked this"; "Start empty instead" leaves no mark; an edited answer survives a
re-upload; the cost centre question's Team list offers only the company's departments; nothing in
3.3 can be applied by the administrator before the client checks it (existing rule, unchanged).

## Out of scope for S1 (do not build)

Usual choices, question sets, the plan rename, the "who applies" control, any reading of pay
files, any AI call, working weeks and who follows them, approval holders from the people file,
leave balances, anything on a live site, the Excel question workbook.

## Report

Write `docs/handovers/clientsetup/SELFSERVE_S1_REPORT.md` (append a section per task): at most
300 words plus lists — what was built, files changed, what you ran and the result (say plainly
what you could not run), deviations and why, UNVERIFIED facts you resolved, new traps for the
ledger (prefix `SS`), anything open.
