# OPENROLE P6 — One place to change a role: edit mode, old doors retired

Read first, fully: `OPENROLE_PROGRAM.md`, `OPENROLE_LEDGER.md` (R1–R16 binding,
every OR row), §1–2 of the P1–P5 reports (as-built names), then
`OPENROLE_FACTS.md` §1, §12 (shell API, GS-8), §13 (ALL — especially §13.5 the
field cross-reference and "Actions only on ONE retired surface"), §14, §15,
§16. FACTS line numbers were read on `a52631b55` — open the code before
changing it. Do not re-derive.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`; start with `git fetch && git rebase origin/19.1`). Mock-up
(read-only, never copy into the repo):
`/Users/adity/Documents/GitHub/gitlocal/docs/design/open-role-studio-poc.html`
— its findings list is the "small faults" source for §7.

Modules: `pb_hiring` → next minor version (P5's + 0.1.0); `pb_guided_studio` →
next patch version (§6 only). Test tag `openrole_p6`. Tier: `normal` unless you
add a stored field (then `risky`).

**White label (R1):** the word "Odoo" never appears in anything a user can see
or receive. Technical identifiers and comments keep it.

**Programme change (Fable, 2026-12-12):** the old P6 is split. THIS phase =
edit mode + doors + the role page. **P6b** (next) = team heads' "Raise a hiring
request" moves into the studio. **P7** = lessons, helper text, close-out. So in
this phase: DR7 still holds (the 4-step wizard stays), DR8 still holds (no
lesson content changes; keep every `data-coach` anchor the lint needs — R15).

## 1. Scope

1. **The studio opens any role** — being set up, open, filled or closed — from
   one door "Edit the set-up". A live role opens with the rules of §3.
2. **Every field that today can only be changed on the old nine-step form is
   changeable in the studio** (§4).
3. **The old nine-step form is off every door** (§5). The views themselves stay
   in the code (other modules inherit them).
4. **The role page is slimmed** (§5.3): set-up editors that the studio now owns
   leave the Details tab; the candidate's offer work moves to its own tab
   "Offers".
5. **Close it / Open it again** get a home (§3.4).
6. Escape closes the shared shell's in-page question (§6).
7. Small faults (§7). en + vi_VN + id_ID, tests, walk, release.

## 2. Binding non-goals

- No change to what the request presses do (Ask, Remind, Their link, Agree, Not
  approved, Send it in myself) — they stay on the role page's Details tab.
- No change to publishing, the publish panel, offers, background checks,
  papers, joining — the Offers tab is a MOVE of the existing template and
  handlers, not a rewrite.
- The team-head wizard and its `create` verb are untouched (P6b).
- No lesson / helper-text / replica changes (P7). No kind-label renames (owner
  has not decided). No dark studio (OR1).
- Do not delete the old form views, `premium_records.js`, the window action or
  `_act_new_role` / `open_requisition` verbs (tests and scripts use them);
  they only lose their doors.
- `state` / `request_state` never written directly (R7).

## 3. Edit mode (server + client)

### 3.1 Loading

`load(role_id)` no longer returns `moved` for a role that is not being set up.
It returns the full payload plus `mode`: `setup` | `live` (state open) |
`ended` (filled / closed), and per step `lock: {locked: bool, why: str}`.
`save()` and every step verb take their gate from ONE helper
`_edit_rule(role, step)` so client locks and server refusals cannot disagree
(test 3). Access to load: as today (`_gate()` + role access + company).

### 3.2 What can change on a live role (`mode == 'live'`)

| Step | Live rule |
|---|---|
| The role | editable by whoever `_require_recruit(req)` admits. Department and company are locked once the role has candidates ("It has candidates — the team cannot change now"); kind of role follows today's gate (`role_family` = talent lead) — a recruiter sees it read-only with the usual line. A changed title / requirements does what the model's `write` already does (job sync) — read `_ensure_job` and do not add a second sync. |
| Budget and sign-off | the four choices are GONE; one read-only card: the request's status in plain words, who it waits on, the money facts, and ONE door "Go to the request" (role page › Details › Request). Expected cost / needed by / what the person needs stay editable here only while the request has not been sent in (the model's own whitelist decides — reuse it). |
| Hiring team | editable (recruiter change follows the existing rule and its notice — do not suppress it on a live role; RF28 told-once still holds). |
| Stages | talent lead only on a live role (same as the board's "Show a hidden stage" today); the busy refusal from P2 applies. Template tiles are hidden on a live role (remove / add back only). |
| Interviews | as in set-up (`_shape_gate` without the `setup` condition). |
| Advert | editable: the P4 rule already starts a new draft version from the final one. A draft that differs from the advert in use shows "Make it the advert in use" (→ `action_make_final`, existing gate) and, when the role is advertised and `advert_stale`, the existing "Republish" press. |
| Application form | as P4: locked once anyone has applied. |
| Where it goes | read-only on a live role: "Where it is now" from the publish panel's own rows (`get_publish_panel` — live / not posted), ONE door "Open the role's publishing". The plan fields are not shown. |
| Last step | title "Check and save" → on a live role it is **"Summary"**: the P1 facts card, the After-the-offer card, and §3.4's presses. No Open button. |

`mode == 'ended'`: every step read-only (`lock.why` = "This role is filled" /
"This role is closed"), last step offers "Open it again" where the model allows.

Autosave on leave, `saved` indicator, refusals — unchanged. A live role shows
one quiet band under the title: "This role is open — changes apply straight
away." (GS-8).

### 3.3 Doors into edit mode

- Role page header: ONE ghost button "Edit the set-up" (replaces the Details
  footer's "Open the record"), for anyone `load` admits. A role being set up
  keeps its primary "Continue set-up".
- Deep link: the action accepts the role and an optional step
  (`/open-a-role?role=<id>&step=<key>` — follow how P1 passes the id; plain
  `#name`-safe params only as the router already does).
