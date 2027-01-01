# Self-service set-up, stage 2

## Task 1

Undo now withdraws untouched, unchecked answers when a pending People file has problems after it is read again. It keeps personal edits. If removing public holiday timesheet lines fails, the message explains why nothing changed.

Undo checks each earlier answer separately. A failed copy of the People file cannot cancel other answers. The result lists skipped questions by name in the reader’s language. If a department has moved or disappeared, late rules use names from the earlier file. Extra columns no longer dilute the match between template headings and their hidden keys.

**Tests written**

- Pending file loses its manager and its unchecked department answer is withdrawn.
- Holiday removal fails and all changes roll back.
- A 19.0.19.2.0 log built independently of the current writer restores an old department and removes a new one.
- Changed contract, unreadable attachment, moved department and 14 extra headings.

**Checks**

Python syntax and translation parsing passed. The seven new tests and existing Start pack tests need a database. The column matching and Undo screens still need a browser check. No change to the log format or the rule protecting personal edits.

**Files under `pb_client_setup/`**

- `models/start_changes.py`, `models/start_files.py`, `models/start_fill.py`, `models/start_pack.py`
- `tests/test_start_fill.py`, `tests/test_start_pack.py`
- `i18n/id_ID.po`, `i18n/vi_VN.po`

## Task 2

On **Plan → Question set**, a system administrator can apply Essential, Professional or Enterprise before the site goes live. The page marks the matching plan and shows topic and visible question counts. It asks before hiding answered questions and checks the count again when applying. I verified in code that **Show question** already removes only the exclusion. It leaves the stored answer intact.

Manual changes show **Custom mix**. **Save this mix as a set**, **Rename** and **Delete** manage shared sets. Deleting a set keeps every plan’s choices. Viewers and set-up managers can see the sets. Only system administrators can change them through Plan.

Starter becomes Essential and Growth becomes Professional. The upgrade changes only the two original plans with exact old English names. It updates matching Vietnamese and Indonesian values only. Codes, prices, limits, custom names and past invoices stay unchanged. The upgrade contacts no other database. **Plans → Edit → Save the plan** sends the new name to serving sites on the next normal save. Selecting a plan on a site’s **Plan** tab also sends it.

**Tests and open checks**

- Added tests for selection, counts, confirmation, saved answers, names, permissions, live sites, shared sets, migration and screen updates.
- All six Python check scripts passed. Built-in sets have 5, 8 and 9 optional topics. Syntax passed for 17 Python files. Four XML and four translation files parsed. Checked translated text references and placeholders.
- No database or browser here. Module, migration, billing, browser unit, walkthrough, layout and contrast tests remain unrun, including `check_question_help.js` and widths 390, 780 and 1280 px. `check_answer_queue.cjs` could not start without `jsdom`.
- No commit, push or deployment. Tasks 3 and 4 untouched.

**Files**

- `pb_client_setup/` (19.0.20.0.0) — `__manifest__.py`, `data/question_sets.xml`, `models/__init__.py`, `models/answers.py`, `models/plan.py`, `models/question_sets.py`, `security/ir.model.access.csv`, `static/src/plan.js`, `static/src/plan.xml`, `static/src/setup.scss`, `static/tests/review.test.js`, `tests/test_plan.py`, `i18n/id_ID.po`, `i18n/vi_VN.po`
- `pb_tenants/` (19.0.2.5.7) — `__manifest__.py`, `data/pb_plan.xml`, `i18n/id_ID.po`, `i18n/vi_VN.po`, `migrations/19.0.2.5.7/post-migrate.py`, `static/src/xml/tenants.xml`, `tests/test_billing.py`, `tests/test_billing_rules.py`
- `docs/handovers/clientsetup/` — `check_question_sets.py`, `SELFSERVE_S2_REPORT.md`

## Task 3

Version 19.0.20.0.1 adds **Usual choice ready** between files and personal answers. Clients and analysts can keep one choice, preview a topic before keeping all, or open the editor. A suggested answer still counts as unanswered. The page updates the list, buttons, answers and counts without navigating away.

Keeping rechecks the displayed choice, access and revision. A changed setting, draft or failed save cannot overwrite an answer or cancel the other saves. The result gives the count and names missed questions. A failed suggestion falls back to **Your answers**. Editing a kept answer clears its note. Review uses the existing match result.

[The full table](SELFSERVE_S2_USUAL_TABLE.md) covers all 149 original questions. I chose 84 company readings, 10 declared choices and 26 written answers. I moved 29 to **Your answers** because they need a file, local rule or company decision.

The shared approval table still counts once. Each kept route records its wording and published version. Missing routes can propose the manager where allowed. Publication checks still apply. Leave rules that the editor cannot represent get no suggestion. Check the marked settings and all 58 approval paths on a fresh database.

**Checks and tests**

