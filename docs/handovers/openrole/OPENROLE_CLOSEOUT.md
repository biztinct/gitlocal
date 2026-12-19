# OPENROLE — close-out (one guided "Open a role" screen for Hiring)

Programme started 2026-12-12 after the owner called opening a role "a very bad
experience" (four set-up surfaces, no order, cryptic labels). Finished
2026-12-13 with P7; the owner's answers to five open questions were built
the same day as P8 (`OPENROLE_P8_REPORT.md`). Design pack: `OPENROLE_PROGRAM.md` (decisions OD1–OD4,
rulings DR1–DR8), `OPENROLE_FACTS.md`, rules and gotchas `OPENROLE_LEDGER.md`
(R1–R16, OR1–OR52), one handover and one report per phase in this folder.
Mock-up: `docs/design/open-role-studio-poc.html` (main checkout, not committed
on purpose — it quotes a client budget figure).

## 1. What is live

Every phase was released with `tools/release.sh` to the five databases —
**payobook, payobook_template, p0clone, rize, sudima** — never abm. Nothing
was created or changed by hand on rize or sudima.

| Phase | Released (Sydney) | Versions | Run | What |
|---|---|---|---|---|
| P1 | Sat 12 Dec, 6:50 pm | pb_hiring 19.0.2.32.0 | `pbrel-20261212-074728-74641` | the guided screen; steps 1–3 + Check and open; four sign-off choices; budget check; "Being set up" / "Continue set-up"; quick dialog retired |
| P2 | Sat 12 Dec, 7:52 pm | pb_hiring 19.0.2.33.0 | `pbrel-20261212-085228-15332` | named stage templates (three starters per company); step 4 Stages; journey card; "Open with the usual set-up" |
| P3 | Sat 12 Dec, 9:10 pm | pb_hiring 19.0.2.34.0 | `pbrel-20261212-100746-59668` | step 5 Interviews; schedule-sheet pre-fill; interview plan in templates |
| P4 | Sat 12 Dec, 10:25 pm | pb_hiring 19.0.2.35.0 | `pbrel-20261212-112304-5441` | step 6 Advert; step 7 Application form |
| P5 | Sun 13 Dec, 1:24 am | pb_hiring 19.0.2.36.0 | `pbrel-20261212-142128-1568` (risky) | step 8 Where it goes; "Open and publish"; After the offer card; done card |
| P6 | Sun 13 Dec, 3:17 am | pb_hiring 19.0.2.37.0, pb_guided_studio 19.0.1.9.4 | `pbrel-20261212-160858-59312` | edit mode (Edit the set-up, locks, Close / Open it again); old nine-step form off every door; Offers tab; Escape on the shell's question |
| P6b | Sun 13 Dec, 4:32 am | pb_hiring 19.0.2.38.0, pb_learn 19.0.20.13.45 | `pbrel-20261212-172516-417` | team head's "Raise a hiring request" in the same screen (four steps); old 4-step pop-up retired |
| P7 | Sun 13 Dec, 6:40 am | pb_hiring 19.0.2.39.0, pb_learn 19.0.20.13.46, pb_payroll_ai_insights 19.0.3.14.10, pb_guided_studio 19.0.1.9.5 | `pbrel-20261212-193150-73246` | lessons + helper follow the screens; role notes on Activity; sheet people search; Ctrl+Enter on Mac; catalogue tidy and vi/id pass |
| P8 | Sun 13 Dec, 1:24 pm | pb_hiring 19.0.2.40.0, pb_guided_studio 19.0.1.9.6, pb_learn 19.0.20.13.47, pb_payroll_ai_insights 19.0.3.14.11, pb_leave_setup 19.0.1.6.1, pb_new_hire 19.0.1.10.5, pb_workforce_setup 19.0.1.9.4, pb_settings 19.0.1.21.1, pb_attendance_policy 19.0.1.4.5, pb_me_portal_comm 19.0.1.2.1 | `pbrel-20261213-022453-35986` | the owner's five answers: one press for a team head's request; boards posted by hand ready; "Business roles" / "Sales and marketing"; a dark look for every guided set-up screen; the usual interview plan on every untouched live starter template |

