# HUDDLE DIRECTION, part A — build handover (Release 2a of "Huddle Next")

Written 2026-12-09 against `origin/19.1` at `2728e025c` (`pb_huddle` 19.0.7.0.0, file reading live on payobook).
Read with `HUDDLE_LEDGER.md` (rules R1–R14, owner decisions O1–O17, gotchas G1–G60 — all bind) and the
mock-up `docs/design/huddle-next-poc.html`: tab "Try it", **step 4 "The plan writes up"**, the **Gut check**
card in step 5, and the **big-screen frame** under the phone. Nothing else in the mock-up is this build.

**One sentence:** goals get a person and a number, Huddle spots goals in chat and in files, offers
wordings for the vision from the room's own material, shows the whole plan on one page, and asks each
founder one private question a week.

Part B (Ask remembers and reads files, search, "start with what you have") is a separate handover. Do not start it.

---

## 1. Scope

| # | Feature | On screen |
|---|---|---|
| D1 | A goal can have an owner, one number (what is counted, target, where it stands) and a link to a strategy point. All optional. | goal sheet; bar "3 of 5 pilot customers live" |
| D2 | Goal health, by plain rules (no AI) | tag "On track", "Slipping", "Quiet 12 days" |
| D3 | One coach line per goal, by plain rules; a suggested number only on tap | "No number yet" · **Suggest one** |
| D4 | Goal spotted in chat (a new card kind) and in files (a new row kind) | "Goal spotted" · avatars to pick the owner · **Not needed** |
| D5 | Draft the wording: three wordings for the vision, each showing what it drew on | "A sharper wording · 1 of 3" · **Use this** / **Another** / **Not now** |
| D6 | The plan on one page | Brief opens on it (phone); rail item "Plan" (wide) |
| D7 | Gut check: one private tap a week per goal | "Will we …?" **Yes / Not sure / No**; the room sees the spread only |

### Binding non-goals

- Ask history, Ask over files, follow-up questions, search, the empty-room start (all part B).
- Morning card, nudges, agenda, investor update (Release 3).
- More than one number per goal, number history or trend charts, sub-goals, weights, percent typed by hand.
- Wording suggestions for strategy points (vision only in this build).
- Any module other than `pb_huddle`. No new server package. payobook only.
- Requiring an owner or a number. **Owner ruling O17: both stay optional; Huddle only suggests.**

---

## 2. Owner rulings (2026-12-09, question cards)

| # | Ruling |
|---|---|
| O15 | Direction ships as two smaller releases: part A (this file), then part B. |
| O16 | Gut check is included. The spread is shown only in a way that cannot identify a person (rule in §5.7). |
| O17 | A goal's owner and number are both optional. No save is ever refused for lacking them. |

Still binding from earlier: the AI saves nothing by itself (R4); off the record, AI off, locked and forgotten
material never reach an outside call (R6, O11); no "Odoo" in anything a member sees (R1); plain words on
screen — say "goal", "number", "what you count"; never "OKR", "key result", "metric", "KPI", "objective", "pulse".

---

## 3. Verified facts (file:line at `2728e025c` — do not re-derive)

Paths are under `pb_huddle/`.

