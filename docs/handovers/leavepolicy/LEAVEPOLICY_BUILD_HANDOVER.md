# LEAVEPOLICY — build handover

**For:** the engineer (Codex) building the Leave policies guided studio.
**Read with:** `LEAVEPOLICY_LEDGER.md` (rules R, rulings A, gotchas LP), `LEAVEPOLICY_DESIGN.md` (what the screen is),
`LEAVEPOLICY_FACTS.md` (F-numbers, `path:line` at `4eb26dfac`; do not re-derive),
`docs/design/GUIDED_STUDIO_STANDARD.md` (the standard), `docs/design/leave-policy-studio-poc.html` (prototype).
Short names as in FACTS: `pol.py`, `pol.xml`, `nh.js`, `nh.xml`, `nh.scss`, `ls.py`, `ls.js`, `ls.xml`.

## 0. Before you write code

1. Worktree from `origin/19.1`, branch `leavepolicy` (LP1). Copy the pack and the two design files in; commit them
   first ("LEAVEPOLICY docs: design pack").
2. `git log --oneline -8 origin/19.1 -- pb_timeoff pb_leave_setup`: if anything is newer than `4eb26dfac`, read the
   diff and correct the FACTS line numbers you rely on (LP2).
3. Record a test baseline: `pb_timeoff`, `pb_leave_setup`, `pb_updates` (it reads policies), `pb_new_hire`
   (count, named failures) BEFORE changing anything (F39, LP17).
4. Open the prototype in a browser and walk all four "Open as" modes, all eight steps, and play with every example.

## 1. Scope

1. New module **`pb_guided_studio`**: the shared three-column shell (A1).
2. In **`pb_leave_setup`**: the Leave policies list and the policy studio (DESIGN sections 3–14), on that shell.
3. In **`pb_timeoff`**: two pure helpers extracted from the posting code (A8); plain-word names for one act_window,
   one menu and four sibling screens (A12). Nothing else.
4. The "Leave policies" button on Kinds of leave opens the new list; a ⌘K row is added.
5. Vietnamese and Indonesian for every new string.
6. `AGENTS.md`: add one line under its design rules pointing at `docs/design/GUIDED_STUDIO_STANDARD.md`
   ("every configuration screen follows it").

### Binding non-goals (do not build, do not "improve")

- No new or changed field, constraint, record rule, access row or state on any `pb.leave.policy.*` model.
- No change to `write` / `create` / `unlink` / `copy` / `action_publish` / `action_new_edition` of the policy models.
- No change to `_pb_validate_policy`, payroll classification, year opening, settlements, or anything in F96.
- No change to Add employee, Workforce setup or the Updates flow; do not move them onto the shell.
- No redesign of Year opening, Balance postings, Final leave pay-outs or the one-person pop-up; names and links only.
- No assigning people to a policy, no linking a line to a kind of leave, no "try it on a real person".
- No font added (A10). No new Python package. No stored "visited steps".
- Nothing created, published or edited on rize or sudima (R10).

## 2. The problem being fixed

F43–F44, F97: a stock card list named "Absence Policy Editions" and a stock five-tab form with auto labels
("Exit Divisor", "Pay Treatment", "Source Reference"); replacing a live policy needs a hand edit of the old one's
end date first (F92); nothing shows what a rule will do to a person until a real grant is posted.

## 3. Architecture

### 3.1 Files

