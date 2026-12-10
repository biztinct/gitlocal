# HUDDLE — Calm, Plan from files, Alerts for everyone (P9–P11)

Designer: Claude, 2026-12-10, from a study of the first real room on payobook (5 members, 73 messages,
7 files) at `pb_huddle` 19.0.8.2.0, commit `500f5df63`. Builder: Codex.
Read `HUDDLE_LEDGER.md` first (rules R1–R14, decisions O1–O22, gotchas G1–G72). This file is binding.

Three releases, in this order, each released on its own to **payobook only**:

| Phase | Release | Version | One line |
|---|---|---|---|
| P9 | Calm and correct | 19.0.9.0.0 | No repeated or wrong suggestions, quiet chat, right clock, time on tasks |
| P10 | Plan from files, several owners | 19.0.10.0.0 | A planning slide becomes strategy, goals, tasks with a lead and helpers |
| P11 | Alerts for everyone | 19.0.11.0.0 | Per-person clock, one morning note, reminders, email fallback |

## 0. Non-goals (binding)

- Ask over files, Ask memory, chat search, empty-room start (Direction part B) — not here.
- No new server package, no new AI account, no change outside `pb_huddle` (docs and PENDING excepted).
- The AI still saves nothing by itself (R-rule, O19). Every record needs a member's tap.
- Never post, edit or delete anything in a real room on payobook. All checks use invented DEMO rooms on the
  private copy. Do not copy real room content (messages, names, files) into the repository, tests or reports.
- The word "Odoo" never appears in anything a member can see or receive (screens, alerts, emails, translations).
- `pb_huddle` never goes to `payobook_template`, `p0clone`, `rize`, `sudima`. Never `abm`.

## 1. What the live room showed (do not re-derive)

Names below are stand-ins. The patterns are exact.

| # | Observed | Cause (file:line at `500f5df63`) |
|---|---|---|
| F1 | One task ("Implement DEMO payroll", already finished) was proposed again from 6 later messages, including "Hello" and "Welcome Lan". | `ai.py:232` puts the 12 earlier messages in `context`; the model extracts from them. `ai.py:233` lists only **open** tasks, so a finished task is unknown. Dropped cards are never supplied. |
| F2 | One meeting became 5 saved tasks; one catch-up became 3. | Duplicate check is exact text only: `ai.py:296-300`, `capture_api.py:84-87`. `_op_task_save` (`memory_api.py:87`) has none. |
| F3 | A joke by member A got four `done` cards for member B's tasks; the sample line "Pricing page draft is done" closed two unrelated real tasks. | `ai.py:285-289` accepts any open task key. No check that the subject mentions the task or that the author owns it. `capture_api.py:90` auto-finishes when author = owner. |
| F4 | 40 of 73 chat rows are system lines. | `api.py:66` `_system` writes a row for every save; `huddle_root.xml:60` renders each. A kept card also shows its own chip, so the line is an echo. |
| F5 | A typed planning slide (9 headed boxes each with people, one marked "(L)"; 7 numbered actions; a revenue target) → "I read it · nothing to keep", while the summary said "a set of actions and goals". | `doc_api.py:14-52` is a contract prompt ("ignore vague aspirations", "at most two goal rows"); `doc_validation.py:121` needs a 12-character quote; `:193` caps goals at 2; `:214` caps rows at 7; no strategy kind; owner needs the name inside the quote (`:185`). |
| F6 | A reply to the file saying "generate actions and goals from this file" became an `idea` card. | The chat reader never sees file content and has no way to ask for a re-read. |
| F7 | "Due today" alerts for a 2 pm meeting arrived mid-afternoon. | Room `tz` was `Europe/Brussels`: `api.py:113` defaults a new room to the **company partner's** tz. `push.py:207` fires once at 09:00 room time. Tasks have no time. (The live room was set to `Asia/Ho_Chi_Minh` by hand on 2026-12-10.) |
| F8 | 3 of 5 members have a phone subscription. One goal owner has never opened the room and has no channel at all. | `alerts.js:20` shows the prompt once, on the second visit, only in the standalone page. No email fallback. `push.py:146` silently skips a present member (no in-app notice). |
| F9 | One member got 5 separate "due today" pushes in one minute. | `push.py:215-217` sends one alert per task. |
| F10 | One owner per task and goal; strategy rows have none. | `memory.py:20`, `memory.py:96`, `memory.py:123`. |
| F11 | The three "Try:" sample chips stay in a busy room. | `huddle_root.js:90`, `huddle_root.xml:93`. |

