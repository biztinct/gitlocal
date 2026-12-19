# UPDFLOW — code facts for the People › Updates flow redesign

Read-only study. **Every `path:line` is at `origin/19.1` = `5b42f9063`.** The main checkout is ~210
commits behind: read code with `git show origin/19.1:<path>`, never from the working tree.
Do not re-derive what is written here; anything not confirmed is marked **NOT VERIFIED**.

Short names used below:

| Short | Path |
|---|---|
| `desk.js` | `pb_updates/static/src/js/updates_desk.js` (2,698 lines) |
| `review.js` | `pb_updates/static/src/js/updates_review.js` (1,273) |
| `ytd.js` | `pb_updates/static/src/js/updates_ytd.js` (610) |
| `desk.xml` | `pb_updates/static/src/xml/updates_desk.xml` (1,403) |
| `ytd.xml` | `pb_updates/static/src/xml/updates_ytd.xml` (377) |
| `desk.scss` | `pb_updates/static/src/scss/updates_desk.scss` (1,362) |
| `nh.xml` / `nh.scss` / `nh.js` | `pb_new_hire/static/src/{xml,scss,js}/new_hire_studio.*` |
| `py:` | `pb_updates/models/` |

White-label rule (binding on the implementation): the word "Odoo" never appears in a user-visible
string. Three tests enforce it on these very files (F§N3).

---

## F§A — Component anatomy

### F§A1 File map (`git ls-tree -r -l origin/19.1 -- pb_updates/static`)

| File | Bytes | Role |
|---|---|---|
| `static/src/js/updates_desk.js` | 128,467 | `PbUpdatesDesk` root, drafts (`Object.assign` on the prototype), registry doors |
| `static/src/js/updates_review.js` | 57,228 | `icon()`, counting helpers, `UpdFixRow`, `UpdPersonFinder`, `UpdReview` |
| `static/src/js/updates_ytd.js` | 28,809 | `patch(UpdReview.prototype)` + `patch(PbUpdatesDesk.prototype)` for year-to-date |
| `static/src/js/monthonly.js` | 1,032 | patches `PayrunWizard` / `ImportWizard` (other screens) |
| `static/src/js/payrun_oneoff.js` | 3,166 | Run Payroll screen patch (other screen) |
| `static/src/js/payrun_since.js` | 4,248 | Review pay data patch (other screen) |
| `static/src/xml/updates_desk.xml` | 93,604 | all desk + review templates |
| `static/src/xml/updates_ytd.xml` | 23,736 | `WayOut`, `YtdStart`, `YtdApply`, `YtdView` |
| `static/src/xml/monthonly.xml` / `payrun_oneoff.xml` / `payrun_since.xml` | 2,200 / 3,224 / 4,404 | other screens |
| `static/src/scss/updates_desk.scss` | 81,600 | ONE stylesheet for the desk AND the three other-screen patches |
| `static/src/scss/ytd_portal.scss` | 912 | portal (frontend bundle) |

`desk.scss` also styles the other screens' pieces (`.pbu-pw-clash` ~l.790–822, `.pbu-since` ~l.1035–1048,
`.pr-review` l.1038). Do not delete "unused" `.pbu-*` rules without grepping the three other xml files.

### F§A2 Manifest (`pb_updates/__manifest__.py`)

- `version: '19.0.1.9.0'` (:75). A front-end change still needs a version bump (assets + `.po` load on `-u`).
- `depends` (:80–111): `web, pb_records, pb_people_hub, pb_import_kit, pb_scheme_map, pb_payrun_wizard,
  pb_payroll_templates, pb_import_wizard, pb_hr_payroll_base, pb_people_advanced, hr_holidays, pb_me_portal`.
  **`pb_new_hire` is NOT a dependency** (the dependency runs the other way: `pb_new_hire/__manifest__.py:84`
  depends on `pb_updates`). `pb_hub` is reachable transitively (`pb_people_hub/__manifest__.py:38`).
- `web.assets_backend` order (:123–140): `updates_desk.scss`, `updates_review.js`, `updates_desk.js`,
  `updates_desk.xml`, `payrun_oneoff.js/.xml`, `monthonly.js/.xml`, `payrun_since.js/.xml`,
  `updates_ytd.js`, `updates_ytd.xml`. A NEW js/xml/scss file must be added here by hand.

### F§A3 Registration (three doors, `desk.js`)

- `registry.category("actions").add("pb_updates_desk", PbUpdatesDesk)` (:2666).
- People hub lens: `registry.category(PEOPLE_LENSES).add("updates", {key:"updates", icon:"fileSpreadsheet",
  label:_t("Updates"), title:_t("Update many people at once"), Component: PbUpdatesDesk, groups: UPDATES_GATE},
  {sequence: 41})` (:2681–2688).
- Command palette: `registry.category("pb_hub_palette").add("peoplehub_updates", {… requires: "pb_updates_desk",
  action: {xmlid: "pb_people_hub.action_pb_people_hub", lens: "updates"}}, {sequence: 1441})` (:2690–2698).
  The action registry key `pb_updates_desk` is load-bearing (`requires`).
- `UPDATES_GATE` (:2674–2679): `pb_records.group_records_viewer, hr.group_hr_user,
  pb_hr_payroll_base.group_payroll_base_officer, base.group_system`.
- Action record: `pb_updates/views/updates_action.xml:11` `action_pb_updates_desk`, `tag pb_updates_desk`, name "Updates".

### F§A4 Class shape and the three prototype extensions

- `export class PbUpdatesDesk extends Component` (`desk.js:101`); `static template = "pb_updates.PbUpdatesDesk"`,
  `static components = { UpdReview }`, `static props = { "*": true }` (:102–104).
- Services (:107–110): `orm`, `notification` (as `this.notif`), `dialog`, `action`.
- Drafts are added with `Object.assign(PbUpdatesDesk.prototype, {…})` (:2382–2664) — NOT `patch()`.
- `ytd.js:89` `patch(PbUpdatesDesk.prototype, {…})` (same module, loaded last) and `ytd.js:62`
  `patch(UpdReview.prototype, {…})`.
- `pb_new_hire/static/src/js/hiring_patch.js:63` `patch(PbUpdatesDesk.prototype, { async loadHome() {…} })` (F§E1).
- So: a method that is patched (`loadHome`) must keep its name and stay `super`-callable; methods the patches CALL
  (`newUpdate`, `openJoinerSheet`, `canHire`, `state.joinerSheet.open`, `go`, `setKind`) are an outside contract.

### F§A5 Props

- `props.embedded` — read in exactly ONE place: `desk.xml:10`
  `t-att-class="{ 'pbu-root--embedded': props.embedded }"`; its only style is `padding-top: 16px` (`desk.scss:31`).
  No JS branch reads it.
- `props.action.context` — the desk itself never reads it. Only `hiring_patch.js:68–69` does
  (`ctx.pb_nh_joiners_sheet`).
- As a hub lens the component receives ONLY `{embedded: true, ...def.props}` — never `action`
  (`pb_hub/static/src/js/hub_shell.js:598–621`; stated in `pb_people_hub/static/src/js/people_hub.js:96–100`).
  The Updates lens registers no `props` / `propsFromContext`, so in the hub `props.action` is `undefined`.
  **Consequence: an action-context deep link (F§E1) only works on the standalone action, never through the lens.**

### F§A6 `state` (verbatim shape, `desk.js:111–173`)

```
view: "home", loading: true, error: "",
home: { can_write, can_export, people_count, topics:[], history:[], coming_up:[], today:"",
        oneoff:{available,items,months:[],this_month}, waiting:{months:[],clashes:[],can_choose},
        leave:{available,may_set,types:[],policy_people,today,min},
        ytd:{available,may_send,may_setup,figures:[]}, attendance:{available} },
kind: "lasting",            // lasting | oneoff | leave | ytd
month: "",                  // oneoff: YYYY-MM-01
cutover: "", cutoverNote: "", leavePicked: {}, leaveOutlook: null,
ytdCovers: "", ytdCoversNote: "", ytdOutlook: null, ytd: null,   // ytd = the year-to-date VIEW's state
monthNote: "", openMonth: "", choosing: "",
historyAll: false, historyTotal: 0,
picked: {},                 // {topic key: bool}
download: { busy, msg, tone },
file: { name, b64, busy, rows, phase, error, over },   // phase: "" | "read" | "review"
match: null, matchError: "",
rv: null,                   // the review object (F§H2)
apply: { name, busy, error, touched },
when: { mode: "today"|"date", date, scope: "pay"|"all", paid, paidKey },
done: null, undoing: 0, starting: 0,
lanes: [], lanesBusy: false, switching: false,
draftId: 0, draftSavedAt: "", draftNotice: [], draftsAll: false, opening: 0,
joinerSheet: { open: false, schemes: null, scheme: "", busy: false, msg: "", tone: "" },
joinerOutlook: null, schemeOutlook: null, applyingNow: 0,
```

Non-reactive instance fields: `_draftTimer` (:174), `_draftFirst`, `_draftChain`, `_restoring`, `_schemeSeq`;
`pbnhJoinersDone` (added by the pb_new_hire patch).
`onWillStart(() => this.loadHome())` (:175); `onWillUnmount` flushes a pending draft save (:176–182).

There is **no state for "which job"** — "Add new employees" does not exist as a kind. `state.kind` only has the four values.

### F§A7 `view` values and who sets them

Values: `home`, `ytd`, `start`, `match`, `review`, `apply`, `done`. All set through `go(view)` (`desk.js:611–616`):

```js
go(view) {
    this.state.view = view;
    const el = document.querySelector(".pbu-root");   // class name is load-bearing
    if (el) { el.scrollTop = 0; }
    if (["match", "review", "apply"].includes(view)) { this.queueDraft(0); }
}
```

| Caller | Line | Goes to |
|---|---|---|
| `newUpdate(kind = "lasting")` → `resetFlow(); setKind(kind); go("start")` | 618–622 | start |
| `takeFile` (own file, not a Payobook sheet) | 1011 | match |
| `toReview` success | 1374 | review |
| `backFromReview` | 1397–1404 | start (if `rv.fromSheet`, also `rv = null`) else match |
| `changeMatching` (`match.fromSheet = false`) | 1406–1409 | match |
| `toApply` | 1411–1426 | apply |
| `applyNow` success | 1857 | done |
| `close()` | 772–785 | home (saves the draft first, toast "Kept as a draft…", `loadHistory`) |
| `undoBatch` / `undoLeave` / `undoYtd` with `thenHome` | 2155–2158, 2346–2349, ytd.js:~218 | home |
| `continueDraft` | 2496, 2511, 2518 (+ via `toReview`/`toApply`) | start → match / review / apply |
| `openYtdView` / `backFromYtd` | ytd.js:241–251 / 604–609 | ytd / home |
| template: match Back | desk.xml:676 `() => this.go('start')` | start |
| template: apply Back | desk.xml:894 `() => this.go('review')` | review |

`resetFlow()` (:751–770) clears draft ids/notice, outlooks, notes, `file`, `download`, `match`, `rv`, `done`,
`apply`, `when`. It does **not** reset `kind`, `month`, `cutover`, `ytdCovers`, `picked`, `leavePicked`, `joinerSheet`.

Gotcha: `newUpdate` is bound bare in three places (`desk.xml:38, 44, 51` `t-on-click="newUpdate"`), so it is
called with the **MouseEvent** as `kind`; `setKind` maps anything unknown to `"lasting"` (:642). A new signature
(e.g. `newUpdate(job)`) must not be bound bare.

### F§A8 Stepper

- `const STEPS = ["start", "match", "review", "apply"]` (`desk.js:45`).
- `stepState(key)` (:787–793): `"skip"` for `match` when `rv.fromSheet` and the user is past it; `"done"` when
  earlier than the current view or the view is `done`; `"on"` for the current; `""` otherwise.
- `stepLabels` (:795–802): `Start`, `Match columns`, `Review changes`, `Apply` (`n` 1–4).
- Template `pb_updates.Steps` (`desk.xml:991–1007`): `<ol class="pbu-steps">` + `draftSavedLine` chip
  (`.pbu-draftsaved`) + the **Close** button (`t-on-click="close"`, disabled while `state.apply.busy`).
  Close lives ONLY in this template; the Done view has its own "Back to Updates" (`desk.xml:973`).
- Styles `desk.scss:217–231`; ≤720px hides step labels except the current (`desk.scss:757–759`).
- Server-side draft steps are a different, 3-value list (F§F3).

### F§A9 Template sections

`desk.xml`:

| Section | Lines | Notes |
|---|---|---|
| root `pb_updates.PbUpdatesDesk` | 9–988 | `div.pbim.pbim-page.pbu-root` > `div.pbu-wrap` |
| loading / load error | 13–15 / 17–23 | |
| view wrapper | 25 | `<div class="pbu-view" t-key="state.view">` — **every view change remounts the subtree** |
| HOME | 28–374 | hero 29–41 · tiles 43–81 · ytd door 84–91 · drafts 94–127 · new employees waiting 131–154 · waiting for a pay run 158–242 · coming up 245–278 · details switch 281–292 · past updates 294–373 |
| YTD view call | 377 | `t-call="pb_updates.YtdView"` |
| START | 380–578 | Steps 381 · kind cards 383–426 · attendance link 428–435 · `YtdStart` call 437 · leave date 439–446 · leave types 447–461 · leave policy note 462–465 · pay month 466–474 · topics heading 475–478 · topics 479–491 · blank new-employee sheet accordion 494–524 · split 526–577 (download 527–543, drop zone 545–576) |
| MATCH | 581–685 | Steps, DraftNotice, heading, scheme chips 588–595, truncated note 596–599, table 600–657, per-kind note 658–673, error 674, bar 675–684 |
| REVIEW | 688–697 | Steps, DraftNotice, `<UpdReview …/>` |
| APPLY | 700–905 | F§I1 |
| DONE | 908–984 | F§I4 |
| `pb_updates.Steps` | 991–1007 | |
| `pb_updates.DraftNotice` | 1010–1019 | |
| `pb_updates.UpdReview` | 1024–1236 | F§H |
| `pb_updates.UpdRow` | 1240–1353 | `t-call`ed twice from UpdReview (new rows 1199–1201, people 1209–1211) |
| `pb_updates.UpdFixRow` | 1355–1381 | |
| `pb_updates.UpdPersonFinder` | 1383–1401 | |

