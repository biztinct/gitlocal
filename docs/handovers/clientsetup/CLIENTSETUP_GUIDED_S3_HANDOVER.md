# CLIENTSETUP GUIDED — stage 3: WHO APPROVES WHAT

Owner go-ahead 24 December 2026 ("yes start"). Route Fable + Codex.
Read first, in this order: `CLIENTSETUP_GUIDED_S1_HANDOVER.md`, `..._S1B_HANDOVER.md`,
`..._S2_HANDOVER.md` (the pack contract and every standing rule still bind), then
`CLIENTSETUP_GUIDED_S3_FACTS.md` (verified facts with file:line — trust it, but re-read the code
you call; its section 9 lists what was not verified), then the ledger.
Worktree `clientsetup-guided-s3`, on top of `d2277865b`. Do not commit, push or deploy. Do not
start other agents.

Standing rules, repeated: the word "Odoo" never appears in a user-visible string; very easy
English for someone new to payroll, short sentences; no customer names in labels, examples or
tests; Lucide icons, no emoji; every new or changed user-visible string gets `vi_VN.po` and
`id_ID.po` entries with matching placeholders; the server decides every permission; packs use the
signed-in administrator's own rights and the owning module's own save service (`pb.approval.matrix`
/ the engine / `pb.hiring.act`), never a direct write to a route, version, binding, responsibility
or delegation; nothing reaches a setting until the administrator presses Confirm and save to
settings; read back, roll back on mismatch; error texts shown to people contain no "_" and no
technical names (facts T11).

## 1. Owner decisions (24 Dec 2026) — these are settled, do not reopen

| # | Decision |
|---|---|
| D1 | The client answers on ONE table page listing every kind of request, not one page per question. Each line shows who approves it today; the client changes only the lines they want. |
| D2 | One approver: saved once the administrator ticks the engine's own warning. For anything that pays money the client must name a second person (two deciders at least). |
| D3 | "No approval needed" may be chosen by the client. For money the administrator must tick a clear warning before it is saved. |
| D4 | Merge the four duplicates (AP-06→AP-45, AP-21→AP-23, AP-47→AP-41, AP-49→AP-29); old answers are kept. |
| D5 | Hide from clients: AP-57 (suspend/close workspace), AP-10 (example data), AP-26 (payroll journal, until a switch exists on screen). |
| D6 | AP-35 asks about REOPENING a closed pay month only (closing is never approved). |
| D7 | Add one question for remote work requests (`remote_work`), same pack. |
| D8 (my default, told to the owner) | A limit means "more than N" and the screen says so. Requests already waiting keep the old steps; the administrator row says how many. |

## 2. Shape of the build

Storage does not change: one `pb.cs.question` per request type, one stored answer per question,
one administrator row per question. What changes is (a) every AP question gets a real pack, (b)
the client page shows all of them as one table (Task 2), (c) questions that cannot be saved are no
longer asked.

### 2.1 Pack `approval_route` (registered for `adapter_key=approval_path`; one class, set up by `question.process_key`)

AP-27 keeps `leave_approval`. Generalise from `LeaveApproval`'s company-route branch (facts §5
says exactly what is reusable); do not weaken the leave pack.

**Payload** `{mode, steps, limit}`:
- `mode`: `keep` (default; "Keep what is set now" — a real, countable answer that never writes
  anything and never makes an administrator save row; the review shows it as "No change"),
  `steps`, or `none` ("No approval needed").
- `steps`: ordered list, 1–4, each `{who, role, person}`; `who` ∈ `manager`, `manager2`, `role`,
  `person`. `role` is a responsibility KEY (never a translated name). `person` is a user id once
  resolved, or the client's typed words until the administrator resolves them.
- `limit`: optional `{fact, value, step}` = one more approver only when the type's own numeric
  fact is MORE THAN value. Offered only for types with a usable numeric fact (facts §3 table;
  verify each fact's type in code; a `float`-typed fact is refused by the engine — facts T9: fix
  `pb_training` claim fact type in this stage only if it is the one-word change the facts say, with
  a version bump and a ledger row, else do not offer a limit there).