## 2. P9 — Calm and correct (19.0.9.0.0)

### 2.1 Shared helper: `similar(a, b)` — new file `models/similar.py`

Pure functions, no ORM. Used by the chat reader, the file reader, keep, and Tidy up.

- `tokens(text)`: `norm()` (clone from `doc_validation.py:97`), strip punctuation, drop stop words
  (`the a an to of on in at for with and by our we i my`), drop time words (`today tomorrow tonight` weekday
  and month names, `am pm`, time-zone words such as `vietnam sydney time`, anything matching a date or clock
  pattern), stem crudely (`-ing`, `-ed`, `-s`, `-es` removed when the stem keeps ≥ 3 letters). Return a set.
- `similar(a, b)`: false when either set has < 2 tokens, or when both contain digits-only tokens and those
  differ. Otherwise true when one set ⊆ the other, or Jaccard ≥ 0.6.

Must hold (test 201): "Attend Pillar 3 - Planning Meeting at 2 PM Vietnam Time" ~ "Attend Pillar 3 - Planning
Meeting" ~ "Plan the Pillar 3 meeting"; "Catch up with Lan on Pillar 6" ~ "Catch up with Lan on Pillar 6,
operations standardisation"; "Pillar 3 meeting" ≁ "Pillar 6 meeting"; "Call the bank" ≁ "Call the lawyer".

### 2.2 Chat reader (`ai.py` READ_PROMPT, TOOL, `_read_material`, `_validated`; `capture_api.py:_read_message`)

1. **Evidence.** Every capture carries `evidence`: 6–200 characters copied verbatim from the **subject**.
   Server check = normalised substring of the subject body (voice: `text_spoken` or `body`). No match → drop
   the capture. Precedent: `checked_quote` (`doc_validation.py:119`). Works for any language. Add `evidence` to TOOL.
2. **Context is for understanding only.** `context` = the replied-to message (if any) plus the 3 messages
   before the subject, 300 chars each. Prompt: "Context only resolves who and what the subject refers to.
   Never return a capture whose evidence is not in the subject."
3. **Handled list.** Add `handled`: names of tasks done in the last 14 days and texts of captures answered
   (kept, dropped, void, lapsed) in the last 14 days, 60 max. Prompt: "Never suggest anything on tasks, dates,
   goals or handled."
4. **Server duplicate guard** in `_validated` for task/date/goal/idea: drop when `similar()` to an open task,
   a task done ≤ 14 days ago, an upcoming event, a current goal, or any capture of the same kind created ≤ 14
   days ago in the room (any state). Exception: the subject contains an explicit re-ask (`again`, `another`,
   `redo`, `reopen`) → allow.
5. **Done rule.** A `done` card needs all of: evidence; author is the task's lead or a helper (P10; in P9 the
   owner); at least one non-trivial token of the task name in the subject's tokens (English or `body_en`);
   a finishing word in the subject (`done|finished|completed|sent|shipped|closed|sorted|submitted|wrapped up`)
   not preceded within 3 words by `not|n't|never|almost|nearly`. At most one `done` per message. For a subject
   whose `language_code` is not `en`, skip the two word checks only if `body_en`/`text_en` is empty.
