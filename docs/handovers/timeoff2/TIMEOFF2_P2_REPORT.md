# TIMEOFF2 P2 — report (request panel, queue context, approve several at once)

Built from `TIMEOFF2_P2_HANDOVER.md` against `TIMEOFF2_LEDGER.md` (R1–R15, O1–O7, A1–A13) and `TIMEOFF2_FACTS.md`.
Worktree `timeoff2`, local only (R11, R12): nothing pushed, nothing released, no server touched.
Hero moment, as built: in "Apply for" (and on the employee's own form) the panel re-counts on every change — the
big "N days left after this request", the bar (taken / booked / this request / the part over the balance, striped
red), the steps, each day that is not counted and why, a clash, who else in the department is off, and who decides.

## What was built (files)

| Part | Files |
|---|---|
| A builder + day counter | `pb_timeoff/models/timeoff_request.py`: `_pb_request_vals`, `_pb_dates`, `_pb_parse_hour`, `_pb_count_days` (+ `_skip_label`, `_fmt_day`); document checks moved here (`sniff_mimetype`, `DOC_*`, `_pb_check_leave_files`, `_pb_attach_leave_files`, `_pb_decode_files`). `pb_ess_workforce/models/ess_workforce.py`: `_leave_vals`, `_parse_hour`, `_check_leave_files`, `_attach_leave_files` are thin callers; the names `sniff_mimetype`, `LEAVE_DOC_*` stay importable there |
| B officer preview | `timeoff_request.py`: `preview_request`, `_preview_target`, `_preview_numbers`, `_pb_clash`, `_pb_team_away`, `_pb_predict_create`, `_pb_approver_label`, `_pb_stock_approver_label`, `get_apply_kinds`, `_kind_unpaid` |
| C "Apply for" drawer | `pb_timeoff/static/src/js/pb_timeoff.js` (drawer state, kind cards, units, documents, debounced preview with a sequence guard, keyboard), `pb_timeoff/static/src/xml/pb_timeoff.xml` (drawer markup, same class names and label nodes the hover help reads), new `pb_timeoff/static/src/scss/timeoff_apply.scss`, `pbto_icons.js` (`clip`); `apply_on_behalf` gains optional `period_from, period_to, hour_from, hour_to, files` |
| D employee form | `pb_ess_workforce/views/portal_templates.xml` (kind cards as radio buttons — the form still posts without scripts; the live panel's words), `static/src/interactions/leave_form.js` (fills numbers and lists, holds "Send for approval" on a clash or a block), `static/src/scss/ess_workforce.scss`; `preview_leave` extended additively; `get_my_leave` types carry `left / sub / color / counted` and are ordered like the drawer |
| E queue context | `pb.timeoff.get_queue_page` cards carry `ctx` from `_queue_ctx` (one ledger call + one overlap read per page) |
| F approve several | `timeoff_request.py` `act_many`; queue header "Select all on this page" / "Approve N selected", tick boxes with Shift-click ranges, a result box listing every request that needs to be opened and why |
| T0 speed | `pb_timeoff.py`: `_pb_expired_parts` remembered per worker process under a fingerprint of the rows it depends on (`_pb_expired_fingerprint`, `_pb_expired_compute`); `timeoff_tabs.py` `_balances_tab` loops over ids and small per-kind tuples, and reads only the page's people for the cards; A12 tie-breakers (`out today` → `request_date_to, id`; old board → `name, id`) |
| G words, Learn | `pb_timeoff/i18n/{vi_VN,id_ID}.po` (+108 / +113 entries; 23 existing entries given the code place they now need), `pb_ess_workforce/i18n/{vi_VN,id_ID}.po` (+28 each); `pb_timeoff/learn_manifest.py` (the "Leave type" field now points at the cards; "Leave type" and "File leave" texts say what changed); versions `pb_timeoff` 19.0.1.17.0 → **19.0.1.18.0**, `pb_ess_workforce` 19.0.1.5.0 → **19.0.1.6.0**; new asset listed in the manifest |
| Tests | `pb_timeoff/tests/test_timeoff2_p2.py` (28 tests), `pb_ess_workforce/tests/test_timeoff2_p2_ess.py` (5 tests), tag `timeoff2` |

## Deviations from the handover (with reasons)

1. **`blocked` is predicted by doing the real create inside a savepoint that is always rolled back** — as the real
   user, with `leave_fast_create`, no chatter, no tracking, no activities and no forced mail. A `new()` record cannot
   answer stock's two refusals: `_check_validity` compares the balance with and without the request (read from the
   database), and the overlap rule is a constraint that runs on a stored record. The past-date rule is asked
   explicitly (as the create asks it), and so is the policy check (`_pb_validate_policy`): for a kind approved at
   once it decides `blocked` (the real create would fail), for any other kind it becomes `approval_note` ("Before it
   can be approved: …"), because the policy check bites at approval, not at create. T3 proves prediction == create
   for over balance, the policy max-days rule (both kinds) and a clash. `cr.clear()` on rollback drops pre-commit
   hooks, so nothing leaks to the bus. The `_pb_count_days` counter itself uses `new()` only.
2. **Short-by wording.** The mock-up says "N days would be unpaid" when the kind allows going below zero. That is
   not what stock does (it lets the balance go negative; it does not make the days unpaid), so the panel says "You
   can still file it; the balance would go N days below zero." Employees see the mock-up's "Shorten the dates, or ask
   HR about unpaid leave." when the server refuses.
3. **"Unpaid · reduces pay" only for kinds marked unpaid** (pay setting `unpaid`, or the route's own unpaid
   code/name rule). Other kinds with no balance (e.g. sick leave) say "Not counted against a balance" / "not counted".
4. **Names in full.** The mock-up shortens names to the first word; in Vietnamese order that is the family name, so
   every screen uses the whole name.
5. **Documents travel as base64 in the call** (`files=[{name, data}]`), not as `attachment_ids`: the employee form's
   checks read bytes, so the same function checks both doors and nothing is uploaded before the checks pass. The
   drawer attaches as the real user; the employee pages still attach under sudo after their ownership guard.
6. **`act_many` treats only `bulk_ok` as "several at once"** (the `bulk_confirm` tier belongs to bank-detail
   changes; this screen has no extra confirmation step). An access error on a routed request ("not waiting for
   you") is shown as "This step is waiting for someone else. Open the request to see who decides it." instead of the
   access message.
7. **Learn**: hover help updated; lesson L21 text and the practice replica `wftime()` were read and left unchanged
   — they describe the queue and "Apply for" in words that are still true (no menu wording, no field the drawer
   lost), so `pb_learn` was not touched or bumped.
8. **Kinds order in both forms**: kinds with days left first (the first is picked for you), then counted kinds with
   none left, then kinds not counted. A first build picked the alphabetically first kind ("Compensatory Days", 0
   left) and opened on a red −5 — caught in the browser walk.
9. **Employee form layout**: the live panel sits under the form in the page's existing side column (the
   handover's "under/beside"), so My requests keeps its place.
10. **Team on the employee form**: approved leave only, `{name, dates}` only (O7); the title is "Also away from your
    team" (no department name is sent either).

## Tests (local, `~/odoo19`, fresh copies of `sf_t2_base`; F10 command + `pb_wf_kit`, `pb_updates:TestUpdatesP4`, `pb_schedule:TestP2Sidebar`, `biz_approval_workflow:TestPeople`, `pb_approval_config:{TestInboxScopes,TestInboxBulkBank,TestWdgapQf1Bulk}`)

| Run | Code | Result |
|---|---|---|
| before | P1 as committed (`ea9d1abfe`, exported archive) | 945 tests: 27 failed, 13 errors |
| final | P2 as committed | 978 tests: 27 failed, 13 errors — exactly the same 40 names; the 33 new tests all pass |

The 40 names are P1's list (P1 report) unchanged: the 11 old pb_timeoff/pb_leave_setup names, the December holiday
test, and other modules' Learn / PayAI / portal / clock tests (two portal tests stop at the privacy notice page).

| # | Result |
|---|---|
| T0 | **Pass** — numbers below (warm ≤ 1.22 s; the first read in a worker is 2.86 s, see the note) |
| T1 | Pass — `test_t1_builder_parity_on_every_employee_form_case` (21 cases incl. every refusal, against a verbatim copy of the old unit logic) |
| T2 | Pass — weekend + holiday skipped and named, half days at each end, hours, own approved leave named, a person on a time-zone copy of the calendar (the company holiday is not theirs, as in stock); `sum(shares) == days` in each |
| T3 | Pass — enough, short (prediction == the create's own message), allowed below zero, not-counted (unpaid / not unpaid), waiting, clash (== create), team 0/1/3/10 (+ another department ignored, no department), half days, hours, another country's kind, another company, outsiders, policy max-days for an asked kind (create allowed, `approval_note`) and an approved-at-once kind (`blocked` == create), preview writes nothing, kind cards |
| T4 | Pass — no keywords: the stored leave equals the old door's field by field; half-day and hour keywords through the shared builder; a PDF attached, an executable refused |
| T5 | Pass — every old key kept and equal, `_vals` never leaks, team = `{name, dates}` only (JSON has no kind, note, state, id or avatar; waiting colleague and other department not listed), clash on my own form, kind cards in the page data |
| T6 | Pass — `ctx` equals the preview's numbers; `_queue_ctx` for 2 vs 10 requests within 2 queries of each other (one batch) |
| T7 | Pass — plain company, two-step kind → "Second approval" (pressed by the person's manager), 51 ids and none refused, non-officer refused, one bad row leaves the others approved, routed company: seat holder approved, non-holder `ok: False` "waiting for someone else" with the request untouched, `bulk_ok` off → "one at a time" |
| T8 | Pass — `pb_mission`, `pb_wf_kit`, `pb_schedule:TestP2Sidebar`, `pb_learn` (incl. `learnrev` guide truth for the drawer's hover help), `pb_updates:TestUpdatesP4`, `pb_ess_workforce` (QF3, P6c ask again), `pb_leave_setup`, `biz_approval_workflow:TestPeople`, `pb_approval_config` inbox/bulk tests: same names failing before and after |
| T9 | Pass — `test_t9_new_words_in_both_languages`, `test_t9_no_tenant_name_and_no_odoo_in_new_files`; `PoFileReader` parses all four files (pb_timeoff vi 510 / id 344 rows, pb_ess_workforce vi 338 / id 45); `msgfmt --check-format` reports the same 2 pre-existing duplicate errors per pb_timeoff file (G12) and none in pb_ess_workforce, before and after; no msgstr says "Odoo" |
| T10 | Pass — `learnrev` guide-truth tests pass with the updated manifest |
| T11 | Pass with limits — below |
| T12 | Pass — below |

### T0 performance (seeded copy: 4,520 active people in Vietnam, 11,854 allocations, about 9,200 requests; warm server, ORM cache cleared before each call)

| Call (Vietnam) | Before (P1 code) | After — first call in a process | After — warm |
|---|---|---|---|
| Balances page of 40 | 2.59 s, 51 queries | 2.86 s, 68 queries | **1.19 s**, 45 queries |
| page of 200 | 2.62 s | 1.20 s | **1.22 s** |
| chips (low / waiting / expiring / above warning / none) | 2.11–2.55 s | 1.10–1.20 s | **1.01–1.14 s** |
| "Least left" sort | 3.73 s | 1.18 s | **1.11 s** |
| `get_scope` / `get_overview` / queue page (with `ctx`) | 0.09 / 0.81 / 0.10 s | — | 0.16 / 0.99 / 0.44 s |

"First call" = the first Balances read after the worker starts (or after a change to leave dated before the last
expiry): stock's per-allocation charging for ~1,400 people with expired days (~1.7 s) runs once and is then
remembered under a fingerprint of those rows; everyday activity (requests for future dates) does not change the
fingerprint. Output proven unchanged: 108 Balances variants (3 countries × 6 chips × 3 sorts × 2 pages), every
`_pb_expired_parts` pair, `get_board` and `get_kpis` dumped with the P1 code and with P2 — identical except the
A12 tie-breaks (two pairs of same-named rows on the old board, the order of equal "out today" cards).
Approving 3 requests at once in the browser on this copy took 3.0 s (stock's own approval, ~1 s each here).

### T11 / T12 browser

Local server on a private port, seeded copy (`tf2_p2_seed`, the 4,520-person Vietnam world), the walk login made
on the copy (G9). The Claude-in-Chrome window cannot change its width (G13) and the chrome-devtools browser was held
by another session (G18), so desktop checks ran in Claude in Chrome (1,556 px) and the 390 px / Vietnamese / file
checks in headless Chrome driven by Playwright. No screenshot was kept.

**HR (T11)** — drawer from the header (mouse and keyboard: Enter opens it, typing + Arrow/Enter picks the person,
Tab reaches the kind cards, arrows move between them, Escape closes), from a person panel ("Apply for" prefilled);
Mon–Sun across a weekend (Sat/Sun named "Weekend, not counted"); 25 working days on a 12-day balance → big red −13,
striped over-bar, the create's own refusal shown, "File leave" disabled; dates on an existing request → clash line,
disabled; team card with names, dates, approved/waiting, "and N more" and the amber "N people from this team are
already off then."; the approver line from the route ("Goes to … for approval."); hour kind (From/To times, To
follows From, "2.5 hours, not counted"); half-day kind single day (Full day / Morning / Afternoon → 0.5) and three
days with "First day: afternoon only" + "Last day: morning only" (→ 2 days counted); a PDF chosen, listed with its
size, filed, attached to the request; filed a request ("Leave filed — pending approval.", waiting count +1, queue
refreshed); queue cards show "N left now · M after this" and the team chip; ticks with a Shift-click range (5),
"Approve 5 selected" on a routed queue the walk login holds no seat on → "5 need you to open them" with each name
and reason; with the route switched off on the copy, 3 ticked → "3 approved", waiting 1,389 → 1,386. At 390 px the
drawer is full width, the panel stacks under the form, nothing runs past the edge, the page never scrolls sideways.
Console: no errors from these screens (the only 500s are the copied filestore's missing logo/favicon, G10).
Not checked in the browser: "Ask again" (the seeded copy has no sent-back request; the server path is covered by
`TestWf2p6cSentBack` and T3's `again_of` handling), a kind that requires a document (none on the copy; the hint is
the same markup with a class), the mixed bulk result on screen (covered by T7).

**Employee (T12)** — `/my/work/leave` as a portal login linked to a Vietnam employee (privacy notice accepted on
the copy): the kinds as cards with days left and "· N waiting", the kind with days left picked first, the live
panel (9 days left after this request, the steps incl. "Still waiting for approval" / "Left if that is approved
too"), "3 days counted", the team list with names and dates only (the list's HTML holds a name and a date, nothing
else); sent for approval ("Leave request sent for approval.") and withdrawn ("Request withdrawn…"); 390 px: no
sideways scroll; Vietnamese page: every template word in Vietnamese (server sentences follow the account's
language, G20). Contrast of the new text colours: amber on amber 4.5, amber text 5.0, red text 6.3, red chip 5.3,
grey chip 6.7, green chip 5.6, muted 4.8, button 5.1.

## Release notes (for the combined release at the end of the programme)

- Modules: `pb_timeoff` 19.0.1.17.0 → **19.0.1.18.0**, `pb_ess_workforce` 19.0.1.5.0 → **19.0.1.6.0**.
  No new field, no data change, no migration. New asset `timeoff_apply.scss`; new `.po` entries: purge
  `/web/assets/%` and restart (code translations need the restart, F48).
- The employee form's page changes (template): `-u pb_ess_workforce` on every database that has it.

## Open questions for the architect

1. Approving 50 at once runs stock's approval 50 times (~1 s each on the 4,500 copy). Fine, or should the button
   cap lower / show progress?
2. Website JSON calls answer in the user's own language, not the `/vi/` address: an employee whose account is in
   English but who browses `/vi/my/work/leave` sees the panel's server sentences ("3 days counted", dates) in
   English. Same as the older preview lines. Pass the page language through, or leave it?
3. "Days given" in the steps is the ledger's `given` (every valid grant, net of what ran out) — the mock-up said
   "Given this year". Keep the honest label, or split by year in P4's leave record work?
4. The single-approve `act` shows the access message ("…top-secret records…") when an officer presses Approve on
   a routed request they hold no seat on. `act_many` translates it; should `act` too (one line, outside P2's scope)?
