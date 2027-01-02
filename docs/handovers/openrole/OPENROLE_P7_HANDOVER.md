# OPENROLE P7 — Lessons, helper text, loose ends, close-out

Read first, fully: `OPENROLE_PROGRAM.md`, `OPENROLE_LEDGER.md` (R1–R16 binding,
every OR row), §1–2 and the "open questions" section of ALL earlier reports
(P1–P6b) — P6b's report lists the lesson / helper-text places that still
describe the old screens; then `OPENROLE_FACTS.md` §14 (the "PayAI / AI" and
"Learning (`pb_learn`)" blocks — exact files and line ranges on `a52631b55`),
§15. For the lessons themselves read the Learn ledgers BEFORE touching content:
`docs/handovers/learnrefresh/LEARN_REFRESH_LEDGER.md` (newest rows first —
LR69–LR81 are the last Hiring refresh), `docs/handovers/PBLEARN_LEDGER.md`,
`docs/handovers/LEARNOS_LEDGER.md`. Their gotchas bind (e.g. a generator that
can wipe `pb_learn`'s `vi_VN.po` — check the file's entry count before and
after; where the content's source of truth is; how anchors, screens, fixtures
and stations are registered and linted).

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`; start with `git fetch && git rebase origin/19.1`).

Modules: `pb_learn` (content + replica), `pb_payroll_ai_insights` (the helper's
description of the Hiring screens), `pb_hiring` (loose ends, catalogue tidy) —
bump each one you change. Test tag for new hiring tests `openrole_p7`.

**White label (R1):** the word "Odoo" never appears in anything a user can see
or receive — this includes lesson text, quiz text, helper answers and replica
screens. Technical identifiers and comments keep it.

## 1. Scope

1. **Lessons follow the screens** (DR8, owner standing rule): every Learn
   lesson, scenario, screen description, practice replica, anchor and quiz that
   describes opening a role, raising a hiring request, the role page's tabs or
   the Details tab now describes what is live after P1–P6b.
2. **The helper's knowledge of the screens** says the same.
3. **Loose ends** inside `pb_hiring` (§4).
4. **Language pass** vi_VN + id_ID over everything OPENROLE added.
5. **Close-out document** and final baseline.

## 2. Binding non-goals

- No new product behaviour beyond §4. No label renames that wait on the owner
  ("Non-tech", "Go-to-market", scorecard names). No dark studio (OR1). No
  agencies in the studio. No change to which job boards count as ready.
- Do not restructure Learn (stations, engine, generator). Edit content and the
  affected replica screens only, in the format the ledgers describe.
- Lesson numbering / ids stay stable (progress records point at them) — rewrite
  in place; add a new lesson only where §3 says so.

## 3. Lessons and helper

### 3.1 What must be true afterwards

| Subject | Now |
|---|---|
| Opening a role (recruiter) | Hiring › "Open a role" → the guided screen: nine steps in three groups (Required: The role · Budget and sign-off · Hiring team; From the kind of role: Stages · Interviews · Advert · Application form · Where it goes; Finish: Check and open). Draft saves itself, shows on the board as "Being set up" with "Continue set-up". "Open with the usual set-up" after the three required steps. "Open and publish" when the careers page is on. Nobody is emailed before Open. |
| Sign-off | four choices on step 2 (ask the manager · I have the figures · already agreed · no sign-off needed — replacements only); only the offer waits for sign-off; "Confirm the sign-off" for the talent lead. |
| Templates | stage templates (three ready-made + the company's own; talent lead makes/changes; a recruiter shapes their own role); the interview plan travels with the template (format, length, scorecard — never people); advert templates; form templates. |
| Changing a role later | role page › "Edit the set-up" → the same screen; open roles change straight away; locks say why; "Close this role" / "Open it again" (talent lead) on the last step. |
| Role page | tabs Board · Interviews · Offers · Details · Activity; Details = Request + Advert and publishing; the offer work is on Offers. |
| Team heads | "Raise a hiring request" → the short guided request (as P6b built it — read its report for the exact steps and words). |
| Booking an interview | picking the round fills interviewers, format, length and scorecard from the role's set-up. |
| Gone | the five-field "Open a role" box; the 4-step request pop-up; the nine-step form; "Open the record". |

Use the words that are ON the screens (read `role_studio_words.js` and the
templates; do not paraphrase step names or buttons).

### 3.2 Where (start from FACTS §14 + P6b's list; grep to be complete)

- `pb_learn/static/content/learn_content.json`: intent `raisehire`; scenario
  `sc_hiring`; screens `hiringrole`, `hiring`, `hiring_request`, `hub_hiring`;
  station `hiring` lesson `L16` (+ L39 / L40 where they name tabs or Details);
  any intent listing screens `hiring,hiringrole,hiring_request`.
- `pb_learn/static/src/anchors.json`: `hi-raise`, `hi-wizard` (as P6b left
  it), `hi-ask`, `hi-askform`, practice anchors `rep-hi-open`, `rep-hi-openbtn`.
  Add anchors for the guided screen ONLY as the registry and lint allow
  (`pb_learn/tests/test_anchor_registry.py` — it reads specific template
  files; if it cannot see `role_studio.xml`, extend the lint's file list in
  the same commit rather than leaving new anchors unlinted). Put `data-coach`
  attributes on the studio's rail, the footer primary and the "Edit the
  set-up" button if lessons point at them (additive, `pb_hiring`).
- Replica engine `pb_learn/static/src/engine/fixture.js` and `screens.js`: the
  practice "Open a role" (five things) and the side-by-side Open/Ask dialogs
  become a practice of the guided screen's FIRST step plus the rail (a
  faithful, small replica — same headings, the rail's nine lines, Save and
  continue; do not rebuild all nine steps); the `hiringrole` replica's tabs
  gain "Offers" and its Details content matches. English and Vietnamese
  strings both (see how the fixture carries "Chi tiết").
- If the content has a separate source (`docs/tutorial_poc/author/data.js` or
  a generator named in the Learn ledgers), change the SOURCE and regenerate
  the way the ledger says; never hand-edit a generated file the next run would
  overwrite.
- Lesson `L16` "Open a role, and get its request agreed": rewrite its steps
  for the guided screen. Add ONE new lesson only if the station has no natural
  home for "Change a role later (Edit the set-up)" — otherwise fold it into
  the role-page lesson.
- Quizzes that ask about the old five fields / the Details tab: fix.
- `pb_payroll_ai_insights/models/payroll_ai_engine.py` (the helper's prompt
  text describing the Hiring screens, FACTS §14) and its test
  (`tests/test_action_envelope.py`, phrase "How do I raise a hiring request?"):
  update the description; keep the routing behaviour and test intent.
- `pb_payai_actions` gate phrases: read only; change nothing unless a test
  text names a retired screen.
- Coach banner text (`pb_learn` coach templates) naming retired things.

Vietnamese for every changed lesson text (Learn's own rule: EN + VI; add ID
where the content already has it).

## 4. Loose ends in `pb_hiring`

1. **The role's history.** Since P6 nothing shows the role's notes ("Closed
   because…", "The request is agreed", comments) — they lived on the old
   form's chatter. Show them on the role page's **Activity** tab: read what
   that tab lists today; if it already reads the role's messages, only make
   sure closing/reopening/sign-off notes appear; if not, add the role's
   message notes (author, date, text; newest first; read-only; the same access
   as the tab) through the existing role payload. No composer.
2. **Catalogue tidy:** remove `.po` entries OPENROLE left unused (P1's
   "Nobody", the retired dialog's and wizard's strings, the old empty-board
   sentence) — only entries whose msgid no longer exists in code or data
   (prove by grep; list them). Never `polib.save()` (R5).
3. **"Standard" stage template has no Indonesian name** (P2 dev. 11) and the
   kind labels are untranslated in id/vi where the SYSTEM label is English but
   a translation is plainly right ("Tech", "Operations", "Other") — add
   translations; leave "Non-tech" and "Go-to-market" exactly as they are in
   every language (owner decision pending).
4. **Board's interviewer search stops at 600 people** (OR16): make the schedule
   sheet's type-a-name search ask the server (the studio's `interview_people`
   seam, same gate as the sheet) instead of filtering the first 600. Small;
   test it (a company with 650 DEMO employees in the test, the 640th found).
5. Anything P6b's report lists as "left for P7".

## 5. Language pass

For vi_VN and id_ID: open every OPENROLE screen (studio in set-up, live and
request modes; role page; Hiring set-up's template cards; the advert dialog)
and list any English left that is a SCREEN word (not company data). Fix in
the catalogues with the right flags (OR5, OR15). Report the count found and
fixed per language. Seeded company data (background-check names, document
names) stays English — owner question, not this phase.

## 6. Tests

- `pb_learn`: its whole suite (anchor lint, content lints, whatever the Learn
  ledgers name) passes; add nothing that the ledgers say is generated.
- `pb_payroll_ai_insights`: its suite passes with the updated text.
- `pb_hiring` tag `openrole_p7`: (1) the Activity payload carries a close note
  and a sign-off note, access as the tab; (2) the sheet's people search finds
  the 640th employee, gate unchanged; (3) static: every removed `.po` msgid is
  absent from code; "Standard" has an id_ID name; no vendor word in any file
  OPENROLE touched across all modules; (4) all `openrole_p1`…`p6b` pass.
- Whole-suite old-vs-new on the same copy for `pb_hiring`, `pb_learn`,
  `pb_payroll_ai_insights`, `pb_guided_studio`.

## 7. Verify, release, report

Browser walk: in Learn — run L16 and every changed lesson to its quiz in
English and Vietnamese, the practice replica, a tour/coach step that points at
`hi-raise`; ask the helper "How do I open a role?" and "How do I raise a
hiring request?" on the LOCAL copy only if the local copy has the helper
configured (do not call any outside AI service with customer data; if it is
not configured locally, verify by the engine's unit test and say so); in
Hiring — Activity notes, the sheet search; the language pass screens. Console
clean.

Upgrade gotcha from the last Learn refresh: upgrading `pb_learn` cascades into
modules that depend on it — the release script handles the five databases;
**abm is never touched**.

Clone etiquette (OR14). Rebase, push `19.1`, PENDING row, release with
`tools/release.sh` (the modules you changed; tier `normal` unless a stored
field was added) taking every other ready row with no hold. Live check on
payobook.com: open the changed lesson and the practice screen as the demo
recruiter; nothing sent, opened, closed or published; nothing by hand on rize
or sudima. Sydney window: Mon–Fri 1:00 am–12:59 pm and all weekend; outside it
STOP before the release and report the rest as done. **Do not release if
anything failed.**

## 8. Close-out document

Write `docs/handovers/openrole/OPENROLE_CLOSEOUT.md`:
- what is live (per phase: date, versions, one line), on which databases;
- the screen as built: the nine steps, the three modes, every door in;
- every deviation from the mock-up and the programme that stayed;
- the complete list of open owner questions collected from P1–P7 reports,
  de-duplicated, each as one plain real-world question with what changes
  either way;
- known limits (light-only studio, agencies after opening, boards "ready"
  rule, pre-existing failing tests with their names);
- the final test baseline (per tag and whole suite);
- where to start for a future change (files, ledger rows worth reading first).

Also: `OPENROLE_P7_REPORT.md` (P1's headings), ledger gotchas + phase-log row,
`OPENROLE_PROGRAM.md` phase table updated to what was actually built (P6 split,
dates). Commit trailer: your own truthful model attribution.

Final message: report + close-out paths; "N of M" per suite/tag + baseline;
released? versions ×5 per module; deviations with reasons; the de-duplicated
owner-question list.

## 9. Addendum after the P6b report (2026-12-13) — THIS SECTION WINS over the text above

Live now: `pb_hiring` 19.0.2.38.0, `pb_learn` 19.0.20.13.45,
`pb_guided_studio` 19.0.1.9.4 (×5). Bump from there. Read
`OPENROLE_P6B_REPORT.md` fully — its §8 is your list of lesson and helper
places — and the ledger rows P6 and P6b added.

1. **Team heads' request as built (for the lessons):** four steps (The role ·
   What it will cost · Interviews · Check and send); nothing is stored until
   "Send the request" (the answers live in that browser tab); after sending,
   the team head still presses "Send it in" on the request's page to start the
   sign-off — teach exactly that, do not change it.
2. **Add to §4 (loose ends):**
   - 6. **Ctrl+Enter does nothing on payobook.com in every guided screen**
     (works on the local copy and other databases). Find what swallows the key
     on that database (compare installed modules payobook vs p0clone — read-only
     SQL on the server; look for a global keydown / hotkey registration, e.g.
     the helper drawer, the command palette or a Learn/coach overlay). Fix at
     the cause if it is ours and small; otherwise make the shell register its
     Save-and-continue key through the web client's hotkey service (as P6 did
     for Escape) so it wins fairly. Walk it on a clone that has payobook's
     module set if the local copy cannot reproduce it; if you cannot reproduce
     it anywhere but live, report what you found and do NOT ship a blind fix.
     Shell change → release `pb_guided_studio` too (about 8 minutes down — say
     so in the PENDING row).
   - 7. The remove-file button added in P6 carries a wrong label ("Use <file
     name>?") — fix the label and its catalogue entries.
   - 8. The pre-existing 3 `pb_learn` anchor-lint failures (`gr-forms`, another
     module) are NOT yours — leave them, list them in the close-out as known.
3. The `hi-wizard` registry row: P6b decided its fate — read what it did
   before touching anchors.
4. The pre-existing baseline is now "14 failed + 2 errors" on the hiring suite
   on P6b's copy; compare old-vs-new on the same copy as always and name the
   tests in the close-out.
