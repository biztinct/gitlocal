# CLIENTSETUP — design specification

The prototype `docs/design/client-onboarding-poc.html` is the visual source of truth. Open it in a
browser and click through every tab before writing a screen. This document says how each part
maps to the product, the exact words, the states, and where the product must differ from the
prototype (§10). Where this document and the prototype disagree, this document wins.

The prototype is one self-contained file. Its script has one render function per screen; the
function names are given below so you can read the exact markup and copy the structure.

| Prototype tab | Render function | Product screen |
|---|---|---|
| 1 · Plan | `rScope()` (admin view and `.welcome` client view) | Plan, Welcome |
| 2 · Answers | `rAns()` | Answers studio |
| 3 · Requirements | `rReq()` → `collect()` / `docv()` | Requirements: Collect, Document |
| 4 · Into the system | `rSys()` | Into the system |
| 5 · Check | `rChk()` | Check |
| Settings, one page | `r4()` | `pb_settings` change (P1) |
| How it works, Every area | static | Not product screens. Background and the starting coverage list. |

## 1. Look and shared building blocks

1.1 **Shell.** Every screen sits on `GuidedStudio` from `pb_guided_studio` (FACTS §1): top bar,
left rail, stage, right column. Do not hand-build a second shell. The prototype's `.studio` grid
(230px / fluid / 300px) is the shell's own grid (236 / fluid / 328); use the shell's.

1.2 **Tokens.** Use the shell's `--pbgs-*` / `--pbim-*` variables. The prototype's variables map
as: `--p` → primary `#5A4BB0`; `--p-soft` → primary soft; `--ok` → success green; `--warn` →
warning; `--off` → neutral; `--line` → border; `--night` → the dark example card. Headings
Manrope, body Inter. Card radius 14px. One solid primary button per bar; everything else ghost or
link. Lucide icons only. No gradients, no emoji. Dark mode is not required in the product (the
prototype has it only because of where it is published).

1.3 **Prototype class → product part.**

| Prototype | Product |
|---|---|
| `.step` in `.rail` | shell rail step (`status.text` = the small line) |
| `.tiles` / `.tile` + `em` "Usual" | `GsChoiceTiles`, usual option tagged |
| `.rowed` list rows with inputs | `GsListEditor` |
| `.tryit` dark card | `GsExample` (the `example` slot) |
| `.sofar` card | the `facts` slot (`GsChecklist` where it is a list) |
| `.pill` | shell chip; colours by meaning, see §1.4 |
| `.editor` + `.tool` | `DocEditor` + `DocToolbar` pattern from `pb_doc_studio` |
| `.reading` bar | shell loading state inside the stage |
| `.toast` | the standard notification service |

1.4 **Status colours and words** (R7, exact strings, translate all):

| Kind | Long label | Short label (document line) | Colour |
|---|---|---|---|
| `set` | Updates the setting | Setting | green |
| `draft` | We can do this: draft ready for checking | Draft | indigo |
| `ask` | Question for the client | Question | amber |
| `todo` | We can't do this yet: on the to-do list | To-do | grey |

After stage 4's button: green label becomes "Setting updated".

1.5 **Word rules.** Step headings are questions. One lead line at most. No paragraph on a working
screen. Use the screen's names for places ("Workforce › Settings › Shifts"), never model names.

## 2. Stage 1 — Plan (platform administrator)

Prototype: `rScope()`, admin branch.

- **Top bar:** crumb "‹tenant› · Set-up plan". Segment "Administrator's plan | Client's welcome
  page" (the second is a true preview of §3).
- **Stage, block 1 "What will they use?"** Area tiles in a grid, each: icon, name, one line,
  tick. "Your workspace", "Company and look", "People and jobs" are always on (no toggle).
  The starting areas are the ten in the prototype's `AREAS`; the final list comes from P0.
- **Stage, block 2 "Questions in the plan".** A chip per ticked area with its count; below, that
  area's questions, one per row, with a remove cross. A removed question is struck through with
  "Put back". Nothing is deleted. Counts update at once. The list also has the Examples and Details controls described in §4.1; opening help preserves all Plan choices.
- **Right column, card "The plan":** "About N questions"; "Who fills it in?" segment "The client |
  Our analyst"; a line per person with their count; "Who approves what — N kinds".