| Fact | Where |
|---|---|
| `pb.huddle.goal` has only `name`, `target_day`, `sequence`, `active` (+ item fields) | `models/memory.py:88-97` |
| Goal serialisation is the tuple in `ITEM_FIELDS['goal']`; `state`/`sync` follow it | `models/memory_api.py:9-17`, `:30-43` |
| `_op_goal_save(room_id, name, target_day, goal_id)` posts a system line on every save | `models/memory_api.py:204-209` |
| A task links to a goal with `goal_id`; goal progress is worked out in the browser as done / all tasks | `models/memory.py:22`; `static/src/app/memory.xml:23-25` |
| Strategy rows are re-created on every save (new `version`, old rows `current=False` and sent as `gone`); vision is exactly one row, text ≤ 200 | `models/memory_api.py:252-279` |
| Card kinds: `KINDS`; the chat reader's tool enum follows it; `vision` and `strategy` are kept through `_op_brief_save` | `models/capture.py:3`; `models/ai.py:25-32`; `models/capture_api.py:203-209` |
| The chat reader does not send goals to the AI | `models/ai.py:215-234` (`_read_material`) |
| Card validation lives in `_validated`; an unknown owner falls back to the author there (keep that for existing kinds) | `models/ai.py:236-282` |
| File reading: prompt `PROMPT`, kinds `date/owe/task/decision/clash`, validation in `models/doc_validation.py`, keep in `_op_doc_keep` | `models/doc_api.py:14`, `:297-331`; `models/doc.py:45` |
| The single file privacy check `_doc_readable` | `models/doc_api.py:73-87` |
| Doors: `_call_chat(room, kind, messages)` (max 900 tokens) and `_call_doc`; kinds must be in `AI_KINDS`, `TIMEOUT`, and (to be capped) `BUDGET` | `models/ai.py:138-180`, `:33`; `models/capture.py:4`; `consts.py` |
| Test 54 pins every provider call to a known door | `tests/test_capture.py` (`test_54_…`) |
| Brief page and its sections; goal list at the bottom of Brief; goal sheet fields | `static/src/app/memory.xml:78-99`, `:104-121` |
| Today's goal bars | `static/src/app/memory.xml:20-31` |
| Phone tabs and wide rail items | `static/src/app/huddle_root.js:70-86` |
| Capture card template (Keep / Change / Not needed) | `static/src/app/capture.xml:2-16` |
| Private per-member data precedent: `pb.huddle.profile` has no access row and is reached with sudo behind the API | `security/ir.model.access.csv`; `models/profile.py` |

---

## 4. Design bar

Verbatim from the owner: **"extreme WOW, intuitive, out-of-this-world experience, best in class"** — and
**concise: few words, one decision per step, key facts kept.** Hero moment of this build: on the big
screen, tapping a goal lights up the strategy point it serves and the tasks that serve it, and everything
else fades. Second moment: a goal Huddle spotted waits with four avatars, and one tap gives it an owner.
Every state is designed (empty, no number, no owner, AI off, AI resting, offline). No dead ends. No emoji.

---

## 5. Architecture

### 5.1 Goal fields (D1)

Add to `pb.huddle.goal` and to `ITEM_FIELDS['goal']`:

| Field | Type | Notes |
|---|---|---|
| `owner_id` | member, optional, `ondelete='set null'` | |
| `measure` | Char 60 | what is counted, in the team's words: "pilot customers live" |
| `target` | Float | optional; must be > 0 when set |
| `current` | Float | default 0 |
| `money` | Boolean | show the number with the room's currency sign and thousands separators |
| `number_at`, `number_by` | Datetime, member | last time the number was changed |
| `strategy_key` | Char | the stable key of a strategy point (§5.2), optional |
| `touched_at` | Datetime | set on any goal save, number update, or when a linked task is added, finished or re-dated |

`_op_goal_save` gains keyword arguments for the new fields (all optional, old callers keep working).
New op `goal_number(room_id, goal_id, current)`: any member; writes `current`, `number_at`, `number_by`,
`touched_at`; one system line "Maya updated ‘Launch the pilot’: 4 of 5". The plain goal edit keeps its
existing system line.

Progress shown everywhere: when `target` is set → `min(100, current / target)`, label
"3 of 5 pilot customers live" (money: "$120,000 of $500,000"). Otherwise the existing done / all tasks bar.
A goal with neither shows no bar, only its coach line.

### 5.2 Stable strategy keys

Strategy rows are replaced on every save, so a goal cannot point at a row id. Add `key` (Char) to
`pb.huddle.brief`, serialise it, and in `_op_brief_save` keep `row.get('key')` when it is one of the
current keys, else mint a new one (uuid4 hex). The strategy editor sends each row's key back unchanged.
Deleting a point leaves goals with a `strategy_key` that matches nothing: treat as unlinked, do not clean up.
Migration: give every current strategy row a key in a `post-migrate` script.

### 5.3 Health and coach line (D2, D3) — plain rules, computed on the server and serialised

`health`: `slipping` when the target day has passed and the goal is not complete, or a linked open task is
late; else `quiet` (+ `quiet_days`) when `touched_at` is more than 14 days old; else `on_track`. A goal whose
number has reached its target, or whose tasks are all done, is `done`.

`coach` (first that applies, one only): `no_number` when there is no target and no linked task;
`no_owner`; `no_day`. Text: "No number yet", "Nobody owns this yet", "No day yet". Each is one grey line
with one action (**Suggest one** / avatars / a date field). Never a block, never more than one line.