6. **Meeting = date.** Prompt: "A meeting, call or appointment with a stated day is a date, with time HH:MM if
   stated. Never return both a date and a task for the same thing." Server: within one message, drop a task
   that is `similar()` to a date.
7. **Author's day.** "today" in the material = the author's local date (`member.user_id.tz`, fallback
   `room.tz`). New `ai._today_for(member)`. Budget days stay on `room.tz` (`ai.py:80`).
8. Cap stays 4 captures per message.

### 2.3 Keep guard (`capture_api.py:_keep_capture`, `memory_api.py:_op_task_save`)

Keeping a task card when a `similar()` **open** task exists and `values.get('anyway')` is not `True`:
return that task (`result_id` = existing), create nothing, write no system line. The card reads
"Already on the list" with **Open it** and a quiet **Add anyway**. Manual add in Tasks: same check, inline
note "Looks like ‘…’. Add anyway?".

### 2.4 Quiet chat

- New field `message.sys_kind` (Char) set by `_system(actor, body, sys_kind=None)`. Values: `task_add`,
  `task_done`, `task_change`, `task_remove`, `goal`, `date`, `decision`, `idea`, `brief`, `member`, `other`.
  Pass it at every `_system` call site (`grep -n "_system(" models/`).
- **No echo:** when a save comes from a card or file keep, do not write the system line. Context flag
  `huddle_from_card`, same seam as `huddle_keep_file_batch` (`doc_api.py:307`). Member join/leave lines stay.
- **Fold:** the thread renders a run of ≥ 3 consecutive system rows (no text/voice/card between) as one line,
  e.g. "Arjun finished 4 tasks · Maya added 2" built from `(author, sys_kind)` counts; rows without
  `sys_kind` count as "updates". Tap expands in place. Unread logic (`huddle_root.js:693`) unchanged.
- **Samples:** show the "Try:" chips only while the room has fewer than 5 text/voice messages (F11).

### 2.5 Clock and time

- `api.py:113`: new room tz = client-supplied browser zone (`Intl.DateTimeFormat().resolvedOptions().timeZone`,
  validated against `pytz.all_timezones_set`) → `self.env.user.tz` → `'Australia/Sydney'`. Never the company's.
- Room sheet shows the clock in words ("Room clock: Ho Chi Minh, 2:05 pm now").
- `task.time` Char `HH:MM`, optional (precedent `event.time`, `memory.py:59`; validation regex `ai.py:283`).
  A task card with a time keeps it. Shown as "Thu 10 Dec · 2:00 pm". Add to `memory_api.py:11` field list and
  `_op_task_save`.

### 2.6 Tidy up (Tasks screen)

A quiet link "Tidy up (3 look alike)" appears when open tasks form `similar()` groups. The sheet lists each
group; **Merge** keeps the oldest, moves `goal_id` if the kept one has none, archives the rest
(`active=False`), writes one system line (`sys_kind='task_change'`). Admin or the lead of every task in the
group may merge. New op `task_merge(room_id, keep_id, other_ids)`.

### 2.7 Tests 201–222 and walks W20–W24

201 similar() table above · 202 evidence missing → no card · 203 evidence present in context only → no card ·
204 finished task is not re-proposed · 205 dropped card is not re-proposed within 14 days · 206 re-ask word
allows it · 207 near-duplicate of an open task dropped · 208 done without task word → no card · 209 done by a
non-owner → no card · 210 "not done yet" → no card · 211 two done candidates → one card · 212 meeting with a
time → date with time, no task · 213 author tz decides "today" (author 23:30 vs room next day) · 214 keep on
similar open task returns the existing id, no new row, no system line · 215 `anyway` creates · 216 kept card
writes no system line; manual add writes one with `sys_kind` · 217 room create uses the browser zone, rejects
an invalid one, never the company's · 218 task time saved, validated, serialized · 219 `task_merge` rights and
result · 220 non-English subject with evidence keeps working · 221 context is at most 4 messages and includes
the reply target · 222 replay: the stand-in script of F1–F3 (12 messages) yields 0 repeats and 0 wrong `done`.