- All seven Python checks passed, including validation of all ten declared choices without private reads. Syntax passed for 20 Python files. Four XML files and two translation catalogues parsed.
- Added database and page tests for both pack sources, administrator saves, snapshots, private settings, failed reads, partial saves, editing, eligibility, counts, translations, all four written shapes and approvals. No database here to run them.
- Added two screen update tests. `check_answer_queue.cjs` could not start without `jsdom`. No browser for `check_question_help.js`, interaction, layout or contrast checks at 390, 780 and 1280 px.
- No commit, push or deployment. Task 4 untouched.

**Files**

- `docs/handovers/clientsetup/` — `SELFSERVE_S2_REPORT.md`, `SELFSERVE_S2_USUAL_TABLE.md`, `check_answer_queue.cjs`, `check_usual_choices.py`, `selfserve_question_bands.json`
- `pb_client_setup/` — `__manifest__.py`, `controllers/answers.py`, `data/more_questions.xml`, `data/questions.xml`, `i18n/id_ID.po`, `i18n/vi_VN.po`, `views/answers.xml`
- `pb_client_setup/models/` — `__init__.py`, `answers.py`, `approval_page.py`, `approval_route.py`, `claim_packs.py`, `leave_packs.py`, `packs.py`, `pay_packs.py`, `pay_rows.py`, `review.py`, `setup_packs.py`, `time_packs.py`, `usual.py`
- `pb_client_setup/static/src/` — `answers_page.js`, `review.xml`, `setup.scss`
- `pb_client_setup/tests/` — `__init__.py`, `test_approval_route.py`, `test_guided_client.py`, `test_usual.py`

## Send-back 1

Undo now restores hidden answers by question key. Re-reading updates hidden answers from that pending file only. If the file has problems, an unchecked answer with an edit or note keeps the edit and gets a warning. The old-log test uses the released mark calculation, an employee, linked records, files and existing notes.

Only custom sets have a unique name key. The screen still checks all names. Set matching ignores omissions outside the visible selection. Buttons use the side panel count. Failed saves and renames keep the name, show the error beside it and restore focus. Both actions identify the set to screen readers.

**The two set failures** look like a test assumption. The only early return before storing the set is the prompt when checked answers would be hidden. No later action in those tests clears the reference. Both tests now follow that prompt when the preview requires it, then check the stored value after clearing the cache and read the plan again. I could not verify the original database state or reproduce the failures here.

**Checks**

- All seven Python checks passed. Parsed 112 Python files, 15 XML files and both language files.
- Added tests for F1–F7, whole-topic hiding and restoration, an archived selection and a viewer without a plan.
- No database or browser for the Plan, Start pack, screen, translation or layout tests. The queue check needs jsdom. Please rerun the three reported failures on the original test copy.
- Left the unrelated tenant failures alone. No commit, push or deployment.

**Files**

- This report and `pb_client_setup/__manifest__.py`
- `models/` — plan.py, question_sets.py, start_fill.py, start_pack.py
- `static/` — src/plan.js, src/plan.xml, tests/review.test.js
- `tests/` — test_plan.py, test_start_fill.py, test_start_pack.py
- `i18n/` — vi_VN.po, id_ID.po

## Task 4

Plan now lets an administrator choose who applies answers before launch. The default is “Our team checks everything”. Changes use the existing private settings history (`pb.settings.source`). It records the administrator, time, company and both choices. Direct writes follow the same rule.

**Permission decisions**

- The [full table](SELFSERVE_S2_SENSITIVITY_TABLE.md) covers 71 packs and 130 questions. Eight packs are everyday, five concern pay, one concerns approvals and one controls access. The other 56 stay with the team. This includes route publication, staff-only services and clock connection security.
- Missing declarations, personal rights and shared changes across active companies fail closed. Existing review and save checks run under the contact's own user ID with elevated access limited to this company's operation. No extra group, public argument or context flag grants permission.
- The new protected POST checks identity, scope, site and plan, permission, confirmation, revision, blocks and exact ticks. A private Python object passes through the private apply methods. A failed change rolls back the setting, decision and history together.

The contact sees the change, ticks, result and later edits in place. Configure identifies and filters client changes. Administrator Undo shows the existing reversal note on the answer. There is no client batch action or Undo.

**Checks**

- All eight Python checks passed, including the permission matrix and translation checks. Parsed 114 Python files, 15 XML files and both catalogues.
- Database tests cover the ordered refusals, forged requests, direct writes, audit, repeat changes, administrator access, Undo and rollback.
- No database or browser for the model, HTTP, screen, layout, contrast or language checks. The queue test requires jsdom.
- No commit, push or deployment.

**Files**