## 2. The screen as built

**Nine steps in three groups** (rail, `role_studio_words.js roleSteps()`):

| Group | Step | Question |
|---|---|---|
| Required | 1 The role | What role are you opening? (name, department, country, where, how many people, why is it needed, kind of role, Confidential, More: level, who can apply, wanted by, anything else) |
| | 2 Budget and sign-off | Who agrees the cost of this role? — Ask the manager · I have the figures · Already agreed · No sign-off needed (replacements only, OD1); budget check beside it |
| | 3 Hiring team | Who is hiring for this role? — recruiter, hiring manager (= "asked for by", DR3), reports to, recruiter's manager |
| From the kind of role | 4 Stages | template, remove / add back for this role, reset; journey card |
| | 5 Interviews | per round: interviewers, format, length, scorecard, what to look for; plan card; "Save it to the template" |
| | 6 Advert | template, text, edit dialog, share for comments; final at Open |
| | 7 Application form | pick, take out / put back, required, reset, preview |
| | 8 Where it goes | ready places first, the rest folded, quiet roles locked |
| Finish | 9 Check and open | issues with jumps, "When you open it", After the offer (read-only); one button: **Open the role**, or **Open and publish** when the careers page is on |

"Open with the usual set-up" appears once the three required steps are
answered (OD3). The draft is a real role in "Being set up" from the moment
step 1 is left (DR2); nobody is emailed before Open.

**Three modes of the one screen**

| Mode | Who | What differs |
|---|---|---|
| Set-up | hiring team, a role being set up | the nine steps above; Check and open |
| Edit (live / ended) | hiring team, an open, filled or closed role | changes apply straight away; locked answers say why (`_edit_rule`); last step is **Summary** with **Close this role** / **Open it again** (talent lead) |
| Request | a team head outside the hiring team | four steps: The role · What it will cost · Interviews · Check and send; nothing stored until **Send the request**, which also sends it in for sign-off (P8: one press; "Sent for sign-off to …" / "Agreed — no sign-off is needed for …") |

**Every door in**

| Door | Opens |
|---|---|
| Hiring board header **Open a role** (`data-coach="hi-raise"`) | set-up, new role |
| Hiring board header **Raise a hiring request** (team head, same anchor) — reads **Continue your request** with a half-written one in that tab | request mode |
| Empty board **Open the first role** / **Raise a hiring request** | as above |
| A card's Next line **Continue set-up** (role being set up) | set-up on that role |
| Role page **Continue set-up** (being set up) / **Edit the set-up** (open, filled, closed; `data-coach="hb-editsetup"`) | set-up / edit mode |
| Role page department and seats pills | step 1 of that role |
| The request page's set-up door (`hiring_requests_p3.js` `roleNext.cont`) | that role's step |
| Hiring requests list **New** (`role_list.js`) | request mode for a team head, set-up for the hiring team |
| ⌘K **Open a role** (`hiring_open_role`, seq 4030) | set-up, new role |
| URL `/odoo/open-a-role?role=<id>&step=<key>` | that role and step |
| Done card **Go to the role** / **Open the role's publishing**; Learn's Show me (`hi-raise`) | the role page / the board |

The old doors are gone: the five-field Open a role box, the 4-step request
pop-up, the nine-step form, "Open the record".

## 3. Deviations from the mock-up and the programme that stayed