- **Right column, card "Excel, out and back":** "Download" and "Import filled sheet". After
  import, show the four result lines from the prototype (read / matched / unclear turned into
  questions / extra remarks added to Requirements) with real counts.
- **Primary button:** "See what the client gets" → the preview. A second action "Send" issues the
  invitations (P2: creates the fenced users and emails each their link and topics).
- **Assigning topics to people:** each area has one owner picked from the invited client people;
  in analyst mode all areas belong to the analyst.
- States: no areas beyond the fixed three → the plan still works. Import of an unreadable file →
  plain reason and nothing changed.

## 3. Client welcome page

Prototype: `rScope()`, `.welcome` branch. No rail, no right column, centred, max width 760px.

- Eyebrow "Welcome, ‹first name›". Heading "Let's set up ‹product› for ‹company›".
- Lead: "About N short questions, saved as you go. Here is what we will ask about."
- Read-only tiles: only this person's areas (the main contact sees all), each "N questions ·
  ‹owner›", plus "Who approves what".
- Three rows: "1 · Answer — Tap, type, or tell us in your own words." / "2 · Send what you have —
  Handbook, shift table, a payslip, chats." / "3 · Check examples — See real cases under your
  rules and confirm them."
- Footer line "Not sure about something? Skip it or pass it to a colleague." Primary "Start".
- **No menus anywhere** (R2). The only navigation a client has: the stage stepper of this flow,
  language switch, sign out.

## 4. Stage 2 — Answers

Prototype: `rAns()`. Guided studio.

4.1 **Rail.** Topics grouped by area. Small line = live status: "3 questions", "2 of 3 answered",
the answer itself when short, "1 to talk through" (amber), "With a colleague", "Not relevant,
skipped". The prototype shows five example topics; the product shows every question in the plan.

**Optional help for every question (owner ruling CS18).** At the top, label two independent checkboxes “Show for all questions” with “Examples” and “Details”. Both start off. Below each question, before its answer fields, give it its own “Example” and “Details” disclosure controls. Example shows a made-up sample answer. Details explains unfamiliar words and what to include in everyday language. Neither changes an answer or becomes a source for PayAI. A local change affects only that question. A global change applies only the selected type of help across the list, including other topics. A partly selected list shows a mixed checkbox. Preserve the reader’s choices while they move between topics. Translate both pieces of help alongside each question for the product.

4.2 **The six answer shapes** (each question in the bank names one):

1. **Tap, or their own value** (`payday` in the prototype). Choice tiles, the usual one tagged
   "Usual", last tile always "Something else" → a wide input. A typed answer is kept verbatim and
   becomes a `draft` (the adapter cannot map free text).
2. **A list they build** (`hours`). Rows with the fields of that thing (shift: name, start, end,
   unpaid break minutes). "Add a shift". Remove cross per row. Starts with the usual rows, all
   editable. Secondary link "Or send your shift table" → Collect › Files.
3. **Rules they write** (`late`). One sentence per row with inline inputs:
   "From [n] to [n] min late, [what happens] for [whom]". Empty "to" = "or more". "Add a rule".
   The "for whom" list comes from the product's groupings (worker / manager today, FACTS §4.2).
4. **Approval paths** (`appr`). One row per request kind that exists for the ticked areas (from
   the approval process list, FACTS §4.3). Steps as chips in order with "then" between, remove
   cross on each, "Add a step" menu: Their manager, Manager's manager, a role, a named person,
   "Only above an amount" (asks the amount). "Make all the same as Time off".
5. **Their own words** (`words`). A large text box (min height 150px), "Work out my rules",
   "Attach a file". Result = one block per rule found: outcome label (§1.4 or "Fits: ‹topic›"),
   the statement, the quote with the used words highlighted, buttons **Right · Edit · Not quite**.
   "Edit" turns the statement into an input with "Save"; edited lines show "Edited by you".
   "Right" on a rule that fits a topic adds it to that topic's answer (the prototype's
   `applyFound()` shows this for late rules and the approval step).
6. **A file.** Upload inside any topic; it lands in Collect › Files tagged with the topic.

4.3 **Under every question** (left of the Back / Next buttons): "Let's talk about this one"
(flags it, nothing else is held up), "Someone else knows" (pick or invite a colleague; they get
that question only), "Not relevant to us" (no setting is made; shows "Marked as not relevant" with
"Put it back"; the platform administrator sees it in stage 4).