```
pb_guided_studio/                      NEW  depends: web, pb_import_kit, pb_hub
  __manifest__.py                      name "Payobook guided set-up shell"; assets in web.assets_backend
  static/src/scss/guided_studio.scss   the shell stylesheet (3.2)
  static/src/js/icons.js               gsIcon(name, size) cached wrapper over pb_import_kit ic() (F34, LP12)
  static/src/js/guided_studio.js       useGuidedStudio(), GuidedStudio component
  static/src/js/parts.js               GsChoiceTiles, GsBigNumber, GsChecklist, GsExample, GsYearStrip, GsSplitBar, GsDone
  static/src/xml/guided_studio.xml     templates pb_guided_studio.*
  tests/test_static.py                 clone of pb_new_hire/tests/test_static.py:45-127 (F37)
  i18n/pb_guided_studio.pot, vi_VN.po, id_ID.po

pb_leave_setup/                        + depends: pb_guided_studio; version 19.0.1.2.0
  models/policy_studio.py              NEW  AbstractModel pb.leave.policy.studio (3.3–3.6)
  models/__init__.py                   + import
  views/leave_setup_actions.xml        + two client actions (3.7)
  static/src/js/policy_home.js         NEW  PbLeavePolicies (the list)
  static/src/js/policy_studio.js       NEW  PbLeavePolicyStudio (root) + step components
  static/src/js/policy_words.js        NEW  _t getters for categories, tiles, chips, checks (one place)
  static/src/xml/policy_home.xml, policy_studio.xml   NEW
  static/src/scss/policy_studio.scss   NEW  only pblp- classes (list rows, kind lines, diff list)
  static/src/js/leave_setup.js:99-101  openPolicies -> doAction("pb_leave_setup.action_pb_leave_policies")
  static/src/js/leave_setup_palette.js + one row "Leave policies" (same gate as manage_policies, F42; see F40 for row numbering)
  tests/test_policy_studio.py          NEW
  i18n/*.po, *.pot                     + strings (also add the missing "Leave policies" button string, F98)

pb_timeoff/                            version 19.0.1.15.0
  models/rize_policy.py                + _joiner_days, _exit_months; post_annual_credit / assess_exit call them (3.4)
  views/rize_policy_views.xml          names only (3.7)
  views/policy_year_opening_views.xml  action/menu name only
  tests/test_rize_policy.py            + helper-equality tests
```

### 3.2 The shell (`pb_guided_studio`)

Copy, do not import, the shell parts of `pb_new_hire` listed in F35 (SCSS ranges and JS pieces), renaming
`pbnh-` → `pbgs-` and removing everything that is about hiring. Keep the values in F13–F16 exactly (grid
`236px minmax(0,1fr) 328px`, sticky offsets, breakpoints 1180 / 820 / 600, tokens mapped on `--pbim-*`). Root
element: `class="pbim pbgs"`; the root is the scroller (F14).

`useGuidedStudio({ steps, status, onLeaveStep, primary, backXmlid })` returns the reactive state and an `api`:
- `steps`: `[{key, group: "required"|"optional"|"finish", title, heading, lead, locked?}]`; `status(key)` →
  `{state: "done"|"todo"|"warn", text}` supplied by the screen (shape of F20).
- `go(key)`, `next()`, `back()`, `skipToEnd()`; step in the URL through `updateActionState` (F21); `onLeaveStep(key)`
  is awaited before the step changes (this is where a screen saves; precedent `setup_studio.js:305-320`, F22).
- `saved`: `"saved" | "saving" | "failed" | "unsaved"` shown in the top bar ("Saved", "Saving…", amber
  "Not saved — retrying", grey "Not saved yet").
- `toast`, `dialog` (in-page confirm; never `window.confirm`), `ask(key, method, args, apply)` dropping late
  replies and `later(key, ms, fn)` (F23), Ctrl/Cmd+Enter = primary, Alt+↓/↑ next/previous step, focus on the new
  `<h1>` after a step change (F21).
- Back button through `goBack` of `pb_hub` with a fallback action (F32).

`GuidedStudio` props: `studio` (the object above), `crumbs`, `chip`, `readonly`, `readonlyAction` ({label, icon,
onClick}), and slots `default` (step body), `facts`, `example`, `footer-extra`. It draws: top bar, rail (group
headings Required / Optional, with defaults / Finish), eyebrow + heading + lead (in `readonly` the heading is the
step title and the lead is dropped), Back / Save and continue (readonly: Next), the side column.

Parts (all dumb, props in → markup out): `GsChoiceTiles` (options `{value,title,line}`, `usual`, `disabled`),
`GsBigNumber`, `GsChecklist` (rows `{kind: ok|warn|bad, title, line, jump}`), `GsExample` (title, slot for inputs,
`busy`, slot for result), `GsYearStrip` (12 entries `[from,width]` 0..1 or `"q"` for the hatched "HR decides"
month), `GsSplitBar` (parts `{value, tone}`), `GsDone`.

The shell knows nothing about leave. No string in it mentions leave, pay or people.

### 3.3 `pb.leave.policy.studio` (AbstractModel, `pb_leave_setup/models/policy_studio.py`)

Gate: `_can_manage()` = `env.su or user.has_group('hr_holidays.group_hr_holidays_manager')` (same as F42).
Reads work for anyone who can read the editions (record rules F76 then show only live ones). Every writing method
starts with the gate and raises `AccessError` otherwise. No `sudo()` except the two counts in `_family_people` /
`_kinds_using` (numbers only).