**Suggest one** (number only): op `goal_suggest(room_id, goal_id)` → one `_call_chat` of a new kind `plan`
(add to `AI_KINDS`, `TIMEOUT['plan']=40`, `BUDGET['plan']=20`). Material: the goal name, target day, the
names of the other goals, the current strategy titles. Answer JSON `{"measure": "...", "target": 5}`;
validate (measure ≤ 60 letters, target a positive number below 1e9), return it without saving. The sheet
shows "Try: 5 pilot customers live" · **Use this** / **Write my own**. AI off or resting → the button is
not shown; the line still is.

### 5.4 Goal spotted (D4)

**In chat.** Add `'goal'` to `KINDS`. Add `measure` (Char) and `target` (Float) to `pb.huddle.capture`
and to the tool schema. Prompt additions to `READ_PROMPT`: a goal is an aim the team commits to with a
result that can be counted or a clear end state; it is not a single job (that is a task); at most one goal
per message; set `owner` only when the speaker names who will own it; copy the number and what it counts
if stated. Send the existing goals in `_read_material` (`'goals': {f'g{id}': name}`) and tell the model
not to repeat one. In `_validated`: for `kind=='goal'` the owner is the named member or EMPTY (do not fall
back to the author); drop a goal whose normalised text equals an existing goal; target must be positive.
Keep: `_keep_capture` branch → `_op_goal_save(..., owner_id, measure, target, target_day, source_message_id)`.