When passing a question on, the recipient starts with a blank answer. They can see the question, its example and its explanation. The sender retains the earlier answer and files privately (owner decision CS20).

4.4 **Right column.** Card "What we understood": the answers so far as plain sentences, ticks,
amber for flagged. Dark card: a worked example that recalculates on every change — "A day under
your rules" (a named worker, in 12 minutes late, out at shift end; paid time; which rule applied
or "No rule covers 12 minutes late, so nothing happens") for attendance topics; "How it will run"
(the steps a sample request takes) for approvals; "What it means" for pay day. Each area's
example uses the real calculation where an engine exists, otherwise the same arithmetic the
adapter will configure. The example is the guard against a wrong answer; every area needs one.

4.5 **Saving.** Every change saves at once ("Saved"). Any topic can be reached at any time.
Language switch EN / VI / ID in the top bar.

## 5. Stage 3 — Requirements

Prototype: `rReq()`. Top bar segment **Collect | Requirements document**.

### 5.1 Collect (`collect()`)

- **Rail "Where it came from":** Files, Zalo, WhatsApp, Email, Call notes, Notepad, each with a
  live count ("4 files", "3 messages", "2 pages"). The list of chat kinds is data, so another
  (Teams, Viber) can be added without code.
- **Files:** rows (icon, name, size or pages), "Add files", drop anywhere on the page. PDF,
  Excel, Word, images. 10 MB each (existing upload limit).
