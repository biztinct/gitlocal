# TIMEOFF2 P1 — report (tabs, shared line, one ledger method, Balances by country, person panel, download)

Built from `TIMEOFF2_P1_HANDOVER.md` against `TIMEOFF2_LEDGER.md` (R1–R15, O1–O4, A1–A9) and `TIMEOFF2_FACTS.md`.
Worktree `timeoff2`, local only (R11, R12): nothing pushed, nothing released, no server touched.
Hero moment, as built: on Balances, picking a country collapses the grid to that country's kinds of leave; every
cell is a bold number over a thin bar (taken solid, booked faded, waiting striped amber, rest grey).

## What was built (files)

| Part | Files |
|---|---|
| A tabs + shared line | `pb_timeoff/static/src/js/pb_timeoff.js` (tab state, scope, localStorage memory, `tab_overview` / `tab_balances` on the existing `pbCmd` nonce channel, `setPlaceSub`), `pb_timeoff/static/src/xml/pb_timeoff.xml` (tab strip, `data-coach="wf-leave-balances"` on the Balances tab, balance board moved out), `PbtoScopeLine` in `pb_timeoff/static/src/js/timeoff_tabs.js` + `pb_timeoff/static/src/xml/timeoff_tabs.xml` |
| A server | `pb_timeoff/models/pb_timeoff.py`: `get_kpis(scope=None)`, `get_queue_page(..., scope=None)`, `_kpis(extra)`, `_heatmap(..., extra)`, `_pbf_base_domain` reads `pbf_ctx.scope`; new `get_scope`, `get_overview` in `pb_timeoff/models/timeoff_tabs.py` |
| B country + ledger | `timeoff_tabs.py`: `hr.employee.pb_leave_country_id` (stored, indexed, computed; dynamic `@api.depends`), `_pb_leave_country_source`, `pb.timeoff._pb_ledger_numbers`, `_pb_expiring` |
| C Balances | `timeoff_tabs.py` `get_balances_tab` / `_balances_tab` / `_country_kinds`; `PbtoBalances` (JS/XML), `pb_timeoff/static/src/scss/timeoff_tabs.scss` |
| D person panel | `timeoff_tabs.py` `get_person_panel` (+ `_person_card`, `_person_requests`, `_person_record`, `_alloc_rows`, `_person_projection`); `PbtoPersonPanel` (JS/XML) |
| E download | `timeoff_tabs.py` `download_balances` (reuses `pb_filter_kit` `_xlsx_bytes` + its formula guard; client `saveFile`) |
| F words, Learn, version | `pb_timeoff/i18n/vi_VN.po`, `id_ID.po` (124 new vi entries and 135 new id entries — vi already had 11 of the words — incl. the field label; 5 existing entries given the JS/Python flag they now need); `pb_learn/static/src/anchors.json` (`wf-leave-balances`, reserved); `pb_learn` → `19.0.20.13.38`; `pb_timeoff` → `19.0.1.17.0`; 3 new assets listed in the manifest; 9 Lucide icons added to `pbto_icons.js` |
| Tests | `pb_timeoff/tests/test_timeoff2_p1.py` (21 tests, tag `timeoff2`) |

## Deviations from the handover (with reasons)

1. **`get_overview(month, scope)` added** and used by the Overview instead of `get_board` (whose payload still carries
   the balance grid the Overview no longer shows). `get_board` is untouched and byte-equal (T1). The heatmap is
   narrowed by the shared line too, so every number on Overview answers the same question.
2. **The queue panel's own counts follow the line** through the filter kit's existing `ctx` channel
   (`pbf_ctx.scope` → `_pbf_base_domain`); on a change the page calls the kit's own `reconfigure`, so the view-tab
   counts and the "N of M requests" total narrow too (a first build only refreshed counts and the total stayed
   company-wide — caught in the browser check).
3. **Kinds that apply to every country** (no country set) appear as a Balances column only when somebody of the
   chosen country holds or used days of them; a country's own kinds always appear. Otherwise stock kinds nobody uses
   (e.g. "Paid Time Off") would put empty columns on every country. `get_scope.kinds` counts the same way so the
   chooser card and the grid agree.
4. **`_pb_balance_numbers` internals**: the two legacy `read_group` calls became `_read_group` (same SQL sums, no
   display-name fetch: 0.29 s → 0.014 s for 619 people). Signature and output unchanged; re-verified by T1.
