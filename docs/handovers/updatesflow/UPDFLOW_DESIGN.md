# UPDFLOW — design of record

**What:** the "New update" flow of People › Updates (`pb_updates`, component `PbUpdatesDesk`), rebuilt as five steps on a
left rail. **Prototype (binding for look, tone, order and words):** `docs/design/updates-flow-poc.html`
(published: https://claude.ai/artifact/JnLqKY1HaEGN37M77oY4BU). Where this document and the prototype differ, this
document wins; the known differences are listed in §16.
**Written:** 2026-11-29 by the architect session. Facts are in `UPDFLOW_FACTS.md` (cited **F§x**), build plan in
`UPDFLOW_BUILD_HANDOVER.md`, rules and rulings in `UPDFLOW_LEDGER.md`.

---

## 1. The idea in one paragraph

Today the flow has four steps across the top, and the first one ("Start") asks five different things on one page: which
kind of sheet, which topics, a fold for new employees, a download and an upload, each with a paragraph of text. A person
who pressed **Many at once** in Add employee lands there with "Lasting changes" selected and has to find a fold in the
middle of the page. The new flow asks **one thing per step**, shows the steps down the left exactly like Add employee,
says each thing in one short line, and shows the sheet instead of describing it. Nothing about what the server does
changes: same sheets, same reading, same checks, same approvals, same undo.

Owner's words (2026-11-29): *"It is premium but not very user friendly… it becomes a little confusing… on the left
column have different steps, and do not be so verbose, as it takes time to read for people. Make it concise, but
important information should be there."*

## 2. The five steps

| # | Rail title | Group | The one question | Replaces today |
|---|---|---|---|---|
| 1 | What to update | Prepare | Which job is this sheet for? | The four "kind" cards + the "Blank sheet for new employees" fold + the Attendance strip |
| 2 | Your sheet | Prepare | Get the sheet, bring it back | Topics / month / date pickers + "For whom" + download + drop zone |
| 3 | Match columns | Check | Which of your columns goes where? | "Match columns" (problems first now) |
| 4 | Review changes | Check | Is every change right? | "Review changes" (same grid, lighter surround) |
| 5 | Apply | Finish | Name it, send it | "Apply", then the Done view |

### 2.1 The five jobs (step 1)

A **job** is what the person came to do. Four of them are today's four kinds; the fifth is new on the screen only.

| Job key (front end) | Tile title | Tile line (max 8 words) | Icon | Server kind | Notes |
|---|---|---|---|---|---|
| `new` | Add new employees | A whole intake in one sheet | `userPlus` | `lasting` | Uses the blank new-employee sheet; the review's "add new employees" switch starts **on** (§8.1) |
| `change` | Change existing people | Job, contract, bank, ongoing pay | `users` | `lasting` | Today's "Lasting changes" |
| `oneoff` | One-off pay | Bonus or deduction, in one pay month | `coins` | `oneoff` | |
| `leave` | Leave opening balances | What each person has left on a date | `calendarRange` | `leave` | |
| `ytd` | Year-to-date figures | Pay and tax from before {company brand} | `history` | `ytd` | Keep today's brand-aware wording source for "before Payobook" (F§C) |
| — | Attendance and timesheets | Opens the Attendance screen | `clock` | — | Quiet dashed tile, leaves the flow (today's `openAttendance`). Shown only when available |

Order on screen is the order above (the most common first). Six tiles fill a 3 × 2 grid; when the Attendance tile is
hidden the grid is 3 + 2 and the last row is left-aligned.

## 3. The word rule (binding — the reason for this build)

1. **One decision per step.** If a step needs a second decision, it is a control in the same row, not a new block.
2. **Budgets.** Tile or card: a title (max 4 words) + one line (max 8 words). Step: a title + at most one lead line
   (max 10 words). Helper under a control: one line (max 12 words). No paragraph anywhere on a working step.
3. **Important facts stay, in their shortest true form.** `Blank cell = no change. Type CLEAR to empty a value.`
4. **Second-order explanation moves, it is not deleted:** into the rail status, a tooltip (`title` + `aria-describedby`),
   the "What the colours mean" popover, or a fold. §12 lists where every sentence of today's screen goes.
5. **Show, don't tell.** The sheet preview (§6.3) replaces every sentence that described the sheet.
6. **Problems first, the rest folded.** What needs the person is on top; what was done for them is one folded line.
7. Screen words only: person, team, pay scheme, pay item, pay month, pay run, sheet, file. Never a model, field or
   code name. "Odoo" never appears (ledger R1).

## 4. The shell (cloned from Add employee)

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│ ‹ Updates   People › Updates › New update          ✓ Saved as a draft   2 of 5 ▬▬▭▭▭  ✕ Close │  top bar
├───────────────┬──────────────────────────────────────────────────────────────────────────┤
│ PREPARE       │ STEP 2 OF 5                                                              │
│ ✓ What to …   │ Your sheet for new employees                                             │
│ ❷ Your sheet  │ Download it, fill it in Excel, bring it back.                            │
│ CHECK         │ ┌ options row ────────────────────────────────────────────────────────┐  │
│ 3 Match …     │ ┌ Your sheet will look like this ───────────────────────────────────┐  │  stage
│ 4 Review …    │ ┌ Download the sheet ─────┐ ┌ Upload the filled file ─────────────┐  │
│ FINISH        │                                                                          │
│ 5 Apply       │ ← Back                                   Ctrl Enter  [ Next: … → ]       │  sticky nav
└───────────────┴──────────────────────────────────────────────────────────────────────────┘
```

- **Top bar:** back chip (label = where Close goes: `Updates`, or `Add employee` when the person came from Many at
  once) · crumb `People › Updates › New update` (last part bold) · spacer · `Saved as a draft` with a tick (today's
  `draftSavedLine`, only when a draft exists) · `n of 5` + a 90 px progress bar · `Close` (ghost; today's `close()`
  — keeps the draft and says so in a toast).
- **Rail (232 px):** group headings `PREPARE`, `CHECK`, `FINISH`; five buttons, each a 26 px dot + title + one status
  line. States: `on` (white card, shadow, indigo dot with the number), `done` (green-soft dot with a tick, green status
  line), `auto` (indigo-soft dot with the `wand` icon — "Done for you"), `todo` (grey dot, muted title), `blocked`
  (todo + `disabled`). A step is a button whenever the person may go there (§4.2).
- **Stage:** eyebrow `STEP n OF 5` (11 px, uppercase, indigo) · `h1` 26 px Manrope 800 · optional lead · blocks 18 px
  apart. Enters with a 280 ms rise (6 px, opacity .4 → 1) only when the step changes, never on a re-render.
- **Nav (sticky bottom of the stage):** left `← Back` (step 1: `← Cancel`) ghost; right the `Ctrl` `Enter` hint and
  ONE solid primary button whose label says where it goes or what it does (§4.3).
- **Embedded in the People hub** (`props.embedded`, F§E): the same shell inside the lens area. The layout switches on
  the **container** width, not the window: under 920 px the rail becomes one horizontal row of dots + titles above the
  stage (no group headings, no status lines, scrolls sideways if it must); under 560 px tiles and cards stack to one
  column.

### 4.1 Rail status lines (every state — these carry information the old paragraphs carried)

| Step | Before | While | After |
|---|---|---|---|
| 1 | `Pick one` | — | the job's short name: `New employees`, `Existing people`, `One-off pay`, `Leave balances`, `Year-to-date figures` |
| 2 | `Download, fill, upload` | `Reading your file…` | `<file name> · <n> rows` (name truncated with an ellipsis; full name in `title`) |
| 3 | `After upload` | `1 to confirm` / `<n> to confirm` (amber) | `Done for you` (Payobook sheet, `auto` state) · `All matched` |
| 4 | `After upload` | `<n> need attention` (rose) · `All clear` | `All clear` |
| 5 | `Last step` | `Sending…` | `Done` |

### 4.2 Where the person may go

- Step 1: always. Step 2: once a job is chosen. Steps 3–5: only after a file has been read.
- Step 3 is reachable when the file needed matching, **and** for a Payobook sheet (it then opens today's "Change the
  matching" path, `changeMatching()`); its dot shows `auto` until the person changes something.
- Step 4 needs step 3 to have no open refusal (today's `matchRefusal`); step 5 needs today's `canContinue`.
- Going back never loses anything already done. Going forward again re-uses it (today's behaviour).
- **Changing the job after a file was read:** picking another tile shows one inline strip under the tiles:
  `Switch to One-off pay? Your file is kept as a draft.` `[Switch]` `[Keep]`. Switch = save the draft, `resetFlow()`,
  set the new job, stay on step 1 → auto-advance. Never a browser dialog.
- **Changing an option on step 2 after a file was read** (pay month, balances-as-at date, leave types, covers-up-to
  date — the ones the server uses to read the file, F§C): the same file is read again by itself with the new option
  (the drop card shows `Reading your file…`). Topics and the new-employee pay scheme only shape the download, so
  changing them re-reads nothing.

### 4.3 The primary button, per step

| Step | Label | Enabled when |
|---|---|---|
| 1 | `Next: your sheet` | a job is chosen (choosing a tile also advances by itself after 220 ms) |
| 2 | `Upload a file to continue` (disabled) → `Next: match columns` / `Next: review changes` | a file has been read |
| 3 | `Show me the changes` (today's label) | no open refusal |
| 4 | today's `continueLabel` (`Continue` · `Continue without the N that need attention` · `Nothing to apply yet`) | today's `canContinue` |
| 5 | today's `applyLabel` (e.g. `Add 12 employees`, `Apply 38 changes`) | today's rule (F§I) |

Reading a file on step 2 moves on **by itself** as today (to step 3, or straight to step 4 for a Payobook sheet).
`Ctrl`/`⌘` + `Enter` presses the primary button on every step.

## 5. Step 1 — What to update

- Title `What are you updating?` · lead `One sheet does one job.`
- A `radiogroup` of tiles (§2.1). Tile: 38 px icon badge + title (Manrope 700 15 px) + one line (13 px muted).
  Hover: border `--p-light`, lift 1 px, shadow. Chosen: indigo border, `--p-soft` fill, solid indigo badge.
- **A tile that cannot be used** stays visible, dimmed, `aria-disabled`, with its reason as the one line (replacing the
  normal line), led by a 13 px icon:

| Case (today's flag, F§B) | Line |
|---|---|
| `new`: person may not hire (`!canHire`) | `lock` Needs permission to add employees |
| `oneoff`: `!oneoffInfo.available` | `info` No pay scheme has a one-off pay item yet |
| `leave`: `!leaveInfo.available` | `info` No leave type keeps a balance yet |
| `ytd`: `!ytdInfo.available` | `lock` Needs a payroll role |

- **A tile the person can use only to check a sheet** stays enabled and keeps its normal line; a small amber chip
  `Check only` sits after the title, with the reason in its tooltip and repeated on step 5 where it matters:
  `leave` + `!mayLeave` → "Setting them needs the HR officer role" (this exact sentence must stay in `updates_desk.xml`, F§N3); `ytd` + `!ytdInfo.may_send` → "Sending needs
  the Payroll Officer role"; `change`/`new` + `!canWrite` → "Applying needs the HR or Payroll Officer role".
- Arrow keys move between tiles (roving `tabindex`), Space/Enter chooses.

## 6. Step 2 — Your sheet

Title: `Your sheet for new employees` (job `new`) or `Your sheet: <job short name, lower case>`.
Lead: `Download it, fill it in Excel, bring it back.` Three blocks, top to bottom.

### 6.1 Options row (one card, one row; wraps on narrow widths)

| Job | Controls (label above each) | Defaults | Was |
|---|---|---|---|
| `new` | **Pay items of** — select: `No pay items`, then each pay scheme as `<name> · <n> pay items` | today's default | the fold's select (`joinerSheet.scheme`) |
| `change` | **Topics** — one chip per topic: tick box · label · count. Bank chip carries a small `lock` icon and the tooltip `Off unless you pick it, so a shared sheet carries no account numbers`. A topic the person can read but not change (`t.locked`) shows `lock` and the tooltip `You can read these but not change them` | all on except Bank (today) | the four topic cards |
| `oneoff` | **Pay month** — select (today's `oneoffInfo.months`, current one marked `(this month)`) | this month | month picker |
| `leave` | **Balances as at** — date · **Leave types** — one chip per type (tooltip = today's `leaveTypeLine`) | today's | date + type cards |
| `ytd` | **Figures cover up to** — date · a muted `Tax year <yyyy>` note beside it (today's `YtdStart` content, compacted; keep every control it has, F§A) | today's | `YtdStart` |

Errors and notes that today sit under these controls (`cutoverError`, `cutoverNote`, `monthNote`, `ytdCoversNote`,
`leavePolicyLine`) appear as ONE line directly under the row: rose with `alert` for an error, muted with `info` for a
note. With no topic or no leave type picked the line reads `Pick at least one.` and Download is disabled.

### Employee filters

On the four jobs that download employee rows, put **Show filters** below the lead. Opening it places the People filter panel between Prepare and the sheet options. At narrower container widths it stacks above the options. The panel includes employee search, searchable filter sections, counts and removable selections. **Hide filters** keeps the selections in effect. A fresh job starts with everyone in scope.

The preview and download use the same employee selection. Zero matches disables Download and leaves Upload available. Add new employees always downloads a blank sheet and has no people filters.

### 6.2 Counter

Right of the preview heading, one muted line: `<n> columns · <who>` where `<who>` is
`Headings only. One row per new person.` (`new`) or `<people count> people, filled with today's values.` (others;
people count = today's `people_count`). This replaces the "For whom / Everyone you can see (242)" block and the long
`downloadHint`.

### 6.3 The sheet preview — the hero moment

A card titled `Your sheet will look like this` with a miniature spreadsheet: one header row of the **real headings the
download will have**, in order, and two body rows.

- Headings come from data the screen already has, or one small read-only call — see F§L and handover §3.4. At most
  **9** headings are shown, then a muted `+<n> more` cell. For `change`: `Employee code`, `Name`, then the first two
  headings of each picked topic.
- Headings a row must have are marked with a rose `*` (`new`: Name, Team, Contract start — the real headings, F§D3). Foot line for `new`:
  `* Needed in every row. A wage gives the person a first contract.` Foot line for every other job:
  `Blank cell = no change. Type CLEAR to empty a value.` (for `oneoff` add `Amounts without a minus sign.`)
- Body rows: empty cells for `new` (it is a blank sheet); soft grey bars (skeleton, no shimmer) in every cell for the
  other jobs, meaning "filled in for you". No real names are fetched for the preview.
- **Motion:** when a topic, leave type or pay scheme changes, headings that appear fade and drop in 3 px over 250 ms,
  staggered 20 ms; the counter's number ticks to its new value. Nothing else moves.
- The table scrolls sideways inside its own box on narrow widths; the page never does.

### 6.4 Download and Upload (two cards side by side, 1 : 1.25)

**Download the sheet** — icon badge, title, the same `<who>` line, an outline button `Download` (it becomes a plain
button once a file has been uploaded, so the page has one clear next action). States:

| State | Shows |
|---|---|
| building | spinner in the button, label `Building…` |
| done | green chip `Downloaded. Fill it in, then upload it.` |
| truncated (today's `res.truncated`) | amber chip `<shown> of <total> people fit in one file. Do the rest in a second update.` |
| refused / error | rose line with today's message (`res.msg`) |
| may not export (`!canExport`) | button disabled; line `Needs permission to export employee records. Your own file still works.` |

**Upload the filled file** — dashed drop zone: icon badge, title, line `Drop it here. Excel or CSV, your own layout
works too.`, solid primary `Choose a file`. States:

| State | Shows |
|---|---|
| drag over | solid indigo border, `--p-soft` fill, line `Drop it to check it` |
| reading | title = today's `busyLine`, line `Nothing changes while it is read.`, indeterminate bar |
| error | rose icon, `That file cannot be used yet`, today's `state.file.error`, primary `Choose another file` |
| read (**new**) | a solid card: sheet icon · file name · `<rows> rows · <columns> columns` · ghost `Replace`; under it ONE chip — green `Payobook sheet. Columns matched for you.` or blue `Your own layout. Match the columns next.` |
| over 10,000 rows (`truncated`) | amber chip added: `Over 10,000 rows. Only the first 10,000 are used.` |

The "read" state is what the person sees when they come back to step 2 from a later step (today the zone is empty
again). `Replace` opens the file picker; the new file replaces the old one everywhere.

## 7. Step 3 — Match columns

- Title `Match your columns` · lead (one line, built from today's `matchCounts`):
  `<m> of <t> matched for you.` + amber `<k> need you.` when k > 0 + `Remembered next time.`
- **Rows that need the person, first** (a card, one row each): a column is in this group when its match is a best
  guess (`how === 'guess'`), it has no target and was not deliberately left out, it is a duplicate
  (`duplicateOf`), or it is part of the current refusal. Row layout, four columns:
  `your column (bold) + up to two example values (12 px, faint)` · `→` · the **Goes to** select (today's options and
  groups, unchanged) · status: today's chip (`chipOf`) + `Looks right` for a guess. The "What kind of value" column
  becomes a 12 px muted tag under the select and is shown only when today's `kindOf` returns a label.
- **Everything else, folded:** one card line `✓ <n> matched for you` with a chevron. Open, it lists the same row
  component (every row stays editable). A row the person changes moves to the top group with the chip
  `Chosen by you`. The fold opens by itself when there is nothing in the top group and the file is not a Payobook sheet.
- Above the list, only when present: the pay-scheme chips line (today's `matchSchemes`, label shortened to
  `Pay schemes found:`), the draft notice (§10), the 10,000-row chip.
- One muted line under the list (replaces the four long notes):
  - `change`/`new`: `Blank cell = no change. Type CLEAR to empty a value. Nothing is written until you apply.`
  - `oneoff`: `<today's oneoffMatchLead>` + ` Blank = no change. No minus signs. CLEAR takes an amount back.`
  - `leave`: `<leaveMatchLead>` + ` Blank = no change. Days, or hours where the type counts hours. Set once.`
  - `ytd`: `<ytdMatchLead>` + ` Blank = no change. No currency or minus sign. Months 0 to 12. CLEAR removes.`
- A refusal (`state.matchError`) shows as today, directly above the nav.
- Empty file / no columns: the card reads `No columns were found in this file.` with `Choose another file` (back to
  step 2).

## 8. Step 4 — Review changes

The grid and everything inside it (`UpdRow`, `UpdFixRow`, `UpdPersonFinder`, cell clicks, fix rows, paging, column
toggle) is **not redesigned and not re-coded**. Only what surrounds it changes:

| Today (top to bottom) | Now |
|---|---|
| Green note "This is a Payobook sheet… Change the matching" | Removed. The rail says `Done for you`; clicking step 3 is "Change the matching" |
| Summary sentence (`heroParts`) | Kept as the one headline (Manrope 700 19 px); the part about fixes in rose |
| Line under it (`identityLine`, `ignoredLine`) | Moved into the `Details` popover |
| "Add as new employees" card with a paragraph | One compact row: icon · `Add rows that match nobody as new employees` · sub-line · switch. Sub-line: `On because you chose Add new employees.` (job `new`) or `Each goes through new-hire approval.` Its full explanation is the tooltip. `newError` shows under it as today |
| "Rows match nobody" band | Kept (it is a problem list). Sub-line shortened: `Find the right person, or skip the row.` |
| Month / leave / year-to-date strips | Kept, as one chip row under the headline |
| "Pay schemes in this file" chips | Kept; label `Pay schemes:` |
| Three "lanes" tiles ("what happens to each kind of value") | Removed here. Column lane tags stay in the grid header; step 5 says what happens |
| Filter buttons | Restyled as stat pills with a coloured dot, **today's keys and labels** (F§H3): `Everyone n` · `With changes n` · `Needs attention n` · `Nothing to change n` (+ the off-scheme, `Starts later`, `Dated in the past` pills when present). Same behaviour |
| Legend (six swatches) | Into a popover opened by `ⓘ What the colours mean` (right end of the pills row). Popover also holds the old hint paragraph as three short lines: `Click a red cell to fix it here.` `Click a changed cell to leave it out.` `Grey = on file today, not touched.` (+ the off-scheme line when `rv.pay_items`) |
| Hint paragraph under the grid | Removed (now in the popover) |
| `attentionNote`, no-permission line | Kept, one line each |

**8.1 — the switch starts on for job `new`.** When the person chose `Add new employees` and the review opens
with rows that match nobody, the screen turns the switch on once (exactly what a click does today — `toggleNew` /
`judgeNew`, F§D), unless the person may not add employees or the server refuses, in which case the refusal shows under
the switch as today. The person can switch it off. For every other job it starts off, as today.

Headline examples: `12 new employees, ready to add.` · `38 values change for 21 people. 1 needs a fix.` Use today's
`heroParts` text; do not invent new counting.

## 9. Step 5 — Apply, and Done

Title `Name it and apply`. Blocks:

1. **Name this update** — one input (today's rules, today's placeholder).
2. **What will happen** — ONE list card; each row = 38 px icon badge · bold label · one muted line · an outcome chip.
   Under the card's label, one muted line: `<people> people · <values> values · <left out> left out` (today's three
   count tiles, as one line). Rows, each built from what the screen already works out:

| Row | Shown when | Muted line | Outcome chip (text = today's line) |
|---|---|---|---|
| each approval lane (personal / pay and contract / bank) | `change`/`new` with lanes | today's `laneValues` | green `Applied now` · blue `Goes to approval · <who>` · amber `A second person checks` · rose `Nobody can approve this` + today's way-out link |
| New employees | `newCount` | today's `joinerCount` | today's `joinerCardLine` |
| Pay scheme | `schemeCount` | today's `schemeCountLine` | today's `schemeCardLine` |
| One-off amounts | `oneoff` | `<n> amounts · adds <total> · takes <total>` | `Paid once in <month>` |
| Opening balances | `leave` | `<n> balances · <total>` (+ `· <n> through the absence policy`) | today's leave outlook line |
| Year-to-date figures | `ytd` | today's `YtdApply` totals | today's ytd outlook line |

   While an outcome is still being worked out the chip is a small spinner + `Checking…`.
3. **When it starts** — one card. `change`/`new`: segmented `Today` | `Pick a date` + the date input; the two "what
   waits" radio rows only when a future date is in play; today's `whenSummary` as one line; today's errors
   (`whenDateError`, `tooManyDatesLine`) in rose; today's `paidNote` as an amber line. Other jobs: one line with a
   calendar icon — `oneoff`: `Paid by the first <month> pay run, then gone.` · `leave`: `Leave already taken or asked
   for is not touched.` · `ytd`: `Covers up to <date>.`
4. **One reassurance line** (replaces the note boxes; `shieldCheck` icon, or `info` when it is a limit):

| Case | Line |
|---|---|
| `change` | `Undo any time from Past updates, unless a value was changed since.` |
| pay scheme changes present | add: `Pay scheme changes are changed back on each person's record.` |
| new employees present | `Adding a person cannot be undone here. To remove someone, end their employment.` |
| `oneoff` | `Cancel any time before a pay run takes them.` |
| `leave` | today's `leaveUndoLine`, shortened to one sentence |
| `ytd` | `Undo from Past updates, unless a finished payslip has used a figure.` |
| approval in play (any job) | add: `Nothing changes until it is approved.` |

5. A may-not-apply line (today's three variants) sits above the nav in place of the primary button, as today.

**Done** — a centred card: 62 px green ring with a tick that scales in (450 ms, slight overshoot), today's `doneTitle`
and `doneLine`, then today's lists (lanes, new employees, pay schemes, approval route, refused rows) in the same order,
restyled as "What will happen" rows; buttons as today (`Back to Updates`, `See the year-to-date figures`, `Undo…`).
The rail shows five ticks and is no longer clickable. Icon and tone of the ring follow today's rules (waiting = blue
clock, nothing changed = grey info, scheduled = indigo calendar).

## 10. Drafts, and coming back

- A draft is saved exactly as today (after a file is read, on every later step, on Close). `Saved as a draft` in the
  top bar replaces the line in the old step bar.
- The job is saved with the draft (F§F) so `Continue` reopens on the right job; an old draft without it opens as
  `change` (or the kind it has).
- The draft notice ("Continued from your draft, read again against today's records" + its list) keeps its place at the
  top of steps 3 and 4; its heading is shortened to `Continued from your draft. Checked against today's records.`

## 11. Ways in

| From | Lands on |
|---|---|
| Updates home → `New update` | step 1, nothing chosen |
| Updates home → a job tile (§13) | step 2, that job chosen (step 1 shows a tick and can be changed) |
| **Add employee → Bulk import** | Step 1 with all five jobs and no preselection. The back chip and Close return to Add employee. |
| Updates home → `Continue` a draft | the step the draft was on (today's rule) |
| Any other door that opens Updates today (F§E) | unchanged (the home) |

## 12. Copy deck — where every sentence of today's flow goes

| Today | Now |
|---|---|
| Lasting changes — "Job details, contracts, bank details and ongoing pay items. They stay until changed again." | Tile `Change existing people` — `Job, contract, bank, ongoing pay` |
| One-off pay items for a pay month — "A bonus, a one-time deduction, an overtime amount. Paid once, in that month's pay run." | Tile `One-off pay` — `Bonus or deduction, in one pay month`; "paid once" is said on step 5 |
| Leave opening balances — "How much leave each person still has on a date. Set once per person and leave type." | Tile line `What each person has left on a date`; "set once" in the step 3 note |
| Year-to-date figures before … — "Gross pay, tax and contributions so far this year, from the payroll used before. Set once, replaced or cleared later." | Tile line `Pay and tax from before <brand>`; the preview shows the figures |
| Attendance and timesheets — "Loaded on the Attendance screen, with its own checks." | Quiet tile — `Opens the Attendance screen` |
| "What do you want to update? Pick the topics. The sheet you download has exactly these columns, filled with today's values." | Label `Topics` + the preview + the counter |
| Topic card sub-lines ("Job Title, Department, Manager and 55 more") | The chip's count + the preview's headings; the full sentence becomes the chip's tooltip |
| Bank: "Left out unless you pick it, so a sheet you send around carries no account numbers." | Bank chip tooltip + `lock` icon |
| "Blank sheet for new employees — Headings only: name, team, contract start, wage and the pay items of a pay scheme. Fill one row per new person." | Job `new` + the preview + counter `Headings only. One row per new person.` |
| "Each row needs a name, a team that already exists and a contract start date. A wage gives the person a first contract." | Rose `*` on the three headings + foot line `* Needed in every row. A wage gives the person a first contract.` (a team that does not exist is caught on step 4 with a fix) |
| "For whom — Everyone you can see (242)" | Counter `242 people, filled with today's values.` |
| `downloadHint` (four long variants) | Counter + preview foot line |
| "Downloaded "x" with 242 people. Change what you need, save it, then drop it back here." | Chip `Downloaded. Fill it in, then upload it.` |
| "Drop your filled-in file here — Excel or CSV. Your own layout works too." | `Upload the filled file` — `Drop it here. Excel or CSV, your own layout works too.` |
| Match: "Each person's pay scheme is worked out for you, the same way a pay run does it." | `Pay schemes found:` + chips; the sentence is the label's tooltip |
| Match: the four note boxes | The one muted line in §7 |
| Review: hint paragraph + legend | `What the colours mean` popover |
| Review: new-employee paragraph | Switch row sub-line + tooltip (full sentence kept there) |
| Apply: "The name is how you will find this update later in Past updates." | Removed; the input's label says it. Done says `Find it in Past updates as "<name>".` when nothing else is said |
| Apply: three count tiles | One line `<people> people · <values> values · <left out> left out` |
| Apply: "What happens to each part" cards, month / leave / year-to-date cards, joiner and scheme cards | Rows of `What will happen` |
| Apply: "When do these changes start?" + two sentences | Label `When it starts` + `Rows with their own start date keep it.` / `Written on the day, by itself.` |
| Apply: note boxes about undo / cancel / approval | The one reassurance line (§9.4) |

Every new or changed sentence ships in English, Vietnamese and Indonesian (ledger R6). Sentences that are removed are
removed from the templates; do not leave them hidden.

## 13. The Updates home (small tidy, last phase)

Only two things change on the home; every list on it (drafts, new employees waiting, waiting for a pay run, coming up,
past updates, the approval switch) is untouched.

1. The five big tiles under the hero become the **same five job tiles as step 1** (same component, same one-line
   copy, same disabled reasons), plus the quiet Attendance tile. Pressing one opens the flow on step 2 with that job.
   The two generic tiles ("Download a ready-to-fill sheet", "Upload your own file") go: both are inside every job now.
2. Hero text: title unchanged; body one line: `Download a sheet, change it in Excel, send it back.`

## 14. States — nothing is a dead end

| Situation | What the person sees | Way out |
|---|---|---|
| Opening | Skeleton of the shell: five grey rail rows, title bars, one card | — |
| Could not open | Today's failure card | `Try again` (new) · `Back to Updates` |
| Job not available | Dimmed tile with its reason (§5) | Another tile |
| May not export | Download disabled with its line | Upload their own file |
| Download refused / failed | Rose line with the server's sentence | Change the option, try again |
| No topic / no leave type picked | `Pick at least one.`; Download disabled | Pick one |
| File cannot be read | Error state of the drop zone | `Choose another file` |
| File has no usable rows | Step 4 headline says so (today's text); primary disabled | `Back`, or `Replace` on step 2 |
| More than 10,000 rows | Amber chip on steps 2, 3, 4 | Second file |
| Columns need matching | Step 3, problems on top | Choose, or `Don't bring this column in` |
| Rows match nobody | Band on step 4 | `Find person…`, `Skip this row`, or the new-employee switch |
| Cells need a fix | Rose cells; pill `Needs attention n`; primary `Continue without the N that need attention` | Click the cell, or continue without them |
| Nobody can approve a part | Rose chip on its row + today's way-out link | The link |
| May check but not apply | Line in place of the primary button | Ask an administrator (the line says which role) |
| Sending | Primary shows a spinner; rail `Sending…`; nothing else clickable | — |
| Sending failed | Rose line above the nav with today's message; everything still there | Try again |
| Leaves mid-way | Toast `Kept as a draft. Continue it any time.` | Home → Continue |
| Switches job with a file read | Inline strip (§4.2) | Switch / Keep |

## 15. Motion, keyboard, access

- Motion has a job each time: step change (stage rise 280 ms), rail dot colour (250 ms), progress bar width (350 ms),
  preview headings (250 ms, stagger 20 ms), counter tick (300 ms), Done ring (450 ms), drop-zone hover (200 ms). No
  shimmer, no bounce elsewhere. `prefers-reduced-motion: reduce` turns all of it off.
- Keyboard: Tab order = top bar → rail → stage top to bottom → nav. Rail steps are buttons with `aria-current="step"`.
  Tiles are a `radiogroup` with arrow keys. Chips are `aria-pressed` buttons. `Ctrl`/`⌘`+`Enter` = primary.
  `Esc` closes a popover or the inline switch strip, never the flow.
- After a step change, focus goes to the stage's `h1` (`tabindex="-1"`), and the page scrolls to the top (today's
  `go()` does the scroll).
- Live regions: the review headline (`aria-live="polite"`), the drop zone while reading, the outcome chips on step 5.
- Focus ring: 2 px indigo, 2 px offset. Hit targets at least 36 px high. Colour is never the only signal (every
  state has an icon or a word).

## 16. Styling

Reuse the tokens the desk and the Add employee studio already use (F§J); add **no new colours**. New class names are
prefixed `pbu-fl-` (flow shell) so nothing collides with the existing `pbu-` rules that the grid and the home keep.

| Token | Value | Use |
|---|---|---|
| primary / hover / soft / light / dark | `#5A4BB0` / `#4A3D96` / `#EDEAF8` / `#CBC2EE` / `#241F52` | primary button, current dot, chosen tile, preview header ink |
| ok / ok-soft | `#2E7D4F` / `#E4F3EA` | done dots, green chips, Done ring |
| warn / warn-soft | `#B45309` / `#FDF1DD` | "need you", best guess, second person |
| err / err-soft | `#DC2668` / `#FCE7EF` | fixes, errors, required star |
| info / info-soft | `#2563EB` / `#E5EDFD` | approval chips, own-layout chip |
| ink / muted / faint / line / line2 / canvas / soft | `#1E1B2E` / `#64748B` / `#94A0B4` / `#E2E8F0` / `#EEF0F6` / `#F4F5FB` / `#FAFAFD` | text, borders, page, table ground |

| Element | Measure |
|---|---|
| Work area | grid `232px minmax(0,1fr)`, gap 28 px, max-width 1240 px, centred |
| Rail step | padding 9 × 10, radius 12; dot 26 px; title 14 px/600; status 12 px |
| Rail group heading | 11 px/600 uppercase, letter-spacing .09em, faint |
| Stage title / eyebrow / lead | Manrope 800 26 px (22 px under 560) / 11 px/700 uppercase .1em / 14 px muted, max 60ch |
| Card | white, 1 px line, radius 14 px; no shadow at rest |
| Tile | padding 15, gap 12; icon badge 38 px radius 11; grid 3 columns → 2 under 920 → 1 under 560 |
| Options row | padding 14 × 16; controls 38 px high, radius 10 |
| Chip (topic / leave type) | 38 px high, radius 10; tick box 17 px radius 5 |
| Preview table | 12.5 px; header fill `#F0EEF9`, ink primary-dark, 600; cells 7 × 12; ground `soft`; radius 10 |
| Download / Upload | grid `1fr 1.25fr`, gap 14; drop zone 1.5 px dashed `light`, fill `#FBFAFF`, min-height 168 |
| Match row | grid `minmax(0,1fr) 22px minmax(0,1.1fr) 200px`, padding 12 × 16 |
| Stat pill | 36 px high, radius 10; dot 8 px |
| "What will happen" row | grid `38px minmax(0,1fr) auto`, padding 13 × 16 |
| Status chips | radius 99, padding 3 × 9, 12 px/600 |
| Primary / other buttons | 38 px high, radius 10, 600; small 30 px radius 8 |
| Nav | sticky bottom, padding 12 × 0, fades into the page colour |

Type: Manrope (display) + Inter (body), as the studio. Icons: Lucide through the desk's icon helper (F§K); add a
missing glyph to the helper — never an emoji, never an image. One solid primary button per step. No gradients on any
surface (the nav's fade into the page is the only one). Scrollbars are left alone.

### Known differences between the prototype and this document (this document wins)

1. Prototype preview rows show sample names; the build shows grey bars (§6.3).
2. Prototype "matched for you" fold is a read-only list; in the build every row there is editable (§7).
3. Prototype grids and numbers are made up; the build uses the real review grid untouched (§8).
4. Prototype has a dark "Prototype" strip and pretend uploads; neither exists in the build.
5. Prototype preview for new employees shows a shortened heading list; the build shows the real headings (F§D3).
6. Prototype uses `calendar`; the build uses the desk's `calendarRange` / `calendarClock` where it does today.

## 17. Deliberately NOT in this build

- Any change to what a sheet contains, how a file is read, matched, checked, approved, applied, scheduled or undone.
- Any change inside the review grid: cells, fix rows, the person finder, paging, the column toggle.
- The year-to-date view (`YtdView`), the pay-run screens, the pay data file screens.
- The lists on the Updates home (drafts, waiting, coming up, past updates) beyond §13.
- New kinds of sheet, new columns, templates saved by name, an in-browser spreadsheet editor.
- Changing who may do what.

The prototype models one Country of Work selection with sample counts. The product uses the live shared filter panel and its full set of available sections.
