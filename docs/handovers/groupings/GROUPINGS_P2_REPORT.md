# GROUPINGS P2 — report

Implemented by Opus, 11 December 2026. Spec: `GROUPINGS_P2_HANDOVER.md` (§8 addendum applied).
Ledger: `GROUPINGS_LEDGER.md` (GQ10–GQ13 added).

## 1. What was built

`pb_approval_config` 19.0.1.11.2 → **19.0.1.12.0**, `pb_group` 19.0.2.2.0 → **19.0.2.3.0**. Everything
new sits behind `pb_group.groupings` (off/absent in every live database). With it off,
`get_people()` and `user_options()` answer **byte-identically** to the base commit (deep compare below).

| File | What |
|---|---|
| `pb_approval_config/models/matrix_facade.py` | `get_people(company_id=None, grouping_id=None)` → flag on: `_people_grouped`. New: `_role_steps`, `_step_grouping`, `_role_groupings_in_use`, `_roles_in_use_by_division`, `_role_usage`, `_live_groupings`, `_grouping_scopes`, `_grouped_cells`, `_no_value_text`, `_check_unit_key`, `_people_here`. `set_responsibility` validates `unit:<id>`; `_scope_label` names units; `user_options(..., scope_key=None)` lists the unit's people first |
| `pb_approval_config/static/src/{js/people_tab.js,xml/people.xml,scss/approval_matrix.scss}` | "Split by" pills, "New grouping" pill (group admins only), "Whole company" header + headcounts, route chips under each responsibility, "N people have no …" line, "N more in <grouping>" banner buttons, "Works here" badge in the picker, chosen grouping kept in `sessionStorage` for the tab |
| `pb_group/models/pb_grouping.py` | `_grouping_in_use` filled; unit helpers `_scope_key`, `_holder_rows`, `_refresh_holder_labels` |
| `pb_group/models/pb_group_room_groupings.py` | `merge_units` re-keys holders after `_check_merge_holders` (refuses before any change); `rename_unit` / `split_unit` refresh `scope_label` |
| i18n | `pb_approval_config` pot + vi + id: 14 new msgids, "Whole company" gains its JS marker, and the old banner fragment "assignments need an approver…" added to the `.pot` (it was translated but never shown — GQ10). `pb_group` pot + vi: 4 new msgids. Every msgid confirmed in a fresh `i18n export` |
| `pb_approval_config/tests/test_groupings_people.py` (new) | handover cases 1–11 |

### Payload keys added to `get_people` (flag on only)

Top level: `groupings_on` (true), `groupings` = `[{id, name, icon, main, field_label}]` (live, built-in
first), `grouping_id` (shown), `can_add_grouping`, `no_value`, `no_value_text`, `other_gaps` =
`[{grouping_id, name, count}]`. Per scope: `people`. Per role: `used_by` = `[{name, scope:
'grouping'|'company'|'area', grouping_id}]`. New cell text: `empty` + "Nobody · not used yet".
`user_options` rows gain `here` (bool) only when the flag is on, a unit/division key is passed and
somebody works there.

### Deviations from the handover (and why)

1. **"New grouping" pill only for group administrators** (`can_add_grouping` =
   `pb.group.room._can_write()`). The approvals admin usually is not one; the studio would only
   say "Only an administrator can set up groupings." (GQ13).
2. **Built-in division gaps ignore roles asked for by another grouping** (`_roles_in_use_by_division`).
   Found on the server clone: a role used only by "the budget holder for the person's country of
   work" still raised "Needs a person" on every division. With no grouping step anywhere (every
   route today) the set equals `_roles_in_use`, so the handover rule is unchanged for existing data.
3. **A unit with nobody working in it is never a gap** (D4: nothing would really stop). Headcounts
   are the group-wide figures of `scope_options()`.
4. **Merge refusal also covers groups of people (pool roles)**: two group rows of one role on the
   kept unit would hide one of them on the grid. Refusal names the responsibility and both units.
5. **Put-away refusal wording**: `_grouping_in_use` returns one entry, "People & backups: HR lead for
   Vietnam, Finance approver for India (and N more)", so `archive_grouping` says "Country of work is
   still used by: People & backups: … Change those first." — names the seats instead of a count.
6. **Whole-company column with the flag on** keeps today's rule (gap when any route names the role).
   A role used only by a grouping step and with no company holder therefore shows the company cell
   AND the empty units as gaps; naming the company person clears all of them.