| # | What | Why |
|---|---|---|
| 1 | Nine steps, not ten (GS-5 allows eight) | DR1: After the offer is a read-only card on step 9; owner saw the grouped rail |
| 2 | No per-role stage order and no role-only stage names (mock-up had move up/down) | DR5: order and names are company-wide; a role keeps a set |
| 3 | The draft is a real role ("Being set up"), not a hidden draft | DR2; it shows on the board with Continue set-up |
| 5 | Agencies are not chosen in the studio | adding one emails people at once (P5) |
| 6 | After the offer is read-only | nothing about it is stored per role (FACTS §8) |
| 7 | A team head's half-written request lives in that browser tab only; one discussion is enough | P6b deviations 1, 5 |
| 8 | Opening a role with a written advert opens it to referrals at Open | P4: the advert becomes the one in use at Open |
| 9 | Typical days on step 4 use the company's history until the role has its own | OR9 |
| 10 | Starter templates were laid on rize and sudima too; payobook's DEMO templates were left without kinds | P2 (Fable's call, told to the owner) |
| 12 | Two dates ("Wanted by", "Target closing date"), the role page's Publish presses and label renames (mock-up finding 3, 15a, 22) unchanged | owner decision pending |
| 13 | Lessons and the helper text moved from P6 to P7 | P6 was split into P6 / P6b (DR8 timing) |
| 14 | Learn no longer teaches the Ask a manager window in L16 — asking the manager is step 2's first choice; `hi-askform` is reserved | P7 (the window still exists on the board and the role page) |
| 15 | The team head's budget check never shows what is left in the department | P6b deviation 10; owner 2026-12-13: keep |
| 16 | "Add interview steps" stays on Details for managers who cannot open the guided screen | P6 |

## 4. Open questions for the owner (P1–P8, de-duplicated)

Each is one real-world question; "either way" says what changes.