**In files.** Add `'goal'` to the find kinds, to `PROMPT` and to `doc_validation`: at most 2 per file,
same quote proof as every other row, sorted after decisions, `ticked` only when the file names a member
as owner (otherwise unticked — picking the owner on the row ticks it). `_op_doc_keep` creates the goal.
G60 notes the test corpus has two sales goals this release must now find ("10 paying customers by
31 March 2027", "50 paying customers by December 2027" — the second has a month only: keep the goal, no day, G59).

**Card.** "Goal spotted" · the text · "10 paying customers · by 31 Mar" · row of member avatars
("Who owns it?") + **Nobody yet** + **Not needed**. Tapping an avatar keeps the goal with that owner;
**Nobody yet** keeps it without one. **Change** opens the goal sheet pre-filled. One tap, like every card.

### 5.5 Draft the wording (D5)

Capture the stated vision when a file is read: add `vision` (Char 200) and `vision_place` to
`pb.huddle.doc`; the file prompt already may return a one-sentence vision — store it only if it passes
the same quote proof against its place. Cleared by `doc_forget`.

Op `vision_suggest(room_id)` → one `_call_chat` kind `plan`, any member. Material (all through the
existing private filters): the current vision and strategy, agreed decisions (≤ 20), goal names, every
readable doc's `vision` and `summary` (≤ 10 docs, newest first, `_doc_readable`), and nothing from chat
messages. Answer: `{"wordings": [{"text": "...", "used": ["doc12", "d7"]}, …]}`, exactly three.
Validate: text 20–200 letters, different from the current vision and from each other, `used` keys must be
ones that were sent (drop unknown keys; a wording with no valid key is dropped). Fewer than two left →
"Nothing sharper to offer yet. Share your deck or plan in Chat." Return them; store nothing server-side.

Screen: under the vision, when the room has at least one readable file or three agreed decisions, a quiet
link **Suggest wording**. It opens in place: "A sharper wording · 1 of 3", the wording, source chips
(file chips open the stored passage through the existing passage sheet; decision chips open the decision),
**Use this** (calls the existing `_op_brief_save('vision', …)`, so wording history works unchanged),
**Another**, **Not now**. Thinking state: the three dots already used on Ask. AI off / resting: link hidden.

### 5.6 The plan on one page (D6)

A new place `plan`. No new data.

- **Wide (≥ 1024):** rail item "Plan" (icon `target`) after Today. Three columns: "Where you are going"
  (vision block, then strategy points), "Goals" (cards: name, number line, bar, owner avatar, health tag,
  gut-check spread when allowed), "Next tasks" (open tasks linked to any goal, soonest first, max 8, then
  "All tasks"). Tap a goal → its strategy point and its tasks get the highlighted outline, everything else
  drops to 40% opacity; tap again to clear; Escape clears. The right Numbers panel stays as it is.
- **Phone / tablet:** Brief opens on "Plan" as the first of a chip row **Plan · Decisions · Minutes ·
  Files · Parking lot** (the existing Brief sections become chips; one section visible at a time — this
  also fixes the long scroll). Plan stacks: vision (+ Suggest wording), strategy titles, goals (same card).
  No highlighting on the phone; tapping a goal opens its sheet.
- Goal sheet: name, owner (avatars + "Nobody yet"), the number (what you count / target / so far, with
  **Update the number** as the first action when a target exists), day, strategy point (select, "None"),
  its tasks, the coach line. Add goal moves to the Goals head on the Plan.
- Empty states: no vision → "Say where you are going, in one line." + **Write it**; no goals →
  "No goals yet. Say one in Chat and Huddle will spot it." + **Add a goal**.
- Today's goal bars (`memory.xml:20-31`) use the new progress rule and show the health tag.

### 5.7 Gut check (D7)

Model `pb.huddle.pulse`: `room_id`, `goal_id` (cascade), `member_id` (cascade), `week` (Date, the Monday
in the room's time zone), `answer` (`yes`/`unsure`/`no`); unique `(goal_id, member_id, week)`.
**No access row, no record rule that lets a member read it, never in `state`/`sync` as rows** (profile
precedent). Removing a member deletes their answers.

Ops: `pulse_answer(room_id, goal_id, answer)` (upsert for this week); the goal serialisation gains, per
viewer, `pulse_mine` and `pulse_room`:

| Situation this week | `pulse_room` |
|---|---|
| 4 or more members have answered | counts `{yes, unsure, no}` → "3 yes · 1 not sure" |
| fewer than 4 answered, and every active member has answered | `all_yes` → "Everyone says yes", else `mixed` → "Not everyone is sure" |
| otherwise | `waiting` → "2 of 3 answered" |

Counts are never sent when fewer than four people answered. Changing your answer is allowed all week.
Because the value is per viewer, send goals' pulse fields through a small `pulse` map in `state` and a
`_change(goal)` poke to the room after each answer (the poke carries no answer).

Screen: on Today, one card "Gut check · private" from Monday, for the goal with the nearest target day
that the member has not answered this week (one goal at a time; the next appears after answering; at most
three a week; goals that are done are skipped). Question: "Will we {goal name, lower-cased first letter}
by {day}?" or without the day. Buttons **Yes / Not sure / No**. After the last one: the spread line and
"The room sees this spread. Never who said what." No alert, no badge, no reminder — if ignored it simply
waits. The spread also shows on the goal card on the Plan.

---

## 6. Safety rails (each one is tested)

1. Nothing is saved by the AI: a spotted goal exists only after a member's tap; a wording only after **Use this**; a suggested number only after **Use this**.
2. A goal's owner comes from the message or file, or from a member's tap — never the author by default.
3. File goals carry the same quote proof as every file row. No proof, no row.
4. `vision_suggest` and `goal_suggest` read only through `_records`, `_doc_readable` and the room's `ai_on`; no chat message text is sent by either.
5. Gut-check answers are readable by nobody but the server; counts appear only at four or more answers; an administrator who joins sees only what a member sees.
6. Budget: kind `plan`, 20 calls per room per day; over it the two suggestion controls disappear and nothing breaks.
7. No save is refused for a missing owner or number (O17).
8. Chat never waits (R5): both suggestion ops are their own requests with a visible thinking state and a "Try again" on failure.

---

## 7. Tests (`tests/test_direction.py`, numbers 141–170; AI mocked like `tests/test_docs.py`)

| # | Case |
|---|---|
| 141 | Goal saves with no owner and no number; with each alone; with all fields. Old `goal_save` call shape still works |
| 142 | `target` zero or negative is refused; `current` above target shows 100% |
| 143 | `goal_number` by any member writes who and when, sets `touched_at`, posts one system line; a non-member is refused |
| 144 | Progress rule: number when a target exists, else tasks, else none |
| 145 | Strategy keys survive a save that reorders points; a new point gets a new key; a removed point leaves the goal unlinked without error; the migration keys existing rows |
| 146 | Health: slipping (day passed; late linked task), quiet at 15 days, on track, done |
| 147 | `touched_at` moves when a linked task is added, finished, re-dated |
| 148 | Coach: one line only, in the stated order |
| 149 | `goal_suggest` returns a validated suggestion and saves nothing; bad JSON, huge target, long text → nothing offered |
| 150 | Chat reader: a goal card is created; at most one per message; a duplicate of an existing goal is dropped; existing goals are in the material |
| 151 | Chat goal with no named owner has an empty owner (not the author); with a named member it has that member |
| 152 | Keeping a goal card with an avatar, with "Nobody yet", and through Change creates the goal with `source_message_id` |
| 153 | Existing card kinds still fall back to the author as before (regression) |
| 154 | File reader: goal rows pass quote proof, at most 2, unticked without an owner; `doc_keep` creates the goals; a month-only date gives no day |
| 155 | `doc.vision` is stored only with a proven quote and is cleared by `doc_forget` |
| 156 | `vision_suggest` material contains no chat text, no private or forgotten doc, no record whose source is off the record |
| 157 | `vision_suggest` drops wordings equal to the current vision, duplicates, over-long text and unknown `used` keys; fewer than two left → the empty answer |
| 158 | **Use this** goes through `_op_brief_save` and the wording history shows the old vision |
| 159 | Budget: the 21st `plan` call of the day is refused and the serialised room says suggestions are resting |
| 160 | Test 54 still lists every provider call (no new door: `plan` uses `_call_chat`) |
| 161 | Gut check: one answer per member per goal per week; changing it updates; week boundary follows the room's time zone |
| 162 | `pulse_room`: 4 answers → counts; 3 of 3 all yes → `all_yes`; 3 of 3 mixed → `mixed`; 2 of 3 → `waiting`; 3 of 5 → `waiting` (never counts) |
| 163 | No pulse row and no other member's answer appears in any `state`, `sync` or goal payload (assert on serialised JSON for two different members) |
| 164 | Removing a member deletes their answers; removing a goal deletes its answers |
| 165 | A non-member and a not-yet-joined administrator get nothing from any new op |
| 166 | `state` for a room with 200 goals and 2,000 pulse rows stays one query per kind (no per-goal query for pulse) |

Browser walks (Chrome, 390×844 and 1440×900, console clean, contrast ≥ 4.5:1):
W8 say a goal in chat → "Goal spotted" → tap an avatar → it is on the Plan with its owner.
W9 open the goal → "No number yet" → **Suggest one** → **Use this** → **Update the number** → bar moves.
W10 share the pitch-deck test file → goal rows unticked → pick an owner → Keep → on the Plan.
W11 **Suggest wording** → **Another** twice → open a source chip → **Use this** → history shows the old one.
W12 wide: tap a goal → strategy point and tasks light up → Escape clears. Phone: Brief chips, one section at a time.
W13 gut check as four DEMO members → spread appears at the fourth answer; as three → "2 of 3 answered", then "Everyone says yes".
W14 AI off for the room → no suggestion controls anywhere, everything else works. Offline → the Plan shows saved state.

**Live check (real AI, private copy, DEMO room, invented material only):** the ten `filetest/` files
again (goal rows expected from the pitch deck: 2), five chat messages that state a goal and five that do
not, three `vision_suggest` runs, three `goal_suggest` runs. Report counts, and paste the nine wordings
offered so the owner can judge the tone. Mind G57: the day's file budget.

---

## 8. Release

- `pb_huddle` only, version `19.0.8.0.0`, payobook only: `DBS=payobook tools/release.sh normal pb_huddle`;
  then confirm Huddle is still absent from the other four databases.
- AGENTS.md rules: release hours, `docs/deploy/PENDING.md` row at the start, private clone for testing.
- Migration: strategy keys; `touched_at` = the goal's `write_date`. Nothing else.
- One release: server and screens together.

## 9. Report back (append to `HUDDLE_REPORT.md`)

1. Test counts (whole suite + 141–166) and walks W8–W14 with what was seen.
2. The live-check counts and the nine wordings.
3. Deviations with reasons; new gotchas appended to the ledger (G61+).
4. How the Brief chip row reads on a 390-wide phone (does five fit without scrolling; if not, what you did).
5. Self-score against §4, and the one screen you would still tighten.
6. The payobook-only check and the release NOTE line.