- `docs/handovers/clientsetup/` — SELFSERVE_S2_REPORT.md, SELFSERVE_S2_SENSITIVITY_TABLE.md, check_pack_sensitivity.py, check_answer_queue.cjs
- `pb_client_setup/` — `__manifest__.py`, controllers/answers.py, views/answers.xml, i18n/id_ID.po, i18n/vi_VN.po
- `models/` — `__init__.py`, access.py, client_apply.py, plan.py, review.py, packs.py, approval_people.py, approval_route.py, claim_packs.py, company_packs.py, hiring_packs.py, leave_packs.py, overtime_rules.py, pay_packs.py, pay_rows.py, people_packs.py, roster_packs.py, roster_people.py, setup_packs.py, time_packs.py
- `static/` — src/answers_page.js, src/plan.js, src/plan.xml, src/review.js, src/review.xml, src/setup.scss, tests/review.test.js
- `tests/` — `__init__.py`, test_client_apply.py, test_guided_client.py

## Send-back 2

Kept paths stay out of the requirements page and Word file. The review uses the reader’s language while the path matches. After a change it keeps the original wording and offers Send back. The client can keep the new version. Sending the table now records the same choice and author as keeping one path.

Leave suggestions omit locked cells and empty rows. Four restricted settings use declared defaults. Seven questions moved to Your answers. Permission choices require a separate press. Notes keep the mark, file fills clear it and a repeat press on the same revision succeeds.

The page skips closed answers and reuses route and leave data. The query test logs the extra queries for all paths and ten leave types and fails above 150. The count is unmeasured here. The earlier run measured about 4,100 queries and 6.5 seconds per page. It stopped after 280 tests, with a timeout in test_company_client_browser_layout. Rerun that test and the remaining suite.

- Version 19.0.20.0.4. All eight Python checks passed, including 149 decisions in three languages. Python, XML and translation files parsed.
- Database, HTTP and browser tests remain unrun. The queue check needs jsdom, which is missing.

Tests cover closed and broken suggestions, portal keeps, permissions, wrong plans, stale revisions, retries, file fills, notes, mixed leave types, table confirmation, missing paths, bulk keeps, changed paths, review language and document rows. One savepoint protects the whole optional read from database errors. Individual cards do not open their own transactions.

Files changed

- `docs/handovers/clientsetup/` — `SELFSERVE_S2_REPORT.md`, `SELFSERVE_S2_USUAL_TABLE.md`, `check_usual_choices.py`, `selfserve_question_bands.json`
- `pb_client_setup/` — `__manifest__.py`
- `pb_client_setup/controllers/` — `answers.py`
- `pb_client_setup/data/` — `more_questions.xml`, `questions.xml`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `answers.py`, `approval_page.py`, `approval_route.py`, `leave_packs.py`, `packs.py`, `pay_packs.py`, `review.py`, `time_packs.py`, `usual.py`
- `pb_client_setup/static/src/` — `answers_page.js`, `review.xml`
- `pb_client_setup/tests/` — `test_approval_route.py`, `test_guided_client.py`, `test_leave_packs.py`, `test_usual.py`
- `pb_client_setup/views/` — `answers.xml`

## Send-back 3

This replaces the earlier Task 4 design. Only the Plan action can enable client applying. The plan records the administrator and date. Choosing the mode again transfers permission. Team mode clears it. If the administrator loses access, applying pauses.

The contact still passes the eight ordered checks. The preview and settings save use the named administrator’s normal rights, one company and the contact’s language. The existing review handles restricted decision records. The private argument only identifies who pressed Apply. A refusal rolls back the entire change. The decision and private history name both people. The product service records the administrator as writer. See SS-L14.

The [table](SELFSERVE_S2_SENSITIVITY_TABLE.md) covers 31 everyday, 19 pay, 9 access, 5 approval and 7 team packs. I treated switches that can remove checks on pay, bank accounts, interviews, sheet imports and clock connections as safeguards. Shared settings stay with the team on sites with multiple active companies. Joining papers includes shared invitations.

- Version 19.0.20.0.5. All eight Python checks passed. The offline matrix covers 130 questions in three modes with and without other companies. Python, XML and translations parsed.
- Added tests for takeover, loss of rights, direct writes, forged requests, the eight checks, individual approval panels, attribution, rollback, editing and Undo. Database, HTTP and browser tests remain unrun. The queue check needs jsdom.

Files changed

- `docs/handovers/clientsetup/` — `SELFSERVE_S2_REPORT.md`, `CLIENTSETUP_LEDGER.md`, `SELFSERVE_S2_SENSITIVITY_TABLE.md`, `check_pack_sensitivity.py`
- `pb_client_setup/` — `__manifest__.py`
- `pb_client_setup/controllers/` — `answers.py`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `approval_people.py`, `approval_route.py`, `claim_packs.py`, `client_apply.py`, `company_packs.py`, `hiring_packs.py`, `packs.py`, `pay_rows.py`, `people_packs.py`, `plan.py`, `review.py`, `roster_packs.py`, `roster_people.py`, `setup_packs.py`, `time_packs.py`
- `pb_client_setup/static/src/` — `answers_page.js`, `plan.xml`
- `pb_client_setup/tests/` — `test_client_apply.py`, `test_guided_client.py`
- `pb_client_setup/views/` — `answers.xml`