`ytd.xml`: `pb_updates.WayOut` 12–23 (expects `fix` in scope; called from desk.xml:339, 751, 922) ·
`pb_updates.YtdStart` 26–50 · `pb_updates.YtdApply` 53–72 · `pb_updates.YtdView` 75–end.

Templates are plain `t-name`s called with `t-call` from the root, so they evaluate against the **desk instance**
(`this` = `PbUpdatesDesk`), except `UpdRow`, which is called from `UpdReview` (`this` = `UpdReview`).

---

## F§B — Every server call

Model is `pb.updates.desk` (`const MODEL`, `desk.js:44`) unless stated. All calls are `orm.call(MODEL, method, [], kwargs)`;
`orm.silent.call` where marked (no error dialog). The model is an AbstractModel extended by 10 `_inherit` files
(`py:updates_desk.py:127` + drafts, joiners, lanes, dates, schemes, history, oneoff_desk, leave_desk, ytd_desk,
person_scheme; and `pb_pay_scales/models/joiners.py:101`). `get_home`, `read_columns`, `review`, `recheck`, `apply`,
`undo`, `cancel`, `save_draft`, `get_history` are **override chains** — the listed line is the base.

### F§B1 Home

| Call | JS | Python | Returns |
|---|---|---|---|
| `get_home()` | desk.js:193 | base `updates_desk.py:272`; + `updates_oneoff_desk.py:990`, `updates_lanes.py:273`, `updates_joiners.py:1180`, `updates_drafts.py:155`, `updates_leave_desk.py:593`, `updates_ytd_desk.py:323` | F§B2 |
| `get_history(limit=8\|200)` | :220 | `updates_desk.py:1132` (+ history/leave/ytd overrides) | `{batches:[row], total}` |
| `get_coming_up()` | :221 | `updates_dates.py:244` | `{items:[{apply_id,name,date,values,people,user,note,can_start,can_cancel}]}` |
| `get_waiting()` | :222 | `updates_oneoff_desk.py:936` (+ `updates_ytd_desk.py:1990`) | `{months:[…], clashes:[…], can_choose}` |
| `list_drafts()` | :223 | `updates_drafts.py:93` | `{drafts:[draft row]}` (F§F2) |
| `get_joiners_waiting()` | :224 | `updates_joiners.py:1164` | `{items:[{id,name,team,line,state,state_label,batch,can_apply_now}]}` |
| `start_now(apply_id)` | :326 | `updates_dates.py:269` | `{ok, written, msg}` |
| `cancel(batch_id, apply_id)` | :363, :726, :2319 | `updates_dates.py:287` (+ oneoff :1049, leave :1356, ytd :1029) | `{ok, values, msg}` |
| `undo(batch_id, apply_id)` | :2145, :2343, ytd.js:213 | `updates_desk.py:1145` (+ lanes :335, oneoff :1070, leave :1337, ytd :1009) | `{ok, restored, skipped_changed_since, msg}` |
| `discard_draft(draft_id)` | :573 | `updates_drafts.py:123` | `{ok, msg}` |
| `apply_now(joiner_id)` | :598 | `updates_joiners.py:1062` | `{ok, msg}` |
| `set_details_now(on)` | :1583 | `updates_lanes.py:260` | `{ok, on, can_set, route, company}` |
| `pb.updates.oneoff.resolve_clash(row_id, choice)` | :741 | `updates_oneoff.py:538` | `{ok, msg}` |

`loadHome` (:191–216) calls `get_home` once, seeds `picked` (every topic true except `bank`, :196–202) and
`leavePicked` (types with `in_use > 0`, or all when none is in use, :205–209), then `loadHistory()`
(:218–232, five calls in `Promise.all`) which **overwrites** `home.history / coming_up / waiting / drafts /
joiners_waiting`. `get_home` is never called again in the component's life.

### F§B2 `get_home` payload (merged across overrides)

```
{ can_write: bool, can_export: bool, people_count: int, today: "YYYY-MM-DD",
  topics: [ { key: "employee"|"contract"|"bank"|"component", label, icon, count,
              field_ids: [card id…],
              fields: [ { id, label, group, ttype, editable, locked,
                          code?, schemes?: [{id, name}] } ],     // code/schemes on "component" only
              examples: [≤3 labels], locked: bool } ],
  history: [...], coming_up: [...],
  oneoff:  { available, items: <count only>, months: [{value, label, current}], this_month },
  waiting: { months, clashes, can_choose },
  details_now: { on, can_set, route, company },
  joiners_waiting: [...], can_hire: bool,
  drafts: [...],
  leave:   { available, may_set, types: [{id, name, unit, in_use, policy, managed}],
             policy_people, today, min },
  attendance: { available, action?: xmlid, context? },
  ytd:     { available, may_send, may_setup, figures: [{key, label, count, item}],
             this_year, last_year, today, default, max, min, people, maps,
             start_month, year_labels: {"2026": "…"}, last_year_end } }
```

Sources: base `updates_desk.py:272–285`; topics built in `_catalogue` `updates_desk.py:164–214` (labels
`_topic_label` :154–161: "Personal and job details", "Contract", "Bank details", "Ongoing pay items"; order
`TOPICS` :87–92). A topic lists only fields that are `editable` or `locked` (:200–202). `oneoff`
`updates_oneoff_desk.py:990–1002`; `details_now` `updates_lanes.py:247–257`; `can_hire` = `_may_hire()`
(`updates_joiners.py:196–198`, groups `hr.group_hr_user` / `hr.group_hr_manager`); `leave` `_leave_home`
`updates_leave_desk.py:543–568`; `attendance` `_attendance_door` :574–590; `ytd` `_ytd_home` returns at
`updates_ytd_desk.py:~282–292`, year words :~310–321. Each optional block is wrapped in `try/except` and
degrades to `available: False`.

### F§B3 Sheets (all return `{ok, msg}` or `{ok:true, file_b64, filename, mimetype, rows, total, truncated}`; saved by `saveFile`, desk.js:80–92)

| Call | JS | Python | Args |
|---|---|---|---|
| `download_sheet` | :862 | `updates_desk.py:288` | `topic_keys: [key…]` |
| `download_oneoff_sheet` | :861 | `updates_oneoff_desk.py:273` | `month` |
| `download_leave_sheet` | :858 | `updates_leave_desk.py:606` | `cutover, type_ids: [id…]` |
| `download_ytd_sheet` | :856 | `updates_ytd_desk.py:335` | `covers_to` |
| `joiner_sheet_schemes` | :891 | `updates_joiners.py:1249` | — → `{schemes: [{id, name, items}]}` |
| `download_joiner_sheet` | :906 | `updates_joiners.py:1260` | `config_id` (0 = no pay items) |

Every download except the joiner sheet refuses without the export right (`desk._may_export()`); the JS also
gates the button on `canExport` (:852). The joiner sheet has **no export gate** (it holds no people).
File name of the lasting sheet: `"%(product)s update sheet %(date)s.xlsx"` (`updates_desk.py:330`).

### F§B4 Reading a file → review

| Call | JS | Python | Notes |
|---|---|---|---|
| `pb.records.desk.import_probe(file_b64, filename)` | :974 | `pb_records/models/pb_records_io.py:771` | advisory row count `{ok, rows, truncated}`; failure swallowed (`.catch(() => null)`) |
| `read_columns(file_b64, filename [,kind, month\|cutover])` | :977, :2498 | base `updates_desk.py:385`; `updates_joiners.py:1195`; leave :1383; ytd :1056 | F§C6 |
| `file_schemes(file_b64, filename, identity)` *(silent)* | :1178 | `updates_desk.py:497` | `{ok, schemes:[{id,name,count}], no_scheme}` |
| `oneoff_file_schemes(…, month)` *(silent)* | :1175 | `updates_oneoff_desk.py:507` | same |
| `review(file_b64, filename, columns [,kind,…])` | :1317 | base `updates_desk.py:549`; `updates_person_scheme.py:242`; leave :1389; ytd :1062 | F§H2 |
| `recheck(changes [,kind,…])` | :1385 | `updates_desk.py:786` (+ leave :1396, ytd :1069) | `{items:[{emp_id, field_id, status, old_label, new_label, why, cleared, amount, role, field_label}], people?: {emp_id: {scheme, scheme_ids, no_scheme}}}` |
| `judge_joiners(rows)` | :1390 | `updates_joiners.py:719` | F§D5 |
| `lookup_people(term, limit=8)` | :1394 | `updates_desk.py:815` → `pb_records_io.py:1110` | `[{id, label}]` (label `"Name — code"`, split on `" — "` in review.js:340) |

`columns` sent to the server is `matchColumns()` (:1274–1288):
`{used: {idx: target}, identity: {code|name|email: idx}, heads: {idx: head}}`.

### F§B5 Apply-step forecasts (all *silent*, all "a forecast, never a gate")

| Call | JS | Python | Returns |
|---|---|---|---|
| `lane_outlook(changes)` | :1502 | `updates_lanes.py:107` | `{lanes:[{lane: details\|pay\|bank, label, icon, values, people, outcome: now\|approval\|second\|nobody, names, line, tone, fix?}]}` |
| `joiner_outlook(count)` | :1438 | `updates_joiners.py:740` | `{count, outcome: now\|approval\|none, names, line}` |
| `scheme_outlook()` | :1451 | `updates_person_scheme.py:420` | `{outcome: now\|approval\|none, line}` |
| `leave_outlook(changes)` | :2270 | `updates_leave_desk.py:1020` | `{outcome, line}` |
| `ytd_outlook(changes)` | ytd.js:169 | `updates_ytd_desk.py:743` | `{outcome, line}` |
| `paid_since(people: {emp_id: date})` | :1721 | `updates_dates.py:338` | `{count}` |

### F§B6 Apply

`apply` (`desk.js:1834–1849`, python base `updates_desk.py:888`, outermost override
`updates_person_scheme.py:514` with the full signature
`(name, file_b64, filename, columns, changes, stats, start_date, hold_scope, kind, month, draft_id, joiners, cutover, schemes)`):

```
kindArgs({ name, file_b64, filename, columns: matchColumns(), changes: changesToSend(rv),
           stats: { rows, unmatched, left_out, off_scheme },
           start_date: isLasting ? (defaultStart || false) : false,
           hold_scope: when.scope, draft_id: draftId || 0,
           joiners: isLasting ? joinersToSend(rv) : [],
           schemes: isLasting ? schemesToSend(rv) : [] })
```