1. **Scorecard names in Vietnamese and Indonesian.** Translate the seeded scorecard names ("Tech", "Recruiter review"…) and the seeded background-check and document names? Yes = translated where nobody renamed them; no = they stay English on those screens.
2. **Advert language.** The advert is written in the recruiter's own language (a Vietnamese recruiter gets the Vietnamese template). Fine, or should it follow the role's country?
3. **Referrals at Open.** Opening a role with a written advert opens it to referrals at once. Keep, or should referrals wait for Publish?
4. **Agencies.** Agencies are chosen only on the role's page after opening (adding one emails them). Keep, or add a quiet "choose now, tell them at Open"?
5. **Careers-page title.** When an open role is renamed and it is the only role on its job, should the careers-page job be renamed too? Yes = the public title follows; no = it keeps the old title.
6. **Two dates.** Merge "Wanted by" and "Target closing date" into one "Fill it by" date? Yes = one date everywhere; no = two stay.
7. **Publish presses and labels on the role page.** Remove the extra Publish presses and rename the confusing labels (mock-up findings 3, 22)? Yes = a tidier role page; no = every press that exists today stays.
8. **One discussion enough.** A team head's request needs one interview discussion (the old pop-up demanded three). Keep it so?
9. **Half-written request on another device.** Keep a half-written request only in that browser tab, or let a team head continue on another device (needs a stored draft hidden from every hiring list)?
10. **"Add interview steps" for managers.** Keep it on Details for managers who cannot open the guided screen, or fold it into the request screen?
11. **A slow cancel.** Cancelling a set-up takes about 3.6 s on payobook.com with nothing moving on screen. Add a small "keep the buttons dimmed until Hiring is drawn"?
12. **The publishing panel's first view.** Roles opened by the older doors can still show "A role is on each channel once" if the panel is opened twice at once on first view. Fix it in the panel itself?
13. **A question added in the form builder for one role** cannot be put back from the guided screen after it is taken out. Acceptable?
14. **Indonesian for the rest of Hiring.** P7 translated the Indonesian words on the OPENROLE screens (role page, Details, Offers, board, set-up's template section). Parts of Hiring outside them (candidate CV extraction, consent and retention, some set-up cards) are still English for Indonesian users. Translate the rest of Hiring into Indonesian?
15. **Labels shown in English in both languages** (role status filter on the board, role type and interview kind on Details, offer and check states on Offers — 11 in Vietnamese, 16 in Indonesian). Fix them in the code (a small engineering change across about 13 places)? Yes = those labels follow the reader's language; no = they stay English.

16. **Screens shown inside Settings in the dark look** (P8). Settings goes dark; the other screens it shows inside a step (group of companies, suppliers, who can do what, pay formulas, AI providers…) keep their light look on a light panel. Make each of them dark too? Yes = about ten more screens changed one by one; no = the light panels stay.
17. **Job sites that read the careers page by themselves** (P8). Careerjet, Jooble and Google job search still sit under "Not ready yet" on "Where it goes" ("Not set up for <company> yet") although nobody posts to them. Take them off that list, or keep them?

Answered by the owner on 2026-12-13 and built in P8: dark look for every guided set-up screen; the two kind-of-role names; the usual interview plan on the live starter templates; boards posted by hand count as ready; one press for a team head's request. Answered, nothing to build: closing a role stays the talent lead's; a team head still does not see what is left in the department's budget. Resolved during the programme (not to ask again): Escape on the screen's own
questions (P6), the 600-person interviewer list (P7), the role's message
history (P7), Ctrl+Enter on payobook.com (P7), where Confirm the sign-off lives
(kept on the role page), the catalogue clean-up (P7).

## 5. Known limits

- Agencies are added after opening, on the role's page (P5).
- Feed and discovery boards (Careerjet, Jooble, Google job search) are never offered as ready on "Where it goes" — they are fed from the careers page (P8).
- Inside a dark Settings page, screens shown inside a step that are not guided screens keep their own light look on a light panel; record forms drawn on the shell stay light (P8, OR48).
- Labels read raw from selections stay English in vi/id (OR43); timeline notes and the stored budget note stay in the language they were written in (OR44).
- A team head's half-written request is not kept across devices, and attached files are not kept across a reload (P6b).
- Undo of a removed template brings back its name, kind and stages but not its interview plan (P3).
- Replying to an advert comment is on the role page, not in the guided screen (P4).
- The publishing panel's first-view race remains for roles opened by the older doors (OR25).
- Pre-existing failing tests (not OPENROLE's, unchanged by it): 36 on the four modules, identical before and after P7
  (section 6):
  - **pb_guided_studio** (1): TestGuidedStudioStatic.test_34_review_fixes_number_typos_and_panel_escape
  - **pb_hiring** (13): TestA3SourceGates.test_t1_two_offer_letters_ship_and_both_have_a_body, TestClientReview.test_hiring_only_cannot_read_access_directory, TestRecruitInterviewsP5.test_07b_without_google_nothing_changes, TestRecruitJoining.test_11_the_numbers_filters_funnel_ageing_leadership_and_exports, TestRecruitPrivacy.test_02_the_manager_sees_the_card_and_a_sentence_until_shared, TestRecruitPrivacy.test_02b_unsharing_regenerates_the_file_tokens (error), TestRecruitPrivacy.test_08_the_resume_bank (error), TestRecruitPrivacyFiles.test_02_tokenised_cv_link, TestRegistersP9.test_06_the_overview_tiles_equal_the_register_counts, TestRegistersP9.test_08_the_hub_names_the_two_registers_between_overview_and_interviews, TestTheCover.test_t7_who_is_asked_to_agree_it_is_said_out_loud, TestTheOffer.test_t4_a_country_template_beats_the_generic_one, TestTheOffer.test_t4_the_letter_leaves_no_placeholder_behind
  - **pb_learn** (19): TestAnchorRegistry 01 / 05 / 08 (`gr-forms` in pb_govt_reports, stray anchors in other modules, unreferenced `pe-doc-*` — addendum item 8), TestAssets.test_01, TestBundle.test_10, TestCoach 04 / 09 / 14, TestComposer.test_03b (error), TestFeatureGate 01 / 02 / 02b / 05, TestLearnrevLessonDoor 01 / 02, TestLearnrevP2.test_a, TestLearnrevP4.test_d5, TestLearnrevP5b.test_n, TestPlainwordsP1.test_12 (error)
  - **pb_payroll_ai_insights** (3): TestEgressSeams.test_04e, TestOneChatConversation.test_1_17 (error), TestOneSession.test_01 (error)

## 6. Final test baseline

**P8** (`OPENROLE_P8_REPORT.md` §3.3): the ten modules P8 changed, whole suites on one copy — old code 2,071 tests, 41 failed + 7 errors; new code 2,083 tests (+11 `openrole_p8`, +1 shell test), the identical failing list once the two "tidy 2" static tests were fixed (`1ca5fab07`). Every OPENROLE tag passes in full, `openrole_p8` 11/11. The P7 table below stays as the four-module record.

| Module | Old code (`0aa4996b1`) | New code (`3dd6521a9`) |
|---|---|---|
| pb_hiring | 749 of 762 | 760 of 773 (+11 `openrole_p7`) |
| pb_learn | 445 of 464 | 445 of 464 |
| pb_payroll_ai_insights | 143 of 146 | 144 of 147 (+18b) |
| pb_guided_studio | 14 of 15 | 14 of 15 |
| **All four** | **1,387 tests, 30 failed + 6 errors** | **1,399 tests, 30 failed + 6 errors — the identical list** |

Every OPENROLE tag passes in full: openrole_p1 29/29 · p2 23/23 · p3 22/22 ·
p4 22/22 · p5 23/23 · p6 17/17 · p6b 18/18 · p7 11/11; recruit_p1 19/19,
recruit_p3 40/40, rfit_f1–f4 30/18/14/5 all pass. The first new-code run had
one extra failure (`TestRefreshPaths.test_02`: L39 at eleven steps); fixed in
`3dd6521a9` and the whole suite re-run on a fresh copy (the numbers above).

The 36 pre-existing failures are named in §5. Earlier phases measured a
narrower run (pb_hiring + the anchor lint: "14 failed + 2 errors" at P6b);
this is the whole of the four modules OPENROLE touched.

## 7. Where to start for a future change

| Area | Files | Read first |
|---|---|---|
| The screen | `pb_hiring/static/src/js/role_studio.js` (root, save model, rail status, modes), `role_studio_steps.js` (one component per step), `role_studio_words.js` (every word, `_t` getters), `xml/role_studio.xml`, `scss/role_studio.scss` (prefix `pbor-`) | R3, OR2, OR28, OR35, OR38 |
| Server facade | `pb_hiring/models/role_studio.py` (`pb.hiring.role.studio`: `blank`, `load`, `save`, `checks`, `open`, step verbs, `_edit_rule`, request mode, `_next_lines`) | R6, R7, OR22, OR26, OR33, OR35, OR39 |
| Templates | `pb_hiring/models/board_p1.py` (presets, starters, `_ensure_standard`), `hiring_setup.xml` | OR10, OR12 |
| Role page | `pb_hiring/static/src/xml/hiring_board_p1.xml` (RolePage, Activity), `hiring_board.xml` (RoleDetails — never move markup out, OR31) | OR31, OR36 |
| Shared shell | `pb_guided_studio/static/src/js/guided_studio.js` (keys: document Ctrl/Cmd+Enter, window Alt+arrows / Escape) | OR20, OR42 |
| Lessons | `docs/tutorial_poc/author/data.js` (L16, L39, L40, sc_hiring, screens, intents), `practice-data.js` (`hiring.studio`, `hiringrole`), `pb_learn/static/src/engine/screens.js` (`hiring_request`, `hiringrole`), `pb_learn/static/src/anchors.json` (product block by hand; practice block generated). Regenerate with `python3 docs/tutorial_poc/author/tools/gen_learn_data.py` | LEARN_REFRESH_LEDGER LR1, LR69–LR81; OR45 |
| Helper | `pb_payroll_ai_insights/models/payroll_ai_engine.py` (ONBOARDING_SYSTEM_PROMPT, the "- Hiring:" and "- A role's page" lines) | test_action_envelope 18, 18b |
| Languages | `pb_hiring/i18n/vi_VN.po`, `id_ID.po` — append as text, three comment lines, `#: model:` lines for selection labels | R5, OR5, OR15, OR43 |
| Tests | tags `openrole_p1` … `openrole_p7`, `pb_hiring/tests/test_role_studio*.py` | R12, R16 |