W20 send the F1 script in a DEMO room: no repeated card. W21 "Pricing page draft is done" with no such task:
no card. W22 a run of 6 notices shows as one line and expands. W23 keep a look-alike: "Already on the list".
W24 Tidy up merges three look-alikes. Both widths (390×844, 1440×900), clean console.

**Real-AI check (DEMO room, private copy):** replay a 25-message invented script that mirrors F1–F3 three
times. Pass = 0 repeated suggestions, 0 wrong `done`, and ≥ 8 of 10 planted new commitments still caught.
Report the numbers.

## 3. P10 — Plan from files, several owners (19.0.10.0.0)

### 3.1 A lead plus helpers (O20)

- `task.owner_id` stays (required) and **means lead**. Add `helper_ids` Many2many `pb.huddle.member` on
  `pb.huddle.task`, `pb.huddle.goal`, `pb.huddle.capture`, `pb.huddle.find`; add `owner_id` + `helper_ids` on
  `pb.huddle.brief` (strategy rows only). A helper is never also the lead. Removing a lead from the room
  promotes the first helper; with none, a task goes to the remover (existing rule), a goal/strategy to nobody.
- Save ops take `helper_ids` (list of member ids, max 8, each through `_person`, `memory_api.py:61`).
  Add to the serializer lists (`memory_api.py:11-14`) and to `_ser_capture` / `_op_doc_found`.
- **"Mine" = lead or helper** everywhere: Today, the "open for you" ring, "Who is on track", `ask.py:79`,
  `memory_api.py:321`, done rights (`capture_api.py:90,116`), alert targets (P11). One helper function
  `_mine_domain(member)`; do not scatter `'|'` domains.
- People picker (one component, used by task, goal, strategy sheets and by cards/rows): tap faces; the first
  tapped is the lead and wears a small "Lead" tag; tap the tag on another face to move it. Lists read
  "Lan (lead), Ash, Nhung". Chips show up to 3 stacked avatars then "+2".
- Chat reader: `owner` becomes `owners` (member keys, lead first). The named-owner rule applies to each name.

### 3.2 The file reader learns plans

1. Reply gains `doc_type`: `contract | plan | report | other`, and `legible`: `clear | hard` (photos).
2. **Plan rules** (when `doc_type == 'plan'`, or forced by "Look again"): headed boxes, pillars, workstreams or
   themes → kind `strategy` (title = heading ≤ 60 chars, text = its bullet words joined, ≤ 200); numbered or
   bulleted actions → `task`; a stated number with a period ("5K in Jan, 100K by year end") → `goal` with
   `target` and `measure`. The "ignore vague aspirations" line does not apply to plan files.
3. Limits for plan files: 9 strategy, 6 goals, 12 tasks, 24 rows in all; the sheet shows 10 and "Show 14 more".
   Other files keep today's limits.
4. Quote: minimum 3 characters for plan files and photos (was 12). Photos keep `place == 'photo'`.
5. `people`: for each row the printed names next to it, in order, with `lead: true` on the one marked
   "(L)", "lead" or "owner". Server matches each name to a member by any name word (precedent `named_owner`,
   `doc_validation.py:65`); matched → lead/helpers; unmatched → `find.unknown_names` (Char, comma list, ≤ 120).
   The name no longer has to sit inside the quote for plan files; it must be in the reply's `people` for that row.
6. Ticked by default (O19): every row is ticked except money-caution rows and rows from a photo marked `hard`.
   A task with no matched person shows lead "You" (the keeper), as `doc_api.py:341` already does on keep.
7. Keep: `strategy` rows append through `_op_brief_save` (precedent `capture_api.py:208-213`) with owner and
   helpers; the primary button reads "Keep 14". One system line for the whole batch (existing batch seam).