## Send-back 4

Version 19.0.20.0.6 ties permission to the main contact the administrator approved. Changing that contact or who answers switches applying off and tells the administrator why. Existing grants without a recorded contact require a fresh choice.

Working weeks and late groups show only the proposed client summary. Private settings stay with the team. Visibility changes outside the plan’s company, country changes and removing checks on money or pay are refused. Only the main contact sees progress for client changes.

Apply checks the signed comparison, including warning text and setting version, under the plan lock. A stale page receives a fresh card. Staff changes need client confirmation. Matching settings receive no client credit. Database conflicts can retry. The administrator’s review again records a safe error after a failed individual save.

- The [table](SELFSERVE_S2_SENSITIVITY_TABLE.md) lists 27 everyday, 22 pay, 10 access, 5 approvals and 7 team packs. With privacy rules, 25 stay with the team even on a single-company site.
- Added tests for permission changes, private summaries and status, company boundaries, stale cards, changed warnings, staff edits, matching settings, retry, rollback, review errors and real settings across the pack families. Refusals check for unchanged data and history.
- All hiring packs inherit the privacy rule. The hiring test checks refusal even with a talent lead’s permission, then checks an administrator’s save stays private. A successful client save would violate S2.
- All eight Python checks passed, including 130 visible questions in three modes. Python, XML and both translation files parsed. The whitespace check passed.
- Database, HTTP and browser tests remain unrun. The queue check could not start because jsdom is missing.

Files changed

- `docs/handovers/clientsetup/` — `SELFSERVE_S2_REPORT.md`, `SELFSERVE_S2_SENSITIVITY_TABLE.md`, `check_pack_sensitivity.py`
- `pb_client_setup/` — `__manifest__.py`
- `pb_client_setup/controllers/` — `answers.py`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `answers.py`, `client_apply.py`, `packs.py`, `people_packs.py`, `plan.py`, `review.py`, `roster_packs.py`, `setup_packs.py`
- `pb_client_setup/static/src/` — `answers_page.js`
- `pb_client_setup/tests/` — `common.py`, `test_approval_route.py`, `test_claim_packs.py`, `test_client_apply.py`, `test_company_packs.py`, `test_guided_client.py`, `test_pay_packs.py`, `test_review.py`, `test_roster_packs.py`, `test_setup_packs.py`, `test_time_packs.py`
- `pb_client_setup/views/` — `answers.xml`

## Send-back 5

Version 19.0.20.0.7 loads approval workflows and versions together. Leave previews share column definitions, options and the list already filtered by country. Keep all reuses those reads within the locked request. One savepoint protects the whole preview batch. If a query fails, the batch rolls back, clears the temporary cache and resumes after the failed question in a new savepoint.

Returned approval questions now reach the contact in analyst mode. Confirming Keep records the current wording and version without publishing anything. Kept sentences stay in Answers, the review and the document. Undo preserves notes and flags missing departments even when the pending file still reads correctly. The pay-run approval choice requires a separate decision.

All five reported failures were test issues, based on the current code.

1. `test_confirmed_edit_invalidates_the_previous_page` expected the wrong refusal. The edit matched the site, so the readiness check runs first. The test verifies the match and unchanged records.
2. `test_usual_only_includes_editable_cells` chose an invalid analyst. It now uses a staff member in the company.
3. `test_usual_page_query_budget` had the same fixture error and measured only a helper. It moved to `TestGuidedClient` and compares two full GET requests with the record cache cleared, ten leave kinds and all available paths.
4. `test_private_declaration_for_contact_then_admin_apply` used the plan editor’s permissions. It now uses the contact’s scoped page service.
5. `test_retry_note_stale_and_file_fill` omitted the upload state. The fixture now supplies `read`.

- Added regression tests for V1–V5, including a company profile test independent of the optional Workforce menu. Translation checks enforce “lựa chọn thường dùng” and “pilihan umum”.
- All eight Python checks, Python syntax, XML, translations and whitespace passed.
- Database, HTTP and browser tests remain unrun. The 150-query limit is unverified. The queue check needs jsdom.

Files changed

- `docs/handovers/clientsetup/` — `SELFSERVE_S2_REPORT.md`, `SELFSERVE_S2_USUAL_TABLE.md`, `check_usual_choices.py`
- `pb_client_setup/` — `__manifest__.py`
- `pb_client_setup/controllers/` — `answers.py`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `answers.py`, `approval_page.py`, `approval_route.py`, `leave_packs.py`, `review.py`, `start_fill.py`, `usual.py`
- `pb_client_setup/tests/` — `test_approval_route.py`, `test_client_apply.py`, `test_guided_client.py`, `test_leave_packs.py`, `test_start_fill.py`, `test_usual.py`
- `pb_client_setup/views/` — `answers.xml`