- "Back to Hiring" from edit mode returns to that role's page, not the board
  (OR17: pass the role in the action context the way the board expects).

### 3.4 Close it / Open it again

On the last step (and nowhere else new): "Close this role" (in-page question
with a required short reason → the model's `action_close(note)`; refusal
sentences from the model shown as they are) for `setup`/`open`; "Open it again"
(→ `action_reopen`) for `filled`/`closed`. Gate = what the model/old form
allowed (read `action_close` / `action_reopen` and the `_act_close` verb; add a
facade method with an explicit gate — `_require_recruit(req)` unless the code
shows a stricter rule). P1's "Cancel this set-up" stays for clean drafts.

## 4. Fields that must not be lost (FACTS §13.5 "YES (N)")

Check each against what P1–P5 built; add what is missing; report a table
field → step → control.

| Field | Home in the studio |
|---|---|
| `location` (Where they would work), `pb_role_level`, `target_start_date` (Wanted by), `remarks` (Anything else) | step The role, under "More" |
| `requirements`, `pb_target_close_date`, `budget_cost` + `currency_id` | already P1 (figures) — make them reachable for every sign-off way: "More about the money and timing" fold on step 2 |
| `pb_jd_file` (+ name), `pb_assignment`, `pb_assignment_file` (+ name) | step Advert: "Attach a job description file" (pdf/doc/docx ≤ 10 MB — same limits as the wizard, `journey.py`); step Interviews: switch "Include an assignment" + file |
| `reporting_manager_id`, `recruiter_manager_id`, `requested_by_id`, `pb_staff_posting` | step Hiring team (some already there — P1 put "Who can apply" on step 1; leave it where it is) |
| `is_confidential`, `referral_open` | NOT here — they stay as the role page's switches (`set_confidential`, `toggle_referrals` keep their checks) |
| `pb_plan_id` | read-only quiet line on step 1 when set and the field exists (R14 probe) |

`budget_confirmed`, `budget_agreement` stay on the role page (request block).
File uploads: plain file input → base64 through the facade with size/type
checks server-side; show the file name with a remove button. No drag-and-drop.

## 5. Doors

### 5.1 Every door to the nine-step form (FACTS §14 rows 5, 12–16, palette `hiring_requests`)