8. Unknown names render as grey chips "Dat · not in this room"; tapping opens the existing Room QR / invite sheet.
9. Vision from a photo is allowed (today `doc_api.py:237` passes `photo=False`).
10. **Honest empty state:** with zero rows the sheet says "Nothing I could turn into goals or tasks." and the
    summary is shown without the words goals/actions/tasks if no row survived (strip the sentence that has them).
11. **Look again:** every read file's sheet has "Look again for goals and tasks" (sender or admin; max 2 per
    file per room day; counts against the `doc` budget). It re-reads with plan rules forced and replaces only
    rows still `new`. Files already read with nothing kept get the same button — no automatic re-read.
12. **Asking in chat:** TOOL gains boolean `file_request` = the subject asks Huddle to pull goals, tasks,
    actions or strategy from a file. When true and the subject (or its reply target) has exactly one readable
    doc, call the Look-again path for it and create no capture for that request. The file card shows
    "Looking again…" then the new count.
13. `consts.py` BUDGET `doc` 30 → 60.

### 3.3 Tests 231–252 and walks W25–W29

231 helper fields saved/serialized on all five models · 232 helper cannot equal lead; max 8 · 233 "mine"
includes helpers in Today, ring, track, Ask · 234 helper may finish a task · 235 lead leaves → first helper
leads · 236 chat reader returns two owners, lead first · 237 plan reply → strategy/goal/task rows within the
new limits · 238 3-character quote accepted for a plan file, refused for a contract · 239 "(L)" sets the lead ·
240 unmatched names land in `unknown_names`, never as members · 241 rows ticked by default; caution and
`hard` photos unticked · 242 keep strategy with owner + helpers appends to the current strategy · 243 photo
vision accepted · 244 empty read hides the misleading summary sentence · 245 Look again: rights, cap of 2,
budget counted, kept rows untouched · 246 `file_request` on a reply triggers the re-read, no idea card ·
247 two docs on the message → no re-read, normal reading · 248 forgotten/locked file refuses Look again ·
249 contract file behaviour unchanged (Release 1 suite still green) · 250 keep-all writes one system line ·
251 `_records` privacy filter (`ai.py:210`) covers helper-owned rows · 252 budget 60.

W25 upload the DEMO planning slide: ≥ 20 rows offered, ticked, "Keep N" saves; Plan shows strategy, goal and
tasks with leads. W26 change the lead on a row before keeping. W27 unknown name chip opens the invite sheet.
W28 reply "make goals and tasks from this file" to an old empty file. W29 add two helpers to a task in Tasks;
each helper sees it under Today.

**Real-AI check:** build an invented DEMO slide image with the same shape as F5 (9 headed boxes with people,
one lead each, 7 numbered actions, one revenue target; invented names, four of them room members). Three
reads. Pass = each read offers ≥ 8 of 9 strategy rows, ≥ 6 of 7 actions, the goal with its number, and the
right lead on ≥ 7 of 9 boxes; 0 invented people. Report every miss. If `gpt-4o-mini` cannot reach it after two
prompt rounds, stop and report — do not switch model (O14).

## 4. P11 — Alerts for everyone (19.0.11.0.0)

### 4.1 Each person's clock (O21)

- `member.tz` Char. Set on every boot from the browser zone when valid and different; migration backfills
  `user_id.tz` → `room.tz`. `member.last_morning_date` replaces the use of `room.last_morning_date`
  (`push.py:207-210`); the hourly job loops members, morning = 08:00 in `member.tz`.

### 4.2 Who is told

All alerts for a task, goal or strategy row go to **lead and helpers** (minus the actor). New kinds on
`pb.huddle.alert` (`push.py:39`): `goal` ("You were added to a goal"), `soon`, `morning`, `nudge`.
Being added as a helper later alerts only the newly added people.

### 4.3 Reminders