| Method | Returns / does |
|---|---|
| `home()` | `{can_manage, policies: [...], ended: n}`. One entry per family (code, company, country): the live version, else next-starting, else newest draft (DESIGN 3); fields: `id` (the version the row opens), `live_id`, `draft_id`, `name`, `country_code`, `country`, `company`, `people`, `annual_days`, `live_since`, `starts`, `ended`, `undecided` (count of lines with pay or who-pays undecided, on the live version). |
| `load(edition_id)` | `{can_manage, readonly, edition: {...all fields of DESIGN 2...}, kinds: [...], base: {...} or False, people, countries, companies, currency: {symbol, position, digits}, year, prev_end, draft_id}`. `readonly` = not draft or not manager. `base` = the live version of the same family when this is a draft of a family that has one (for "What changes"). `kinds[i].used_by` = names of kinds of leave matching the F66 kinds domain for that category (verify the domain by a run, LP9). |
| `blank()` | defaults for a brand-new policy: the model defaults, `company` = current, one Annual leave line (paid, employer), `code` not included. |
| `save(edition_id, vals, kinds)` | Draft only. `edition_id` False → create (needs name, country, start, document; code per A3). Writes only whitelisted keys. `kinds` = full list: create / write / unlink lines to match, by category; keeps the annual line's `quantity = annual_days` (A6); the annual line cannot be dropped. Returns `load(id)` or `{ok: False, step, field, message}` with a plain-words message (map of model errors in 3.6). |
| `example(vals, kinds, kind, inputs)` | 3.4. Saves nothing. |
| `start_change(edition_id, start_date)` | Live version only. If a draft of the family exists → return its id (A7). Else `copy({'effective_from': start_date})` after checking start > model today and > live start; returns the draft id or a plain refusal. |
| `publish(edition_id)` | 3.5. |
| `set_end(edition_id, end_date)` | Live version: `write({'effective_to': end_date})`; refusal mapped to "The end date must be today or later." |
| `delete_draft(edition_id)` | Draft only: `unlink()`. |
| `checks(edition_id)` | the DESIGN section-10 table as `[{kind, title, line, step}]`, computed on the server so the list of blockers is one truth (the client renders it; the client may recompute live from the same rules for instant feedback, but Publish re-runs this). |

### 3.4 The example — same sums, nothing saved (A8)