| Door | Becomes |
|---|---|
| Details footer "Open the record" (`open_requisition`) | removed; header "Edit the set-up" (§3.3) |
| `pb.hiring.jd/offer/bgv.action_open_requisition` | open the role's page on the board (hub action + the role in context, as the deep link in row 17 does) |
| Palette `hiring_requests` "Hiring requests" → raw list | points at the board's Roles view; keywords kept |
| `action_pb_hiring_requisition` list (still used by `pb.vendor.action_open_hiring` and admins) | keeps its list; opening a row goes to the role's page instead of the form — a tiny list `js_class` that overrides open-record, set on the list view used by that action (precedent: any `js_class` list in our modules; if none is cheap and safe, leave the list alone, remove the palette row only, and say so in the report) |
| Role-page "Next" lines and pills that send people to Details for a set-up item | go to the studio step that owns it |

Grep `open_requisition`, `action_pb_hiring_requisition`, `pb_hire_record` across
ALL modules in the repo (not only `pb_hiring`) and list every caller with its
fate in the report. Callers in modules that depend on `pb_hiring` may be edited
(additive, R14); bump and release those modules too.

### 5.2 Anchors

`hi-raise`, `hi-wizard`, `hi-ask`, `hi-askform` stay (R15). If an anchor's
element must move files, change the `pb_learn` registry in the same commit and
run its lint (`pb_learn/tests/test_anchor_registry.py`).

### 5.3 The role page

- Tabs become: Board · Interviews · **Offers** · Details · Activity. "Offers" =
  today's Details sub-tab "Offer & joining" moved as it is (template + handlers
  + state key; keep every verb). Fix the sentence that sends people to "the
  Details tab" for the offer (`hiring_board.js`, FACTS §13.5 last block) and any
  other user-visible sentence naming the old place inside `pb_hiring` — grep and
  list. (Lessons that name tabs are P7.)
- Details keeps two sub-tabs: "Request" (request presses, money confirm, budget
  watchers, confidential, read-only facts, agencies, share defaults) and
  "Advert and publishing" (versions list with share / make final / republish,
  where it has gone, referrals).
- REMOVED from Details because the studio owns them (each replaced by a quiet
  line + door to the studio step): Kind of role, per-round scorecard, "Add
  interview steps" focus lines, application form "Change", advert "From a
  template… Start" and "Write one". Their server verbs stay (tests).
- If the candidate drawer or any other screen deep-links to
  `details` + `offer`, repoint it to the Offers tab.

## 6. Shared shell: Escape closes the in-page question (OR20)

`pb_guided_studio`: make `studio.confirm`'s question close on Escape with the
SAFE answer (the same as its "keep" button), using the web client's own hotkey
service (register while the question is open, remove on close) — not a second
window listener. Additive: no prop change, no behaviour change when no question
is open. Walk it on this studio AND on Leave policies and Add employee (their
questions must still work with mouse, Enter and now Escape). Release
`pb_guided_studio` in the same run.

## 7. Small faults

Read the mock-up's findings list (24 items). For each: fixed by P1–P5 /
fixed now / left (why). Fix now only those that are inside role set-up or the
role page, need no owner decision and no stored field. Put the table in the
report. Also from earlier reports: the unused catalogue entries left in the
`.po` files stay for P7.

## 8. Numbered tests (`tests/test_role_studio_p6.py`, tag `openrole_p6`)

1. `load` of an open role → `mode == 'live'`, full payload, no `moved`; filled
   and closed → `ended` with every step locked.
2. Live locks: department locked once a candidate exists; sign-off choices
   absent; places read-only; stages locked for a recruiter, open for the talent
   lead.
3. For each step, the server refuses exactly what `lock` says is locked (call
   each step verb as recruiter and as talent lead on a live role).
4. Live save of title + location + remarks writes them; `state`,
   `request_state` untouched; the job's name follows the title (the model's
   own sync).