## Send-back 6

Version 19.0.20.0.8 adds three safeguards inside `pb_client_setup`. No access desk files changed.

1. The desk’s shared check reserves client sign-in changes, password resets, invitations and replacement sign-in slips for administrators.
2. During set-up, an account or partner email change by another internal user without administrator rights switches applying back to the team. The Plan names who changed the sign-in. The existing settings history records the switch. Password changes by the contact, an administrator or a public reset link keep the permission.
3. The permission records the user, login, partner and normalised email. The card and Apply check them again. A mismatch stops the change. A refused press saves a pause so restoring the address cannot restore permission. Older grants without these details need an administrator to choose again.

Administrators see the main contact’s name and email before and after choosing. Enabling requires an active client sign-in with a valid email. An uninvited contact must be invited first.

Packs must explicitly allow a reason before a client sees it. Removing all checks on any approval route stays with the team. Constraint failures roll back and return the plain team message. Concurrency errors still retry.

- Added tests for all seven scenarios, the administrator notice, protected fields, separate safeguards, rollback and the HTTP 409 reply. The bank change and past pay cases include retired questions to exercise the rule directly.
- All eight Python checks, Python syntax, XML, translation parsing, notice references, placeholders and whitespace passed.
- Database, HTTP and browser tests remain unrun. The queue check could not start without `jsdom`.

Files changed

- `docs/handovers/clientsetup/` — `SELFSERVE_S2_REPORT.md`, `SELFSERVE_S2_SENSITIVITY_TABLE.md`
- `pb_client_setup/` — `__manifest__.py`, `static/src/plan.xml`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `access.py`, `client_apply.py`, `company_packs.py`, `packs.py`, `plan.py`
- `pb_client_setup/tests/` — `common.py`, `test_approval_route.py`, `test_client_apply.py`, `test_company_packs.py`, `test_guided_client.py`, `test_pay_packs.py`

## Send-back 7

Version 19.0.20.0.9 fixes the message after a confirmed edit. My Send-back 5 diagnosis was wrong. The code checked for a matching setting too soon. Apply now checks confirmation and staff edits, then the revision, then the remaining conditions. I restored the original assertion.

When a department disappears, the answer warns the reader without naming the pending file. A withdrawn file keeps its own warning. Both translations are included. Pending writes are flushed before the usual choices run so a failed read cannot roll them back.

The run did not identify the page that took 1,561 queries. Leave tables are a likely cause. They repeatedly loaded history, allocations and translations for each kind of leave. Guided pages also built an unused plain editor prompt. The sidebar and document checks repeated the question list. These reads now share work within one request. Time rules, monthly holidays, approval currencies and leave policies also share reads. Ordinary pages already checked just the open answer for an Apply card. The approval table now reads card history together.

All nine reported failures were test faults. Four approval tests now choose an active analyst in the company. Five client tests used empty refusal patterns. The helper now requires a message and still checks for unintended writes. Send-back 6 had already supplied the rollback test’s message.

- Added checks for pending files in both states, failed reads, shared lookups, calendar results, card scope and page costs with active rules and pay.
- The page tests log the median and ten highest counts by question, role and live status. They require fewer than 225 queries overall and at most 150 extra for usual choices on the comparison pages.
- Eight Python checks, Python syntax, XML, translations and whitespace passed. Database, HTTP and browser tests remain unrun. The actual peak and improvement need that run. The queue check lacks `jsdom`.

Files changed

- `docs/handovers/clientsetup/SELFSERVE_S2_REPORT.md`
- `pb_client_setup/` — `__manifest__.py`, `controllers/answers.py`, `views/answers.xml`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `answers.py`, `approval_currency.py`, `approval_page.py`, `approval_route.py`, `client_apply.py`, `collection.py`, `leave_packs.py`, `packs.py`, `pay_rows.py`, `reading.py`, `time_packs.py`, `usual.py`
- `pb_client_setup/tests/` — `test_approval_route.py`, `test_client_apply.py`, `test_guided_client.py`, `test_leave_packs.py`, `test_pay_packs.py`, `test_start_fill.py`, `test_time_packs.py`, `test_usual.py`

## Send-back 8

Version 19.0.20.0.10 requires a password and a first sign-in before an administrator can give permission. The Plan checks the contact and email shown when the choice was made. A refusal refreshes the details without repeating the choice. The trust warning ships in all three languages.

Permission now includes a private mark made from the stored password hash and the database secret. Password writes switch applying back to the team and record the reason and actor. The card and Apply independently check the mark. Only a signed-in contact who supplies the old password can keep a valid permission. Their earlier cards expire. Going live ends permission across the site.