**choices()** — read at run time, per type:
- current route in words (use the engine's own sentence builder, facts DEF:197) for "Keep what
  is set now";
- `manager` only where the type really finds a manager: start from the engine's `manager_mode`,
  then remove `orgplan` and `payreview` (no employee — every request would block) and remove
  `manager2` for `hiring_offer`; for `fnf`, `letters` (and manager2 on `contract`, `verdict`)
  offer it and add a plain note for the administrator row: "People without a sign-in cannot be
  found this way. Their request will wait." Keep this table in ONE place with the reason and the
  file:line as a comment, and a ledger row;
- responsibilities from the catalogue by key with their real labels, never `platform_owner`;
  say beside each whether somebody holds it in this company ("Nobody yet");
- the limit facts with a unit the client understands (money with the company currency, hours,
  days, people, percent) — if a fact has no clear plain-English name, do not offer it;
- `none`.

**clean()** refuses, with one plain follow-up question each: zero steps; more than 4; the same
decider twice in a row; a money type with fewer than two deciders (D2: "This pays money. Who is
the second person to check it?"); a limit on a type without that fact; `manager` where not
offered. Money types = `process.money` plus `paychange`, `payrun`, `fnf` (facts §4.7 item 4 —
record in the ledger why these three are added). A typed person name that does not match exactly
one active internal user of the company is not an error for the client: the draft is held for the
administrator with "We could not find this person. Choose them here." and an editable picker in
the review.

**blocked()/fixed** (facts §4.2, every row): type not connected or covered by another row → not
asked at all (see 2.3); unfinished draft in the approval settings → refuse with a link to the
LIST (never open the route — facts T3; if the only draft is byte-for-byte the published
definition and the owning service has its own discard, use that service, else refuse); route used
by more than one binding or owned by another screen (`managed_by`) → refuse with link; binding
paused, pinned or dated → refuse; parts of the business with their own route → save the company
route and say "N parts of the business keep their own steps."; a named responsibility nobody
holds → the answer is allowed, the save is blocked, the row points to the holders question
(pack `approval_holders`, 2.2).

**Responsibility scope** (facts T14): take the scope the same responsibility has in the type's
current published route; else the scope its seeded default uses for this type; else `company`.
Never one fixed value. Test `hr_lead` on a company that names HR leads per part of the business
only, and a pay-data type.

**confirmation()** — acknowledgement ticks on the administrator row, each in plain words:
1. every engine warning for the new definition, obtained WITHOUT creating a draft
   (`_validate_definition_for_publish`), codes passed back exactly so the publish accepts them;
2. "N requests already waiting keep the old steps." when N > 0;
3. "This replaces steps that only apply sometimes." + the old route in words, whenever the
   current definition has a condition, tier, tell-only, joint, any or slot step that the new one
   drops;
4. `none` on a money type: "Payments of this kind will go through with nobody checking them."
The server refuses a save when a required tick is missing (same helper pattern as stage 2).

**apply()** — validate → `save_draft` + `publish` with the confirmations (or the bulk
no-approval service with its undo note for `none`); never archive a binding (facts §2.2); keep the
current safeguards (independence, due, late) untouched; return `[workflow id, version id]` so
`cases.py` and `past.py` keep working. Read back the published definition and compare with what
was meant; on mismatch roll back.

**snapshot / undo** (facts §4.1): snapshot the FULL old definition JSON, published version id,
binding id and revision, workflow id. Undo publishes a NEW version holding the old definition
(with that definition's own warning ticks — precedent `test_packs.py:1049`), or the bulk
no-approval undo. Undo is refused when the binding, its revision or the published version changed
since the save. Say before the save: "Undo puts the old steps back for new requests. Requests
sent in between keep the steps they started with."

**example()** — "Try an example": use `engine.preview` on the unsaved definition, for a sample
person when the type has one; for a limit, show one case below and one above the value using the
type's own fact (fix `cases.py`/`past.py` where they assume the fact is always `amount`).

**link()** — the approval settings LIST, labelled with the screen's real title (facts T4: the
label says "Settings › Approvals" but the screen is titled "Approval Matrix"; use what the user
sees).

**from_answer()** — old `rows` payloads convert for display where possible; never auto-saved.

### 2.2 People packs

- `approval_holders` (AR-03): one row per responsibility used by any route of this company (and
  any named in a waiting draft answer): holder, backup. Include pool responsibilities (HR lead)
  — the old `ApprovalPeople` adapter refuses them (facts §3.2); a pool row takes a list of
  people and has no backup. Save `set_responsibility` / `clear_responsibility`. Tick: "Requests
  already waiting can move to these people straight away." Undo writes the old holder back, or
  clears when nobody held it. Holders cannot overlap in dates.
- `approval_cover` (AR-04): cover while away — who, for whom, from, to, reason (the engine
  requires both dates' rules and a reason; no chains). Save `set_delegation`; undo =
  `end_delegation`; say before the save "Cover cannot be deleted, only ended early."
- `recruiter_cover` (AP-20): per country row from `pb.hiring.country.rule`: lead, stand-in, away
  dates, through `pb.hiring.act('country_save', …)`, snapshot = its returned `before`. Later
  ("We will ask this after your hiring countries are set up.") while there is no active country
  row. Check the overlap with HI-01's `HiringPeople` adapter and do not let two questions own the
  same field: if HI-01 already saves the same value, AP-20 is retired into HI-01 instead and you
  say so in the report.

### 2.3 Stop asking what cannot be saved

- Plan building filters on the request type being CONNECTED for this database and not covered by
  another row, not merely present in the catalogue (facts 0.2 row 9). A type that becomes
  connected later appears then. Stored answers are never deleted.
- Retire per D4 with the stage 2 `retired_into` mechanism ("Now asked under …").
- D5: AP-57, AP-10, AP-26 are not shown to clients and not counted; stored answers stay readable
  for the administrator. Reuse the retirement mechanism with no target, or the smallest new flag;
  migration must not lose answers.
- D6: reword AP-35 (name, detail, example) to reopening only. D7: add `q_ap_66` for
  `remote_work`. Keep `CLIENTSETUP_QUESTION_BANK.md`, `check_question_bank.py`,
  `check_question_help.js` and the rendered bank consistent with every question change.
- Fix every example that promises what the type cannot do (facts T5, T7, T8) and fill the empty
  hints (T2) — the hint text is produced by the table in Task 2, so in Task 1 only fix examples
  and names.
- AR-01 (who approves each request) duplicates the whole table and AR-02 duplicates the limit:
  retire both into the table's first question in the plan order. AR-05 and AR-06 stay unchanged.
- WF-25 overlaps AP-09/AP-64: leave unchanged, note in the ledger.
- "Make all the same as Time off" (facts §0.3) is removed from the server path used by new
  answers; Task 2 replaces it on screen with "Copy to other lines" that only copies to lines whose
  type offers every chosen step. Update `test_answers.py:212`.

## 3. Tasks

**Task 1 (this run): sections 2.1 and 2.3** — the route pack, filters, retirement, question data,
migration, tests. No screen work beyond keeping the existing generic rendering from crashing.

Tests (copy `TestQuestionPacks.round_trip`, `ApprovalCase`, `MatrixCase`; use `generic` as the
fixture type; no demo data): choices come from the engine per type (manager offered / not
offered / manager2 not offered for offers); `keep` writes nothing and makes no save row; one
approver saves with the tick and is refused without it (THE gap — facts §6 last line); money type
with one decider is refused at clean; `none` on a money type needs the money tick; limit saved as
"more than" on the type's own fact and refused on a type without it; role by key survives a
language switch; scope cases of T14; conditional route replaced → tick 3 required and undo
restores the full old definition (conditions included); undo refused after a later publish;
unfinished draft / shared route / paused binding refused; holder missing blocks the save and
points to holders; requirement records keep the `[workflow, version]` shape; unconnected type not
in a new plan, stored answer kept; D4/D5 retirement keeps answers; AP-66 present; migration.

**Task 2 (do not start): section 2.2 people packs.**
**Task 3 (do not start): the one-table client page, administrator before/after, wording,
translations** (brief to follow in this file as section 4).

Housekeeping: `pb_client_setup` → `19.0.13.0.0` with a migration folder; ledger rows continue
from the last CS number; bump the version of any other module you must touch and say why (keep
behaviour for existing callers unchanged). You cannot run database tests in your sandbox; write
them anyway and run every offline check you can (python compile, the bank check scripts, the JS
checks). Report in at most 300 words: done / partly / not done per numbered item, files changed,
assumptions, anything in the facts file you found to be wrong.

## 4. Task 3 in detail (the one-table page, administrator view, wording, translations)

Tasks 1 and 2 are built (models/approval_route.py and the people packs; see the ledger). Do not
change saving rules; if a screen needs a value a pack does not expose, add a read-only helper and
say so. Follow stage 1's guided layout and stage 2's per-kind table control (reuse its styles and
behaviour: sticky header below the page bar, greyed fixed cells with a one-line reason, stacked
cards at ≤ 500 px, no horizontal scroll at desktop width).

**Client page — one table "Who approves what" (owner decision D1)**
- All approval-route questions of the plan appear as ONE page in the approvals area: one line per
  kind of request, grouped under plain headings in the order of the plan's areas (for example
  Time and leave, Pay, People and records, Hiring, Claims and travel, Learning, Access). The
  group of a line comes from data (the request type's own category if it has one, else the
  question's area), never from a hard-coded customer list.
- Each line: the request in everyday words (the question's short name, not the catalogue name —
  facts T10), "Today: <current route in words>", and one control whose first choice is "Keep what
  is set now" (already selected). Other choices come from the pack's `choices()`: ready-made
  shortcuts the type really allows (for example "Their manager", "Their manager, then HR lead"),
  "Choose the steps…" (opens an in-line editor on the same line, up to 4 steps, each: Their
  manager / Their manager's manager / a role by its real label with "Nobody yet" where empty / a
  named person typed in words), "Add another approver for more than [value] [unit]" only where the
  pack offers a limit (with the sentence "More than 500 means 501 and up."), and "No approval
  needed".
- Money lines: when fewer than two different approvers are chosen, the line asks in place "This
  pays money. Who is the second person to check it?" and Submit stays disabled for that line's
  change (the server refuses too).
- Lines the pack reports as fixed or refused are shown greyed with the pack's one-line reason.
  Types that are not connected are not shown at all.
- "Copy to other lines": copies one line's steps only to lines whose type offers every chosen
  step; lists which lines were skipped and why. It replaces "Make all the same as Time off".
- A filter box ("Find a request") and a "Show only lines I changed" switch. 60 lines must stay
  usable: no layout jump when an editor opens, keyboard reachable, visible focus.
- One primary Submit for the page. "Is this right?" reads back ONLY the changed lines as
  sentences, then "Everything else stays as it is today (N requests)." Submitting stores `keep`
  for every untouched line so the area counts as answered. Edit reopens the table with the
  choices kept. "None of these fit" is available per line (free words → held for the
  administrator) rather than for the whole page.
- Progress counts the table as one item for the client ("Who approves what — done"), while the
  administrator still gets one row per changed request.
- The people questions (holders, cover while away, recruiter cover) follow the table as their own
  pages using the same table control; the holders page lists only responsibilities that some
  route of this company or some line of the client's draft uses, and marks the ones the draft
  needs ("Needed for: Expense claims, Pay run").
- AP-27 (leave) keeps its own stage 1 page; the table shows its line read-only with "Answered
  under Who should sign off on leave" and a link.
- Later items and retired questions as in stages 1b and 2.

**Administrator review**
- `keep` answers are collapsed into one quiet line "N requests: no change" (expandable); only
  changed requests get a row. Each row: Before / After in sentences, the pack's ticks in its own
  words (engine warnings, waiting requests, replaced conditional steps with the old route in
  words, money with no approval), the person picker where a typed name could not be matched, the
  "missing holder" block with a link to the holders row on the same page, "Try an example", the
  undo sentence BEFORE the save, and "Open in settings" to the approval list (real screen title).
- Rows with ticks stay out of "save all" (existing rule). Add "Tick the same warning on all
  rows" ONLY for the single identical engine warning "only one person signs this off", as an
  explicit administrator action that lists the rows it will tick; never for money, waiting
  requests or replaced steps. The server still checks every row's own ticks.

**Wording and translations**: very easy English; never "Odoo"; no customer names; no catalogue
or technical names; error and refusal texts without "_". Every new or changed user-visible string
(Tasks 1 and 2 included) gets `vi_VN.po` and `id_ID.po` entries with matching placeholders.

**Tests**: extend tests/test_guided_client.py (table renders only connected types; untouched
lines post `keep`; a fixed line cannot be posted; money line with one approver refused; copy
skips lines that do not offer a step; AP-27 line read-only; progress counts) and
static/tests/review.test.js (collapsed no-change line, ticks, tick-all only for the one warning).
Bump the script and style version labels. Ledger rows for decisions. Report in at most 300 words.