- **Morning note** — one alert per member per local day, kind `morning`, only when there is something:
  "Today: 2 due · 1 late · 1 date". Body names the first item. Opens Today. It **replaces** the per-task
  `due`/`late` pushes (F9). Late tasks stay in the note every morning for 3 days, then Mondays only.
  Mondays also list goals the member leads with no number update for 7+ days and goals due within 7 days.
- **Soon** — a task or date with a time alerts its people 30 minutes before (member-local), once
  (`soon_sent` Boolean on task and event). Checked in the 2-minute sweep. Dates still alert attendees the day
  before (existing) and now appear in the morning note on the day.
- A member with `alert_mode == 'none'` gets none of these.

### 4.4 Email fallback

- `member.alert_email` Selection `auto | always | never`, default `auto` (email only while the member has no
  working phone subscription). Shown under "Alert me about" (`huddle_root.xml:153`).
- Kinds mailed: `task`, `goal`, `mention`, `morning`, `nudge`. Not `message`, not `soon`.
- **Content-light on purpose** (addresses from QR registration are unverified): subject "Huddle: 2 new for
  you", body = counts by kind, the room name, one button "Open Huddle". No task text, no names, no message text.
- Batched: at most one email per member per 10 minutes, plus the morning one. Sent through `mail.mail` with
  the precedent in `data/mail_invite.xml`; white-labelled (R-rule), no footer branding.
- An alert whose push was `skipped` for lack of a device counts as "no working phone" for `auto`.

### 4.5 Getting people switched on

- The turn-on card (`memory.xml:48`, `alerts.js:16-21`) shows on **every** visit until answered, in both
  shells. "Not now" hides it for 7 days. On iPhone outside the installed app it shows the two steps
  (Share → Add to Home Screen, then open and tap Turn on).
- Room → People shows each member's channel: "Phone alerts on", "Email only", "Nothing yet" (admins only).
  **Nudge** (admin, once per member per day) queues a `nudge` email: "Turn on Huddle alerts" with the steps.
- A present member (`push.py:146`) gets an in-app toast for `task`, `goal`, `mention` instead of nothing
  (bus event to that partner; no alert row needed).

### 4.6 Tests 261–280 and walks W30–W33

261 member tz set from browser, invalid ignored, migration backfill · 262 morning note fires at 08:00 member
time, once, not when empty · 263 two members in different zones get it at different hours · 264 note replaces
per-task due/late · 265 late for 3 days then Mondays · 266 Monday goal lines · 267 `soon` fires once, 30 min
before, member-local, for lead and helpers · 268 helper added later is the only one alerted · 269 actor never
alerted · 270 email only when no device under `auto` · 271 `never` sends none, `always` sends with a device ·
272 email body holds no task, message or person text · 273 batching window · 274 nudge rights and daily cap ·
275 channel status admin-only · 276 present member gets the toast payload · 277 `alert_mode none` silences
everything · 278 turn-on card returns after 7 days · 279 mail is queued on the private copy and never sent to
a real address in tests · 280 no "Odoo" in any new string or mail (grep the rendered mail).

W30 two DEMO members in different zones: morning notes at their own 8 am (move the clock in the test hook).
W31 timed task: "soon" alert to lead and helper. W32 member with no phone: one content-light email in the
private mail queue. W33 admin sees channels and nudges.

## 5. Releases

Per phase: private clone suite green (old tests included) → walks at both widths → real-AI check where stated →
rebase on `origin/19.1`, push → `DBS=payobook tools/release.sh normal pb_huddle` inside release hours
(AGENTS.md, `docs/deploy/PENDING.md`) → verify version, file match, three jobs active, module uninstalled on
the other four databases. After P11, set nothing in the live room by hand: member zones fill on their next visit.

## 6. Report back (append to HUDDLE_REPORT.md, one section per phase)

Commits; test counts; walk results; the real-AI numbers asked for in §2.7 and §3.3; any rule you bent and
why; new gotchas (add to the ledger as G73+); a self-score out of 10 with the weakest moment named.