Internal staff without administrator rights cannot mint links or change existing contact sign-ins in any mode. The set-up invitation has a private exception for new accounts. Employee lists leave protected links blank. Public resets still work.

I verified the framework methods against the local source. Both sign-up URL generation and the sign-up authentication helper use the same token generator. I found no separate generator and no unverified framework method names.

- Checked `_generate_signup_token(expiration=None)`, `signup_prepare`, `_get_signup_url_for_action`, `signup_get_auth_param`, `signup`, `change_password(old_passwd, new_passwd)`, `_change_password`, `_update_last_login`, the password storage and HMAC helpers, mail preview, portal wizard, employee email, export and live flag hooks.
- Added tests for all five link routes with non-administrator accounts, archived contacts, mixed lists, sign-in writes, password changes, stale choices and cards, private fields, history and going live. The own-password test uses a simulated request session and the real password check.
- All eight Python checks passed. Parsed 114 Python files, 15 XML files and both translations. Checked new references, placeholders and whitespace.
- Database, HTTP and browser tests remain unrun. The queue check needs `jsdom`. No other module changed.

Files changed

- `docs/handovers/clientsetup/SELFSERVE_S2_REPORT.md`
- `pb_client_setup/__manifest__.py`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `access.py`, `client_apply.py`, `plan.py`
- `pb_client_setup/static/` — `src/plan.js`, `src/plan.xml`, `tests/review.test.js`
- `pb_client_setup/tests/` — `common.py`, `test_client_apply.py`, `test_company_packs.py`, `test_guided_client.py`, `test_pay_packs.py`, `test_roster_packs.py`

## Send-back 9

Version `19.0.20.0.11` ships with client applying off. Only the exact site value `pb_client_setup.client_apply=1` enables it. When off, the Plan section and client card disappear, Apply refuses, and the shared account hooks pass through. No setting was changed on any site.

When enabled, the administrator checks the address and sends a one-use link. The plan stores only its hash. The link expires after 72 hours or five failed submissions. Resending replaces it. Only the issuing response includes the link. Mail goes directly to the outgoing service after commit, without a stored message. Mail servers that record full conversations are skipped.

### Who can end up pressing Apply, and what stops them

| Who | What happens |
|---|---|
| Confirmed main contact | Must enter the password on every press. Existing company, answer and administrator checks still apply. |
| Staff who prepared a password earlier | Confirmation replaces it before permission starts. |
| Someone who resets it later | The password mark changes and permission ends. A verified personal change or a routine rehash preserves it. |
| Someone with a stolen session, single sign-on or an API key | Still needs the password. Five errors in 15 minutes end permission. |
| Other contacts | Cannot use the main contact’s permission. |

Anyone controlling the trusted mailbox or the administrator’s copy could confirm first. The application hides the link in its request logs, but external web servers must also hide confirmation paths.

- Added tests for both switch states, ordinary writes and query cost, confirmation, mail, sign-in, password changes, the three account routes, scheduled jobs, going live and Plan controls.
- Checked the local framework source. All eight Python checks passed. Parsed 115 Python files, 15 XML files and both translations.
- Database, HTTP, mail delivery, query counts and browser tests remain unverified. The queue check lacks `jsdom`. Its old Apply fixture also lacks the password field.

Files changed

- `docs/handovers/clientsetup/SELFSERVE_S2_REPORT.md`
- `pb_client_setup/__manifest__.py`
- `pb_client_setup/controllers/` — `__init__.py`, `answers.py`, `confirmation.py`, `welcome.py`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `access.py`, `client_apply.py`, `plan.py`
- `pb_client_setup/static/` — `src/answers_page.js`, `src/plan.js`, `src/plan.xml`, `tests/review.test.js`
- `pb_client_setup/tests/` — `common.py`, `test_client_apply.py`, `test_company_packs.py`, `test_guided_client.py`, `test_pay_packs.py`, `test_roster_packs.py`
- `pb_client_setup/views/` — `answers.xml`, `welcome.xml`

## Send-back 10

Version `19.0.20.0.12`. The eight screen fixes are in the working tree. Client applying is unchanged. The decorator on `res.users.reset_password` remains removed.

- **Choose something else** opens the editor without saving an answer. The list and **Keep all** still include the offer. After a different draft is saved, **Use the usual choice instead** checks the latest offer and answer revision before keeping it. This also works in the approvals table.
- The empty result takes no space. Editing clears the old keep message. A kept answer says whether the site already matches or the team will check it. Private choices always use the review message.
- The plan separates the set name from the warning. Both ways of applying a set show its name and question and topic counts.
- **Keep all** explains how many choices still need an individual decision. Both question lists mark them. Field and value pairs now read as sentences in English, Vietnamese and Indonesian. The questions are unchanged.

Checks and tests