5. Changing the recruiter on a live role sends the model's usual notice once.
6. `stages_save` on a live role as talent lead; a stage with candidates is
   refused (P2's sentence).
7. `interview_save` on a live role as its recruiter works.
8. Advert on a live role: edit → new draft version from the final one;
   "make it the advert in use" → `jd_current_id` moves; `advert_stale` set when
   advertised.
9. Form verbs on a live role with no applicants work; with one → refused.
10. Every §4 field round-trips through the facade (one case per field,
    including the two files: wrong type and > 10 MB refused).
11. `close` with a reason closes the role and stores the reason; empty reason
    refused; plain employee refused; `reopen` on a closed role works; on an
    open role refused.
12. Set-up mode is unchanged: all `openrole_p1`–`p5` tests pass (list any
    assertion you had to change and why — expected: only "an open role is
    refused / moved" assertions, now covered by 2–3).
13. Doors: `jd/offer/bgv.action_open_requisition` return the board action with
    the role in context (carry `views` where an act_window remains, RC13); the
    palette row no longer points at the raw list (static).
14. Static: "Open the record" gone from the templates; the Offers tab exists;
    the five removed editors are gone from the Details templates; the four
    anchors still present; new strings in both catalogues; no vendor word; no
    `pbgs-` restyle in `pb_hiring`; version pins "at least".
15. Shell: a static test in `pb_guided_studio` that the question registers and
    removes its Escape hotkey (match the code, not a comment — OR3).
16. `_act_new_role`, the team-head `create` verb, `tools/rfit_f4_walk.py`'s
    verbs are unchanged.

Also run: `openrole_p1`–`p5`, `recruit_p1`…`recruit_p9` tags that exist,
`rfit_f1`–`f4`, the `pb_guided_studio`, `pb_leave_setup` and `pb_new_hire`
suites, `pb_learn` anchor lint, and the whole `/pb_hiring` suite old-vs-new on
the same copy.

## 9. Verify, release, report

Same procedure as P1 §7 / P3 §8. Browser walk (recruiter, talent lead, a
hiring manager who can only read): open a live role from its page → every step
with its locks → change something on each editable step → back lands on the
role page; an ended role; close with a reason and open again; the Offers tab
with a real candidate at offer stage on the local copy (draft an offer, the
whole tab still works — this is the riskiest move, walk every press that
existed); Details' two sub-tabs and each new door; every retired door; Escape
on the questions here, in Leave policies and in Add employee; widths
1440/1180/820/390; dark (board/role page dark, studio light); vi, id;
keyboard; console clean (OR13, OR17, OR24).

Clone etiquette (OR14, strictly). Then rebase, push `19.1`, PENDING row,
`WHO=ClaudeOPENROLE tools/release.sh <tier> "pb_guided_studio pb_hiring
<others you changed>" "<the same>"` (read `tools/release.sh` usage for the
exact multi-module form) with every other ready row that has no hold. Live
check on payobook.com as the demo recruiter: open an EXISTING DEMO role's
"Edit the set-up", walk the steps, change nothing that emails or publishes,
leave; nothing by hand on rize or sudima. PENDING → Released, push. Sydney
window: Mon–Fri 1:00 am–12:59 pm and all weekend; outside it STOP before the
release and report the rest as done. **Do not release if anything failed.**

Report `OPENROLE_P6_REPORT.md` (P1's headings + the §4 field table, the §5.1
caller table, the §7 findings table). Ledger: new gotchas, phase-log row.
Commit trailer: your own truthful model attribution.

Final message: report path; "N of M" per tag + baseline; released? versions ×5
per module; deviations with reasons; owner decisions needed.

## 10. Addendum after the P5 report (2026-12-13) — THIS SECTION WINS over the text above

P5 is released (`pb_hiring` 19.0.2.36.0 ×5). P6 `pb_hiring` = **19.0.2.37.0**.
Read `OPENROLE_P5_REPORT.md` §1–2 and ledger OR25–OR30 before coding.

1. **Open now publishes** (when the careers page is in the plan) and sets up
   every row of the role's publishing panel itself. Edit mode's "Where it is
   now" card (§3.2) reads those rows.
2. **Publishing-panel race (P5 owner question 4):** a role opened by another
   door can still show "A role is on each channel once" when the panel is
   opened twice at once. Fix it in the panel's own row-making seam (find the
   row before creating it, inside the same transaction / tolerate the unique
   refusal and re-read) — small, with a test (two calls in a row give the same
   rows, no error). Add as test 17.
3. Agencies stay on the role page (adding one emails people at once — P5 dev.
   4); do not move them into the studio.
4. Referrals are in the usual places only where the company lets referrals
   open by themselves (P5 dev. 2) — keep.
5. P5's tests and screens stay unchanged except where §3 makes a step
   available on a live role.
