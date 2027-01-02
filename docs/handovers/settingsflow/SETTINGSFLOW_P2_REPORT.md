# SETTINGSFLOW P2 — report (guided Settings pages, "Later on" mode)

Built from `SETTINGSFLOW_P2_HANDOVER.md` in worktree `gitlocal-worktrees/settingsflow` (branch `settingsflow`).
Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF14–SF22).

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `fb7b1cc5f` | handover, ledger SF-R7…R10, SF12–13 (the architect's commit, rebased) |
| `53ed7afdb` | SETTINGSFLOW P2: guided Settings pages ("Later on" mode) — shell props, settings studio, facts server, menus, ⌘K, lessons |
| `d2db70cf3` | Vietnamese for the native-section step titles |
| `74b9e544e` | finish retiring L33 (PayAI lesson list, the structures screen's own name, Library node count) |
| `657d94b0d` | mark the two structures anchors only L33 used as `reserved` — **released** |
| this commit | this report, ledger SF14–SF23, programme state |

Rebased twice onto `origin/19.1` while Codex (PLAINWORDS) pushed and released `pb_learn` every 10–30 minutes; each
time `learn_content.json` was taken from upstream and regenerated (never hand-merged), `--check` clean, and `pb_learn`
bumped above upstream (final 19.0.20.13.16). Pushed fast-forward (`cb1af2ec2..657d94b0d`); nothing rewritten.

## 2. Tests (local, `~/odoo19`, fresh copies of `sf_base`)

Same command each side: `-u <suites> --test-enable --test-tags /<suite>,… --stop-after-init`.
Before = `git archive` of the base commit; after = this branch.

**Main suites** (base `a890e8918`'s code = `origin/19.1` at 13:00 UTC for these modules; sf_base copies `sf_p2_before` /
`sf_p2_after`):

| Suite (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 121 | 136 (T2–T6: 9 new tests; the counter moves by 15) — 0 failed |
| pb_guided_studio | 8 | 9 (T1) — 0 failed |
| pb_new_hire | 223 — 1 failed | 223 — same 1 |
| pb_leave_setup | 100 — 2 failed | 100 — same 2 |
| pb_workforce_setup | 122 | 122 |
| pb_workforce_workspace | 24 | 24 |
| pb_hiring | 803 — 13 failed / errors | 803 — same 13 |
| pb_me_portal_comm | 22 — 3 failed | 22 — same 3 |
| pb_pay_delivery | 145 — 4 failed | 145 — same 4 |
| pb_hub | 44 — 3 failed | 44 — same 3 |
| pb_learn | 532 — 10 failed / errors | see below |
| **total** | 1668 run — 31 failed, 6 errors | 1678 run — same names except pb_learn (below) |

The first after-run of `pb_learn` showed five NEW failures, all from retiring L33 (bilingual parity: the structures
screen lost its name; the Library node test counted 50 stations; PayAI's lesson whitelist still named L33, twice).
Fixed in `74b9e544e` / `657d94b0d`, then `pb_learn` + `pb_payroll_ai_insights` were run again before/after on the
final upstream base (`be4cb0928` vs this branch, `sf_p2_lbefore` / `sf_p2_lafter`):

| Suite | Before | After |
|---|---|---|
| pb_learn | 532 | 532 |
| pb_payroll_ai_insights | 173 | 173 |
| **both** | 11 failed, 4 errors | 11 failed, 4 errors — **same names**; assertion texts identical except `test_08_every_product_anchor_is_referenced_or_reserved`, whose list is now back to the baseline's four `pe-*` anchors after `sr-new`/`sr-kpis` were marked reserved |

After the last rebase the L33-related classes (TestBundle, TestLearnrevLessonDoor, TestRefreshPaths,
TestRetirementSeams, TestLearnrevP3/P5, TestAnchorRegistry, TestActionEnvelope) were run once more on the released
commit: only the two baseline anchor failures. All seven Library node suites: 0 failed.

**Baseline failures (same names both sides — none is new):**
- `pb_hiring`: TestA3SourceGates.test_t1_two_offer_letters_ship_and_both_have_a_body, TestClientReview.test_hiring_only_cannot_read_access_directory, TestRecruitInterviewsP5.test_07b_without_google_nothing_changes, TestRecruitJoining.test_11_the_numbers_filters_funnel_ageing_leadership_and_exports, TestRecruitPrivacy.test_02_the_manager_sees_the_card_and_a_sentence_until_shared, TestRecruitPrivacy.test_02b_unsharing_regenerates_the_file_tokens, TestRecruitPrivacy.test_08_the_resume_bank, TestRecruitPrivacyFiles.test_02_tokenised_cv_link, TestRegistersP9.test_06_the_overview_tiles_equal_the_register_counts, TestRegistersP9.test_08_the_hub_names_the_two_registers_between_overview_and_interviews, TestTheCover.test_t7_who_is_asked_to_agree_it_is_said_out_loud, TestTheOffer.test_t4_a_country_template_beats_the_generic_one, TestTheOffer.test_t4_the_letter_leaves_no_placeholder_behind
- `pb_hub`: TestHubKitStaticGates.test_the_kit_stacks_nothing_above_twenty, TestPaletteRowsFollowTheirTabs.test_every_tab_has_a_row_or_says_why_not, TestPaletteRowsFollowTheirTabs.test_every_tab_row_carries_its_tabs_gate
- `pb_learn`: TestAnchorRegistry.test_05_no_stray_anchors, TestAnchorRegistry.test_08_every_product_anchor_is_referenced_or_reserved, TestCoach.test_14_every_screen_can_actually_be_detected, TestComposer.test_03b_the_source_order_in_ask_is_retrieval_then_column_then_compose, TestFeatureGate.test_02_the_two_p4_moments_carry_the_right_switch, TestFeatureGate.test_05_gate_keeps_both_when_on_and_never_writes_the_tree, TestGuideTruth.test_02_files_say_what_the_code_says, TestGuideTruth.test_02b_practice_copies_say_what_the_screens_say, TestLearnrevP4.test_c1_practice_copies_say_what_the_screens_say, TestPlainwordsP1.test_12_the_21_sample_fields
- `pb_leave_setup`: TestPortalHttp.test_p4_the_page, TestStarters.test_r2_nothing_on_install
- `pb_me_portal_comm`: TestT3bNoticesPages.test_social_post_rendering_and_permission, TestT3bNoticesPages.test_t3b_7_board_notice_and_home, TestT3bPoGate.test_t3b_11_every_page_word_has_a_vietnamese_line
- `pb_new_hire`: TestNewHireStatic.test_s6_every_screen_sentence_is_in_the_template
- `pb_pay_delivery`: TestS2cBl4OtherName.test_bl4_3_goldens_under_both_settings, TestS2cGeneralListGolden.test_s2c_2_general_list_is_byte_identical, TestS2cLayouts.test_s2c_bl1_general_list_unchanged, TestS2cLayouts.test_s2c_golden_general_list_with_layout_file_made
- `pb_payroll_ai_insights`: TestEgressSeams.test_04e_the_consent_copy_names_what_actually_leaves, TestOneSession.test_01_first_call_creates_one_and_the_next_reuses_it (error), TestOneChatConversation.test_1_17_can_answer (error); `pb_learn` on the newer base also TestFeatureGate.test_01 / test_02b.

New tests:
- **T1** `pb_guided_studio/tests/test_static.py::test_28_index_mode_is_additive` — the six props and two slots are
  declared; with none given the template still draws the top bar, the meter, the numbered dots, the whole list and
  the built-in eyebrow; index rules hang off modifiers only; no bare `min(` in the stylesheet (SF14).
- **T2** `TestStepFacts.test_t2_…` — unknown ref absent; a provider whose model is not installed absent; every ref
  answered as JSON with string values (or `False` = "Not set"); only Outgoing email may warn.
- **T3** `test_t3_outgoing_email_follows_the_readers_rights` (basic internal user: no email facts; admin with one
  failed `mail.mail` today: one amber row "1 failed this week") and `test_t3b_no_sudo_in_the_facts`.
- **T4** `TestStepWords` — every registered (not retired) category, every card of every menu-owned category, every
  shortcut and both lens cards has words; no dead words; no "Odoo"; every question ends with "?"; every lead ≤ 12
  words; menu sections in the owner order.
- **T5** `TestSettingsStudioStatic` — literal `_t`, every icon exists, no emoji, every new string in the new
  `pb_settings.pot`; Open still goes through the old door (`openCard` / `open`), padlock kept, Learn's place contract.
- **T6** `test_t6_hubs_answer_only_for_menus_the_reader_can_open` — real hub true; unknown / non-action false; a
  menu whose left-menu entry is administrators-only: false for a basic user, true for the administrator.
- **T7** P1's `TestSettingsHomes` T0–T6 unchanged and passing.

One existing test was amended (deviation 3): `TestSettingsGroupsNavP2.test_the_rail_is_the_rail_standard` asserted
the old template (`t-foreach="groups"`, `t-foreach="currentGroup.cats"`); it now asserts the studio and that steps
follow the seven groups in their fixed order. Its stylesheet half is unchanged. Two `pb_learn` tests list the retired
station keys and now include `structures` (as the LEARN REFRESH step 5 precedent did for `contracts`).

## 3. The ref → words table used

Titles are today's category / card labels (SF-R7). Builder-written lines (not in §4.2) are the five `attendance_calculation/*` rows and the category-level `hiring`, `announcements`, `attendance_calculation`, `learning` rows. Fallback cards seen on a database: **none** (T4 makes a missing line a build failure; locally every step had words).

| Ref | Question | Lead | Where it shows | Facts provider |
|---|---|---|---|---|
| `glance` | What needs you, and where is everything? | Workspace settings here; each area keeps its own. | — | — |
| `org` | Which companies are on this platform? | For platform administrators only. | Sign-in page, Every company | _fact_org |
| `company` | What is your company called? | Heads every payslip, letter and the sign-in page. | Payslips, Letters, Sign-in page | _fact_company |
| `payai_providers` | Which AI service does PayAI use? | The account PayAI thinks with. | PayAI, Field help | _fact_payai_providers |
| `group` | How do your companies add up? | Only needed when you run more than one company. | Insights, Group totals | _fact_group |
| `nav` | What does the left menu show? | Who sees each entry, and in what order. | Left menu | _fact_nav |
| `vendors` | Which agencies and suppliers do you use? | And who here looks after each one. | Hiring, Learning | _fact_vendors |
| `access` | Who can do what? | Roles, people, and cover while someone is away. | Every menu | _fact_access |
| `formula` | How is pay worked out? | Your pay schemes and the formula behind each. | Pay runs, Payslips, Add employee | _fact_formula |
| `attendance_approvals` | Which hours does pay read? | Hours, worked days and overtime for each pay run. | Pay runs, Timesheets | _fact_attendance_approvals |
| `pay_run_review` | When should a payslip be checked? | Marked "Need review" when take-home pay moves this much. | Pay run review, Payslips | _fact_pay_run_review |
| `approvals` | Who signs off what? | One route per process. | Pay run board, Leave, Updates | _fact_approvals |
| `workflow_studio` | Which of your own processes run here? | Steps, forms and tasks you build yourself. | My tasks | _fact_workflow_studio |
| `integrations` | Which other systems send data here? | All optional. Mapping says where each value lands. | Import, Pay runs | _fact_integrations |
| `zoho_sso` | Can people sign in with Zoho? | Adds a "Sign in with Zoho" button. | Sign-in page | _fact_zoho_sso |
| `email` | Which address sends your emails? | Works already. Use your own server if you prefer. | Welcome links, Payslip emails, Password resets | _fact_email |
| `guided_setup` | Build a new pay scheme, step by step? | Six steps with one person's pay shown throughout. | Formula Studio | _fact_guided_setup |
| `about` | What is new, and what is your plan? | Release notes, your plan and what you use. | Billing | _fact_about |
| `branding` | How does the product look? | Name and colour on every screen. | Every screen, Sign-in page | _fact_branding |
| `form_builder` | Which extra fields does your company keep? | Your own fields, and the staff profile page. | Employee record, My Payobook | _fact_form_builder |
| `payai_can_act` | What may PayAI do for people? | People ask in words. PayAI can act for them. | Ask PayAI, Field help | _fact_payai_can_act |
| `demo_data` | Show example people? | Demo people to try things on. Remove any time. | Every menu | _fact_demo_data |
| `native_apps` | Need a setting not shown above? | The original screens, for platform administrators. | — | — |
| `hiring` | How do you hire? | Stages, forms, countries and what a panel scores. | Roles, Offers | — |
| `announcements` | Which announcements are written once? | Templates, and who looks after them. | Announcements | — |
| `attendance_calculation` | How are worked hours counted? | Policies, rosters, patterns and working calendars. | Attendance, Pay runs | — |
| `learning` | How does learning run? | Country packs, day one, reminders and reports. | Courses, My learning | — |
| `announcements/comm_templates` | Which announcements are written once? | Town hall, holiday notice and others, ready to copy. | Announcements | _fact_comm_templates |
| `announcements/comm_responsibles` | Who writes announcements? | The HR lead of each company, unless you name someone. | Announcements | _fact_comm_responsibles |
| `ask_hr/ask_hr` | Who answers staff questions? | New questions from staff go here first. | My Payobook › Ask HR, Ask HR queue | _fact_ask_hr |
| `connections` | Is your own calendar connected? | See your meetings beside leave and shifts. | Calendar | — |
| `calendars/calendars` | Which calendar services can people connect? | Set up once for everyone. | Calendar | — |
| `bank_layouts/bank_layouts` | Which bank pays your people? | The payment file your bank takes. | Pay run › Pay, Bank files | _fact_bank_layouts |
| `statutory/statutory` | Which insurance and tax tables apply? | Ready-made for each country. Check the rates. | Payslips, Statutory reports | _fact_statutory |
| `pb_org_structure.action_pb_org_jobs` | Which jobs and levels exist? | Every person and every role points at one. | Add employee, Hiring roles, Org chart | _fact_jobs |
| `pb_pay_scales.action_pb_pay_scales` | Do you pay by grade and step? | Only if your company uses grades. | Contracts | _fact_pay_scales |
| `pb_pay.action_pb_pay_band` | What is the salary range for each level? | Shows when an offer is outside the range. | Offers, Contracts | _fact_pay_bands |
| `documents/doc_studio` | Which letters and certificates do you send? | Wording, languages and page design. | Offers, Contracts, Exits | _fact_documents |
| `pb_lifecycle.action_journey_template` | What does each journey start with? | The list for joiners, movers and leavers. | Joiners, Exits | _fact_journey_checklists |
| `journeys/journeys` | Which joining and leaving steps are running? | Each person's steps, with a date and a name. | People, Joiners, Exits | _fact_journeys |
| `hiring/hiring_setup` | How do you hire? | Stages, emails and switches for every role. | Roles, Applicants board | _fact_hiring_setup |
| `hiring/hiring_forms` | What do candidates answer? | Per role, in each language. | Job boards, Apply page | _fact_hiring_forms |
| `hiring/hiring_rules` | Who looks after hiring in each country? | One owner per country. | Roles, Offers | _fact_hiring_rules |
| `hiring/hiring_criteria` | What do interviewers score? | Each line scored one to five. | Interviews | _fact_hiring_criteria |
| `hiring/hiring_bgv_lines` | What does a background check cover? | Answered before an offer is drafted. | Offers | _fact_hiring_bgv_lines |
| `hiring/hiring_doc_lines` | Which papers does a joiner send? | Shown on the candidate's own page. | Joining page | _fact_hiring_doc_lines |
| `workforce_workspace/setup` | How do shifts and working weeks run? | Seven guided steps, in order. | Schedules, Pay runs | _fact_workforce_setup |
| `leave_kinds/leave_kinds` | Which kinds of leave do people take? | Ready-made kinds for each country. | Leave requests, Payslips | _fact_leave_kinds |
| `attendance_connectors/attendance_connectors` | Are office time clocks connected? | An office computer uploads the clock-ins. | Attendance | _fact_attendance_connectors |
| `employee_self_service/employee_self_service` | What can staff do from their own page? | Clock in, and record project time. | My Payobook, Attendance | _fact_employee_self_service |
| `pb_hr_workforce.action_pb_ot_ceiling` | How much overtime is allowed? | The law sets a cap. You can set a lower one. | Schedules, Pay runs | _fact_ot_ceilings |
| `attendance_calculation/policies` | How are worked hours counted? | Shift edges, unpaid breaks and lateness. | Attendance, Pay runs | _fact_attendance_policies |
| `attendance_calculation/employees` | Which rules does each person follow? | Worker or manager, and their policy. | Attendance | — |
| `attendance_calculation/rosters` | Are the shifts and hours right? | Check suggested shifts, then publish them. | Schedules, Pay runs | — |
| `attendance_calculation/patterns` | Which shift patterns repeat? | Working days, rest days and repeating rosters. | Schedules | — |
| `attendance_calculation/calendars` | What is a normal working week? | Standard days and paid holidays for pay. | Payslips, Leave | — |
| `pb_business_trip.action_pb_trip_policy` | What does a day of travel pay? | Daily allowances and how they are paid. | Business trips | _fact_trip_policies |
| `pb_business_trip.action_pb_trip_expense_category` | Which trip costs can be claimed? | Hotel, transport, meals and others. | Business trips | _fact_trip_categories |
| `pb_expense_allowance.action_pb_expense_allowance` | How much can each person claim a year? | Limits by kind of expense. | Expenses | _fact_claim_limits |
| `pb_expense_payroll.action_pb_expense_pay_setup` | How are approved claims paid back? | With pay, or paid separately. | Pay runs, Expenses | _fact_claims_paid |
| `report_builder` | Which reports do you keep? | Build a report once, reuse it. | Insights | _fact_report_definitions |
| `pb_young_worker.action_pb_young_worker_rule` | What limits apply to young workers? | Hours and work rules by age. | Schedules | _fact_young_worker |
| `pb_goals.action_pb_goal_cycle` | When does a goal year run? | Most companies use the calendar year. | Goals, Reviews | _fact_goal_years |
| `pb_goals.action_pb_goal_template` | Which goals does a new sheet start with? | Starting goals for each goal sheet. | Goals | _fact_goal_templates |
| `reviews/review_forms` | What does the year-end review ask? | Goals, a few skills and how the result is worked out. | Reviews | _fact_review_forms |
| `voice/voice_library` | Which survey questions are ready to use? | Switch off, reword or add your own. | Surveys | _fact_voice_library |
| `learning/country_packs` | Which country courses are required? | Required courses for each country. | Courses | — |
| `learning/day_one` | What does a joiner learn first? | Courses a new person gets on day one. | Joiners, My learning | — |
| `learning/reminders` | Who is reminded, and when? | For courses and certificates. | My learning | — |
| `learning/feedback` | How do you ask how a course went? | And ask the manager whether it worked. | Courses | — |
| `learning/report_pack` | Who gets the training numbers by email? | Weekly or monthly, to whoever you choose. | Insights | — |

Main-Settings categories that borrow a card's words (shown on the main page only when their menu is not installed): `statutory` → `statutory/statutory`, `documents` → `documents/doc_studio`, `journeys` → `journeys/journeys`, `workforce_workspace` → `workforce_workspace/setup`, `leave_kinds` → `leave_kinds/leave_kinds`, `attendance_connectors` → `attendance_connectors/attendance_connectors`, `employee_self_service` → `employee_self_service/employee_self_service`, `ask_hr` → `ask_hr/ask_hr`, `bank_layouts` → `bank_layouts/bank_layouts`, `calendars` → `calendars/calendars`, `reviews` → `reviews/review_forms`, `voice` → `voice/voice_library`.


## 4. Facts per step

Read by `pb.settings.step_facts` (`pb_settings/models/step_facts.py`), one call per page, under the reader's own
rights (no `sudo`; T3b checks the file). A fact the reader may not read is left out, and the step still shows its
question, lead and Open.

| Step (ref) | Shipped facts | Source |
|---|---|---|
| Companies & Tenants (`org`) | Companies; Tenants (where `pb_tenants` is installed) | `res.company`, `pb.tenant` counts |
| Your company (`company`) | Company, Country, Currency | the reader's company |
| AI providers | In use (the active insights provider, else "Not set") | `payroll.ai.config` |
| Group | Companies; Groups; Rates last updated | counts; latest `res.currency.rate` date (the Exchange rates screen's own model) |
| Navigation | Entries; Sections | `pb.sidebar.item` / `.section` |
| Vendors | Vendors | `pb.vendor` |
| Access & delegation | People with a login (internal, active); Covers active now | `res.users` share=False; `pb.access.delegation` state active |
| Formula Engine | Pay schemes in use | `hr.formula.config` state active (Formula role needed: dropped for others) |
| Attendance approvals | Pay reads approved weeks only On/Off; Pay run waits for every week On/Off | company fields |
| Pay run review | Take-home pay moves more than "30%" (or Off) | system parameter (administrators) |
| Approvals | Processes with a route | `biz.approval.binding` live for the company (deviation 5) |
| Workflow Studio | Live workflows | `pb.workflow` enabled |
| Integrations | Connections; Last fetch (when any connector has one) | `hr.integration.connector` |
| Zoho single sign-on | Sign in with Zoho On/Off | system parameter |
| Outgoing email | Sends with (own server's sender, else "Payobook's mail"); **amber** "N failed this week" | company server field (platform administrators); `mail.mail` state exception, last 7 days |
| Guided setup | Unfinished drafts | `pb.formula.blueprint` draft/editing |
| About Payobook | Plan | system parameter `pb_tenancy.plan_name` |
| Branding | Product name | system parameter `biz_debrand.brand_name` |
| Form builder | Your fields | custom fields (`ir.model.fields` state manual) |
| PayAI can act | PayAI may: Look · Prepare · Decide (or "Nothing yet") | company switches |
| Demo data | Demo people | `pb.demo.record` employees not gone |
| Home: Templates / Who looks after them / Ask HR | Templates; Companies with a named person; Open questions | `pb.hr.comm.template`; `pb.hr.comm.default` with a person; `pb.ask.hr.ticket` new / with HR |
| Payroll: Bank layouts / Insurance & Tax | Layouts; Insurance policies, Tax tables (published) | counts |
| People: Job structure / Pay scales / Pay bands / Documents / Journey checklists / Journeys | Jobs; Scales; Bands; Letters; Checklists; Running now | `hr.job`; `pb.pay.scale`; `pb.pay.band`; `pb.letter.template`; `pb.journey.template`; `pb.journey.case` active |
| Hiring (6 cards) | Stages; Forms; Countries; Lines; Checks; Items | `hr.recruitment.stage` (Payobook stages); `pb.hiring.form`; `.country.rule`; `.criterion`; `.bgv.template`; `.doc.template` |
| Workforce: Set up Workforce / Kinds of leave / Attendance connectors / Employee self-service / Overtime Ceilings / Calculation policies | Shifts; Kinds switched on; Connected clocks; Clock in On/Off, Project time On/Off; Rules; Policies in use | `hr.shift.template`; `hr.leave.type`; `pb.clock.connector` connected; per-company parameters (administrators); `pb.ot.ceiling`; `pb.attendance.policy` active |
| Expenses (4) | Policies; Categories; Limits; Approved claims are paid (when the company has a set-up) | counts; `pb.expense.pay.setup.paid_by` |
| Insights: Report definitions | Saved reports | `pb.report.definition` |
| Compliance: Young worker rules | Rules | `pb.young.worker.rule` |
| Talent (4) | Current goal year; Templates; Forms; Questions switched on | open `pb.goal.cycle`; counts |

**Dropped** (no cheap true source, or only through a helper that reads with sudo): Calendar › Personal connections and
Calendar providers; Learning's five cards (country packs and day one are read through `pb.training` helpers that use
sudo; reminders / feedback / report pack had no fact intent); Employee self-service etc. for non-administrators (system
parameters); the group currency ("if recorded": not on `pb.group`); Workflow Studio drafts (the model has no draft
state, only switched off); Vendors "without an owner"; Original application settings (none by design). Locally the
administrator has no Formula role, so Formula Engine, Integrations and Guided setup showed no facts there (SF19) —
true, not a defect.

## 5. Shell props added, and the W7 regression

`pb_guided_studio` 19.0.1.4.0: props `top` (false hides the top bar), `progress` (false hides "N of M steps done"),
`eyebrow` (replaces "Step n of m · Group"), `filter` (rail shows steps it keeps; headings follow the visible steps),
`dotIcons` (the dot draws the step's icon; current = icon on indigo; a warning step that is not current = triangle),
`index` (root modifier `pbgs--index`: the rail scrolls on its own, "Find a setting" stays pinned at its top; below
760 px it is the standard's sideways strip with the find box pinned left); slots `rail-top`, `rail-empty`.
Root modifier `pbgs--notop` when `top` is false (sticky offsets 20 px). Standard: new §2.6 "Index mode".

**W7** at 1440×900, base code (port 8070) vs this branch (port 8069), same database copy: the shell's outerHTML is
byte-identical for Add employee, Leave policies and Workforce setup (same length, same hash). Pixel diff: Leave
policies 642 px and Workforce setup 698 px, all inside the floating "Ask PayAI" button (its pulse); Add employee
differs only where the "Payobook was updated" notice covered the side card on the base run. Screenshots in the
scratchpad (`w7_*_before.png` / `w7_*_after.png`).

### Browser walk (local `sf_p2_ui`, assets purged, headless shell over CDP; 0 console errors on every walk)

| # | Result |
|---|---|
| W1 | Opens on At a glance (20 working · 0 · 11 menus); a tile per menu; Payroll and Expenses tiles open their page and "Back to Settings" returns to At a glance. |
| W2 | All 22 main steps clicked: question, lead, facts (skeleton first), buttons. Open Integrations / Open Mapping / Open Your company / Open Attendance approvals → Back lands on the same step each time (remembered in `pbst.cat.v1`). |
| W3 | "email" → only Outgoing email; Esc clears; "zzz" → "Nothing called "zzz" here."; "mapp" → Integrations (its Mapping button); "payslip" → Your company, Formula Engine, Pay run review, Outgoing email. |
| W4 | One failed `mail.mail` made locally: Outgoing email amber in the rail, "1 failed this week" band + amber row, At a glance "1 need attention" with Fix it (jumps there, and the rail scrolls to it), side card lists it. |
| W5 | All 11 menus: sections in §4.3 order, every card a step, Open + Back to the same step; the chip says "Back to Home / People / Hiring / Compliance / Talent / Workforce settings". Insights has no Settings page locally (SF21). Calendar providers' own "← Settings" and Learning's back-chip-less screen are pre-existing (SF20). |
| W6 | 1280×800: the rail scrolls on its own (662 of 1432 px shown), "Find a setting" stays pinned; 1440 three columns; 1000 two columns, side cards below; 700 one column, the rail a sideways strip with the find box pinned left, side cards full width (SM19 fix on our own cards); nothing scrolls sideways. |
| W7 | See §5: markup byte-identical for Add employee, Leave policies, Workforce setup. |
| W8 | `switchLens("integrations")` → the Integrations step, published lens "integrations"; `switchLens("system")` → the first System step. `platform` / retired keys are refused by `hub_place` as before (SF17). |
| W9 | Payroll manager without the administrator permission: At a glance · Group · Access & delegation · About Payobook; no Platform step, no Original application settings; tiles only for the 9 menus their left menu shows; 0 errors. |
| vi | Admin switched to Vietnamese: every new word on the page in Vietnamese ("Tổng quan", "Tìm một cài đặt", "1 email lỗi trong tuần này", "Mở Máy chủ email gửi đi"…). |

## 6. Lessons, ⌘K and PayAI

| Where | Old | New |
|---|---|---|
| ⌘K Bank layouts (`pb_pay_delivery`) | "Settings" / vi "Cài đặt" / id "Pengaturan" | "Payroll › Settings" / "Lương › Cài đặt" / "Penggajian › Pengaturan" |
| ⌘K Kinds of leave (`pb_leave_setup`, + `.pot`) | "Settings" / "Cài đặt" / "Pengaturan" | "Workforce › Settings" / "Lực lượng lao động › Cài đặt" / "Tenaga Kerja › Pengaturan" |
| Settings screen guide, "what next" | "Pick one of the seven groups on the left. Most changes here affect the next pay run…" / "Hãy chọn một trong bảy nhóm ở bên trái…" | "Start at At a glance, or type in Find a setting. Each step shows what is set now; Open changes it, and Back brings you here." / "Bắt đầu ở Tổng quan, hoặc gõ vào Tìm một cài đặt. Mỗi bước cho thấy giá trị hiện tại; Mở để thay đổi, và Quay lại đưa bạn về đây." |
| Settings guide, HR group | "…A card waits here only when its menu is not installed." / "Một thẻ chỉ nằm ở đây…" | "…A step shows here only when its menu is not installed." / "Một bước chỉ hiện ở đây…" |
| PayAI facts (`payroll_ai_engine.py`, Settings paragraph) | lists the groups and their contents | unchanged: it names groups and places, not the layout (no rail, cards or Open), and stays true |
| PayAI lesson list (`payroll_ai_engine.py`) | `"L33": Salary structures…`; "salary structures: L33"; `'L33'` in the lesson whitelist | removed (L33 is retired; `pb_learn`'s `test_08_every_lesson_key_payai_may_send_resolves_to_a_station` requires it); test_action_envelope's L33 example removed. `pb_payroll_ai_insights` bumped to 19.0.3.14.5 |

No other lesson line described the layout: every other Settings line is a place word ("Settings › Integrations ›
Mapping", "Settings › Pay run review"), which SF-R7 keeps true because step titles are the category labels.

**L33 retired** the way LEARN REFRESH step 5 retired `contracts`: the `structures` station and lesson L33 are removed
from `data.js`, and `STATION_ALIASES` gains `structures: "formula"`, so a deep link, a progress write or a PayAI
"Show me" naming the old key lands on the pay scheme station the lesson itself pointed to. Unlike the precedent there
is **no migration**: those stations were folded into a lesson that teaches the same thing; Formula Engine does not
teach structures, so carrying "started" onto it would be untrue. Old progress rows stay on the retired key (the map and
`learn_runtime` count stations, not rows). The Salary structures screen guide (`structures` screen) stays: the screen
exists and old links still open it; it now names itself ("Salary structures" / "Cấu trúc lương") since it lost its
station's title, and the two anchors only L33 used (`sr-new`, `sr-kpis`) are marked `reserved` in `anchors.json`.
The Library's node test counts 49 stations (was 50). Regenerated, `--check` clean; `pb_learn` bumped above upstream.

## 7. Release

**Deploy notes** read first: Codex's last release before mine was `1225271d9` (14:15–14:22 UTC, `pb_payslip_review,pb_learn`),
an EARLIER commit than mine, so I released (SF11). Line written by the script:

`2026-12-06 14:54 UTC | Opus SETTINGSFLOW P2 | START … 15:02 UTC | DONE | pb_guided_studio,pb_settings,pb_pay_delivery,pb_leave_setup,pb_learn,pb_payroll_ai_insights,pb_workforce_workspace | payobook,payobook_template,p0clone,rize,sudima | 489s down, 510s total | tier=normal commit=657d94b0d backup=nightly` — **RESULT: OK**.

**Versions** (all five databases, installed = manifest): pb_guided_studio 19.0.1.4.0 · pb_settings 19.0.1.11.0 ·
pb_pay_delivery 19.0.1.9.1 · pb_leave_setup 19.0.1.3.1 · pb_learn 19.0.20.13.16 · pb_payroll_ai_insights 19.0.3.14.5 ·
pb_workforce_workspace 19.0.1.2.1.

**Content**: the seven module trees on the server hash byte-identical to `657d94b0d` (skipping `__pycache__`, `*.pyc`,
`.DS_Store`). Server log since 14:54 UTC: 0 ERROR / CRITICAL / Traceback. `PoFileReader` reads the five changed
catalogues on the box (pb_settings vi_VN: 416 code rows with a translation). payobook.com, rize, sudima, p0clone →
200 on `/web/login`.

**Live walk on payobook.com** (QA login, headless browser, password read at run time and never written; nothing
saved, only Open and Back):
- W1: Settings opens; At a glance: **20 settings working · 1 need attention · 11 menus**; the amber row "Outgoing
  email: 70 failed this week" with Fix it (real: 70 `mail.mail` "Connection refused" this week, SF23); tiles for all
  11 menus. People and Workforce tiles open their Settings pages.
- W2: every main step clicked (Company 4, Access 3, Payroll 3, Workflows 2, Connect 2, System 7, all with live facts
  — e.g. Formula Engine "Pay schemes in use: 13", Integrations "Connections: 31 · Last fetch 09/01/2026", PayAI may
  "Look · Prepare · Decide"); Open Integrations → Integrations cockpit → "Back to Settings" → back on the
  **Integrations** step.
- W3: "email" leaves only Outgoing email.
- W5 People: Jobs and pay (Job structure 68 jobs, Pay scales, Pay bands) · Employee lifecycle (Documents 16 letters,
  Journey checklists, Journeys 25 running); Open Documents → the chip reads **"Back to People settings"** → back on
  Documents. Workforce: Guided setup · Leave and devices · Self-service · Overtime rules; Open Overtime Ceilings → the
  chip reads **"Back to Workforce settings"**. (Kinds of leave opens a screen with no back chip — pre-existing, SF20.)
- Console: 0 errors (one recaptcha storage-access log line from the sign-in page, environment).

## 8. Deviations

1. **No "Platform" heading.** In P1 the Platform group repeated six categories already listed elsewhere; one step per
   category means each appears once. The platform-only steps sit where §4.1 puts them (Companies & Tenants in Company,
   Original application settings last in System). Learn's `switchTo("platform")` still lands on the first of them.
2. **Words written by the builder** for cards §4.2 has no line for (T4 requires every card to have words):
   Workforce's five "Attendance calculation" cards (Calculation policies, Employee attendance settings, Review rosters
   and hours, Recurring shift patterns, Normal working calendars), and category-level words for menu categories that
   the main Settings shows only when their menu is not installed (Hiring, Announcements, Attendance calculation,
   Learning; single-card ones borrow their card's words through `SAME_AS`). Listed in §3.
3. One NAV P2 test amended (see §2); two `pb_learn` tests extended with the retired key.
4. **Fact labels**: the rail status line is "Label: value" ("Jobs: 4") rather than "4 jobs" — one string, no plural
   forms, same in Vietnamese.
5. **Approval Matrix fact** counts processes with a live binding for the reader's company (the Matrix's own notion of
   "in use"), not every workflow.
6. **Workforce crumb**: to make the way back say "Back to Workforce settings" the mission's breadcrumb is renamed while
   its Settings lens is open (SF18) — a small `pb_workforce_workspace` patch, released with it.
7. `pb_settings` now ships a full `.pot` (it had none) and Vietnamese for every new string (370 entries, including
   the four native-section step titles that were English before).
8. **`pb_payroll_ai_insights` changed only for L33** (its lesson whitelist must match the stations); its Settings
   paragraph was left as it was.

## 9. Open questions

**For P3 (inline steps)**
1. Calendar › Settings › Calendar providers: its own "← Settings" button goes to the main Settings › Integrations
   (its pre-P1 home), and Learning › Settings cards open a screen with no back chip (SF20). Fix in P3 (pb_hiring,
   pb_training) when those steps turn inline, or earlier?
2. Facts dropped for lack of a cheap true source: Calendar providers set up, Learning country packs / day one
   (read through a helper that uses sudo), group currency, Formula Engine for readers without the Formula role. P3's
   inline steps can show the real values from the same reads the forms use.
3. At a glance shows a tile for a menu whose Settings page has nothing for this reader (Insights locally) (SF21).
   Hide it (one more server answer per menu) or keep?
4. Learn's practice copy of Settings (`hub_settings.tabs`, fixture.js / screens.js) still draws the P1 card page —
   redraw it with P3 or P4 (handover non-goal).
5. PayAI's product facts could mention "At a glance" and "Find a setting".

**For P4 (first time)**
6. At a glance's three numbers count "settings working" as steps without a warning; P4's "Needed first" will need a
   per-step "done" rule from the server.
7. A menu with no Settings page today (Insights on a database without Report definitions) — should P4 give every menu
   at least its Access step so the tile always lands somewhere?