- All eight Python handover checks passed. Checked Python and JavaScript syntax, parsed the XML and both language files, and verified 117 texts and their translation references in each language.
- Added server and page tests for opening, reloading, restoring drafts, kept messages, individual choices, translated leave rules and the hidden result. Added component tests for set notices, list updates and clearing stale messages.
- Database, HTTP, component and browser tests remain unrun here. The queue check could not start because `jsdom` is missing. No commit, push or deployment.

Files changed

- `docs/handovers/clientsetup/SELFSERVE_S2_REPORT.md`
- `pb_client_setup/__manifest__.py`, `controllers/answers.py`, `views/answers.xml`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `answers.py`, `approval_page.py`, `usual.py`
- `pb_client_setup/static/src/` — `answers_page.js`, `plan.js`, `plan.xml`, `setup.scss`
- `pb_client_setup/static/tests/review.test.js`
- `pb_client_setup/tests/` — `test_approval_route.py`, `test_guided_client.py`, `test_usual.py`

## Send-back 11

Keep the switch OFF until the sixth review clears it. The manifest is unchanged.

- **B1** Mail and **Copy link** use only `web.base.url`. The panel shows the host. Tests cover a different website domain and an invalid system address.
- **B2** Apply validates the form before checking the password. Failed page updates cannot undo the count. **Change my password** checks the old password first. Both pages share the limits of five errors in 15 minutes or ten in 24 hours. Tests cover malformed requests, failed refresh, mixed attempts and expiry.
- Refused support links keep their history. Only protected accounts use the login savepoint.
- Administrators see any email mismatch and the last change to the address or sign-in within 30 days. Tracking starts when enabled and skips live sites.
- Switching OFF cancels links and grants immediately and records team mode. To preserve existing OFF tests, the old selection remains readable inside that transaction. It resets to team after commit or on earlier reactivation. Tests cover removal, renaming, disabling and delayed cleanup.
- **Operators** Mask `/client-setup/confirm/*` in proxy and server logs. Restrict and rotate existing logs. The first GET contains the secret. Later submissions use a fixed URL. Disable request body logging.
- Employee link dependencies stay fixed because the framework registers them at startup. Removing them could share cached links across viewers or accounts. OFF still calls the original method.

Five failures, assessed from source

- Forced password page — code. Restricted contacts now use a standalone form with the existing validation.
- Approval cards — test. Enable the switch.
- Contact swap — test. Flush the old unique link before reassignment.
- Password rehash — test. Patch the checker actually used by sign-in.
- Group restoration — code. Block protected membership edits early and clear cached rights after refusal. Check both sides of membership and account type.

Checks

- Passed Python compilation, XML and both translation files, JavaScript syntax, eight Python handover checks and isolated checks of form validation and both time limits.
- No database or browser. The 919-test run, including all five failures and OFF tests, new database and HTTP cases, component tests and browser checks remain unverified. The queue check needs `jsdom`, which is absent.
- No commit, push or deployment.

Files changed

- `docs/handovers/clientsetup/SELFSERVE_S2_REPORT.md`
- `pb_client_setup/controllers/` — `answers.py`, `confirmation.py`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `access.py`, `client_apply.py`, `plan.py`
- `pb_client_setup/static/src/plan.xml`, `pb_client_setup/static/tests/review.test.js`
- `pb_client_setup/tests/` — `test_client_apply.py`, `test_guided_client.py`
- `pb_client_setup/views/welcome.xml`

## Send-back 12

Keep the switch OFF pending review. The manifest and Stage 3 files are unchanged.

1. `_client_apply_site_ok()` checks the switch, live status, staff logins across all companies and the fixed site address. Grants, confirmation and Apply use it. Apply checks before asking the password service. User, group and site changes lock plans in order and cancel permissions and links. The plan shows a dated reason, a count and a filtered link to Users.
2. Five wrong sign-in passwords in 15 minutes block that account for 15 minutes. A separate database cursor saves failures before refusal. Success leaves the count alone. A new confirmed grant starts fresh. Sign-in failures never cancel permission or use the Apply count.
3. Passkeys without a login name go to the sign-in provider. The protected-account checks remain.
4. **Keep this address** checks the displayed address, fixes it and records the administrator and date. The link search found six destinations. All use `_site_url()`, even when OFF.
   - `plan.py` builds contact invitations from the relative sign-up path, analyst invitations and confirmation links.
   - `answers.py` links to a passed question, `document.py` to a document or question and `ongoing.py` to reminders.
   - No direct record base URL or request host remains. The general sign-up guard in `access.py` still delegates to the framework.
5. The 30-day warning checks email and login tracking plus recorded changes. Missing evidence prompts a warning.

Both reported failures were code faults.

- Agency invitations still linked and mailed existing users. A registry hook for optional Hiring checks before either action. OFF delegates immediately.
- New contact creation can finish its own group changes. The exception ends when creation returns.