- **Chat threads (Zalo, WhatsApp, Email):** messages in time order, a small centred date label
  when the date changes, each message a bubble with the sender's name. Composer card under the
  thread: who said it, date (default today), a large paste box (min height 110px, "Paste the
  ‹kind› chat here. Several messages at once is fine."), "Add to the thread", "Add a screenshot".
  New pastes are appended; nothing is overwritten. Empty kind: "Nothing from ‹kind› yet. Paste the
  first one below."
- **Call notes and Notepad:** pages. A chip per page ("‹title› · ‹date›") and "+ New page". Title
  input. Toolbar: Bold, Heading, List, Picture. Editor min height 320px, headings, lists and
  pictures kept. "Saved as you type."
- **Right column, "Ready to read":** counts of everything collected; the primary button
  "Read everything" (then "Read everything again", or "Read again: N new" when something was
  added since). Under it: "Only what changed is updated. Your edits are kept." Dark card "Four
  outcomes" explaining §1.4 in one paragraph.

### 5.2 Requirements document (`docv()`)

This is R9. Study the prototype closely; density is the point.

- **Rail "Contents":** "Whole document — N requirements", then one entry per area, numbered 1…n,
  with its count; an area with an open question shows amber and "question open".
- **Head:** eyebrow "Requirements document", the company name, one line "N requirements · M
  linked to a setting · updated ‹when›".
- **Filter bar, two rows of chips:** "From": Everything, then each source kind present (Form,
  Files, Zalo, WhatsApp, Email, Call notes, Notepad, Own words) with counts. "Show": All, then the
  four kinds with counts. Filters combine. No match → "Nothing matches these filters."
- **Sections:** "1. Workspace", "2. People", … in a fixed order; a section with no lines is not
  drawn (in "Whole document") or shows "No requirements in this area yet."
- **A line** (one grid row, about 30px tall, wraps to two for long text):
  `number` · statement · **source tag** · status dot + short label · icons.
  - Number: `F-01` for a form answer, `R-01` for one PayAI or a person wrote, `W-01` for own
    words. Numbers never change once given.
  - Source tag: the source kind. Hover shows the full source ("Zalo, Mr Binh, 9 Dec"). Press
    toggles an indented block under the line: the full source, the quote with the used words
    highlighted, and "Setting: ‹path›" / "Draft in: ‹path›" / the note for questions and to-dos.
  - Icons, each with a tooltip: open the setting (when linked), edit (a form line shows "Change in
    the form" and jumps to that question), ask the client (questions only; becomes "Sent"), drop
    ("Not a requirement"; kept in history, never hard-deleted).
  - Edit turns the statement into an input with "Save"; afterwards "(edited)" follows the text.
- **Add by hand:** "+ Add a requirement" at the end of each section (not in the prototype; needed
  for P5 and when no AI is connected): statement, area, source kind.
- **Right column:** "At a glance" (four counts, "See them as settings"); "Questions for the
  client" (list, "Send all N to the client"); "Share" ("Download as Word", "Send to confirm" — the
  client reads the document, fenced, and presses "Looks right" or comments on a line).
- Before the first read: a soft notice "Files, chats and notes have not been read yet. Only
  answers from the form are shown." with "Go to Collect".

### 5.3 What the client sees of stage 3

The same two views. The client does not see adapter paths as links to open (they have no menus):
for a client, the "open the setting" icon is hidden and the expanded block says in words where it
will apply.

### 5.4 PayAI hard limits (P6)

- It proposes; a person accepts. Nothing is written to a setting from a read.
- Every proposed line carries at least one quote that appears word for word in the source text.
  Lines whose quote fails the check are discarded, not shown.
- One line per requirement; split compound sentences; merge duplicates across sources and keep
  every source on the merged line.
- Two sources that disagree → one `ask` line that shows both quotes (prototype R-06).
- Something clear that no adapter can express → `todo` with a one-line "Suggested:".
- Something an adapter can express but no question asked for → `draft`.
- Reading again never overwrites an edited or dropped line, and never renumbers.
- Names and personal data: use the existing redaction helper before sending (FACTS §6).
- No provider connected → button disabled, "No AI service is connected. Ask your administrator."

## 6. Stage 4 — Into the system

Prototype: `rSys()`. Platform administrator and analyst only. Wide stage, no rail.

- **Stat tiles:** "Settings to update", "Drafts to check", "Waiting on the client", "We can't do
  yet". Primary button "Update N settings"; after it, "Start the checks".
- **Table 1** — columns: Setting (name, area under it) · What we understood (sentence; under it
  "From: ‹source›") · Open it (link with the readable path, opens that Settings page in a new
  tab at the right step) · Status (§1.4).
- A `draft` row has "Check the draft" → opens the adapter's preview with Accept / Edit / Reject.
- Under the table: "Marked not relevant by the client, so no setting is made: …" when any;
  and "Nothing reaches your people until you go live." (A2).
- **Table 2 "To-do list: asked for, but we can't do it yet"** — No. · Requirement (with "From:")
  · Suggested way · Status (Not started / Planned / Done, set by the platform administrator).
  Download as Excel.
- "Update N settings" runs each `set` adapter in its own savepoint; a failure leaves that row
  amber with the reason in plain words and does not stop the others. Rows that the target sends
  to approval show "Waiting for approval" with a link to the request.
- Every successful update writes the source line for that Settings step (PROGRAM A7).

**Adapter contract** (one per target): `key`, `area`, `preview(payload) → sentence`,
`validate(payload) → problems[]`, `apply(payload) → {state, record refs}`,
`link() → {action xmlid, context/step, path label}`. Idempotent: applying the same payload twice
changes nothing.

## 7. Stage 5 — Check

Prototype: `rChk()`.

- **Top row:** "Check with:" segment "Their past data | Test cases made for them"; beside it
  "Upload last month's file" (past data) or "Make more cases" (test cases).
- **Area chips:** Attendance, Roster, Payroll, Time off, Expenses, Approvals (only areas in the
  plan); a signed area shows a tick.
- **Past data table:** Example (who, and the day or item) · Before · With the new set-up · Why
  (the rule, and how many cases share this reason) · Your call ("New result is right" /
  "Change the set-up"). Only differences are listed, grouped by reason, one sample row per
  reason, plus one "Same" row for reassurance.
- **Test case table:** Case (plain situation + small detail) · What happens with this set-up ·
  Rule used · Your call ("That is right" / "Not right"). Cases sit on both sides of each
  threshold (9 and 10 minutes), cross boundaries (midnight, month end, part month), and include
  gap cases whose result says "No … rule was given. Do you want one?".
- Stat tiles: past data → checked / same / different; test cases → made / decided / to decide.
- "Sign off ‹area›" is disabled until every listed line is decided. Signed: "‹area› signed by
  ‹name› ‹date›". "Change the set-up" / "Not right" opens that topic in stage 2 and marks the
  area "to re-check".
- All areas signed → the platform administrator gets "Ready to go live", which hands over to the
  existing go-live step in Settings.

## 8. Settings, one page (P1, `pb_settings`)

Prototype: `r4()`.

- Remove the "First time / Later on" switch everywhere (main Settings and each menu's Settings).
- One list of steps, grouped as today. Each row: icon, name, live fact, and a small dot: amber
  "needs an answer", grey "standard" (never changed), green "set".
- Filter chips above the list: All N · Needs an answer N (hidden when zero) · Standard N · Set N.
- While the page is not live: a strip under the top bar, "Getting ready · ‹page› has N thing(s)
  still needed", a small progress bar, and "Next: ‹step›" on the right. After go-live the strip is
  gone; nothing else changes.
- Above each step's content: the source line — "Answered by ‹name› in the set-up form · ‹date›",
  "Standard choice. Nobody has changed it.", or "Set by ‹name› · ‹date›".
- Everything else about Settings (in-place editing, embedded builders, go-live rule, needed-first
  logic) is unchanged. `sessionStorage` mode keys are retired.

## 9. Client access: what must be true (P2)

- A fenced user reaching any backend URL, `/`, `/my` or a deep link lands on the client set-up
  action. Tested by direct URL, not only by clicking.
- The fenced user's record rules: only this engagement's plan, answers, sources and requirements;
  their own questions only, unless they are the main contact.
- RPC to any other model's write methods fails for the fenced group (access rights, not UI).
- The sidebar component does not render for the action (no flash on load).
- Invitation: email with a set-password link (existing sign-up flow). No password in any file.
- Invitations grant restricted client access. At launch a platform administrator handles the separate staff-access handover and the system records who performed it.

## 10. Where the product must differ from the prototype

1. "Practice copy" wording is gone (PROGRAM A2).
2. The prototype's PayAI results, counts, file names and people are canned examples. Real ones.
3. The toast "In the product this opens: …" is a real link (new tab, right step).
4. Download buttons produce real files (Excel questions, Word document, Excel to-do list).
5. The prototype shows five example topics in stage 2; the product shows the whole plan.
6. Add "+ Add a requirement" (§5.2) and "Check the draft" (§6).
7. The client never sees "Open it" links or stage 4.
8. Dark theme not required.

## 11. States every screen must design

Empty (nothing answered / nothing collected / no differences found: "Everything matches."),
loading, error with the reason and the next step, partial (some people have answered), large
(300 questions, 600 requirement lines: the document and tables must stay smooth — render by
section, not all at once), narrow (rail becomes a horizontal strip, right column drops below).

## 12. Numbered test cases (extend per phase)

T1 Remove a question in Plan → it is absent from the client's studio and from the Excel sheet;
"Put back" restores it with any earlier answer intact.
T2 Client user opens `/odoo`, `/web`, a Settings deep link → lands on the set-up action each time.
T3 A list answer with three shifts incl. one overnight → three shifts exist after Update, with
correct break and overnight flag; pressing Update again creates nothing new.
T4 "Something else" on pay day with free text → a `draft` row, no setting changed.
T5 "Not relevant to us" on a topic → no row in table 1, listed under the table.
T6 An approval path with an amount step → published route matches; sample request walks it.
T7 A receipt requirement above a specified amount has no setting → `todo`. Full-block overtime produces a proposal for administrator review. Before application the rule is unchanged. After approval, with 30-minute blocks and zero grace, 44 eligible minutes count as 30.
T8 PayAI line whose quote is not in the source → discarded.
T9 Edit a line, read again → the edit stays, the number stays.
T10 Two sources disagree → one `ask` line with both quotes; "Send all" marks it sent and the
client sees it as a question.
T11 Filters: From = Zalo and Show = Question → only matching lines; counts on chips correct.
T12 600 requirement lines → document scrolls smoothly; section jump from the rail works.
T13 Excel: download, fill 10 answers, import → 10 answers present, unclear cells listed.
T14 Test cases for late rules sit on both sides of each band edge; a missing rule yields a gap
case.
T15 Sign-off blocked until all lines decided; "Not right" reopens the topic and un-signs.
T16 Settings: no mode switch; strip visible on a not-live page, absent on a live one; filters
count correctly; source line shows after an Update.
T17 No user-visible string contains "Odoo"; vi_VN and id_ID exist for every new string.
T18 Live tenant: stage 4's button is disabled with the reason.

T19 For every question, both kinds of help can be hidden, either one shown, or both shown. Test all four global choices, independent local overrides, mixed state, topic navigation, keyboard access, narrow width and unchanged answers.
T20 Pass a question with an existing answer and attachment. The recipient has a blank editor, no earlier summary, and no file or filename. Their invitation contains only the question and link. Saving their own answer preserves the sender’s earlier answer and attachment.