7. **Opened on one seat** (the Matrix's "fix this gap", `focus.scope_key` set) the tab starts on the
   built-in grouping, whose columns carry that seat's key, not on the remembered one.
8. The picker also puts a division's people first on the built-in grid (flag on only).

## 2. Tests

| # | Case | Result |
|---|---|---|
| 1 | flag off: payload keys exactly today's; `grouping_id` ignored; today's divisional gap rule; picker unchanged; unit key refused. **Plus cross-commit deep compare**: a temporary dump test run on the base commit and on P2 (same DB copy, flag absent) produced byte-identical JSON for `get_people` (both call forms) and `user_options` | pass |
| 2 | flag on, no `grouping_id`: column keys == flag-off keys; built-in first; headcount; unknown id → built-in; `can_add_grouping` false for the approvals admin | pass |
| 3 | field grouping: company + units in unit order, headcounts North 2 / South 1, `no_value` 1 | pass |
| 4 | hold on `unit:<id>` via `set_responsibility` → `held`, label "North"; clear → `empty` | pass |
| 5 | unit states empty / gap (draft step `{scope:'grouping', grouping:<id>}`) / inherited for a no-fallback role; `used_by`; `other_gaps` on the built-in view; that role is NOT a division gap | pass |
| 6 | built-in, flag on: unused no-fallback role no division gap; used one still; fallback role still covered | pass |
| 7 | refuses archived unit, `unit:abc`, `unit:999999`, `unit:`, unit of a draft grouping | pass |
| 8 | `archive_grouping` refuses while a holder exists; succeeds after clearing | pass |
| 9 | merge refuses on a same-role clash and changes nothing; after clearing one, moves the other (key + label "North + South"); no active row on an archived unit; split keeps it, label back to "North" | pass |
| 10 | `rename_unit` refreshes `scope_label` | pass |
| 11 | picker lists the unit's people first with `here`; division too. Static contract + translation entries (pot, vi, id) checked by export | pass |

Suites (local, copy of `tf2_p7_walk` upgraded to the base commit): base **5 failed + 1 error of 229**
(`pb_approval_config` 210, `pb_group` 73 — the GQ3 set); P2 **the same 5 + 1 with identical messages,
of 240** (`pb_approval_config` 223, `pb_group` 73). After the deviation-2 fix the full
`pb_approval_config` suite was run again: the same 5 + 1, 223 tests, all 11 P2 cases pass.

## 3. Chrome

- **Local, flag on, 1500 px** (`grp_p2_ui`, 30 people, two DEMO divisions, Country of work 3 units,
  DEMO Site 11 units, a draft route "HR lead by country"): Split by Departments / Country of work /
  DEMO Site; headers "Whole company", "Vietnam · 3"…; chips "DEMO Time off by country · by country of
  work"; "19 people have no country of work…"; "2 more in Departments" switches; "Give it its own"
  on HR lead · Vietnam → drawer "Who is the HR lead for Vietnam?", own person first with "Works
  here" → saved; Reviewer · Vietnam "Nobody · not used yet" → Name somebody → held → Empty it →
  back to "Nobody · not used yet"; DEMO Site 13 columns, Left/Right and the range moved 0 → 957 px;
  page 1500 wide (no sideways scroll); reload keeps DEMO Site.
- **Local, 390 px EN + VI, 1500 VI** (headless Chrome, GQ9): no element past the screen edge, drawer
  fits; Vietnamese strings shown ("Chia theo", "Thêm 2 ở Phòng ban", "19 người chưa có quốc gia làm
  việc…"). Console: only the unrelated Home warning of GQ11.
- **Local, flag off**: no split row, header "DEMO Farms", no counts/chips/line, Budget holder ·
  DEMO Field "Needs a person" as today, picker without "Works here".
- **Server clone** (`claude_clone` from p0clone, commit 56991d733): upgrade 0 errors, versions
  19.0.1.12.0 / 19.0.2.3.0, switch absent → screen as today, payload keys today's, console clean.
  Switch on (clone only; service restarted for GQ6) with a draft "budget holder by country" route:
  EN 1500 px — built-in "4 … need an approver" + "3 more in Country of work"; Country of work
  "Indonesia · 5 / Singapore · 1 / Vietnam · 5", Budget holder units "Needs a person", "1 person has
  no country of work…", New grouping shown (group admin); named somebody on Indonesia → gap count
  down. VI 390 px — all Vietnamese incl. the banner (GQ10 fix confirmed), no New grouping (not a
  group admin), no sideways scroll; console clean both. This clone run found deviation 2.
- **Server clone again on the final commit 9feb6543e**: upgrade 0 errors, same versions, switch
  absent → today's payload keys; switch on with the same fixture → built-in Budget holder divisions
  "empty" (no longer gaps), `other_gaps` = Country of work 3, Country of work units Indonesia /
  Singapore / Vietnam "gap", no-value line correct. Clone dropped afterwards; local server stopped,
  local copies dropped, screenshots deleted.

## 4. Release

**Not released** (orchestrator instruction: P1 went out in today's window at 10:07 am; rows that
become ready later wait for the next combined release). PENDING row added and marked **ready**.
Tier `normal`, modules `pb_group,pb_approval_config`, five databases. After release: versions on
five DBs, switch still absent, People & backups unchanged (read-only check).

## 5. Commits on 19.1

- `d0982aaa0` GROUPINGS P2: People & backups split by a grouping (flag off)
- `9feb6543e` GROUPINGS P2: division gaps ignore roles asked for by another grouping (+ ledger GQ10–GQ13)
- GROUPINGS P2: report + pending row (ready) — see git log

## 6. For P3 (engine + step picker)

- Write steps as `who = {'mode': 'role', 'role': <key>, 'scope': 'grouping', 'grouping': <pb.grouping
  id>}`. The grid reads exactly that (`_step_grouping`); no facade change is needed for gaps, chips or
  `other_gaps`. For the built-in grouping write `grouping: <builtin id>` (its divisions then count).
- The grid says a field unit with no holder is "Covered by <whole-company person>" for EVERY role.
  The engine must agree for grouping steps (`[unit key, '']` regardless of `fallback_to_company`).
- A focused open (`focus.scope_key`) starts on the built-in grouping. If P3's coverage "fix" sends a
  `unit:` key, pass the grouping too (e.g. extend `focus` with `grouping_id` and let `load()` use it).
- Fill `_grouping_in_use` further with the routes that ask for a grouping (it returns a list; append).
- Holders on units are re-keyed only by `merge_units`; `scope_key_for` never returns an archived unit.