Checks and tests

- Added tests for the site conditions, cancellation, OFF cost, address control, links, tracking, sign-in limits, both sign-in routes, passkeys and invitations. Existing OFF and master-switch tests are unchanged. Fixtures archive non-administrator staff inside the test transaction.
- Passed eight Python handover checks, Python and JavaScript syntax, XML, both translation files, and isolated checks of all 16 site combinations and simulated sign-in timing.
- No database or browser. The 398-test suite, new database and HTTP tests, real cursor commits, query counts, mail, component tests and browser checks remain unverified. The queue check needs the missing `jsdom` package.
- No commit, push or deployment.

Files changed

- `docs/handovers/clientsetup/SELFSERVE_S2_REPORT.md`
- `pb_client_setup/i18n/` — `id_ID.po`, `vi_VN.po`
- `pb_client_setup/models/` — `access.py`, `answers.py`, `client_apply.py`, `document.py`, `ongoing.py`, `plan.py`
- `pb_client_setup/static/src/` — `plan.js`, `plan.xml`
- `pb_client_setup/static/tests/review.test.js`
- `pb_client_setup/tests/` — `common.py`, `test_client_apply.py`, `test_guided_client.py`

## Send-back 13

Keep the switch OFF pending database tests and review.

1. Group creation, deletion and changes to either side of group inheritance now recheck the site. Removing the last reason for refusal cannot restore a cancelled link or permission. An administrator must grant it again.
2. The final registry hook checks outstanding links and permissions after upgrades. OFF stops at the switch read.
3. Blocked sign-ins take no plan lock. A second check after locking catches a block that started while waiting.
4. The count includes active non-administrator portal editors. It uses write rights on all four listed models, inherited groups and the three fallback groups. Membership and access rule changes trigger checks. **See staff logins** includes portal editors.

### Four reported results

- **a — Code.** Group changes clear the shared parameter cache. The switch now remembers OFF within the transaction and refreshes on parameter edits. The original cost assertion is unchanged. Without a database trace I cannot confirm that cache misses account for all three extra queries.
- **b — Test.** Enabling tracking does not guarantee a record. Separate tests cover missing and recorded changes.
- **c — Test.** The archived manager was the default analyst. The test now names an active analyst in the company.
- **d — Test helper.** Pack tests keep their staff active. Only existing test staff are excluded from the site check during that test. The company test is unchanged.

### Standard new site

The customer administrator keeps an internal login without full administrator rights. There is no exemption. With the switch ON, a full administrator sees this under **Who turns answers into settings?**

> Only administrators can have staff logins while the client applies answers. There is 1 other staff login. Check the list or let the team apply answers.

Both client choices are disabled. OFF hides the panel.

### Checks

- Passed all eight Python handover checks, 115 Python compilations, 15 XML parses, both translation files, JavaScript syntax and isolated checks of the switch, registry decision, sign-in order and Users action.
- Added 13 database tests. Did not run the 946 existing tests or the new tests, including SQL counts, upgrades, rollback, concurrent sign-ins, mail and HTTP. No database or browser was available. Component and browser checks remain open. The queue check also needs jsdom.
- No manifest or Stage 3 changes. No commit, push or deployment.

## Checker's note after send-back 13 (2 January 2027, Claude)

- Database run of snapshot `bc7d36d9c` (send-backs 11–13): 959 tests in three groups, 958 pass.
  The one failure, `test_user_creation_cost_with_switch_off_matches_parent` (155 against 152),
  was traced with a query log: the three extra reads are `biz_debrand.brand_name`,
  `biz_debrand.brand_website` and `biz_debrand.product_name`, re-read because creating a user
  clears the framework's stable cache; none is a read of `pb_client_setup.client_apply`. The
  test now counts only reads of our own switch (must be none once known for the transaction)
  and allows the run-order noise. Changed by the checker, re-run: passes.
- State: **parked on `parked/selfserve-s2b`, not on 19.1, not released.** Seventh security pass
  (on send-backs 11 + 12): OFF SAFE, ON NOT SOUND narrowly; send-back 13 answers its findings
  and has NOT been security-reviewed. Before the switch is set anywhere: an eighth pass on this
  branch, then the owner's yes.
- Open product question for the owner (blocks any use of the feature as built): on a standard
  new site the customer's own administrator is an internal login without full administrator
  rights, so the precondition "only administrators have a staff login" refuses every grant.
  The alternative is that "the client applies" means the client's own administrator confirms on
  the plan screen with the Client Set-up Manager role.
- The site-address helper for e-mailed links (send-back 12, section 4) changes behaviour with
  the switch OFF on sites that have a website domain set; check `web.base.url`, its freeze flag
  and the website domain on every database before this branch is ever merged (freeze was not
  set on payobook_template and p0clone on 2 January 2027).
