# OPENROLE P6 — report (edit mode, the old doors retired, the Offers tab, Escape)

Built by Opus, 2026-12-13 (Sunday, Sydney release window open). Spec:
`OPENROLE_P6_HANDOVER.md` (its §10 addendum wins); rules `OPENROLE_LEDGER.md`
(R1–R16, OR1–OR30). Worktree `gitlocal-worktrees/openrole`, branch `openrole`,
on `origin/19.1` (`c8ec0bdf3`, the P6 handover).

`pb_hiring` 19.0.2.36.0 → **19.0.2.37.0**; `pb_guided_studio` 19.0.1.9.3 →
**19.0.1.9.4**. No stored field, no migration — tier `normal`. No other module
changed (no caller outside `pb_hiring` needed an edit — §5.1 table).

## 1. What was built

| File | What |
|---|---|
| `models/role_studio.py` | **Edit mode.** `load()` opens any role the person may read (no `moved`); `_mode(req)` = `setup` / `live` (open) / `ended` (filled, closed); **`_edit_rule(req, step)`** = `{locked, why, fields}` — the ONE rule: ended → every step locked ("This role is filled / closed"); a person `_require_recruit` refuses → locked; stages/interviews/form → P2's `_can_shape` (live stages: talent lead only), form also "people have already applied"; live role step → `department_id` locked once anybody applied, `scorecard_family` for the talent lead only, `is_confidential` stays on the role page; live sign-off step → every field except the request's own figures (`budget_cost`, `currency_id`, `pb_target_close_date`, `requirements`) locked, and the whole step locked once the request is sent in (`SENT_STATES` minus "not approved" — `_page_save`'s own rule); live places → locked. `_locked()` turns a rule into the refusal `{ok: False, step, field, message, locked: True}`. `save()` checks every CHANGED field against its step's rule (unchanged values the screen sends back never trip it); on a live role it skips P2's template re-apply and calls `_after_live_write` (a new recruiter → the model's `_notify_recruiters`, told once; the job → `_ensure_job`, the existing sync). `_shape_gate`, `_form_gate`, `_advert_gate`, `_places_gate`, `template_from_role`, `template_plan_save` answer from the same rule (set-up mode unchanged). `stages_save` never swaps the template on a live role. **Payload** adds `mode`, `locks` (all nine steps), `files`, `plan_name`, `can_close`, `can_reopen`, `can_discard`, `closing_note`, and on a live/ended role `request_card` (status in plain words, who it waits on, money facts, editable?) and `where_now` (the publishing panel's own rows via `get_publish_panel`). `_checks` on a live/ended role = a summary (no sign-off blockers, the request chip, "Where it is now", `can_open` False, no "next" lines). **§4 fields:** whitelist + `remarks`, `target_start_date`, `recruiter_manager_id` (an internal user of my companies), `pb_assignment`; **files** `file_save(role, kind, name, data)` / `file_remove` for the job description (step 6) and the assignment brief (step 5): PDF/DOC/DOCX by name AND by first bytes, ≤ 10 MB decoded, the wizard's 14,000,000-character base64 cap. **Close / Open again:** `close(role, note)` (reason required, `action_close(note)`) and `reopen(role)` (`action_reopen`), both `_require_write` (§2 dev. 3). **Advert on a live role:** `advert_make_final` (`action_make_final`, the role page's gate) and `advert_republish` (`publish_for`, as `_act_republish`); the block carries `can_make_final` and `stale`. `_pb_role_page_action()` on the role (the hub with `pb_role_id`) |
| `models/jd.py`, `offer.py`, `bgv.py` | `action_open_requisition` → the role's page (`_pb_role_page_action`), not the form |
| `models/facade_p7.py` | §10.2: `_p7_rows` makes a missing row through `_p7_row_make` — insert in a savepoint (the expected refusal muted in the log), on the unique refusal read the row again, and when this transaction cannot see the other one's row yet raise `ConcurrencyError` so the server retries the request |
| `models/board_p1.py`, `requests_p3.py` | the two sentences that named the old place: "Make the offer from the role's Offers tab.", "Read the line on the role's Offers tab. …", and the advert note "… Change it with Edit the set-up on the role's page." |
| `views/hiring_views.xml`, `static/src/js/role_list.js` (new) | the Hiring requests list gets `js_class="pb_hiring_role_list"`: a row opens the role's page, "New" opens Open a role (precedent `pb_formula_studio`'s config list); the action, its filters and columns are unchanged |
| `static/src/js/hiring_palette.js` | ⌘K "Hiring requests" → the hub's Roles lens (hub gate + probe) |
| `static/src/xml/hiring_board_p1.xml`, `js/hiring_board.js`, `js/hiring_requests_p3.js`, `js/hiring_hub.js` | role page: tabs Board · Interviews · **Offers** · Details · Activity; header ghost **Edit the set-up** for the hiring team on any role not being set up (a role being set up keeps "Continue set-up"); the team and seats pills open the studio's step 1 for the hiring team (Details › Request for anyone else, `openSetupStep`); `openRoleStudio(id, step)`; `_syncOfferSection` (Offers ⇔ the `offer` section key; an old `section: 'offer'` link lands on Offers); a door may name the role's tab (`pb_role_tab` / `pb_role_section`, used by the studio's "Go to the request"); "The offer comes next, from the Offers tab." |
| `static/src/xml/hiring_board.xml` | RoleDetails: the sub-nav only on Details (Request, Advert and publishing); the budget strip only on Request (finding 12); "Open the record" removed; the form's "Change" and its picker removed, a quiet door line instead |
| `static/src/xml/hiring_requests_p3.xml`, `hiring_p5.xml`, `js/hiring_p5.js` | "From a template… Start" and "Write one" removed (door line to the studio's Advert step; the versions list keeps Share / Make final / Edit / Republish); Kind of role and each round's scorecard read-only (`roleFamilyLabel`, `roundCardName`) with a door to Interviews; "Add interview steps" kept only for someone who cannot open the studio (§2 dev. 4), a door line for the hiring team; the set-up page's scorecard sentence |
| `static/src/js/role_studio.js`, `role_studio_steps.js`, `role_studio_words.js`, `xml/role_studio.xml`, `scss/role_studio.scss` | edit mode on the screen: chip Open / Filled / Closed, the band under the title, no progress meter, no "Open with the usual set-up"; the step questions for an open role (`editStepWords`) and "Summary" as the last step (`lastStepWords`); every step reads its lock (`lockOf`, `ro`, `fro(field)`) and disables what is locked with its line; step 1 More: Wanted by, Anything else, the approved plan's line; step 2 on a live role: the request card + "Go to the request" + the figures fold; on a role being set up the fold "More about the money and timing" for every way that does not already ask them; step 3 More: Recruiter's manager; step 4 live: no tiles, no "Save as a new template"; step 5: "Include an assignment" + brief; step 6: "Make it the advert in use", "Republish", "Attach a job description file"; step 8 live: "Where it is now" + "Open the role's publishing"; Summary: checks, After the offer, **Close this role** (in-page question with a required reason, Escape keeps it open, Ctrl+Enter closes) or **Open it again** (shell question); "Cancel this set-up" only for a clean draft; side card THIS ROLE NOW; Back to Hiring from an open/ended role → its page (`clearBreadcrumbs`) |
| `pb_guided_studio/static/src/js/guided_studio.js` | §6: `studio.confirm` registers "escape" through the web client's hotkey service while the question is open (safe answer = Cancel/keep) and removes it on close and on destroy. No prop, no behaviour change without a question |
| `i18n/vi_VN.po`, `i18n/id_ID.po` | vi: 80 appended, 6 extended; id: 93 appended, 1 extended (OR5 flags/occurrences added to existing blocks). Appended as text, never `polib.save()` |
| tests | `tests/test_role_studio_p6.py` (new, tag `openrole_p6`, cases 1–11, 13, 16, 17 + static P6-S1…S3); `pb_guided_studio/tests/test_static.py` test_36 (case 15); five P1–P5 assertions changed (§3.1); `test_hiring.py` adjacent-strings gate lists `role_list.js` |

## 2. Deviations from the handover (and why)

1. **The offer part is not physically moved into a new template.** Five other modules extend `pb_hiring.RoleDetails` by xpath (`pb_new_hire`, `pb_doc_studio_hiring`, `pb_pay_package` ×2, `pb_org_structure`, `pb_plan_hiring`); moving the markup would break their xpaths and blank the web client. The Offers tab renders the SAME template with the same section key (`drawerSection === 'offer'`) and the same handlers; the Details sub-nav and the request/advert parts are hidden there. To a person it is "moved as it is".
2. **The job's name does not follow a new title** (test 4). The model has no write-time sync, and `_ensure_job` (the one existing sync, now called after a live change) never renames a job — a job can be shared by several roles ("two requests for the same role share one pipeline"). Needs, recruiter, manager and head count follow. Owner question 1.
3. **Close / Open it again are the talent lead's** (`_require_write`), not `_require_recruit`: the code's own rule (`_act_close` → `_require_write`; `_can_recruit`'s docstring: "closing a role and marking one filled are … the manager tier"). The old form let anyone with write access press them. A recruiter sees neither press.
4. **"Add interview steps" stays on Details for someone who cannot open the studio** (a department head or the asked manager, `can_steps`): the studio is for the hiring team only, so removing it would take away the way a manager unblocks their own request. The hiring team gets the door line instead.
5. **The recruiter change notice** is the model's `_notify_recruiters()` (email when hiring emails are on + one "Start hiring" to-do, each person once, `pb_told`), called by the studio after a live save — the model's `write` sends nothing by itself. Never when the new recruiter is the person saving.
6. **Edit mode only refuses a field that CHANGED** — the screen sends its whole form on every save, so an unchanged locked value never trips a refusal.
7. **A step's lock line is not repeated on a filled/closed role** (the band says it once).
8. **On a role being set up the last step now shows "Close this role" (talent lead) when the draft is no longer clean** (asked, or someone applied), and "Cancel this set-up" only for a clean draft — before, "Cancel this set-up" was always drawn and refused on the server.
9. **Step 1's "Where they would work"** was already on step 1 (P1), so it stays there, not under More.
10. **The money fold** opens by itself on an open role whose request is still editable; on a role being set up it is closed and shows only what that way of agreeing does not already ask.
11. **The publishing panel race (§10.2)** is fixed in the panel's own seam; the unique refusal is muted in the log (Odoo logs a failed insert as an ERROR "bad query" otherwise). When the other transaction's row is not visible yet, `ConcurrencyError` makes the server retry the whole request (it then reads the row).
12. **The role page's "Hiring requests" list** keeps its "New" button but it opens the guided screen.
13. Commit trailer `Co-Authored-By: Claude Opus 5.5` (the build agent's own attribution), as in P1–P5.

### §4 — fields that must not be lost: where each lives now

| Field | Step | Control |
|---|---|---|
| `location` | 1 The role | "Where they would work" (main grid, P1) |
| `pb_role_level` | 1 | More › Level (P1) |
| `target_start_date` | 1 | More › Wanted by (date) — NEW |
| `remarks` | 1 | More › Anything else (text) — NEW |
| `pb_staff_posting` | 1 | More › Who can apply (P1, unchanged) |
| `pb_plan_id` | 1 | read-only line "From the approved plan: …" when set (probed) — NEW |
| `requirements` | 2 Budget and sign-off | "I have the figures" card, else the fold "More about the money and timing" — NEW fold |
| `pb_target_close_date` | 2 | same (Needed by) |
| `budget_cost` + `currency_id` | 2 | same (Expected yearly cost / Currency when more than one) |
| `requested_by_id`, `reporting_manager_id`, `recruiter_id` | 3 Hiring team | people pickers / select (P1) |
| `recruiter_manager_id` | 3 | More › Recruiter's manager — NEW |
| `pb_assignment` + `pb_assignment_file` (+ name) | 5 Interviews | switch "Include an assignment" + "Attach the assignment brief" — NEW |
| `pb_jd_file` (+ name) | 6 Advert | "Attach a job description file" — NEW |
| `is_confidential`, `referral_open` | role page (Details › Request, footer) | unchanged — §4 |
| `budget_confirmed`, `budget_agreement` | role page (Details › Request) | unchanged |
| Close it / Open it again | 9 Summary | NEW presses (talent lead) |

### §5.1 — every caller of the old doors

| Caller | Where | Fate |
|---|---|---|
| Details footer "Open the record" (`open_requisition`) | `hiring_board.xml` | removed; header "Edit the set-up" |
| `pb.hiring._act_open_requisition` | `models/pb_hiring.py` | kept (tests, scripts); no screen calls it now |
| `pb.hiring.jd.action_open_requisition` | `models/jd.py` | → the role's page |
| `pb.hiring.offer.action_open_requisition` (+ button in `views/offer_views.xml`) | `models/offer.py` | → the role's page |
| `pb.hiring.bgv.action_open_requisition` | `models/bgv.py` | → the role's page |
| `action_pb_hiring_requisition` | `views/hiring_views.xml` | kept; its list (`view_pb_hiring_requisition_list`) now opens rows on the role's page and New in the studio |
| `pb.vendor.action_open_hiring` "Roles … is working on" | `models/vendor_ext.py` | unchanged code; uses the same list → rows open the role's page |
| ⌘K `hiring_requests` | `static/src/js/hiring_palette.js` | → the hub's Roles lens |
| `pb_hire_record` (`premium_records.js`, `views/premium_views.xml` ×11 inherits) | `pb_hiring` | kept (other forms use it: scorecards, checks, documents, stage visibility, country offer set-up) |
| Role page pills (team, seats) | `hiring_board_p1.xml` | → studio step 1 for the hiring team; Details › Request for others |
| Callers outside `pb_hiring` | grep of the whole repo | none found for `open_requisition`, `action_pb_hiring_requisition` or `pb_hire_record` |
| Left (not in §14): a many2one link to a role inside another back-office form, a chatter / email link to the role record, the URL `/odoo/pb.hiring.requisition/<id>` | core | still open the old form; owner question 2 |

## 3. Tests

### 3.1 Numbered cases (`tests/test_role_studio_p6.py`, `P3Case`, tag `openrole_p6`)

| # | Case | Result |
|---|---|---|
| 1 | load open → `live`, full payload, no `moved`, nine locks, summary checks; filled / closed → `ended`, every step locked with its line; a draft → `setup`, nothing locked | pass |
| 2 | live locks: department once a candidate exists; kind read-only for a recruiter, open for the lead; sign-off choices locked; places locked; stages locked for a recruiter, open for the lead; request card | pass |
| 3 | for each step verb, as recruiter, talent lead and a second recruiter: refused (locked) exactly when `lock` says so, ok otherwise | pass |
| 4 | live save of title + location + remarks + needs writes them; state/request untouched; the job's needs follow, the job keeps its name (§2 dev. 2); `state`/`request_state` in vals ignored | pass |
| 5 | a new recruiter on a live role: one notice email + one to-do; saving again, switching away and back: still one | pass |
| 6 | lead removes a stage on a live role; a stage with a candidate is refused ("… first"); a template id is ignored on a live role | pass |
| 7 | its recruiter changes a live role's round (video, 60 min, an interviewer) | pass |
| 8 | advert on a live role: an edit makes a new draft version from the final one; "make it the advert in use" moves `jd_current_id`, sets `advert_stale` when advertised; nothing to make final → refusal; stranger refused | pass |
| 9 | form verbs on a live role: ok with no applicant; with one → refused (locked, "already applied") | pass |
| 10 | every §4 field round-trips through the facade; PDF and Word files saved; a wrong type, a fake PDF and a > 10 MB file refused and change nothing; remove; plan line key; on a live role the figures change until the request is sent in, then refused | pass |
| 11 | close with a reason (stored); empty reason refused; stranger and recruiter refused; reopen a closed role → set up; reopen an open role refused | pass |
| 12 | set-up mode unchanged: `openrole_p1`–`p5` pass (§3.3); the five changed assertions are listed below | pass |
| 13 | jd / offer / bgv doors → the hub client action with the role in context (no `res_model`); palette row not the raw list; list view `js_class` registered | pass |
| 14 | static (P6-S1…S3): "Open the record" gone, Offers tab, the five editors gone from Details, anchors `hi-raise`/`hi-wizard`/`hi-ask`/`hi-askform`, P6 strings in both catalogues with the right flag and no vendor word, no `pbgs-` restyle, versions "at least" | pass |
| 15 | shell static test_36: the question registers and removes its Escape hotkey (code, comments stripped) | pass |
| 16 | the walk script's verbs that this module defines, `new_role`, `create`, `open_requisition`, `close`, `mark_filled` exist; `_act_new_role` and the team-head `create` work as before; `open_requisition` still returns the form action | pass |
| 17 | `_p7_rows` twice → the same rows; `get_publish_panel` twice → the same rows; `_p7_row_make` for an existing row (a real unique refusal) → that row, still one | pass |

Assertions changed in P1–P5 (expected by the handover: only "an open role is refused / moved"):
P1 test 7 (an open role now saves and loads in `live` mode), P2 test 17 (`moved` → `locked`: recruiter on a live role), P3 test 4 tail (the role's recruiter now changes a live round), P4 test 7 (advert verbs on a live role now work), P4 test 16 tail (form pick on a live role with no applicant now works), P5 test 5 (`moved` → `locked` on places). Nothing else changed.

### 3.2 Static

`openrole_p6` static: 3 of 3. P1's S1–S8 read the studio files whole, so every new studio string is checked in both catalogues again (8 of 8 after the fix in §3.4).

### 3.3 Runs

Base: local copy `or6_base` (`or4_base` + `-u pb_hiring,pb_guided_studio,pb_leave_setup,pb_new_hire` on `c8ec0bdf3` = the released P5 code + the P6 handover). Each run on its own fresh copy of the base.

| Run | Result |
|---|---|
| `openrole_p1…p6` + `pb_leave_policy_studio` (the shell's static tests), one run | 160 pb_hiring + 17 shell + 39 leave tests; all `openrole_*` pass; the only failures were the shell's test_22 (the run's addons folder lacked `pb_import_kit`, environment) and two icon gates that caught three non-icon words inside `icon(...)` — fixed (getters), then green in the whole-module run |
| per tag inside the whole-module run of the final code (§3.4) | `openrole_p1` 21 + 8 static · `openrole_p2` 18 + 5 · `openrole_p3` 18 + 4 · `openrole_p4` 18 + 4 · `openrole_p5` 19 + 4 · **`openrole_p6` 17 of 17** (14 numbered + 3 static) · shell test_36 pass · `recruit_p1` 19 of 19 · `recruit_p2` 23 of 23 · `recruit_p3` 35 of 35 · `recruit_p4` 11 of 15 · `recruit_p5` 11 of 12 · `recruit_p6` 18 of 19 · `recruit_p7` 13 of 13 · `recruit_p8` 16 of 16 · `recruit_p9` (registers) 6 of 8 · `rfit_f1` 30 of 30 · `rfit_f2` 18 of 18 · `rfit_f3` 14 of 14 · `rfit_f4` 5 of 5 · `pb_leave_setup` 165 (all pass) · `pb_new_hire` 225 (one pre-existing) · `pb_learn` anchor lint 7 of 10 (the three failures are about `pb_govt_reports`' `gr-forms`, the same on the old code; every hiring anchor passes). Every non-pass in this list is in the pre-existing list of §3.4 |
| after the last JS edit (Offers tab synced before the role loads), `openrole_p1,openrole_p6,pb_leave_policy_studio` | 54 + 17 + 39 tests: all pass except the shell's pre-existing test_34 |

No server clone: no stored field and no migration (tier `normal`), as in P4.

### 3.4 Baseline (R12) — same DB copy, old code vs new code

| Run | Tests | Failed + errors |
|---|---|---|
| old code (`c8ec0bdf3`), `/pb_hiring,/pb_guided_studio,/pb_leave_setup,/pb_new_hire,/pb_learn:TestAnchorRegistry` | 1,055 | 19 + 3 |
| new code (this phase) | 1,073 (+18: 17 `openrole_p6`, 1 shell) | 19 + 3 — **identical list** (`diff` empty) |

The 22 pre-existing ones: in pb_hiring the same 13 as P2–P5 (TestA3SourceGates.t1, TestClientReview access directory, TestRecruitInterviewsP5.test_07b, TestRecruitJoining.test_11, TestRecruitPrivacy 02 / 02b / 08, TestRecruitPrivacyFiles.test_02, TestRegistersP9 06 / 08, TestTheCover.t7, TestTheOffer t4 ×2) plus TestPortalHttp.test_p4, TestStarters.test_r2; the shell's test_34 (`t-att-type` in GsField, from commit `c7df58e6c`, not this phase); TestNewHireStatic.test_s6, TestWelcomePage.test_v05; pb_learn TestAnchorRegistry 01 / 05 / 08 (`gr-forms` in pb_govt_reports).

## 4. Browser walk

Headless Google Chrome through `playwright-core` (OR7); local copy `or6_walk`
(`or6_base` + this phase's code) with DEMO fixtures in company 1 (DEMO Farms):
DEMO Rita Recruiter, DEMO Tara Talentlead, DEMO Vi / Id recruiters, DEMO Hana
Manager (no hiring group; head of "DEMO OR6 Walk Team" and the walk roles'
hiring manager), a DEMO HR admin for Leave policies / Add employee; roles
"DEMO Walk Seat Live" (opened through the studio, a candidate at the offer
stage picked), "… Draft", "… Closed", "… Filled". Screenshots read, then deleted.

Four scripts, all lines PASS on the final code (46 + 20 + 11 + 19 = 96):

| Check | Result |
|---|---|
| Role page (recruiter): tabs Board · Interviews · **Offers** · Details · Activity; ONE "Edit the set-up" in the header | pass |
| Details: sub-tabs Request / Advert and publishing; "Open the record" gone; budget strip only on Request (finding 12); Kind of role and round scorecards read-only with a door to Interviews; "From a template… Start", "Write one" and the form's "Change" gone, doors to Advert / Application form | pass |
| **Offers tab** (a real candidate at the offer stage, local copy): "The offer" + the candidate, the six path chips, each chip opens / closes its panel, **"Draft the offer" drafted an offer** (Offer "Being prepared"), the offer panel's presses drawn; footer The job / referrals unchanged | pass |
| Edit the set-up → the studio on step 1 "What is this role?", chip "Open", band "This role is open — changes apply straight away.", last step "Summary", no meter, no usual-set-up button | pass |
| Live steps (recruiter): step 1 kind of role read-only with its line, a location change → Saved; step 2 request card "Request agreed" + "Go to the request" + money fold (locked: "The request is agreed …"); step 3 Recruiter's manager under More; step 4 no tiles, the talent-lead lock line; step 5 a length change → Saved, "Include an assignment"; step 6 a summary change → new draft → "Make it the advert in use" → pressed → gone, "Republish" offered (advertised), "Attach a job description file"; step 7 reachable; step 8 "Where it is now" + "Open the role's publishing", no switches; Summary: no Open, no Close for a recruiter, After the offer card, THIS ROLE NOW | pass |
| Back to Hiring → the role's own page | pass |
| Deep link `/odoo/open-a-role?role=<id>&step=advert` → "What will candidates read?" | pass |
| Closed role (recruiter): chip Closed, band, inputs disabled, "Why it was closed", no Open it again | pass |
| Talent lead: kind editable; Alt+↓, Ctrl+Enter, Alt+↑ move; stages: no tiles / no Save as template, remove a stage and add it back; "Close this role" → the in-page question, reason focused, **Escape keeps it open**; closed role "Open it again" → shell question, **Escape = keep**, Enter on the focused safe button = keep, then Open it again → "Being set up" + "Check and open"; set-up summary offers Close (not Cancel) on a non-clean draft; empty reason refused on the field; reason + Ctrl+Enter → Closed | pass |
| **Escape on the shell question in Leave policies** ("Leave without saving?") and **Add employee** ("Leave without adding …?"): Escape closes with the safe answer and stays; mouse Cancel / Stay here and Enter still work; mouse Leave leaves | pass |
| Hiring manager (no hiring group): role page with Offers, no "Edit the set-up", no set-up doors; the studio says "Opening a role is for the hiring team." | pass |
| Retired doors: the Hiring requests list — a row opens the role page, New opens Open a role (no old form); ⌘K "Hiring requests" → the hub's Roles lens | pass |
| OS dark: role page / Offers / Details dark; the studio light (OR1) | pass (by design) |
| vi_VN and id_ID: "Lời mời" / "Penawaran", "Sửa phần thiết lập" / "Ubah penyiapan", the band and "Tóm tắt" / "Ringkasan" in the studio; no sideways scroll at 390 | pass |
| Widths 1440 / 1180 / 820 / 390 on the live Summary: no sideways scroll | pass |
| Console: no error from these screens in any script; server log: no ERROR from the walks | pass |

## 5. Guided Studio standard — section 10 checklist

| # | Item | P6 |
|---|---|---|
| 1 | 5–8 steps, groups, last step "Check and …" | 9 (DR1); "Check and open" while set up, "Summary" on an open/ended role |
| 2 | Rail status lines are live data | ✓ (live: "Where it goes" reads where it is now; "Summary · Open / Closed / Filled") |
| 3 | Headings are questions, one lead line | ✓ (open-role questions: "What is this role?", "How is the cost of this role agreed?", "Where can this role be seen?", "How does this role stand?") |
| 4 | Choices with consequences are tiles, usual one tagged | unchanged; locked tiles drawn disabled with their line |
| 5 | Side card 1 so far + readiness; side card 2 follows the step | ✓ "Where it stands"; THIS ROLE NOW on an open/ended role |
| 6 | Drafts save themselves; Saved shown; any step reachable | ✓ edit mode saves on leave, every step reachable |
| 7 | Last step lists issues with jumps, one primary | set-up unchanged; Summary has no primary (no Open) |
| 8 | **Live record opens in the same screen, locked** | ✓ — this phase: band "This role is open — changes apply straight away.", locks per step and per field with their reason |
| 9 | Empty, loading, error, narrow states | ✓ (no place yet, no file yet, 390 px) |
| 10 | Tokens, Lucide, no emoji, no gradients, one solid primary | ✓ (dark: OR1) |
| 11 | No code word, no vendor word, translatable | ✓ (S1, S4, P6-S2) |
| 12 | Walked with the console open | ✓ (§4) |

## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh normal pb_guided_studio,pb_hiring pb_guided_studio,pb_hiring`
at `9908fe3ef` (code commits `90c05ea5b`, `d18a2840c` + the docs commit; nothing
else had landed on `19.1`), Sunday 13 December 2026, 3:09 am Sydney — weekend,
inside the window. `/opt/deploy-notes.md`: no open START. `PENDING.md`: no other
row (the P6b handover in the worktree is a draft, not a release row).

Run `pbrel-20261212-160858-59312`, **RESULT: OK**. Timings: backup 0 s (last
night's nightly), stop 5 s, upgrades payobook 116 s, payobook_template 86 s,
p0clone 86 s, rize 92 s, sudima 87 s (all `errors=0` — the shell's upgrade
reloads every screen that uses it), crons 67/45/54/97/95 before = after, warm
26 s; 484 s down, 501 s in all.

| Database | pb_guided_studio | pb_hiring |
|---|---|---|
| payobook | 19.0.1.9.4 | 19.0.2.37.0 |
| payobook_template | 19.0.1.9.4 | 19.0.2.37.0 |
| p0clone | 19.0.1.9.4 | 19.0.2.37.0 |
| rize | 19.0.1.9.4 | 19.0.2.37.0 |
| sudima | 19.0.1.9.4 | 19.0.2.37.0 |

Nothing created or changed by hand on rize or sudima.

Live check (payobook.com, `demo.recruiter`, signed in through
`/web/session/authenticate`): the existing open demo role "Demo Export Manager"
(946) → role page tabs Board · Interviews · Offers · Details · Activity; Offers
draws the offer part ("Nobody has been picked for this role yet…"); Details has
Request / Advert and publishing and no "Open the record"; **Edit the set-up** →
the studio, chip "Open", the band, all nine steps visited ("What is this role?" …
"How does this role stand?", no Open button) → Back to Hiring → the role's page.
**Nothing written**: no studio save / close / advert / file / form / places call
was made (checked on the network); console clean.

## 7. Small faults — the mock-up's 24 findings

| # | Finding | Status |
|---|---|---|
| 1 | Seven buttons after opening, no order | fixed by P1 (the guided screen, one Next; one primary "Continue set-up") — the role page's own action row is unchanged (left: no owner decision on the role page's buttons) |
| 2 | The same role set up in four places | fixed now: the nine-step form is off every door (§5.1), Details lost its set-up editors; the team head's 4-step wizard goes in P6b |
| 3 | Different names for the same thing | left — label renames wait for the owner (non-goal) |
| 4 | Five rows of furniture above an empty board | left — the Board tab's layout is outside role set-up |
| 5 | Stages step: an empty table | fixed by P2 (step 4) + the form retired now |
| 6 | Job descriptions step: dead end | fixed by P4 (step 6) + the form retired now |
| 7 | Adverts / Referrals / Interviews history "steps" | fixed now (form retired; the history stays on the role page) |
| 8 | "Anything else" blank step | fixed now (a field under More on step 1) |
| 9 | Hiring team labels with no value | fixed now (form retired; the studio never shows them) |
| 10 | The old top bar, grey buttons, message box | fixed now (form retired) — but see owner question 2 (the role's message history has no door now) |
| 11 | Nothing asks about sign-off | fixed by P1 (step 2) |
| 12 | "No budget set" on all three sub-tabs | fixed now (the budget strip only on Details › Request) |
| 13 | Two screens disagree about the budget | fixed (P1's budget check uses the product's sums; the form is retired now) |
| 14 | "Send it in myself" greyed with no reason, "0 ₫ ₫", "Budget?" | fixed earlier (the press carries "Still to fill in" + a tooltip; P1's money format; "Budget?" no longer exists) |
| 15a | Two dates that mean the same | left — merging "Wanted by" and "Target closing date" is an owner decision |
| 15 | Nobody named for over-budget / countries not ready | fixed by P1 (Check warns, names the fix) |
| 16 | Stage sets hidden | fixed by P2 |
| 17 | Scorecards per round at the bottom of Details | fixed by P3 + moved off Details now (read-only + a door) |
| 18 | No interviewers per round | fixed by P3 |
| 19 | Advert templates and forms found by accident | fixed by P4 + Details doors now |
| 20 | After the offer not part of opening | fixed by P5 |
| 21 | Publish to… lists 16 places | fixed by P5 in the studio; the role page's "Publish to…" sheet is unchanged (left) |
| 22 | Publish three times on one screen | left — removing presses from the role page needs the owner's word (the walk rule: every press that existed still works) |
| 23 | Every country in the world | fixed by P1 (usual countries first) |
| 24 | "Ask a manager" empty box, every employee | left — the Ask sheet is a request press (non-goal) |

The unused catalogue entries in the `.po` files stay for P7 (as earlier reports said).

## 8. New gotchas

OR31–OR35 added to `OPENROLE_LEDGER.md`.

## 9. Open questions for the owner

1. **A new title on an open role does not rename the job on the careers page** (the job can be shared by several roles). Should it rename it when this is the only role on that job?
2. **The role's message history** (notes like "Closed. …", the request trail, comments — the old form's message panel) **has no door any more.** The role page shows its own Activity (board moves) and the request trail; the full message history was only on the old form. Show it on the role page (Activity tab) in P7?
3. **Close it / Open it again are the talent lead's** (the board's own rule). Should a recruiter close their own role?
4. **The team head's "Add interview steps"** stays on Details for managers who cannot open the guided screen. Keep it, or fold it into P6b's request mode?
5. Findings 3, 15a, 22: label renames, one "Fill it by" date, fewer Publish presses on the role page — still waiting for a decision.