5. **Expiry**: for plain allocations the next expiry is the nearest end date and what is left on it (exactly stock's
   answer, without stock's per-allocation accrual simulation, which cost ~120 queries); allocations under an accrual
   plan still go through stock's `_get_closest_expiring_leaves_date_and_count`. The "Has days that expire" pre-filter
   looks at end dates and stored carried-over expiry dates within 90 days; an accrual plan that loses days at its
   carry-over date without a stored date is shown in the person panel but not counted in that chip.
6. **Policy carry-over** (ruling A3) is applied in "Balance on a date" (the annual posting ending 31 Dec runs out,
   then `min(_carry_limit, rest)` comes back as "Carried over into <year> (at most N days)"); it is not part of the
   Balances "expire" chip in this phase.
7. `_emp_country` left unchanged; T3 asserts the stored field equals it in all three branches and after each change.
8. Department filter includes child departments. Only the country is remembered between visits (per viewer,
   localStorage); department and search start empty each visit.
9. "Least / Most <kind> left" put people who hold none of that kind last (they have nothing to count).
10. "Nothing taken this year" = no approved leave of the shown kinds starting between 1 January and today.
11. People with no country at all would get a "No country set" chip (code `NONE`, kinds that apply everywhere).
12. Ring in the person cards drawn as an SVG circle (no gradient); the "waiting" stripe is the mock-up's pattern.
13. Hour kinds: numbers underneath stay in days (the authority); cells, cards, record and totals show hours =
    days × the person's working hours a day, with "h".
14. Learn: only the anchor. The practice replica (`screens.js` `wftime()`) never drew the balance panel and the
    hover-help manifest covers the unchanged Apply drawer, so neither changed.

## Tests (local, `~/odoo19`, fresh copies of `sf_t2_base`, F10 command + `pb_wf_kit`, `pb_updates_p4`, `pb_schedule:TestP2Sidebar`)

| Run | Code | Result |
|---|---|---|
| before | base commit `40b9e6d91` (exported archive) | 896 tests: 27 failed, 13 errors |
| after (first) | P1 before the last fixes | 917 tests: 28 failed, 13 errors — the one new name was `TestHolidaysSeams.test_bracketed_plurals_are_nowhere_on_a_screen` (a JS parameter named `s` read as "(s)", G11) — fixed |
| final | P1 as committed | 917 tests: 27 failed, 13 errors — exactly the baseline names; the 21 new tests all pass |

Failing names identical before and final (40: the 11 named in FACTS F11, the December holiday test, and other modules' Learn / PayAI / portal / clock tests): `TestComposer.test_03b_the_source_order_in_ask_is_retrieval_then_column_then_compose`, `TestHolidaysFacade.test_a_run_of_days_counts_as_a_run_of_days`, `TestLeaveRules.test_a_kind_that_says_do_not_tell_us_does_not`, `TestLeaveRules.test_a_leave_that_has_not_started_is_still_the_persons_own`, `TestLeaveRules.test_sick_leave_can_be_and_says_so_on_the_record`, `TestLeaveRules.test_the_board_shows_the_backdated_chip`, `TestLeaveRules.test_the_hr_lead_is_told_once_and_the_to_do_does_not_mail_twice`, `TestLeaveRules.test_turning_the_switch_off_puts_the_stock_behaviour_back`, `TestPlainwordsP1.test_12_the_21_sample_fields`, `TestT3bClockPages.test_clock_out_immediately_from_both_pages`, `TestTimeoff.test_03_approve_and_refuse`, `TestTimeoff.test_05_balance_math`, `TestWdgapQf3.test_09_cancel_an_approved_leave`, `TestAnchorRegistry.test_01_product_anchors_exist_in_templates`, `TestAnchorRegistry.test_05_no_stray_anchors`, `TestAnchorRegistry.test_08_every_product_anchor_is_referenced_or_reserved`, `TestAssets.test_01_no_space_after_a_closing_interpolation`, `TestBundle.test_10_vietnamese_never_says_web_browser`, `TestCoach.test_04_every_suggested_question_resolves`, `TestCoach.test_09_every_factual_intent_cites_a_source`, `TestCoach.test_14_every_screen_can_actually_be_detected`, `TestFeatureGate.test_01_every_payai_moment_in_a_lesson_is_gated`, `TestFeatureGate.test_02_the_two_p4_moments_carry_the_right_switch`, `TestFeatureGate.test_02b_the_welcome_help_step_is_split_by_the_switch`, `TestFeatureGate.test_05_gate_keeps_both_when_on_and_never_writes_the_tree`, `TestHolidaysFacade.test_a_company_with_a_calendar_can_be_given_a_day`, `TestLearnrevLessonDoor.test_01_every_content_screen_has_its_own_station_or_is_listed`, `TestLearnrevLessonDoor.test_02_the_client_rule_lands_where_the_list_says`, `TestLearnrevP2.test_a_explain_from_the_guide`, `TestLearnrevP4.test_d5_the_lesson_panel_runs_in_node`, `TestLearnrevP5b.test_n_lesson_panel_node_suite`, `TestP3aEmbeddability.test_every_lens_component_declares_the_embedded_prop`, `TestP3aEmbeddability.test_every_lens_template_branches_on_embedded`, `TestPortalHttp.test_p4_the_page`, `TestStarters.test_r2_nothing_on_install`, `TestT3bClockPages.test_t3b_3b_switch_off_page_and_home`, `TestT3bClockPages.test_t3b_4_clock_flow_for_an_employee_login`, `TestT3bClockPages.test_t3b_4b_clock_flow_for_a_full_account`, `TestWdgapQf3Http.test_qf3_http_page_apply_preview_withdraw`, `TestWf2p6cAskAgainHttp.test_http_page_ask_again`.

### T1–T13

| # | Result |
|---|---|
| T1 | **Pass.** Seeded copy (1,227 people, 2,863 allocations, 2,207 requests), dumps with the base code and with P1: `_pb_balance_numbers` over every person × kind (2,400 pairs) and `_pb_expired_parts` byte-equal; `_balances(0..2)` and `get_board` equal except the ORDER of rows with identical names and WHICH 16 of 32 tied "out today" cards are shown — both are ties the old queries never break (no `id` in the order), they differ between two runs of the old code too. |
| T2 | Pass — `test_t2_ledger_splits_the_old_numbers`, `test_t2_ledger_matches_the_old_board_pages`, `test_t2_expiry_is_read_from_stock` (plain, expired-with-part-used, future-dated, past, future, waiting, second approval, refused ignored, hour kind, kind without allocation) |
| T3 | Pass — `test_t3_country_of_work_three_branches_and_recompute` (payroll country, company country, policy; recompute on each) |
| T4 | Pass — `test_t4_scope_lists_countries_with_people_in_these_companies` |
| T5 | Pass — `test_t5_types_follow_the_country`, `test_t5_all_country_returns_no_grid`, `test_t5_chips_return_exactly_the_fixture_people`, `test_t5_totals_sort_and_paging`, `test_t5_scope_department_and_search`, `test_t5_hour_kinds_are_shown_in_hours` |
| T6 | Pass — `test_t6_kpis_and_queue_without_scope_are_unchanged`, `test_t6_a_scope_narrows` |
| T7 | Pass — `test_t7_the_record_ends_at_left`, `test_t7_projection`, `test_t7_another_company_is_refused` |
| T8 | Pass — `test_t8_outsiders_are_refused_everywhere`, `test_t8_payroll_manager_reads` |
| T9 | Pass — `test_t9_download` (openpyxl opens it, headers, "=SUM(1,1)" stored as text, no "Odoo" in cells or properties) |
| T10 | Pass — `pb_mission` TestMissionStaticGates, `pb_wf_kit` TestP3aEmbeddability, `pb_schedule` TestP2Sidebar, `pb_learn` TestAnchorRegistry, `pb_updates` p4, `pb_leave_setup`: same names failing before and after with the same messages (pb_team embedding, other modules' anchors) — nothing about TIME OFF |
| T11 | Pass — `test_t11_new_words_in_both_languages`, `test_t11_no_tenant_name_and_no_odoo_in_new_files`; `PoFileReader` parses both files (rows: vi 279 → 403, id 97 → 232); `msgfmt --check-format` reports the same 2 pre-existing duplicate-message errors per file before and after (G12), nothing new |
| T12 | Pass — numbers below |
| T13 | Pass with one limit — see below |

### T12 performance (seeded local copy, warm server, ORM cache cleared before each call)

| Call | People | Time | Queries |
|---|---|---|---|
| `get_balances_tab` Vietnam, 10 / 40 / 200 rows | 619 | 0.69 / 0.59 / 0.63 s | 38 / 38 / 38 |
| `get_balances_tab` Indonesia, 10 / 40 / 200 rows | 307 | 0.40 / 0.40 / 0.45 s | 37 / 37 / 37 |
| `get_balances_tab` Singapore, 10 / 40 / 200 rows | 301 | 0.39 / 0.40 / 0.39 s | 37 |
| each chip (Vietnam) / "Least left" sort | 619 | 0.46–0.62 s / 0.66 s | 35–38 |
| `get_scope` / `get_overview` (Vietnam) / `get_person_panel` | — | 0.12 / 0.22 / 0.15 s | — |
| `download_balances` Vietnam | 619 rows | 0.85 s | — |

Query count does not depend on the rows on the page. Time grows with the number of people in the chosen country
(totals and chip counts are over the whole set, F51); before the two speed-ups above the Vietnam page took 1.1–1.2 s
and 150 queries. Upgrade of the seeded copy (stored field computed for 1,227 people): 96 s for the whole `-u`.

### T13 browser (Chrome, local server on a private port, seeded copy, a local test user made on the copy)

Checked in the Workforce shell (embedded) at 1400 px and at 522 px (the smallest window Chrome allowed; the app
refuses to be framed, so a 400 px frame was not possible): both tabs; Vietnam / Indonesia / All on Overview (quiet
numbers 32→16→8 out today, 306→170→63 waiting, panel counts and "N of M requests" follow); Balances chooser on
"All"; Vietnam grid (3 kinds, "not counted" column); every chip (619 / 0 → "Nobody matches" with "Clear the
filters" / 158 / 28 / 600 / 204); Days left ↔ Days taken (totals switch); the three sorts; Next / Prev pages; person
panel by mouse and by Enter, closed by Escape, by the scrim and by the close button, focus back on the row each
time; kind and date change ("Booked · …", "Later changes are not shown…" after New Year, "Left on 20 Jan 2027");
"Apply for" from the panel prefilled with the person and only their country's kinds; filing it refreshed the
panel ("2 waiting") and the request list; Escape is held while the form is open; Download (the save was
intercepted in the page — no file was written to disk; it produced `leave-balances-vn-2026-12-09.xlsx`, toast
"Downloaded: 619 people."); reload kept the Balances tab and the country. At 522 px the page never scrolls
sideways, the grid and the record table scroll inside their own boxes, the panel is full width. Console: no
errors from this screen (one `web_tour` asset error came from an earlier copy whose filestore missed a bundle, G10).
Contrast of every new text colour measured 4.5:1 or better (muted 4.76, amber number 5.02, active tab 4.67,
waiting pill 4.5). No screenshot was saved to disk.

### "Earlier changes (no dated record)"

Needed 0 times: all 2,400 person × kind records of the seeded copy and every fixture end exactly at the card's
"left". The seeded copy has only hand-given and expiring allocations — policy postings, earned days and opening
balances from Updates are built from their own rows (code paths exercised only by reading, not by data here).

## Release notes (for the combined release at the end of the programme)

- Modules: `pb_timeoff` 19.0.1.16.1 → **19.0.1.17.0**; `pb_learn` 19.0.20.13.37 → **19.0.20.13.38** (anchor only).
- **New stored field** `hr.employee.pb_leave_country_id` (indexed). Computed on upgrade for every employee of the
  database (1,227 people: part of a 96 s upgrade locally). One addons directory serves all five databases, so every
  database with `pb_timeoff` installed must be upgraded together (owner ruling O2's "rize only" cannot apply to a
  stored field).
- No data migration, no write to leaves or allocations.
- New assets (`timeoff_tabs.js/.xml/.scss`) and new `.po` entries: purge `/web/assets/%` and restart (code
  translations need the restart, F48).

## Open questions for the architect

1. **Size.** Balances time grows with the people of one country: ~0.6 s for 619. A 4,500-person country would be
   roughly 3–4 s (estimate, not measured), mostly the stock call that works out days that ran out
   (`_pb_expired_parts`) and the per-person loops for chips and totals. Measure on the payobook copy (Q8) before P2;
   a short per-request cache or a narrower expired-parts read are the options.
2. **Country taken from the company (L6).** On the local copy 19 people with no payroll country appear under
   Vietnam because the company is Vietnamese (e.g. people in an "Indonesia Operation" department). The panel says
   "Country taken from the company." Should they rather be listed under "No country set"?
3. `get_board`'s "out today" list and the old balance board have no tie-breaker, so equal rows come back in any
   order (seen in T1). Leave as is (R7) or add `id` to the order?
4. The carry-over warning chip counted 600 of 619 on the seeded copy because the warning sits at 5 days; with a
   realistic warning level it is useful. Fine as built?
5. Indonesian (`id_ID.po`) still lacks translations for many OLD strings of this page (only new and touched
   strings were added, per R5). Worth a sweep in P4?