In `pol.py`, add to the edition (pure: they read only `self`'s own fields):

```python
def _joiner_days(self, employment_start, year):
    """Annual days for the joining year, or None when the policy leaves it to HR."""
    start, end = date(year, 1, 1), date(year, 12, 31)
    if employment_start <= start:
        return self.annual_days
    if self.joiner_proration == 'daily':
        return self.annual_days * ((end - employment_start).days + 1) / ((end - start).days + 1)
    if self.joiner_proration == 'half_month':
        return self.annual_days * self._half_months(employment_start, end) / 12
    if self.joiner_proration == 'monthly' and employment_start.day == 1:
        return self.annual_days * (13 - employment_start.month) / 12
    return None

def _exit_months(self, start, end):
    """Months earned in the leaving year, or None when the policy leaves it to HR."""
    if self.exit_proration == 'half_month':
        return self._half_months(start, end, is_exit=True)
    if start.day == 1 and end.day == calendar.monthrange(end.year, end.month)[1]:
        return end.month - start.month + 1
    return None
```

Then make `post_annual_credit` (pol.py:350-361) and `assess_exit` (pol.py:531-539) call them, keeping **every
branch, message and order of checks byte-for-byte in effect**: `None` → the existing reviewed-days / reviewed-months
path or the existing UserError. The 22 + 2 existing policy tests must pass unchanged; add the equality tests T-12,
T-13. This is the only edit to posting code; if it cannot be done without changing a result, stop and report.

`studio.example(vals, kinds, kind, inputs)`: build `policy = self.env['pb.leave.policy.edition'].new(clean(vals))`
(prove LP7 first; if `new()` cannot run the helpers, compute through a tiny plain-Python mirror object that the
helpers accept, never by duplicating the formulas), then:

| `kind` | inputs | returns |
|---|---|---|
| `join` | `date` | `{days or None, months: [12 × [from,width] or "q"], year}` |
| `carry` | `left`, `years` | `{limit: _carry_limit(years), carried: min(limit,left), lost, next_year: annual_days + carried}` |
| `exit` | `date`, `taken`, `carried`, `salary` | `{months or None, earned, unused, cash: min(cap, unused), amount: salary / divisor * cash, payback_days, day_pay, months: [...]}` — the arithmetic of F89 with start = 1 Jan |
| `ask` | `category`, `days` | `{over_request, over_limit, note_needed, proof_needed, pay: payWord}` from that line's values only (DESIGN 4 foot line says what is not checked) |
| `ot` | `hours` | `{enabled, cap, payable, over}` |

Invalid numbers never raise to the client: return `{ok: False, message}` in plain words. Client: 250 ms debounce,
one request in flight, late answers dropped (`ask` / `later`), old result dimmed while waiting (F26 pattern
without the busy/retry machinery, F28).

### 3.5 Publish (A5)

`publish(edition_id)` in one transaction:
1. gate; draft only; run `checks`; any blocker → `{ok: False, checks}`.
2. `prev` = live versions of the same family that would overlap (the search inside `_check_policy`, pol.py:174-181, F51). More than one, or one that starts
   on/after the new start, or `new.effective_from - 1 day` < model today → blocker "Today's policy cannot end before
   this starts. Pick a later start date." (jump to step 1).
3. If `prev` and it is open-ended or ends on/after the new start: `prev.write({'effective_to': new.effective_from - 1 day})` (LP3: that single key).
4. `new.action_publish()`.
5. Return `{ok: True, name, starts, prev_end, people}`. Any model refusal → rolled back by a savepoint, returned
   as plain words.

### 3.6 Plain-word map of model refusals (studio shows these, never the raw text)

| Model message (pol.py) | Shown | Step |
|---|---|---|
| "A policy edition already starts on this date." | Another version of this policy already starts on that date. | 1 |
| "Policy end must not precede its start." | The end date must be after the start date. | 1 |
| "The opening balance limit must cover the annual grant. Use 0 for no limit." | The start-of-year limit must be at least the yearly days. Use 0 for no limit. | 3 |
| "Choose a cutoff from 1 to 27 so every month has two parts." | Pick a cutoff day from 1 to 27. | 2 |
| "Entitlements and caps must be non-negative; the exit divisor must be positive." | Days cannot be below zero, and a day of pay needs a number above zero. | 2 / 3 / 4 by field |
| "Published policy editions must not overlap." | Another live version covers those dates. | 8 |
| "Add policy rules before publishing." | Add at least one kind of leave. | 5 |
| "Record the policy owner approval for replacing email and form steps." | Say who agreed to drop the email and form. | 7 |
| overtime messages (pol.py:152, 154) | Overtime: up to 40 hours a month, and 200 or 300 a year. / Say who allowed 300 overtime hours. | 6 |
| "Only one rule per category and edition is allowed." | That kind of leave is already on this policy. | 5 |
| rule number / pay-share messages (pol.py:689, `_classification`) | Days cannot be below zero and a share is between 0 and 100%. / Unpaid leave has nobody paying; paid leave needs someone who pays. | 5 |
| "Published policy rules are frozen. Create a new edition." | This policy is live and locked. Start a new version to change it. | — (switch to locked mode) |
| "A published edition cannot be closed retrospectively." | The end date must be today or later. | 1 |
| `AccessError` | You need the leave administrator role to change leave policies. | — |
| anything else | "That could not be saved." + the raw text only inside a "Details" fold | — |

Client-side validation mirrors the same rules so most of these never reach the server.

### 3.7 Doors and names

- `pb_leave_setup/views/leave_setup_actions.xml`: `action_pb_leave_policies` (client, tag `pb_leave_policies`, name
  "Leave policies", path `leave-policies`) and `action_pb_leave_policy_studio` (client, tag `pb_leave_policy_studio`,
  name "Leave policy", path `leave-policy`; edition id from `context.pb_lp_edition` or the URL state, step from
  the URL). Tags start with `pb_` so the Payobook rail stays (F31).
- Kinds of leave button → the list (ls.js:99-101). The list's "Kinds of leave" button → `pb_leave_setup.action_pb_leave_kinds`.
- `pol.xml:61` act_window name → "Leave policies"; `pol.xml:67` menu name → "Leave policies" and its action → the
  new client action (reference by xmlid from `pb_leave_setup` is not possible from `pb_timeoff`; instead
  `pb_leave_setup` overrides the menu's `action` in its own data file). The stock views stay (A12).
- Names only: `action_policy_postings` + menu → "Balance postings"; `action_policy_settlements` + menu → "Final
  leave pay-outs"; `action_policy_operations` + menu → "Grant or check one person"; the year-opening action + menu
  → "Year opening". The list's bottom row links to these four act_windows (manager only).
- Chip "Set by your leave policy" on Kinds of leave: leave as is (LP9). If making it a link to the studio is a
  one-line change in ls.xml:145, do it (opens the live policy of the kind's country, step 5); otherwise report it.

### 3.8 Client state (`policy_studio.js`)

- `state.p` (edition values), `state.kinds`, `state.base`, `state.openKind`, `state.ex` (example inputs, defaults:
  join 20 Mar, left 14, years 3, leave 12 Aug, taken 6, carried 4, salary = a round number in the company currency,
  ask 5, hours 38; the year = the policy's start year), `state.exOut`, `state.checks`.
- Dirty tracking per step; `onLeaveStep` saves when dirty (`save`), also on Back to list and before Publish. A
  refusal keeps the person on the step, marks the field, turns the rail step amber.
- Brand-new policy: nothing saved until step 1 is complete (DESIGN 5); the other steps carry `locked` until the
  first save succeeds; the unsaved step-1 answers are mirrored to `sessionStorage` (`pb_lp_new:<company>:<user>`,
  try/catch, cleared on save or leave; precedent F22).
- Status lines and done/amber rules: the DESIGN section-4 rail table, as `_t` getters with `%(x)s` values.
- Locked mode: `readonly` from `load`; every input `disabled`; no save calls; example still live.
- Percent fields show `fraction × 100` and save `÷ 100`, clamped 0–100.
- Pay choice writes both fields: Paid → (`paid`, keep/`employer`); Part paid → (`partial`, keep/`employer`);
  Unpaid → (`unpaid`, `none`); Decide later → (`unconfigured`, `unconfigured`).

## 4. Phases — commit, test and walk at the end of each

| Phase | Builds | Screen is whole when |
|---|---|---|
| P1 | `pb_guided_studio` (shell, parts, static tests); `home()` + the list; `load()` + the studio in **locked mode** for all 8 steps; doors and names (3.7) | a live policy can be opened and read end to end; the old card list is no longer reachable from Kinds of leave |
| P2 | Editing: `blank`, `save`, steps 1–7 with validation, brand-new flow, kinds lines (add / open / remove), Saved indicator, plain-word refusals | a draft can be created, edited, left and reopened |
| P3 | `_joiner_days`, `_exit_months`, the refactor, `example`, the Try it card for all five examples | every example moves as the fields and its own inputs change, and equals the posting maths |
| P4 | `checks`, step 8, "What changes", `publish` (ends today's version), done card, `start_change` + pop-up, `set_end`, `delete_draft`, list chips for all states | the whole life of a policy works without the stock form |
| P5 | vi_VN + id_ID, ⌘K row, narrow widths, keyboard, reduced motion, states of DESIGN 13, `AGENTS.md` line, version bumps, full walks, release | report written |

## 5. Words, translations

Every string through `_t` with a literal first argument or as a plain template text node, one sentence per node
(F36). Category, tile, chip and check words live in `policy_words.js` only. `.po` rules: LP15. The shell's few
strings ("Saved", "Skip to the end", "Back", "Save and continue", "Step %(n)s of %(m)s", group headings…) live in
`pb_guided_studio`'s catalogues. No string contains a model, field or selection key name (R4).

## 6. Test cases

`pb_leave_setup/tests/test_policy_studio.py` (tag `('post_install','-at_install','pb_leave_policy_studio')`),
fixture in the style of `pb_timeoff/tests/test_rize_policy.py:26+` (own company, dates from 2030), plus
`pb_guided_studio/tests/test_static.py` and additions to `pb_timeoff/tests/test_rize_policy.py`.

| # | Test |
|---|---|
| T-01 | `home()` groups versions by family and picks live → next-starting → newest draft; counts people by the F66 domain; `undecided` counts lines with either pay field undecided. |
| T-02 | `home()` as a non-administrator returns `can_manage False` and only live policies; drafts absent. |
| T-03 | `load()` of a draft with a live sibling returns `base` = the live one and `prev_end` = start − 1 day; of a live one returns `readonly True` and `draft_id` when a draft exists. |
| T-04 | `save(False, …)` creates a draft with a generated `LEAVE-` code, the given values and exactly one annual line; missing one of the four required answers → `{ok False, step 1, field}`. |
| T-05 | `save` whitelists keys: `state`, `published_by`, `code` on an existing record, and unknown keys are ignored, not written. |
| T-06 | `save` kinds: adds, changes and removes lines by category; a duplicate category → plain message; removing the annual line is refused; annual line `quantity` follows `annual_days`. |
| T-07 | `save` on a live policy → the locked message; nothing written. Non-administrator → AccessError. |
| T-08 | Each row of the 3.6 map: trigger the model refusal through `save`/`publish`, assert the plain message and step, and assert no raw model text is in `message`. |
| T-09 | `start_change`: makes one draft with the chosen start; called again returns the SAME draft (A7); refuses a start ≤ today and ≤ the live start in plain words. |
| T-10 | `publish` of a new version: the previous one gets `effective_to` = start − 1, the new one is live, both in one transaction; when the model refuses the publish, the previous end date is NOT changed (savepoint). |
| T-11 | LP7: `_carry_limit`, `_half_months`, `_joiner_days`, `_exit_months` on an unsaved `new()` record equal the same calls on a saved record with the same values. |
| T-12 | `_joiner_days` equals the days `post_annual_credit` posts, for: daily, half-month before/after the cutoff, monthly on the 1st; returns None for review and monthly-not-on-the-1st (where the posting still raises its original message). |
| T-13 | `_exit_months` equals `assess_exit`'s `earned_days × 12 / annual_days` for half-month before/after the cutoff and a whole-month exit; None for a part month under review (posting still raises). |
| T-14 | `example('join')` for 20 days, cutoff 15, half-month, 20 Mar → 15.8333…; 10 Mar → 16.6667; `months` strip has March `[0.5, 0.5]` then full months. |
| T-15 | `example('carry')` India values (8 per year of service, limit 45, 20 days): 14 left, year 3 → limit 24, carried 14, lost 0; 30 left → 24 / 6; fixed basis ignores years. |
| T-16 | `example('exit')` 12 Aug, half-month, 6 taken, 4 carried, salary 60,000, divisor 30, cap 60 → months 7.5, earned 12.5, cash 10.5, amount 21,000; taken above earned + carried → `payback_days` > 0, cash 0. |
| T-17 | `example` writes nothing: counts of editions, rules, postings, allocations unchanged; works for a user who is not an administrator on a live policy; garbage input → `{ok False}` not an exception. |
| T-18 | `checks`: one test per row of the DESIGN section-10 table (kind and step). |
| T-19 | `publish` with a blocker returns the checks and changes nothing; with only warnings publishes. |
| T-20 | `set_end` today or later works on a live policy; yesterday → plain refusal. `delete_draft` removes a draft, refuses a live one. |
| T-21 | Existing suites: `pb_timeoff` (all 24 policy tests unchanged), `pb_leave_setup`, `pb_updates`, `pb_new_hire` — baseline failures only. |
| T-22 | Static (both modules): no vendor name in js/xml/scss/manifest/python messages; every icon name exists; no emoji; exact `_t` import with literal first argument; every `_t` string in the `.pot`; action tags registered; no string of DESIGN's forbidden vocabulary (R4 list) in `policy_*.xml` / `policy_*.js` text. |
| T-23 | `pb_guided_studio` contains none of the words leave, pay, employee, policy in any template text node or `_t` string. |

## 7. Browser walks (mandatory; console open; screenshots to `docs/handovers/leavepolicy/shots/`)

Local database with a `DEMO`-prefixed company policy. Widths 1440, 1180, 1024, 820, 390.

| # | Walk |
|---|---|
| W1 | Kinds of leave → Leave policies → list; empty state on a company without policies. |
| W2 | Add a policy: step 1 incomplete (others faded, button disabled) → complete → Saved; reload mid-way keeps the unsaved step-1 answers. |
| W3 | Steps 2–4: every tile; cutoff field appears/disappears; year boxes in step 3 follow the numbers. |
| W4 | Step 5: add three kinds, set pay on two, leave one undecided; amber band, rail count and side card update at once; open question; remove; maternity note for an India policy. |
| W5 | Steps 6–7: switch on overtime, 300 without / with "who allowed"; In Payobook without / with "who agreed". |
| W6 | Try it on every step: move each input and each related field; "HR decides" with the hatched month for both review options and monthly-not-on-the-1st; compare three results by hand with T-14..T-16. |
| W7 | Step 8: every blocker and warning row once; Go to step n; publish; done card; list chip "Live" / "Starts …". |
| W8 | Live policy: locked everywhere, example works, Ends on, Change from a date (pop-up, bad dates), second press opens the same draft. |
| W9 | New version: change two values and a kind's pay → "What changes" shows exactly those; publish; the old version shows "Ended …" under "Show ended". |
| W10 | Leave mid-edit and come back from the list: lands on the first step needing something. Delete a draft. |
| W11 | Sign in without the leave administrator role: list and locked studio only. |
| W12 | Save refusal from the server (make two tabs collide on the start date): plain message on the right step. |
| W13 | Keyboard only through a whole new policy; reduced motion; vi_VN and id_ID (no clipped labels at 1180 and 390). |
| W14 | Side by side with the prototype at 1440 for steps 2, 3, 4, 5, 8 and with Add employee step 3: same grid, type sizes, colours, spacing. |
| W15 | The stock form is not reachable from any Payobook screen; the four sibling links open and their names are the new ones. |

## 8. Release (the owner's standing rule: one script)

Databases: **payobook, payobook_template, p0clone, rize, sudima** — never `abm`. One addons directory (`CLAUDE.md`).

1. Rebase on `origin/19.1` (LP2), rerun T-21, merge `leavepolicy` into `19.1` (no rewrite), push.
2. `ssh Payobook19v2 'tail -40 /opt/deploy-notes.md'` — a `HOLD`, or a `START` without `DONE`, means stop and tell
   the owner.
3. Tier **risky** (A14): read the usage header of `tools/release.sh`, then from a checkout whose HEAD is the merged commit:
   `WHO="Codex LEAVEPOLICY" tools/release.sh risky pb_guided_studio,pb_timeoff,pb_leave_setup +pb_guided_studio,pb_timeoff,pb_leave_setup`
   (`+` installs the new module). Not `OK` → stop and report the log; do not improvise.
4. Only when nobody has been active on rize, payobook or sudima for 15 minutes.
5. Verify + NOTE line: trees identical to the commit; manifest = installed version ×5 for all three modules; asset
   attachments rebuilt; zero ERROR/Traceback since start; five sites answer 200.
6. Live proof on **payobook only**, signed in by the owner or the QA login the owner provides: W1, W2–W7 with a
   policy named `DEMO …` for a country with no live policy, W8. On **rize**: open the list and the live "Rize India
   · Annual leave" policy, read all eight steps, play the three annual-leave examples and check they give 15.83 days
   (20 Mar), 14 carried (14 left, year 3) and 10.5 days paid (12 Aug, 6 taken, 4 carried); **press nothing that
   saves** (no Change from a date, no Ends on). Sudima: open the list, look, leave.
7. Never store a password; ask the owner to sign in.

## 9. Report back — `docs/handovers/leavepolicy/LEAVEPOLICY_REPORT.md`

1. What was built per phase, commit hashes, module versions before/after.
2. Test counts per module before/after, named baseline failures, the command lines used.
3. The refactor proof: the diff of `post_annual_credit` / `assess_exit`, and T-11–T-13 results.
4. Every deviation from DESIGN, the standard or this handover, and why (including any sentence over its budget).
5. Each NOT VERIFIED in the facts that you resolved (LP5 server date, LP7, the F66 kinds domain, how stock menus
   are hidden), with the answer.
6. Walk results W1–W15 with screenshot paths; self-score against the standard's section-10 checklist (12 lines)
   and against R3 and R5.
7. What a future guided screen needs from `pb_guided_studio` that it does not yet have.
8. Release result (log tail, NOTE line), live-proof results.
9. New ledger entries.
10. Open questions for the owner **in plain non-technical English** — at least: should an HR manager who is not a
    leave administrator see Leave policies (A13); the fixed behaviours that ignore the settings (A9 / F96: the "ten
    working days" wording, the 10-day notice rule, maternity days in three countries, months counted as working
    days) — fix them next?; should Add employee and Workforce setup move onto the shared shell; anything in the
    prototype you could not match.