Answer keys the JS reads (Done view): `ok, msg, batch_id, batch_name, nothing, pending, written, people, values,
with_whom, route:[{title, people:[], status}], refused:[{emp_id, emp_name, field_id, field_label, why}],
parts:[{pending, scheduled, kind, date, values, written}], lanes:[{apply_id, lane, pending, scheduled, written,
values, with_whom, block_note, start_date, date, details_now, fix}], joiners:[{id,name,team,line,note,state,
state_label}], joiners_waiting, joiners_added, joiners_not_added, schemes:[{scheme, people, date, pending, names}],
only_schemes, off_scheme, apply_ids, kind, month_label, earn, take, not_used, cutover, cutover_label, days_label,
hours_label, not_set, permanent, undoable, tax_year, tax_year_label, covers_to, covers_label, replaced, cleared`.
**NOT VERIFIED:** the full server-side answer per kind was not enumerated (only what the JS reads; proving it
means reading each `apply` override's return dict).

### F§B7 Drafts

`save_draft` *(silent)* desk.js:2458 → `updates_drafts.py:40` (+ leave :1417, ytd :1096);
`open_draft(draft_id)` desk.js:2483 → `updates_drafts.py:103`; `list_drafts`, `discard_draft` above. Shapes in F§F.

### F§B8 Year-to-date view only (not part of the flow)

`get_ytd_view`, `get_ytd_cell_detail`, `download_ytd_view`, `download_for_payrun`, `get_ytd_setup` and the set-up
writers (`ytd.js:259, 406, 457, 480, 510, 523`; python `updates_ytd_desk.py:1458, 1510, 1609, 1661, 1848`).

---

## F§C — The Start step in detail

### F§C1 Kind

`setKind(kind)` (`desk.js:638–654`): refuses `oneoff`/`leave`/`ytd` when `home.<kind>.available` is false (silent
return, the kind does not change); sets defaults the first time — `ytdCovers = ytd.default || ytd.today || today`,
`month = oneoff.this_month`, `cutover = leave.today || today`; clears `download` message and `file.error`.
Getters `isOneoff / isLeave / isYtd / isLasting` (:628–636); `oneoffInfo / leaveInfo / ytdInfo` (:627–633).
Kind cards `desk.xml:383–426` (`role="radio"`, `t-att-disabled` on unavailable kinds, lock notes for `!mayLeave`,
`!ytdInfo.may_send`).

### F§C2 What each kind needs BEFORE upload, and where it is sent

| Kind | Pre-upload choice | State | Validation | Sent as (`kindArgs`, desk.js:1019–1023) |
|---|---|---|---|---|
| lasting | topics (download only — an upload needs nothing) | `picked` | `pickedTopics.length` for download | nothing extra |
| oneoff | pay month (`<select>` of `oneoff.months`, desk.xml:466–474, `onMonth` :656–660) | `month` | none client-side | `{kind:"oneoff", month}` |
| leave | "Balances as at" date (desk.xml:439–446, `onCutover` :2194–2198) + leave types (download only, :447–461) | `cutover`, `leavePicked` | `cutoverError` (:2202–2209): required, ≤ `leave.today`, ≥ `leave.min` | `{kind:"leave", cutover}` |
| ytd | tax-year segment + "Figures cover up to" date (`YtdStart`, ytd.xml:26–50; `setYtdYear` ytd.js:106–115, `onYtdCovers` :116–120) | `ytdCovers` | `ytdCoversError` (ytd.js:121–128) | `{kind:"ytd", cutover: ytdCovers}` — note the key is `cutover` |

`kindArgs` is applied to `read_columns`, `review`, `recheck`, `apply`. **An invalid date does not block an upload
client-side**: `cutoverError` / `ytdCoversError` only disable *download* (`canDownload`) and show a `.pbu-refuse`
line; the server refuses in `read_columns` and the message lands in `file.error`.
A downloaded sheet carries its own month/date and **wins** over the picked one: `res.sheet_date` /
`res.sheet_month` overwrite state and set `cutoverNote` / `ytdCoversNote` / `monthNote` (desk.js:984–1001).

### F§C3 Topics and the download side

- `toggleTopic` :807 · `pickedTopics` :809 · `pickedColumns` :811 (= sum of `t.count`; an over-count for pay
  items, F§L1) · `peopleLine` :813–815 ("Everyone you can see (N)") · `topicExamples` :844–848.
- `canDownload` (:2188–2192): ytd → `!ytdCoversError`; leave → `pickedLeaveTypes.length > 0 && !cutoverError`;
  else `isOneoff || pickedTopics.length > 0`.
- `downloadHint` (:817–842): per kind; without the export right always
  "Downloading a sheet needs permission to export employee records. You can still upload a file of your own."
- `downloadSheet` (:850–881): guard `d.busy || !canExport || !canDownload`; result into `state.download`
  `{msg, tone: ok|warn|err}`; `res.truncated` → the "N of M people are in the sheet" warning.
- Button disabled expr `desk.xml:531`: `state.download.busy or !canExport or !canDownload`.
- Lasting sheet is always "everyone you can see": the JS never passes `filters` (`download_sheet(topic_keys=…)`).

### F§C4 Drop zone (`desk.xml:545–576`, styles `desk.scss:254–272`)

Three exclusive states + an overlay: **busy** (`state.file.busy`: spinner, `busyLine`, "Nothing is changed while
it is read.", `.pbu-prog--run`) · **error** (`state.file.error`: "That file cannot be used yet", message,
"Choose another file") · **idle** ("Drop your filled-in file here", "Excel or CSV. Your own layout works too.",
"Choose a file") · overlay `.pbu-drop-over` while `file.over && !file.busy`.
Classes `is-over / is-busy / is-err`. `accept=".xlsx,.xlsm,.csv"`. Handlers `onDragEnter/Over/Leave/Drop/onPick`
(:924–937); `file.over` is a counter.
**There is no "file already loaded" state**: coming Back to Start from Match shows the idle zone although
`state.file.name/b64` and `state.match` are still set.

### F§C5 `takeFile(file)` (`desk.js:960–1016`)

1. guard `f.busy`; `Object.assign(f, {name, b64:"", busy:true, rows:0, phase:"read", error:""})`.
2. `readAsBase64` (FileReader); failure → `f.error` "That file could not be read from this computer…".
3. `import_probe` (advisory) → `f.rows`.
4. `read_columns(kindArgs({file_b64, filename}))`; `!res.ok` → `f.error = res.msg`, stop.
5. sheet date/month wins (F§C2).
6. `state.match = buildMatch(res)`; **`saveDraft("match", true)`** — the first save, carrying the file.
7. `res.from_sheet` → `await toReview(true)` (Match is skipped; `f.busy` stays true and `phase` becomes
   `"review"`, so the drop zone keeps showing progress on the Start view); else `f.busy = false; go("match")`.
8. `catch` → `f.error` = server message or "The file could not be read. Nothing has changed."

`busyLine` (:939–949): phase `review` → "Checking N rows against your people…"; else "Reading N rows…" /
"Reading “file”…". In `toReview(true)` a failure writes `f.error` (shown in the drop zone); in
`toReview(false)` it writes `state.matchError` (:1319–1326, 1377–1381).

### F§C6 `read_columns` answer and how a Payobook sheet is recognised

```
{ ok, filename, rows, truncated, layout_known, from_sheet,
  columns: [{ idx, head, samples: [≤3], field_id, identity, how, target }],
  fields: <the same topics list as get_home>,          // feeds goesTo / fieldLabels / fieldGroups
  schemes: [{id, name, count}], no_scheme,
  sheet_month? | sheet_date? }                          // oneoff | leave, ytd
```

(`updates_desk.py:479–484`; columns from `pb_records_io.py:928–935`.) Headings-only file →
`{ok:false, empty:true, msg:"This file has headings only — fill it in and drop it again."}` (:404–407).

`how` values: `id` (the heading cell carries the comment `id: <card id>` — `ID_COMMENT`, `pb_records_io.py:73`,
plus a hidden `_payobook` sheet `META_SHEET` :69), `identity`, `label`, `memory`, `guess`, `""`; the browser adds
`you` and `confirmed`.
`from_sheet` = at least one column placed by `id` AND every column is `id`/`identity`
(`updates_desk.py:476–478`), widened in `updates_joiners.py:1214–1218` to also allow the "Pay scheme" /
"Mid-month advance" columns (`check:scheme`, `check:advance`). One extra column typed by hand into a Payobook
sheet therefore makes it **not** `from_sheet` → Match is shown.

---

## F§D — New employees from a sheet

### F§D1 Today's door (Start view, lasting only)

`desk.xml:494–524`, shown `t-if="isLasting and canHire"`: accordion "Blank sheet for new employees" →
"Pay items of" `<select>` (`No pay items` + `sc.name + ' · ' + sc.items`) + "Download the blank sheet" + hint
"Each row needs a name, a team that already exists and a contract start date. A wage gives the person a first
contract." + `state.joinerSheet.msg`.

- `canHire` (`desk.js:884`): `!!(home.can_hire && canWrite)`.
- `openJoinerSheet()` (:886–897): **toggles** `j.open`; on first open loads `joiner_sheet_schemes` into
  `j.schemes` (`[]` on error).
- `onJoinerScheme` :899 (`j.scheme` is a **string** id or `""`); `downloadJoinerSheet` :901–919 sends
  `config_id: j.scheme ? parseInt(j.scheme) : 0`; success message "Downloaded “%s”. One row per new person; then
  drop it back here and switch on adding new employees on the review."
- Styles `desk.scss:990–1005` (`.pbu-newsheet*`), tokens `--pbu-new`, `--pbu-new-soft` (:935–936).

### F§D2 `joiner_sheet_schemes` (`updates_joiners.py:1249–1257`)

`{schemes: [{id: <hr.formula.config id>, name, items: <count of pay item codes>}]}` sorted by name. **Counts only —
no item names.**

### F§D3 `download_joiner_sheet(config_id)` (`updates_joiners.py:1260–1345`)

Column order of the blank sheet:

1. the identity three, `IDENTITY_COLS` (`pb_records_io.py:77–81`): **"Employee code", "Name", "Work email"**
   (translated server-side);
2. `BLANK_COLUMNS` (`updates_joiners.py:94–99`), each only if the card exists in `desk._cards(0)`, heading = the
   card's label: `f:hr.employee:department_id` (TEAM), `…:job_id`, `…:job_title`, `…:parent_id`,
   `…:work_phone`, `…:country_id`, `…:payroll_country`, `f:hr.contract:date_start` (START),
   `f:hr.contract:date_end`, `f:hr.contract:wage`, `f:hr.contract:resource_calendar_id`;
3. when a scheme is picked: one column per pay item code of that scheme, **sorted by code**, card `c:<code>`;
4. "Pay scheme" (target `check:scheme`);
5. "Mid-month advance" (target `check:advance`) **only if** `_company_has_advances()`.

Shaded "needed" columns: `need = {TEAM, START}` (:1294). A name is required too (`_quick_block`, :423;
`_judge_row` :652). A wage is optional: no wage → person added without a contract (Read-me text :1326–1327;
grid note "No contract yet: no wage in the file", desk.xml:1262). Headings carry `id:` comments, so the file
reads back as a Payobook sheet (`from_sheet` true → Match skipped). Cap `MAX_NEW = 200` (:70).

### F§D4 `_joiner_refusal(count)` (`updates_joiners.py:206–220`) — sentence or `''`

1. `count > 200` → "This file has N rows to add as new employees. At most 200 can be added from one file…"
2. not `_may_hire()` → "Adding new employees is for HR. Ask somebody in HR to send this file, or to give you the HR permission."
3. `_hire_route() == 'none'` → "New employees cannot be added yet: nobody has set up who approves new people in <company>…"

Used by `judge_joiners`, `joiner_outlook`, and by `pb_new_hire` `many_at_once` (`_joiner_refusal(1)`).
**`can_hire` in the home payload is only rule 2** — rule 3 (no route) is discovered only when judging or on Apply.

### F§D5 The review switch — where OFF is set and what turning it ON takes

- Default: `toReview` builds `rv` with `addNew: false, newRows: [], newOutlook: null` (`desk.js:1332`).
  Server doc: "default off, every file" (`updates_joiners.py:4–6`); template comment desk.xml:1045–1046.
- `canAddNew` (`review.js:910–913`): `props.canHire && props.canWrite && props.judgeNew && !rv.oneoff &&
  !rv.leave && !rv.ytd && (some unmatched row that is neither bound nor skipped || rv.addNew)`.
  → **with zero unmatched rows the switch is not rendered at all.**
- Switch markup desk.xml:1047–1059 (`.pbu-newchoice`, `.pbu-toggle role="switch"`, `ui.newBusy`, `ui.newError`);
  title `newChoiceTitle` (review.js:918–921): "Add this person as a new employee" / "Add these N people as new employees".
- `toggleNew()` (review.js:941–982). ON: `open = unmatched.filter(!bound && !skipped)` →
  `props.judgeNew(open.map(unmatchedPayload))` → `!res.ok` ⇒ `ui.newError = res.msg` (stays off); else per row:
  `j.block` ⇒ `u.newWhy = j.block; u.asNew = false` (row stays in the "matches nobody" band with the reason),
  otherwise `u.asNew = true` and `newRowFrom(j)` goes into `rv.newRows`; then `rv.newOutlook`, `rv.addNew = true`,
  `changed()`. OFF: `addNew = false; newRows = []; u.asNew = false; u.newWhy = ""`.
- `judge_joiners` answer (`updates_joiners.py:719–734`): `{ok:false, msg}` (refusal F§D4, counted on rows that
  are not quick-blocked) or `{ok:true, rows:[judged], outlook: joiner_outlook(addable)}`. A judged row (read by
  `newRowFrom`, review.js:224–243): `row, name, code, email, team, scheme, scheme_text, scheme_note, no_contract,
  scheme_id, scheme_why, scheme_ask, scheme_from, scheme_options:[{id,name}], advance, advance_text, country,
  block, start, cells:{fid: {status, old, new, why, value, consumed, label?, note?}}`.
- **The precedent for switching it on from the desk (not from the component)** is `restoreChoices`,
  `desk.js:2599–2616`:

  ```js
  if (choices.addNew && this.canHire) {
      const open = (rv.unmatched || []).filter((u) => !u.bound && !u.skipped);
      const res = await this.judgeNew(open.map(unmatchedPayload));
      if (res.ok) { …same loop as toggleNew…
          Object.assign(rv, { newRows: rows, addNew: true, newOutlook: res.outlook || null });
      } else { notice.push(res.msg); }
  }
  ```

  It runs after `toReview` (which already called `go("review")`), mutating `state.rv` in place; `UpdReview`
  observes the same object (`useState(this.props.rv)`, review.js:677), so the grid updates.
- What "start ON for the Add-new-employees job" therefore needs (facts, not design): a front-end marker of the
  job (none exists, F§A6); after `toReview` succeeds, the block above, guarded by `canHire` and by at least one
  open unmatched row; a place for `res.msg` when refused (cap 200 / no route); `judgeNew` is one extra RPC
  on every entry to the review. It needs **no server change**. Cost note: judging is server work per unmatched
  row (ledger G50: ~1,500 namesake rows once took 67 s before the quick-block; refused above 200).
- `draftChoices()` already stores `addNew` and `newSkipped` (`desk.js:2425–2426`), and `restoreChoices` re-applies
  them — so a draft keeps the switch as the user left it. A default-ON rule must not fight this on Continue
  (`_restoring` is true during `continueDraft`, :2481).

### F§D6 Grouping, states, and what Apply sends

- Grid groups (desk.xml:1190–1208): group row `.pbu-grouprow--new` "New employees" + count pill +
  `newGroupLine` ("N will be added"), the new rows, then group row "Already here" (only when `pageRows.length`).
- `newRowsShown` (review.js:922–929): only when `rv.addNew`; filter `att` → rows in state `fix`; `all`/`chg` →
  all; any other filter → none. New rows are **not paged** and not counted in `filters`.
- `newRowState(row)` (review.js:189–202): `blocked | skipped | fix | add`; labels `newStateLabel` :931–934
  ("Will be added", "Needs a fix first", "Not added", "Cannot be added").
- Per-row actions: "Don't add" / "Add after all" (`skipNew`/`unskipNew`), pay-scheme pick (`pickNewScheme`
  :988–1005), cell fixes via `recheckNew` (:1040–1065) → `judgeNew([payload])`.
- Counting (`reviewCounts`, review.js:251–312): `newPeople` = rows in state `add`; `newFix`; unmatched rows with
  `asNew` are excluded from `rowsOpen`/`leftOut`. `canContinue` accepts `newPeople > 0` alone (:1264).
- `joinersToSend(rv)` (review.js:246–249): `[]` unless `rv.addNew`; else `newRowPayload` of every row in state
  `add`: `{row, code, name, email, values:{fid: value}, scheme, advance, start}`.
- Apply step: `newCount` (desk.js:1431); `refreshJoinerOutlook` (:1433–1442, `joiner_outlook(count)`); the
  "New employees" lane card desk.xml:756–768; the warn note "Adding a new employee cannot be undone here."
  :884–887; Apply is disabled when `joinerOutlook.outcome === 'none'` (:898); labels F§I2.
- Server re-judges every row on apply (`_apply_with_joiners`, `updates_joiners.py:779–…`): all or none.

### F§D7 Rows of a joiner sheet that match an EXISTING person

There is no "joiner sheet" mode on the server: the file is an ordinary `kind='lasting'` file. `review` splits
rows by the desk's matching ladder (code → email → name): a **matched** row becomes a normal grid row whose
filled cells (team, job, contract start, wage, pay items…) are judged as **changes to that existing person**
(`updates_desk.py:549–775`); only rows that match nobody reach the new-employee path. So a name that already
exists in a new-employee sheet shows as an update of that person, in "Already here", and would be applied as
such unless left out. Among the unmatched rows, look-alikes are blocked, never merged: "This looks like %s, who
is already here. Nobody is added…" (`updates_joiners.py:419, 437, 663`), file duplicates (:671), someone already
waiting for approval (:678) — rules listed at `updates_joiners.py:13–23`.
`pb_pay_scales/models/joiners.py:101–135` adds a wage from the pay scale to a judged row (cell with `note`
"From the pay scale") — server only, no JS.

---

## F§E — Entry points and everything that touches the component from outside

### F§E1 "Many at once" (Add employee → Updates)

- Tile: `nh.xml:187–190` (`t-if="many"`, "Many at once" / "Fill a sheet for a whole intake, in Updates");
  `many` = `nh.data.features.many` (`pb_new_hire/static/src/js/step_who.js:48`), server
  `pb_new_hire/models/hiring.py:130` `out['many'] = 'pb.updates.desk' in self.env`.
- Click: `manyAtOnce()` `nh.js:655–666` → `orm.call("pb.new.hire", "many_at_once", [])` →
  `!res.ok` ⇒ toast `res.message`; else `action.doAction(res.action, { additionalContext: res.context || {} })`.
- Server `pb_new_hire/models/hiring.py:482–500`: gates (`_gate`, Updates `_gate`, `_joiner_refusal(1)`) then
  `{'ok': True, 'action': 'pb_updates.action_pb_updates_desk', 'context': {'pb_nh_joiners_sheet': True}}`.
  Test: `pb_new_hire/tests/test_hiring.py:296–304` asserts the action xmlid and `context['pb_nh_joiners_sheet']`.
- The patch, `pb_new_hire/static/src/js/hiring_patch.js:63–80` (whole of it):

  ```js
  patch(PbUpdatesDesk.prototype, {
      async loadHome() {
          const out = await super.loadHome(...arguments);
          const ctx = (this.props.action && this.props.action.context) || {};
          if (ctx.pb_nh_joiners_sheet && !this.pbnhJoinersDone) {
              this.pbnhJoinersDone = true;
              if (this.canHire) {
                  this.newUpdate("lasting");
                  if (!this.state.joinerSheet.open) { await this.openJoinerSheet(); }
              }
          }
          return out;
      },
  });
  ```

  It depends on: `loadHome` (patched name), `props.action.context`, `canHire`, `newUpdate("lasting")`,
  `state.joinerSheet.open`, `openJoinerSheet()`. **Renaming or removing any of these breaks it silently** (a
  missing method throws inside `onWillStart` → the desk shows nothing). This is the standalone action, so there
  is no hub chrome and `props.embedded` is falsy.
- This file is in `pb_new_hire`: changing it means shipping both modules together; `pb_new_hire` has a `.pot`
  (`pb_new_hire/i18n/pb_new_hire.pot`) and static gates (`pb_new_hire/tests/test_static.py`: S1 vendor name,
  S2 every icon name exists, S3 no emoji, S4 `_t` import form).
- No `pb_back` is passed, so `hubBack(props)` would return `{fromStack: true}` and a `HubBackChip` would label
  itself from the breadcrumb stack (F§J6).
- **NOT VERIFIED:** whether `props.action.context.pb_nh_joiners_sheet` survives a browser reload of the Updates
  action (additional context is not part of the URL; prove by reloading after "Many at once" and logging
  `props.action.context`). `pbnhJoinersDone` only guards within one mount.

### F§E2 The People hub lens (`props.embedded`)

- Embedding component: `HubShell` (`pb_hub/static/src/js/hub_shell.js`), mounted by `PbPeopleHub`
  (`pb_people_hub/static/src/xml/people_hub.xml:8–10`). Lens mount: `pb_hub/static/src/xml/hub_shell.xml:165–168`
  `<div class="pbhub-lens"><t t-component="lensDef.Component" t-key="'lens-' + state.lens" t-props="lensProps"/></div>`
  — **the lens is remounted on every lens switch (no state cache); an unfinished flow survives only as a draft.**
- Layout around it (`hub_shell.xml:19–200`, `pb_hub/static/src/scss/hub_shell.scss`): top command bar
  `.pbhub-top` (padding `9px 16px`, :36–42) + `.pbhub-location` breadcrumb strip; then `.pbhub-low` (flex row,
  :202–207) = **`.pbhub-rail` — a hub sub-menu rail already on the LEFT, `flex: 0 0 80px`, never scrolls**
  (:220–240, "THE RAIL STANDARD") + `.pbhub-canvas` (flex 1, :433–440) + optional `.pbhub-dock` (268px, :548;
  the People hub config defines no dock).
- `.pbhub-lens` is a definite-height flex box; its child gets `flex: 1 1 auto; min-width: 0; min-height: 0;
  width: 100%` (:441–453). The desk root is its own scroll container: `.pbim.pbu-root { height: 100%;
  overflow-y: auto; overflow-x: hidden; padding: 22px 24px 40px }` (`desk.scss:20–29`), content capped by
  `.pbu-wrap { max-width: 1240px; margin: 0 auto }` (:33–39).
- Width available to the desk in the hub = viewport − 80px rail. Arithmetic from the above (derived, not
  measured): 1440 viewport → 1360 canvas → 1312 inside padding → wrap 1240; with a 236px step rail + 20px gap the
  stage is ≈ 984px. 1280 viewport → wrap 1152 → stage ≈ 896px. ≤767px the hub rail turns into a top row
  (`hub_shell.scss:659–661`).
- A second (step) rail therefore sits to the right of the 80px hub rail. Sticky positioning inside the desk is
  relative to `.pbu-root` (the scroller), exactly as the studio's is relative to `.pbim.pbnh`.
- Other lenses in the same registry (for sequence context): `records` (40), `updates` (41), plus agency,
  assets, contracts, family, privacy, exits, newjoiners, jobs, orgchart, pay, probation, where.

### F§E3 Standalone action doors (all open `pb_updates.action_pb_updates_desk`; no context except F§E1)

| Door | Where |
|---|---|
| Import screen tile "Update employees from a sheet" | `pb_import/models/pb_import.py:60–63` |
| Country payroll dashboards' "Get/Import employee data" | `pb_updates/models/updates_retire.py:30–43` (`_pb_open_updates`) |
| "This file is used for this pay run only" link on Run Payroll + Load Pay Data | `pb_updates/static/src/js/monthonly.js:14–20` (`pbuOpenUpdates`) |
| Retro board | `pb_retro/models/retro_board.py:147, 721, 754` (`has_updates`, `updates_xmlid`) |
| Command palette row "Updates" | `desk.js:2690–2698` — opens the **hub lens**, not the standalone action |
| Test pinning the import tile | `pb_updates/tests/test_updates_p3a.py:817–820` |

All of these land on the HOME view (`state.view = "home"`).

### F§E4 Greps for anything else that a markup change can break (run on `origin/19.1`)

| Search | Hits outside `pb_updates` |
|---|---|
| `patch(PbUpdatesDesk` / `PbUpdatesDesk` / `UpdReview` | `pb_new_hire/static/src/js/hiring_patch.js:22, 63` only (+ a doc line) |
| `t-inherit="pb_updates.` | **none** |
| `@pb_updates/` imports | `pb_new_hire/static/src/js/hiring_patch.js:22` only |
| CSS `pbu-` | **none** in any module (one hit in `docs/handovers/updates/UPDATES_LEDGER.md`) |
| `pb_updates_desk` (js/xml/py) | the doors in F§E3 + `pb_pay_scales/i18n/*.po` model names |
| `data-coach` inside `pb_updates` | **none** |

Inside `pb_updates`: `monthonly.js:12` imports `icon` from `updates_review`; `ytd.js:22–23` imports
`PbUpdatesDesk`, `UpdReview, plural, dayLabel, moneyLabel, cellKind`; `desk.js:36–42` imports from review
`UpdReview, icon, plural, reviewCounts, changesToSend, PAGE_ROWS, dayLabel, rowStart, startBuckets, oneoffTotals,
moneyLabel, leaveTotals, qtyLabel, LANE_ICON, laneLabel, SCHEME_TARGET, joinersToSend, bindRow, cellFromItem,
newRowFrom, unmatchedPayload, ADVANCE_TARGET, schemesToSend`. `desk.js` exports `defaultName, monthLabel,
whenLabel, offSchemeLine, PbUpdatesDesk, UPDATES_GATE`.

DOM selectors used from JS (keep them): `document.querySelector(".pbu-root")` (`desk.js:613`);
`.pbu-grid [data-cell="<rowKey>|<fieldId>"]` (`review.js:1171`). Test-ish hooks in markup: `data-p5="way-out"`,
`data-fix` (ytd.xml:13–16), `data-cell` (desk.xml:1250, 1257, 1284, 1292, 1294, 1309).

---

## F§F — Drafts

### F§F1 When and what the browser saves

- First save: `takeFile` → `saveDraft("match", true)` (`desk.js:1004`) — the only save that carries the file.
- Then: `go()` to match/review/apply → `queueDraft(0)` (:615); `toReview` → `saveDraft("review", false,
  {matched: matchedMap()})` (:1375); every user action → `queueDraft()` (debounce `DRAFT_DEBOUNCE = 900` ms, :56):
  `setTarget` :1161, `setWhenMode` :1636, `onWhenDate` :1645, `setScope` :1650, `onName` :1810, and UpdReview's
  `onChanged` (desk.xml:696). `confirmGuess` (:1188) does **not** queue a save.
- `queueDraft` no-ops when there is no draft yet, on `done`, or while `_restoring` (:2385).
- `saveDraft(step, withFile, extra)` (:2431–2452): first save tracked in `_draftFirst`; later saves chained in
  `_draftChain` (one at a time — ledger G51).
- `_saveDraftNow` (:2454–2474) payload:

  ```
  save_draft({ draft_id, kind: state.kind,
               month: (isYtd ? ytdCovers : isLeave ? cutover : month) || false,
               filename, file_b64: first ? b64 : "",
               columns: state.match ? matchColumns() : null,
               choices: draftChoices() ∪ extra,
               step: step || (view ∈ {match,review,apply} ? view : "match") })
  ```
- `draftChoices()` (:2403–2428): `{when:{mode,date,scope}, name (only if touched), fixes:[{row, emp_id, new,
  field_id, value|null, left}], binds:[{row, emp_id, label}], skipped:[row], addNew, newSkipped:[row]}` (+ `matched`
  from `toReview`).
- `applyNow` passes `draft_id`, and the draft record **becomes** the update (`_new_batch`,
  `updates_desk.py:~861–885`); `close()` keeps it and toasts "Kept as a draft…".
- Start-step choices are NOT in a draft: picked topics, leave types, joiner-sheet scheme. A draft exists only
  from the moment a file is read.

### F§F2 Server (`pb_updates/models/updates_drafts.py`)

- `save_draft` :40–77: needs `_can_write` (else `{ok:false, quiet:true}` — **read-only users get no drafts**);
  `choices` is **merged key by key** into the saved JSON (:51–53) and stored opaque in `draft_choices`
  (Text, `updates_batch.py:72`) → *a new front-end key in `choices` round-trips with no server change*;
  `columns` → `draft_columns`; returns `{ok, draft_id, saved_at}`.
- `kind`: `'oneoff'` or else forced to `'lasting'` (:61–65); leave / ytd overrides rewrite the kind and the date
  (`updates_leave_desk.py:1417–1431`, `updates_ytd_desk.py:1096…`). **`kind` is a server Selection
  (`updates_batch.py:96`) — a fifth kind cannot be stored there.**
- `_draft_row` :79–90: `{id, filename, kind, month, month_label, step, saved_at}` (+ `cutover, cutover_label`
  for leave, `updates_leave_desk.py:1433–1440`; + `covers_to, covers_label` for ytd).
- `open_draft` :103–121: the row + `ok, file_b64, columns, choices`.
- Drafts are private (`user_id = uid`, :97–99); a manager may discard another's (:123–153).

### F§F3 Step keys ARE validated server-side

`STEPS = ('match', 'review', 'apply')` (`updates_drafts.py:25`);
`step = step if step in STEPS else (draft.draft_step if draft else 'match')` (:50). An unknown key is **silently
replaced** by the previous step (or `match`). New rail step names must map onto these three keys when saving;
"What to update" and "Your sheet" have no key (no draft exists before a file).
Front-end readers of the key: `draftStep(d)` (`desk.js:547–550`, "Stopped at: Match columns / Review changes /
Apply", default Match) and `continueDraft` (`res.step === "match"` :2508, `=== "apply"` :2523).

### F§F4 `continueDraft(d)` (`desk.js:2478–2540`)

`open_draft` → `resetFlow(); setKind(res.kind)` + restore month/cutover/covers → `file = {name, b64, busy:true,
phase:"read"}` → **`go("start")`** (the Start view is the loading screen) → `draftId = res.id` →
`read_columns` (fresh, against today's records) → `buildMatch` → `restoreColumns(res.columns)` →
step `match` ⇒ `go("match")`; else `toReview(!!read.from_sheet)` (fail ⇒ match) → `restoreChoices(choices)` →
step `apply` and something to apply ⇒ restore `when` + name, `syncDefault(); toApply()`. `state.draftNotice`
collects sentences shown by `pb_updates.DraftNotice` (desk.xml:1010–1019) on Match and Review only.
`_restoring = true` for the whole run (no saves), one `saveDraft()` at the end (:2537–2539).

- `restoreColumns(saved)` (:2544–2567): per column, skipped when the heading changed; target restored when it is
  an identity, `when:start`, or still in `fieldLabels`; otherwise a notice "The column “%s” no longer has the
  place it was going to…". Restored columns get `how = "you"`.
- `restoreChoices(choices)` (:2571–2661): matched-people drift notices, re-binds (`bindRow`), skipped rows,
  `addNew` re-judge (F§D5), fixes replayed through `recheck` / `judgeNew`, "N fixes could not be put back".

Draft list on Home: desk.xml:94–127; getters `drafts / draftsShown / draftsMore / draftsMoreLabel`
(:520–523, `DRAFTS_SHOWN = 5`), `draftKind` :531–541 (lasting → "Lasting changes"), `draftIcon` :543–545,
`draftAge` :552–564 (amber after `DRAFT_OLD_DAYS = 30`), `discardDraft` :566–579.

---

## F§G — Match step

- `state.match` (`buildMatch`, `desk.js:1028–1042`): `{filename, rows, truncated, layoutKnown, fromSheet,
  fields: <topics>, schemes: [{id,name,count}], noScheme, columns: [{idx, head, samples: [], target, how}]}`.
- Target value set: `""`/`"ignore"`, `identity:code|name|email` (`identityOptions` :1044–1050),
  `when:start` (`WHEN`, :47; lasting only), `check:scheme` / `check:advance` (`SCHEME_TARGET`/`ADVANCE_TARGET`,
  review.js:182, 184; lasting only), or a card id (`f:<model>:<field>`, `c:<code>`, leave `…:avail|carry|taken`, ytd ids).
- `setTarget(col, value)` (:1156–1163): `how = "you"` (or `""` for ignore), clears `matchError`, `queueDraft()`,
  and `refreshSchemes()` when an identity column changed. `confirmGuess(col)` :1188 → `how = "confirmed"`.
  `duplicateOf(col)` :1191–1194: an earlier column with the same target wins.
- `kindOf(col)` (:1196–1217) → `{label, tone, icon}`; tones `none, key, when, person, contract, bank, pay, leave`;
  labels "Finds the person", "When it starts", "Their pay scheme", "Their mid-month advance", "About the person",
  "Contract", "Bank details", "Ongoing pay", "One-off pay", "Leave balance", "Kept with the balance",
  "Year-to-date figure", "Kept with the figures" (group from `fieldGroups` :1148–1154).
- `chipOf(col)` (:1219–1235) → `{tone, icon, label}`:

  | Condition | tone | label |
  |---|---|---|
  | duplicate | warn | Already used by “head”. Only that one is brought in. |
  | no target / ignore | muted | Not brought in (`how === "memory"`: Not brought in, as last time) |
  | `how: id` | ok | From a Payobook sheet |
  | `memory` | ok | Remembered from last time |
  | `label`, `identity` | info | Matched by name |
  | `guess` | warn | Best guess. Please check (+ button "Looks right", desk.xml:651–652) |
  | `confirmed` | ok | Confirmed by you |
  | `you` / default | pri | Matched by you |

- `matchCounts` (:1237–1249): `{total, placed, guesses, identity, values, dated}`.
  `matchLead` :1251–1267; `matchCheckLine` :1269–1272 ("N best guesses to check.");
  `matchRefusal` :1290–1297 (no identity column / no value column); `continueMatch` :1299–1306 →
  `state.matchError` or `toReview(false)`.
- **Problems-first sorting does not exist today**: the table iterates `state.match.columns` in file order
  (desk.xml:612); "problem" = `how === "guess"`, a duplicate, or no target. A row with no target gets `is-off`.
- "Goes to" `<select>` (desk.xml:620–642): fixed optgroups ("When it starts" lasting only, "Finds the person",
  "Pay scheme" lasting only) then `goesTo` groups (:1080–1135): non-pay topics as-is; pay items grouped as
  `<scheme> · N people in this file` (schemes present in the file, most people first) → "Used by several pay
  schemes" → divider "── Other pay schemes ──" (disabled optgroup, class `pbu-divider`) → other schemes by name →
  "Kept on contracts only". Option labels get " · adds to pay / takes from pay" when `f.role` is set.
- Scheme chips: `matchSchemes` (:1138–1146) → `{chips: [{key, label, count, tone}]}` only when a pay-item group
  has fields; markup desk.xml:588–595 (static chips). `refreshSchemes()` :1168–1186 re-counts through
  `file_schemes` / `oneoff_file_schemes` (silent, sequence-guarded).
- Remembered matching: server `pb.updates.layout` per company, keyed by a heading fingerprint
  (`updates_desk.py:411–418`; `layout_known` = exact fingerprint hit); written on apply (`_remember_layout`,
  `updates_desk.py:~825`). The browser only shows the result (`how: memory`, `layoutKnown`).
- Per-kind note under the table desk.xml:658–673; truncated note :596–599 (cap 10,000 rows,
  `MAX_ROWS`, `pb_records_io.py:61`); the bar :675–684 ("Back" → `go('start')`, primary "Show me the changes").
- Auto-skip today: only `res.from_sheet` (F§C5 step 7). Stepper then shows Match as `skip` (struck through).
  "Change the matching" on the review (desk.xml:1030, `changeMatching`) is the way back in.

---

## F§H — Review component (`review.js`, template `pb_updates.UpdReview`)

### F§H1 Props (`review.js:654–669`) and mount (desk.xml:691–696)

`rv` (Object, the parent's reactive object), `canWrite?`, `recheck(changes)`, `lookup(term)`, `onBack`,
`onContinue`, `onChangeMatching?`, `judgeNew?(rows)`, `canHire?`, `onChanged?`.
Mounted as `<UpdReview rv="state.rv" canWrite="canWrite" recheck.bind="recheck" lookup.bind="lookup"
onBack.bind="backFromReview" onContinue.bind="toApply" onChangeMatching.bind="changeMatching"
judgeNew.bind="judgeNew" canHire="canHire" onChanged="() => this.queueDraft()"/>`.
Props are validated (a closed list): **an extra prop is a hard error in dev mode** — add it to `static props`.
`setup` :671–678: `ui = useState({finder:-1, flash:"", newBusy:false, newError:""})`,
`this._rv = useState(this.props.rv)` — taken once; the component relies on the parent remounting it for a new
review (the `t-key="state.view"` wrapper, desk.xml:25).
The component owns its **Back / Continue bar** (desk.xml:1226–1234): a shell with its own sticky bar must either
keep this bar or move those two buttons out (they call `props.onBack` / `props.onContinue`, gated by
`canContinue` and `props.canWrite`).

### F§H2 The `rv` object (`desk.js:1330–1372`; server `review`, `updates_desk.py:610–620, 742–775`)

```
{ addNew, newRows, newOutlook, filename, summary: {rows, columns_ignored: [], …}, identity: code|name|email,
  truncated, fromSheet, columns: [{field_id, label, group, idx, head, lane, role?, unit?, count?}],
  rows: [{key:"r<i>", row, emp_id, method, name, code, department, twice, cells: {field_id: cell},
          start?, scheme?, scheme_ids?, no_scheme?, scheme_text?, advance_text?, scheme_change?, scheme_suggest?,
          paid_month?, paid_note?, policy?, late?, late_note?, bound?, boundLabel?}],
  unmatched: [{row, code, name, email, why, values: {field_id: value}, start?, scheme?, advance?,
               skipped, bound, boundTo?, asNew?, newWhy?}],
  pay_items, schemes: [{id,name,count}], no_scheme, dated, today, defaultStart,
  leave, cutover, cutover_label, policy_people, ytd, covers_to, covers_label, tax_year, tax_year_label, late,
  oneoff, month, month_label, currency: {symbol, position, digits}|null,
  scheme: null,                       // the scheme chip filter
  filter: rows.length > 300 ? "chg" : "all", allCols: false, limit: PAGE_ROWS (150), fix: null,
  stats: {rows} }
cell = { status: ok|refused|same|dup|off_scheme, old, new, why, value, cleared?, left?, fixed?, date_refused?,
         amount?, role?, unit?, consumed? }
```

`cellKind(cell)` (review.js:125–133): `blank | off | left | dup | change | fix | same`.

### F§H3 CHROME around the grid (candidates for lighter treatment) — in template order

| Block | desk.xml | Getter / logic (review.js) |
|---|---|---|
| "This is a Payobook sheet…" note + "Change the matching" | 1026–1032 | `rv.fromSheet`, `props.onChangeMatching` |
| Hero sentence `p.pbu-sum.is-<tone>` (`aria-live`) | 1034–1036 | `heroParts` :689–743 → `{lead, tail, tone: fine\|att}`; variants: schemes only / nothing to change / only new people / ytd / leave / oneoff / lasting, + "It also adds N new employees." |
| Identity + ignored columns line | 1037–1039 | `identityLine` :745–751, `ignoredLine` :753–756 ("Not brought in: a, b.") |
| Truncated note | 1040–1043 | `rv.truncated` |
| Add-new-employees switch | 1047–1059 | F§D5 |
| "Rows match nobody" band (+ `UpdPersonFinder`) | 1062–1098 | `openUnmatched` :1233, `unmatchedTitle/Values`, `valuesWaiting`, `startFind/cancelFind/skip/unskip/bind` :1249–1260 — *behaviour, not decoration* |
| Leave strip | 1101–1105 | `leaveStripLine`, `leaveSummary`, `leavePolicyChip` :792–804 |
| Year-to-date strip | 1108–1112 | `ytdStripLine`, `ytdSummary`, `ytdLateChip` — **patched in `ytd.js:62–85`** |
| One-off strip | 1115–1122 | `stripMonthLine` :811, `totals`/`money` :778–779, `paidMonthRows` :788, `paidMonthChip` :812–816 |
| Scheme chips (filter buttons) | 1124–1134 | `schemeChips` :841–850, `setScheme` :852–856 |
| Lane strip | 1137–1145 | `laneStrip` :1094–1102 (empty for oneoff/leave/ytd) |
| Toolbar: filters | 1147–1156 | `filters` :758–775: all "Everyone", chg "With changes", att "Needs attention", same "Nothing to change", + off ("Not in their pay scheme" / "Not used for this person", quiet), later "Starts later", past "Dated in the past"; `setFilter` :869–873 |
| Toolbar: legend | 1157–1165 | static: Changes, Needs a fix, Left out, Stays the same, (pay items) Not in their pay scheme, (leave) Not used for this person, Blank in your file — swatches `.lg-*` desk.scss:337–346, 527 |
| Grid foot | 1218–1221 | `moreRows`/`showMore`/`moreLabel` :1066–1071 (paging: `PAGE_ROWS = 150` more each time), `hiddenColumns`/`columnsToggleLabel` :1087, 1104–1108 |
| Hint paragraph | 1222 | static ("Click a red cell to sort it out here…") |
| Attention note / no-write line | 1224–1225 | `attentionNote` :1265–1269, `noWriteLine` :1270–1272 |
| Bar | 1226–1234 | `continueLabel` (:492–499 fn, getter :1263): "Nothing to apply yet" / "Continue without the N that need attention" / "Continue"; `canContinue` :1264 = `changes > 0 \|\| newPeople > 0 \|\| schemes > 0`; Continue is **not rendered** without `props.canWrite` |

`counts` = `reviewCounts(rv)` (:251–312): `{changes, people, cells, rowsOpen, attention, leftOut, offScheme,
cleared, newPeople, newFix, schemes, rows:{all, chg, att, same, off, later, past}}`. The desk's Apply step
reads the same function (`applyCounts`), so the review and Apply can never disagree.

### F§H4 GRID / CELL behaviour (do not restyle structurally)

- Table `table.pbu-grid` in `div.pbu-scroll.pbu-grid-wrap` (desk.xml:1168–1217): `max-height: 62vh`
  (desk.scss:348), sticky header row (:355), sticky first column `th.pbu-who` (:361, width `$pbu-who-w: 210px`,
  :18), sticky "Starts" column when `has-starts` (:561–566), sticky group rows (:960–961).
  `columns` getter (:1074–1085) hides columns where nothing happens unless `rv.allCols`.
- Header cell extras (1174–1186): original heading, lane tag, leave/ytd/oneoff column tags and totals
  (`leaveColTag` :805–810, `ytdColTag` in ytd.js, `roleLabel`/`colTotal` :780–787).
- `pb_updates.UpdRow` (desk.xml:1240–1353): person header cell (new-employee variant 1242–1266: state tag,
  scheme pick/notes, "Don't add"; existing variant 1267–1298: tags, scheme, scheme change/suggestion), "Starts"
  cell (`startCell` :823–837), value cells (`cellClass` :1111–1116 → `pbu-c pbu-c--<kind> [is-fixed] [is-flash]
  [is-open]`; `cellTitle` :1118–1132; `isActionable` :1134–1137; click/Enter/Space → `openFix` :1146–1149,
  `onCellKey` :1151–1159), and the fix row (`rowOpen`, `<UpdFixRow>` 1343–1352).
- `UpdFixRow` (review.js:504–585, template 1355–1381): own draft text, `check()` → `props.onCheck(value)`,
  Esc closes, Enter checks; "Leave this one out" / "Bring it back".
  Handlers on UpdReview: `checkValue` :1195–1216, `leaveOut` :1218–1223, `restore` :1225–1230,
  `closeFix`/`focusCell` :1161–1174 (returns keyboard focus to the cell via the `data-cell` selector).
- `UpdPersonFinder` (review.js:590–646, template 1383–1401): 220 ms debounce, arrow keys, Enter, Esc.
- G7 (ledger): `.pbu-who` once meant two things in one root and turned table header cells into flex boxes —
  one class, one meaning per root.

---

## F§I — Apply and Done

### F§I1 Apply template blocks (`desk.xml:700–905`) — `.pbu-apply` is a 2-column grid (`desk.scss:464–465`)

| Block | Lines | Shown when | Behind it |
|---|---|---|---|
| Steps | 701 | always | |
| Heading "Name it and apply it" | 702–705 | always | |
| Name field `#pbu-name` (maxlength 200) + error | 707–713 | always | `state.apply.name`, `onName` :1806–1811, `onNameKey` :1813 (**Enter = `applyNow()`**), `state.apply.error` |
| Three counts: People / Values (label varies by kind) / Left out | 714–733 | always | `applyCounts` :1731 = `reviewCounts(rv)`; `oneoffEachLine` :665 |
| Off-scheme line | 734 | `applyOffScheme` | :2071–2076 |
| Lane cards "What happens to each part" | 737–753 | `isLasting and state.lanes.length` | `refreshLanes` :1497–1511, `laneValues` :1513–1517, `laneOutIcon` :1519–1521, `WayOut` when `outcome === 'nobody'` |
| "Working out who approves what…" | 754 | `isLasting and state.lanesBusy` | |
| New employees card | 756–768 | `isLasting and newCount` | `joinerCount` :1489–1491, `joinerCardLine` :1478–1482, `joinerOutIcon` :1484–1487 |
| Pay scheme card | 771–782 | `isLasting and schemeCount` | `schemeCountLine` :1464–1466, `schemeCardLine` :1456–1459, `schemeOutIcon`, `schemeBlocked` :1467 |
| Month card + totals | 785–797 | `isOneoff` | `monthCardTitle` :666, `monthCardBody` :667–669, `applyTotals` :1803, `money` :1804 |
| Leave card | 799–815 | `isLeave and leaveApply` | `leaveApply` :2226–2231, `leaveCardTitle` :2233–2240, `leaveTotalLabel` :2242–2249, `state.leaveOutlook`, `leaveOutIcon` :2277–2280 |
| `YtdApply` | 817 | `isYtd` | ytd.xml:53–72; `ytdApply` ytd.js:145–155, `ytdCardTitle` :156–158, `state.ytdOutlook`, `ytdOutIcon` |
| "When do these changes start?" card | 819–862 | `isLasting` | F§I3 |
| Closing note (one of five) | 864–883 | by kind | oneoff "You can cancel these…" · ytd "You can undo this." · leave "What undo can do." + `leaveUndoLine` :2252–2264 (warn tone with a policy) · schemes-only "A pay scheme change is changed back from the person's record." · default "You can undo this." (+ pay-scheme sentence) |
| New-employee warning | 884–887 | `isLasting and newCount` | static |
| Busy bar | 889 | `state.apply.busy` | |
| Permission refusal (one of three) | 890–892 | `!mayLeave` / `!ytdInfo.may_send` / `!canWrite` | |
| Bar: Back + primary | 893–904 | primary rendered only if `isLeave ? mayLeave : isYtd ? ytdInfo.may_send : canWrite` | `applyIcon` :1795–1800, `applyLabel`, `applyNow` |

Primary button disabled expression (desk.xml:898, verbatim):
`state.apply.busy or nameMissing or (!applyCounts.changes and !newCount and !schemeCount) or (isLasting and
(whenDateError or tooManyDates)) or (newCount and state.joinerOutlook and state.joinerOutlook.outcome === 'none')
or schemeBlocked`.

`toApply()` (`desk.js:1411–1426`) sets the default name unless `apply.touched` — ytd "Year-to-date figures
%(year)s, up to %(date)s"; leave "Leave opening balances as at %s"; oneoff "%s one-off pay items"; lasting
`defaultName()` = "<Month YYYY> update" (:58–60) — then `go("apply")` and fires six refreshes
(`refreshPaid, refreshLanes, refreshJoinerOutlook, refreshSchemeOutlook, refreshLeaveOutlook, refreshYtdOutlook`).
They run on **every** entry to Apply (including Back → Continue).

### F§I2 `applyLabel` variants (`desk.js:1733–1793`)

| Case | Idle | Busy |
|---|---|---|
| ytd | "Set N figure(s)" (outlook `now`) / "Send N figure(s) for approval" | "Sending N figure(s)…" |
| leave (n = `leaveApply.balances`) | "Set N balance(s)" / "Send N balance(s) for approval" | "Sending N balance(s)…" |
| oneoff | "Send N one-off amount(s)" | "Sending N one-off amount(s)…" |
| lasting, schemes only | "Change N pay scheme(s)" / "Send N pay scheme change(s) for approval" | "Sending…" |
| lasting, new people only | "Add N new employee(s)" (outlook `now`) / "Send N new-hire request(s)" | "Sending…" |
| lasting, changes + new people | "Apply %(changes)s and add %(people)s" | "Applying N change(s)…" |
| lasting, future + today | "Apply and schedule N change(s)" | same |
| lasting, future only | "Schedule N change(s)" | same |
| lasting, lanes split | "Apply %(now)s and send %(send)s for approval" (`laneSplit` :1524–1530) | same |
| lasting, lanes all waiting | "Send N change(s) for approval" | same |
| lasting, default | "Apply N change(s)" | same |

### F§I3 The "when" card (lasting only; `desk.xml:819–862`)

- Segmented "Today" / "Pick a date" (`setWhenMode` :1635–1642; default picked date = 1st of next month);
  date input bounded by `whenBounds` (:1606–1610, ± `REACH_DAYS = 366`); `whenDateError` :1620–1628.
- Sub-heading depends on `state.rv.dated` (file has its own start-date column).
- Hold-scope radios shown only when `futureInPlay` (:1656–1658): `pay` "Pay and contract changes wait; personal
  details change today" / `all` "Everything waits until that date" (`setScope` :1650).
- `whenSummary` :1672–1689 (from `buckets` = `startBuckets(rv, scope)` :1653);
  `tooManyDates` :1668 (`MAX_DATES = 6`, :51) + `tooManyDatesLine` :1691–1694;
  `paidNote` :1696–1702 (needs `when.paid` from `refreshPaid` :1706–1726 and `pastInPlay`).
- `defaultStart` :1613–1618 → `syncDefault()` :1630–1633 writes `rv.defaultStart` (this makes the review's
  "Starts" column appear when the user goes Back).

### F§I4 `applyNow` (`desk.js:1817–1863`) and the Done view (`desk.xml:908–984`)

`applyNow` guards: `a.busy`; permission (`isYtd ? ytdInfo.may_send : canWrite` — note: leave uses `canWrite`
here while the button uses `mayLeave`); name missing → `a.error`; lasting date errors → `a.error`. Then waits for
the first draft save, calls `apply` (F§B6); `!answer.ok` → `a.error = answer.msg`; success → `draftId = 0` when
`batch_id`, `state.done = answer`, `go("done")`.

Done blocks and getters: icon/tone expression (909–911) · `doneTitle` :1924–1957 · `doneLine` :2010–2064 ·
`doneWhenLine` :1960–2003 · `doneLanes` :1874–1877 + `doneLaneLine` :1879–1897 + `doneLaneTone` :1899–1902
(+ `WayOut`) · `doneJoiners` :1910 · `doneSchemes` :1468 + `doneSchemeLine` :1469–1476 · `doneNotAddedLine`
:1918–1922 · `doneLaterNote` :2005–2008 · `doneOffScheme` :2066–2069 · approval route `state.done.route` +
`stepTone` :2093–2095 · `refusedRows` :2078–2091 · buttons: "Back to Updates" (`close`), "See the year-to-date
figures" (`openYtdView`, ytd only), Undo (`canUndoDone` :2121–2125, `undoDoneLabel` :2113–2117, `undoDone`
:2097–2111). Helpers `doneParts` :1869, `doneScheduled` :1871, `doneOnlyLater` :1904–1907,
`doneOnlyWaitingHires` :1913–1916. **The Done view does not call `pb_updates.Steps`.**
`doneLine` reads `this.applyCounts` (→ `state.rv`) and `refusedRows` reads `state.rv`: `rv` must stay alive on Done.

---

## F§J — Styling

### F§J1 Desk root and tokens

- Root classes `pbim pbim-page pbu-root` (desk.xml:10). `.pbim` emits every `--pbim-*` token
  (`pb_import_kit/static/src/scss/import_kit.scss:55–57`, mixin `pbim-root-vars`
  `import_tokens.scss:58–95`) and sets `font-family: "Inter", -apple-system, …` (:57).
  Inter is self-hosted (`pb_import_kit/static/src/scss/fonts.scss:20–24`, `InterVariable.woff2`).
- Key values (`import_tokens.scss:9–54`): primary `#5A4BB0`, hover `#4A3D96`, light `#CBC2EE`, dark `#241F52`,
  ink `#1B1733`, soft `#EDEAF8`, muted `#64748B`, line `#E2E8F0`, line-2 `#F1F5F9`, bg `#F5F6FA`, surface `#fff`,
  green `#2E7D4F`/`#E3F2E9`, rose `#DC2668`/`#FCE7EF`, amber `#D97706`/`#FEF3C7`, cyan `#2563EB`/`#E5EDFD`,
  slate `#64748B`/`#EEF1F5`, teal `#0F766E`/`#E0F2F1`; radii `--pbim-r 14px`, `-sm 10px`, `-lg 18px`.
- Desk-own tokens: `--pbu-change/-fix/-left/-off` (`desk.scss:21–24`), lanes `--pbu-lane-{details,pay,bank}[-soft]`
  (:829–834), new people `--pbu-new`, `--pbu-new-soft` (:935–936). Sass var `$pbu-who-w: 210px` (:18).
- Type: `.pbu-h1` 24/800, `.pbu-h2` 18/800, `.pbu-h3` 14/800, `.pbu-lead` 14, `.pbu-sub` 12.5 (:48–54).
  Card `.pbu-card` (radius `--pbim-r-lg`, shadow, :59–64); `.pbu-flow { padding: 20px 22px; gap: 16px }` (:67).
- Building blocks with lines: icon badge `.pbu-ib[.sm]` + tones :74–83 · chips `.pbu-chip--*` :86–97 ·
  `.pbu-count-pill` :98–102 · `.pbu-spin` :125 · `.pbu-prog` :133 · `.pbu-note` :141 · `.pbu-refuse` :154 ·
  `.pbu-msg` :160 · hero :169–178 · tiles `.pbu-tiles/.pbu-tile` :180–191 (grid `repeat(auto-fit,
  minmax(210px, 1fr))`) · stepper :217–231 · topics :233–248 · `.pbu-split` :250 · `.pbu-drop` :254–272 ·
  `.pbu-scroll` :273 · `.pbu-select/.pbu-input` :274–279 · `.pbu-bar` :310–315 · `.pbu-toolbar` :326 ·
  `.pbu-legend` :337 · grid :348–424 · unmatched band :426+ · `.pbu-apply` :464 · `.pbu-counts` :468 ·
  `.pbu-done` :477 · schemes strip :499–508 · `.pbu-when-card` :591 · `.pbu-kinds/.pbu-kind-card` :650–651 ·
  `.pbu-month` :663 · `.pbu-attend` :683 · `.pbu-oneoff-strip` :697 · lanes :837–896 · `.pbu-toggle` :905 ·
  `.pbu-newchoice` :939–953 · `.pbu-newsheet` :990–1005 · `.pbu-draftsaved` :1020 · `.pbu-note--draft` :1024.
- One breakpoint: `@media (max-width: 720px)` (:753–767). Keyframes `pbu-in, pbu-open, pbu-spin, pbu-fill,
  pbu-pop, pbu-settle` (:770–778); reduced-motion blocks :780, :915, :1030.
- File header rule (:14–15): never Sass `min()`/`max()` with mixed units — Dart Sass evaluates them and one bad
  call breaks the whole bundle (the studio uses `unquote("min(440px, 100%)")`, nh.scss:716).

### F§J2 Buttons (`pb_import_kit/static/src/scss/import_kit.scss:156–168`, all scoped under `.pbim`)

`.pbim-btn` (inline-flex, gap 7px, radius `--pbim-r-sm`, padding `9px 16px`, 13px/800) with modifiers
`.primary` (solid indigo), `.outline`, `.ghost` (white, line border), `.danger`; `:disabled` grey;
`.pbim-btn-sm` (`5px 11px`, 11.5px, radius 8px). Desk extras: `.pbu-btn-lg` (`desk.scss:107`), `.pbu-link`
(text button, :108+). Inside `.pbu-bar` buttons may wrap (:310–315).

### F§J3 The studio shell to clone (`pb_new_hire/static/src/scss/new_hire_studio.scss`, all under `.pbim.pbnh`, :11)

Root (:36–43): `height: 100%; overflow-y: auto; overflow-x: hidden; background: var(--pbnh-canvas);
font-size: 14px; line-height: 1.5`. Tokens :12–35 map onto `--pbim-*` (`--pbnh-p`, `-p-h`, `-p-soft`,
`-p-light`, `-p-dark`, `-ok[-soft]`, `-warn #B45309`/`#FDF1DD`, `-err`, `-teal`, `--pbnh-line2: #EEF0F6`,
`--pbnh-faint: #94A0B4`, `--pbnh-soft: #FAFAFD`, `--pbnh-r: 14px`, `--pbnh-shadow: 0 1px 2px rgba(30,27,46,.05),
0 8px 24px rgba(30,27,46,.06)`, `--pbnh-display: 'Manrope', 'Inter', system-ui, sans-serif`).

| Piece | Line | Values |
|---|---|---|
| `.pbnh-top` | 58–63 | `position: sticky; top: 0; z-index: 20; background: card; border-bottom: 1px solid line; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 10px 20px; min-height: 52px` |
| `.pbnh-crumb` | 64–66 | muted 13px, flex gap 6px; `b` = ink, display font, 15px; `.pbnh-crumb-sep` faint |
| `.pbnh-sp` | 54 | `flex: 1` spacer |
| `.pbnh-prog` | 67–68 | flex, gap 10px, 13px muted; `b` ink |
| `.pbnh-bar` | 69–70 | `width: 110px; height: 6px; border-radius: 9px; background: line2`; inner `i` green, `transition: width .4s` |
| `.pbnh-btn` | 73–88 | radius 10px, padding `8px 14px`, 600 / 13.5px; `--pri`, `--out`, `--sm` (`5px 10px`, 12.5px, radius 8px), `--ghost`, `--big`; disabled `opacity .45` |
| `.pbnh-work` | 97–100 | `display: grid; grid-template-columns: 236px minmax(0, 1fr) 328px; gap: 20px; align-items: start; padding: 20px` (third column = the record panel, which Updates has no equivalent of) |
| `.pbnh-work--one` | 101 | single column, `max-width: 640px; margin: 40px auto` |
| `.pbnh-steps` (rail) | 104 | `position: sticky; top: 72px; display: flex; flex-direction: column; gap: 2px` |
| `.pbnh-steps h3` (group caption) | 105–106 | 11px/600 uppercase, `letter-spacing .08em`, faint, padding `10px 10px 6px` |
| `.pbnh-step` (rail item, a `<button>`) | 107–113 | flex, gap 11px, `align-items: flex-start`, radius 12px, padding `9px 10px`, width 100%; hover `#ECEDF6`; `.is-cur` = card background + shadow |
| `.pbnh-dot` | 114–122 | 26×26 circle, 700/12px, `background: line2; color: muted`; svg 14px stroke 3; `.is-cur` → primary/white; `.is-done` → ok-soft/ok; `.is-warn` → warn-soft/warn |
| step text | 123–128 | `b` 600/13.5px; `small` muted 12px/1.35 `overflow-wrap: anywhere`; `.is-warn small` warn; `.is-done small` ok; `.is-soon small` faint |
| `.pbnh-stage` | 131 | `min-width: 0; display: flex; flex-direction: column; gap: 16px` |
| `.pbnh-step-in` | 132 | column, gap 16px, `animation: pbnh-rise .22s ease-out` |
| `.pbnh-eyebrow`, `.pbnh-q h1` | 135–137 | eyebrow 12px/600 uppercase primary; h1 27px/800; `p` max 62ch |
| `.pbnh-card`, `.pbnh-pad` | 138–139 | card bg, 1px line, radius 14px; pad `16px 18px` |
| `.pbnh-nav` | 144 | `display: flex; justify-content: space-between; gap: 10px; padding-top: 4px; flex-wrap: wrap; align-items: center` — **NOT sticky** |
| `.pbnh-nav-k` | 145 | faint 12px, inline-flex gap 6px |
| `.pbnh-kbd` | 146 | `border: 1px solid line; border-bottom-width: 2px; border-radius: 5px; padding: 0 5px; font-size: 11px; color: muted; background: card` |
| breakpoints | 735–751 | ≤1180px: `210px minmax(0,1fr)` (panel drops under the stage) · ≤820px: one column, rail becomes a horizontal scroller (`flex-direction: row; overflow-x: auto`), captions and `small` hidden, steps become bordered pills, `.pbnh-bar` and `.pbnh-nav-k` hidden, top padding `10px 16px` · ≤600px: `.pbnh-crumb-path` hidden |
| reduced motion | 773–775 | all animation/transition off |
| keyframes | 778–782 | `pbnh-rise` (translateY 8px, opacity .3 → 1), `pbnh-fade`, `pbnh-turn`, … |

The studio's markup for the shell: `nh.xml:10–28` (top), `:85–123` (work, rail, stage, nav), rail item
`:91–98` (`aria-current="step"`, dot shows a tick when done else the number, `<b>` title + `<small>` live status),
nav `:111–122` (ghost Back with the previous step's title; `Ctrl` `Enter` kbd hints; primary with
`current.next` label + `arrowRight`). Rail JS: `STEP_KEYS` `nh.js:38`, `status(key)` → `{state: done|todo|warn|soon,
text}` :1296–1366, `stepClass` :1367–1370 (`pbnh-step is-<state>[ is-cur]`), `doneCount`/`progressLine`
("%(done)s of %(total)s steps done")/`progressStyle` :1371–1379, `current/prevStep/nextStep` :1380–1382,
`go(key)` :1384–1401 (smooth scroll of the root to top, honours reduced motion).

**Reuse constraints (facts):**
1. Every `.pbnh-*` rule is nested under `.pbim.pbnh`, and `pb_updates` does not depend on `pb_new_hire`
   (F§A2). The classes cannot be used from the desk as they are; the studio itself was made by cloning the
   Workforce set-up shell under a new prefix ("grep-checked free", nh.scss:4–6).
2. The studio's sticky offsets assume its own scroll root; the desk's scroll root is `.pbu-root` (F§E2), which
   today has `padding: 22px 24px 40px` — a sticky top bar inside padded content does not sit flush.
3. The studio is a standalone action only (no `embedded` mode); the desk also runs inside the hub beside an 80px
   rail, so the studio's viewport breakpoints are 80px optimistic there.
4. `'Manrope'` is first in `--pbnh-display`, but no backend `@font-face` for Manrope exists at this commit (the
   only Manrope files are `biztinct_website/static/src/fonts/*.ttf`). **NOT VERIFIED** what the studio's headings
   actually render in (prove with `getComputedStyle(h1).fontFamily` + the Fonts panel on the live studio).

### F§J4 Ctrl+Enter in the studio (`nh.js`)

`useExternalListener(window, "keydown", (ev) => this.onKey(ev), { capture: true })` (:231).
`onKey` (:1437–1472): Esc closes the in-page dialog; ignores events outside `this.root.el` or while
loading; `Enter` + (`metaKey` || `ctrlKey`) → `preventDefault(); this.primary()`; plain Enter in a text input
moves focus to the next field, or runs `primary()` on the last. `primary()` (:1474–1484) = `send()` on the last
step else `next()`. Step components guard their own Enter with `!(ev.metaKey || ev.ctrlKey)`
(`step_docs.js:199`, `step_role.js:217`, `step_welcome.js:131`).
In the desk today the only Enter shortcut is the name field → `applyNow()` (`desk.js:1813`), plus Enter/Esc in the
fix row and the person finder (F§H4) — a global Ctrl+Enter must not fire while those have focus.

### F§J5 Icons in the top bar / rail: see F§K.

### F§J6 `HubBackChip`

- `pb_hub/static/src/js/hub_nav.js:208–240`; template `pb_hub.HubBackChip`
  `pb_hub/static/src/xml/hub_shell.xml:225–232`; import `import { HubBackChip, hubBack, goBack } from "@pb_hub/js/hub_nav"`.
- Props: `back` (Object, required — `{label, tag|xmlid, lens, context}` or `{fromStack: true}`), `tone?`
  (`"dark"` default | `"light"`). It navigates by itself. Renders nothing when there is no destination
  (`hasDestination`, :226–228). Label: previous breadcrumb's name, else `back.label`, else "previous page"
  (:229); text "Back to %s".
- `hubBack(props)` (`hub_nav.js:149–155`) reads `props.action.context.pb_back`, else `{fromStack: true}`.
  In the hub lens `props.action` is undefined → `{fromStack: true}` → it resolves through
  `this.env.config?.breadcrumbs`. **NOT VERIFIED** what that shows for a lens mounted inside `HubShell` (the hub
  already draws its own back chip, `hub_shell.xml:79`); prove in the browser before putting a chip in the embedded shell.
- Light tone style is root-independent: `.pbhub-back--lite` (`pb_hub/static/src/scss/hub_shell.scss:801+`,
  height 32px, soft indigo, max-width 240px).
- Studio usage: `<HubBackChip back="back" tone="'light'"/>` (nh.xml:11), `this.back = hubBack(this.props)` (nh.js:132).

---

## F§K — Icons

- Helper: `export function icon(name, size = 16)` in `pb_updates/static/src/js/updates_review.js:43–51`;
  memoised per `name:size` (a fresh `markup()` on every render re-inserts DOM — memory "owl-markup-flicker").
  It first looks in `LOCAL_GLYPHS` (review.js:34–40: `userRound`, `eraser`, `calendarRange`) and otherwise calls
  the shared `ic(name, size)` from `@pb_import_kit/js/import_icons`
  (`pb_import_kit/static/src/js/import_icons.js:382–387`, registry `IC` :6–~375).
- **An unknown name renders a tick silently**: `IC[n] || IC.check` (import_icons.js:385). No error.
- Requested names — all exist:

  | Name | Where | Name | Where | Name | Where |
  |---|---|---|---|---|---|
  | userPlus | IC:262 | users | IC:22 | layers | IC:28 |
  | coins | IC:236 | calendarRange | **local**, review.js:39 | history | IC:150 |
  | download | IC:9 | upload | IC:8 | fileSpreadsheet | IC:280 |
  | check | IC:10 | checkCircle | IC:11 | info | IC:172 |
  | lock | IC:50 | arrowRight | IC:242 | arrow | IC:13 |
  | back | IC:14 | x | IC:16 | chevronDown | IC:142 |
  | chevronUp | IC:228 | search | IC:30 | shieldCheck | IC:62 |
  | undo | IC:171 | clock | IC:60 | sparkles | IC:141 |
  | eye | IC:271 | columns | IC:329 | table | IC:27 |
  | wand | IC:374 | zap | IC:39 | pencil | IC:98 |
  | alert | IC:12 | calendar | IC:37 | calendarClock | IC:336 |
  | save | IC:170 | refresh | IC:20 | | |

  **Missing: none.** `calendarRange` exists only through the desk's own `icon()` — a component that calls the
  kit's `ic()` directly (e.g. `HubBackChip`, anything in another module) gets a tick for it.
- Others the desk already uses and that exist: `plus, play, trash, send, scale, ban, xCircle, rotate, userCheck,
  userX, minusCircle, link, user, fileText, creditCard, banknote, landmark` (+ local `userRound`, `eraser`).
- Adding an icon: a Lucide path string (24-unit grid, stroke only, no `<svg>` wrapper) either in `LOCAL_GLYPHS`
  (pb_updates only) or in `IC` (shared kit — a change to `pb_import_kit`, another module to deploy).

---

## F§L — Sheet preview feasibility (can the browser know the headings before downloading?)

| Sheet | What the browser already holds | Exact? | Gap |
|---|---|---|---|
| **Lasting** (`download_sheet`, `updates_desk.py:288–333`) | `home.topics[].fields[] = {id, label, group, …}` and `field_ids` — the very list the server iterates (:295–298); identical data again in `state.match.fields` after an upload | Identity three + non-pay topics: **yes** (headings = "Employee code", "Name", "Work email" from `IDENTITY_COLS`, `pb_records_io.py:77–81`, then each card label, `export_records` `pb_records_io.py:262+`). Pay items: **no** | With the `component` topic picked the server narrows the pay-item columns to the schemes of the people in the sheet + items kept on contracts (`_sheet_pay_items`, `updates_desk.py:336–368`) — the browser knows each item's `schemes` but not which schemes people are paid under. `pickedColumns` (the "N columns" in `downloadHint`) is the un-narrowed count and excludes the identity three. |
| **New employees** (`download_joiner_sheet`) | `home.topics` gives labels for card ids; `component` fields carry `schemes: [{id, name}]`, so the items of one scheme can be listed client-side; `joiner_sheet_schemes` gives only `{id, name, items}` | **Approximate** | (a) `BLANK_COLUMNS` are taken from `desk._cards(0)` unfiltered, while `home.topics` drops fields that are neither editable nor locked (`updates_desk.py:200–202`) — **NOT VERIFIED** that all eleven ids (`job_id`, `country_id`, `payroll_country`, …) are in the topics; (b) the list and order of `BLANK_COLUMNS` live only in Python (`updates_joiners.py:94–99`); (c) "Mid-month advance" appears only if `_company_has_advances()` — not in any payload; (d) scheme items are sorted by **code** server-side. |
| **One-off** (`download_oneoff_sheet`, `updates_oneoff_desk.py:273+`) | `home.oneoff = {available, items: <count>, months, this_month}` | **No** | No item names anywhere before an upload; columns also depend on people's schemes for the month. |
| **Leave** (`download_leave_sheet`, `updates_leave_desk.py:606+`) | `home.leave.types = [{id, name, unit, in_use, policy, managed}]` and the picked ids | **Approximate** | Heading text comes from `_part_label(name, part, unit)` (:~488) — up to three columns per type (`avail`, plus `carry`/`taken` for an absence-policy annual type); types not offered to anyone in the sheet are dropped (:~626–636). |
| **Year-to-date** (`download_ytd_sheet`, `updates_ytd_desk.py:335+`) | `home.ytd.figures = [{key, label, count, item}]`; already drawn as chips "Figures in the sheet" (ytd.xml:34–38, `ytdFiguresLine` ytd.js:137–139) | Figure names: yes | Exact heading text and the extra "Source" column are server-built (not traced). |

Identity headings are translated in `pb_records`, not in `pb_updates`: a JS-side copy of "Employee code / Name /
Work email" needs its own `_t` strings and can drift from the file (the desk's own `identityOptions` already says
"Employee **name**", `desk.js:1047`).

If an exact preview is wanted, the smallest read-only addition is one method on `pb.updates.desk` that returns
the headings the matching download would write, e.g. `sheet_headings(kind, topic_keys=None, config_id=0,
month=None, cutover=None, type_ids=None) -> {ok, heads: [{label, need: bool, kind: identity|field|pay|check}]}`,
built by the same code paths as the downloads (`_catalogue` + `_sheet_pay_items`; `BLANK_COLUMNS` +
`_scheme_items` + `_company_has_advances`; `_oneoff_ctx`; `_leave_cards`; the ytd figure list). That is a
**server change** and is outside a "front-end only" scope; without it the preview can only be labelled as
indicative for pay items, one-off and leave.

---

## F§M — Translations

- Shipped: `pb_updates/i18n/vi_VN.po` (341,791 bytes, **1,440 msgid**, 168 with an empty msgstr) and
  `pb_updates/i18n/id_ID.po` (17,180 bytes, **67 msgid** — Indonesian is largely untranslated for this module).
  **There is no `pb_updates.pot`** (so no template filtering here; `pb_new_hire` does have one, F§E1).
- By source file in `vi_VN.po`: `updates_desk.js` 383, `updates_desk.xml` 223, `updates_review.js` 119,
  `updates_ytd.js` 80, `updates_ytd.xml` 44 (rest Python).
- Extraction: JS `_t("literal")` and XML template text nodes / translatable attributes (`title`, `placeholder`,
  `aria-label`, `label`) both export as `#. odoo-javascript` with `#: code:addons/pb_updates/static/src/…:0`.
  Example entry:

  ```
  #. module: pb_updates
  #. odoo-javascript
  #: code:addons/pb_updates/static/src/xml/updates_desk.xml:0
  msgid "Match your columns"
  msgstr "Ghép các cột của bạn"
  ```
- **Three markers per entry or it does not load** (memory `po-translation-loading-rules`; ledger G2;
  `docs/handovers/paybuilder/PAYBUILDER_LEDGER.md` R6 "English, Vietnamese (vi_VN), Indonesian (id_ID) from the
  start; three markers per `.po` entry; append as text"): (1) `#. module: <name>` — missing ⇒ the whole registry
  load **crashes** (`AttributeError … 'groups'`, no file named); (2) `#. odoo-python` or `#. odoo-javascript` —
  missing ⇒ dropped in silence; (3) `#: code:addons/<module>/<path>:0` — missing ⇒ dropped in silence. Markers go
  AFTER the module line. Where a `.pot` exists, a msgid missing from it is dropped (applies to `pb_new_hire`).
- Extractor blind spots (G6): `_t()` inside a template-literal placeholder, or on a variable, is never
  extracted. Literal calls only; one whole sentence per string (earlier phases rewrote split template sentences).
  The export command in 19 is `odoo-bin i18n export -c <conf> -d <db> -l vi_VN -o x.po <module>`
  (NEWHIRE ledger NH87); never `polib.save()` a repo `.po` (rewraps everything) — append entries as text.
- Text moved between `desk.xml` and a JS getter changes its `#: code:` occurrence but not its msgid; text whose
  wording changes is a NEW msgid (the old entry becomes dead weight, and vi/id fall back to English until added).
- A test database has no second language, so green suites prove nothing about translations; the gate is a
  `PoFileReader` parse (memory `po-translation-loading-rules`, "THE GATE"). Browser checks: Chrome's own page
  translation rewrites vi/id screens to English (G92, NH61 — set `translate="no"`); web translations are cached
  in IndexedDB after a `.po` change (NH62).
- White-label: no "Odoo" in any msgid/msgstr (test F§N3).

---

## F§N — Tests

### F§N1 Python suites (`pb_updates/tests/`, all imported in `tests/__init__.py`)

| File | `test_` methods | File | `test_` methods |
|---|---|---|---|
| test_updates.py | 27 | test_updates_p4b.py | 10 |
| test_updates_p2b.py | 13 | test_updates_p5.py | 21 |
| test_updates_p2c.py | 13 | test_updates_p5c.py | 18 |
| test_updates_p2d.py | 26 | test_updates_p5d.py | 10 |
| test_updates_p3a.py | 29 | test_updates_p5e.py | 5 |
| test_updates_p3b.py | 21 | test_wdgap_w2a_tax_year.py | 9 |
| test_updates_p3c.py | 15 | test_pscheme_p2b.py | 10 |
| test_updates_p4.py | 19 | **Total** | **246** |

Tags: `@tagged('post_install', '-at_install', 'pb_updates'[, 'pb_updates_p…'])`. The last recorded full run
(`docs/handovers/updates/UPDATES_P5E_REPORT.md` A5): `pb_records` + `pb_updates`, 343 tests, 0 failed, with
`-u pb_records,pb_updates,pb_import_advanced,pb_clock` on a local isolated tree.

### F§N2 How they are run here (from the reports and ledger)

- Local: an isolated snapshot/worktree of the repo (G13, G94), a copy of a test template database, `-u` the
  modules, free `--http-port` / `--gevent-port` (G18, G19).
- Live `p0clone`: only after the service is started again, on ports 8471/8472, never in the stopped window (G19).
- **NOT VERIFIED:** the exact `odoo-bin … --test-enable --test-tags …` command line is not written out in the
  handovers that were read (only its parts). Take it from the harness scripts of the last phase, or ask.
- **No JS tests** exist for the desk or the studio: no hoot files, no tours (`git ls-tree` shows none under
  `pb_updates` / `pb_new_hire`). The only HttpCase files are `pb_updates/tests/test_wdgap_w2a_tax_year.py`
  (portal) and `pb_new_hire/tests/test_invite.py`. Front-end proof is a browser walk with the console open.

### F§N3 Tests that READ the front-end files (a markup rewrite can fail them)

| Test | What it asserts |
|---|---|
| `test_updates.py:615–633` `test_no_odoo_in_visible_strings` | no line of `updates_desk.xml` contains `odoo` (case-insensitive) unless that line contains `t-name` or `templates` — **comments count**; no `msgid`/`msgstr` in `vi_VN.po` matches `odoo` |
| `test_updates_p4.py:547–553` `test_L14_…` | the string `Odoo` is nowhere in `updates_desk.js`, `updates_review.js`, `updates_desk.xml` — **JS comments count** |
| `test_updates_p4b.py:182–196` `test_B6_wording` | `updates_desk.xml` **must contain** `Setting them needs the HR officer role` (today on the HOME leave tile, desk.xml:71) and must not contain three old "Time Off administrator" wordings; no `Odoo` in the file |
| `test_updates_p5.py:613–626` `test_Y12_…` | no `Odoo` in `_t()` literals of `updates_ytd.js` nor in the visible text of `updates_ytd.xml` |
| `test_updates_p3b.py:701–708` `test_H16_…` | no `Odoo` in `payrun_since.js/.xml` (+ python) |
| `pb_new_hire/tests/test_static.py` S1–S5 | apply if `hiring_patch.js` or any pb_new_hire asset changes (vendor name, icon names exist, no emoji, `_t` import form, action tag) |
| `pb_new_hire/tests/test_hiring.py:296–304` | `many_at_once` returns the Updates action xmlid and `pb_nh_joiners_sheet` |

A NEW js/xml file in `pb_updates` is not covered by any of these — the white-label rule still binds it.

### F§N4 Ledger gotchas that matter to a front-end change (`docs/handovers/updates/UPDATES_LEDGER.md` :160–249)

| Id | One line |
|---|---|
| G2 | A `.po` entry needs the three markers or the load crashes / drops it silently. |
| G3 | A wrong name in a JS service's `dependencies` blanks the whole web client with no server error — browser + console before calling a screen done. |
| G6 | `_t()` in a template-literal placeholder (or `_()` on a variable) is never extracted; build `.po` entries from the extractor's export. |
| G7 | One class, one meaning per root (`.pbu-who` reuse turned grid header cells into flex boxes). |
| G13 | A local run against the shared working tree failed on another session's half-done modules — test from an isolated tree. |
| G18 / G19 | Tests always open the web listener; pass free `--http-port`/`--gevent-port`; never run tests in a stopped-service window on the live box. |
| G35 | `-u pb_updates --test-tags /other_module` runs only the upgraded module's tests. |
| G47 | A template expression that calls a JS global (`String(x)`) throws at render and takes the whole action down — component members only; coerce with `x + ''`. |
| G48 | An xpath on a class that comes from `t-att-class` never matches (relevant only if someone inherits the template later). |
| G51 | Two draft saves in flight → serialisation errors; saves are chained (`_draftChain`), the first carries the file. |
| G60 | Never name a template variable `lt`, `gt`, `lte`, `gte`, `and`, `or`, `not` — OWL compiles them as operators and the screen dies. |
| G64 | After every JS/XML/SCSS edit: sync the tree, purge `/web/assets/%`, reload — or the walk shows the old screen. |
| G70 / G77 | Local walks: set the `cids` cookie for the company; use `127.0.0.1:<port>` so another local server does not sign the tab out. |
| G92 | Chrome auto-translation makes vi/id screens read as English in a walk. |
| G93 / G94 | Other sessions deploy the shared working tree as it stands — build in an own git worktree from `origin/19.1`, commit before bumping the version. |
| G98 | The 19 test loader runs only the test methods a class defines itself (subclassing a case does not re-run its tests). |
| G50 | (cost) judging unmatched rows as new people was slow on a full roster; the 200 cap and the quick-block exist for that — relevant to judging automatically on entry (F§D5). |

---

## F§O — Lessons / coach

Standing rule: a screen change updates its lessons. Searches on `origin/19.1` in `pb_learn` and `pb_learning_hub`
for `pbu-`, `pb_updates`, `pb_updates_desk`, `peoplehub_updates`, `"updates"`, `People › Updates`, `Updates`:

| Hit | What it is |
|---|---|
| `pb_learn/static/src/anchors.json:2202–2207` | anchor `nh-sources` (screen `newhire`, file `pb_new_hire/static/src/xml/new_hire_studio.xml`): its `desc` says "Many at once (the new-employee sheet in Updates)". Describes the Add-employee tile, not the Updates screen. |
| `pb_learn/static/src/engine/screens.js:1219` | practice replica of the pay-file screen carries the sentence "This file is used for this pay run only. To change employee, contract or bank records, use People › Updates." |
| `pb_learn/static/src/engine/screens.js:1481–1482` | practice replica of the Import screen: tile "Update employees from a sheet". |
| `pb_learn/static/content/learn_content.json:~24062–24066` | People hub "often" list: lens `records` "Update many records at once" — that is the **Records** lens, not Updates. |

**There is no lesson, scene, practice screen or coach anchor for the Updates desk itself**: no `"screen": "updates"`
in `anchors.json`, no `data-coach` attribute anywhere in `pb_updates`, no `.pbu-` selector in `pb_learn`. So the
redesign breaks no existing lesson; the only wording at risk is the `nh-sources` description if the Many-at-once
landing changes what it says. If `data-coach` anchors are added to the new shell, they must be registered in
`pb_learn/static/src/anchors.json` (`reserved: true` until content names them) — `pb_learn/tests/test_anchor_registry.py`
checks the registry against the templates in both directions. (The studio's own rail carries
`data-coach="nh-rail"`, nh.xml:86.)
**NOT VERIFIED:** lessons that describe Updates without any of the searched words; and `pb_coach` — no such
module exists on `origin/19.1` (top-level learn modules are `pb_learn`, `pb_learning_hub`).

---

## Risks a markup rewrite must respect (derived strictly from the facts above)

1. **The pb_new_hire patch** (F§E1) calls `loadHome` → `canHire` → `newUpdate("lasting")` →
   `state.joinerSheet.open` → `openJoinerSheet()`. Rename/remove any and "Many at once" breaks with a blank desk.
   Changing the patch means shipping `pb_new_hire` too (its `.pot`, its static tests).
2. **The deep link only works on the standalone action**: a hub lens never receives `props.action` (F§A5).
3. **Two shells, one component**: standalone (full width) and embedded beside an 80px hub rail, remounted on every
   lens switch (F§E2). The scroll container is `.pbu-root`; `go()` finds it by class name (F§A7).
4. **`t-key="state.view"` remounts the stage** and `UpdReview` takes `rv` once in `setup` (F§A9, F§H1) — keep a
   key that changes when the review object changes, or the grid goes stale.
5. **Draft step keys are a server whitelist** (`match | review | apply`); an unknown key is silently replaced
   (F§F3). `kind` is a server Selection of the four kinds; a fifth job can only travel inside `choices` (F§F2).
6. **No draft exists before a file is read**; Start-step choices are not saved (F§F1). The Start view is also
   the loading screen for `takeFile` (Payobook sheet) and `continueDraft` (F§C5, F§F4).
7. **`addNew` defaults OFF in `toReview`** and the switch is not even rendered with zero unmatched rows; turning
   it on is an RPC that can be refused (F§D5). `can_hire` does not include the "no approval route" refusal (F§D4).
8. **A new-employee sheet is a lasting file**: rows that match an existing person are applied as changes to that
   person (F§D7).
9. **`UpdReview` owns its Back/Continue bar** and validates its props (F§H1); `ytd.js` patches both `UpdReview`
   and `PbUpdatesDesk` — getters such as `ytdStripLine`, `ytdCoversError`, `ytdApply` live there (F§A4).
10. **Close exists only in `pb_updates.Steps`**; Done has its own exit and still needs `state.rv` (F§A8, F§I4).
11. **Bare `t-on-click="newUpdate"`** passes a MouseEvent as the first argument (F§A7).
12. **Tests read the files**: the sentence `Setting them needs the HR officer role` must stay in
    `updates_desk.xml`; no `odoo` on any line of that file (comments included); no `Odoo` anywhere in
    `updates_desk.js` / `updates_review.js` (F§N3).
13. **Icons fail silently** to a tick; `calendarRange`, `userRound`, `eraser` exist only via the desk's own
    `icon()` (F§K).
14. **`.pbnh-*` styles cannot be reused directly** (scoped root, reverse dependency); the studio's nav bar is not
    sticky; Manrope may not be loaded (F§J3).
15. **`desk.scss` is shared** with three other-screen patches; one class, one meaning per root (F§A1, G7).
16. **OWL template traps**: no JS globals in expressions (G47), no `lt/gt/and/or/not` variable names (G60).
17. **Translations**: wording changes are new msgids in two `.po` files with three markers each; `id_ID.po` is
    thin already; nothing in a test suite catches a missing translation (F§M).
18. **An exact column-heading preview is not possible from loaded data** for pay items, one-off and leave, and
    only approximate for the new-employee sheet; exactness needs a small server method (F§L).
19. **Enter in the name field applies** (F§I1); a global Ctrl+Enter must coexist with the fix row's and the
    finder's own Enter/Esc handling (F§J4).
20. **A new asset file must be added to the manifest bundle by hand**, and the version bumped (F§A2).
