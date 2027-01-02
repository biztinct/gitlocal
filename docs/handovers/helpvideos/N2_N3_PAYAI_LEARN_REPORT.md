# Help videos in PayAI and Learn

30 December 2026 · Local worktree `helpvideos-next` · Base `5a312c624`

All four parts are implemented locally. The new offline checks passed. Two wider checks failed in the same way on the unchanged code. The app tests, upgrade and Chrome walkthrough still need the isolated practice site.

No commit, push or deployment. Before reading the brief, the required start-up checks could not refresh the remote branch or connect to read the server cleanup log. No server connection was made. The local release log showed only Client Set-up stages 1–6 on hold. The owner-provided brief is unchanged.

## What changed

- **N2a — Matching.** The server ranks only the videos returned by `_guides` for this person. It compares whole words against the titles and phrases in all three languages, folds Vietnamese accents and recognises common ways of describing each of the 24 tasks. It favours specific actions, rejects unrelated policy and pay questions, and offers close results together only within one group. A general request for help with this screen can use its single accessible video. Directory search is unchanged.
- **N2b — Drawer.** I chose the client hook. It looks up the embedded chat when the drawer reads its registration, so it works independently of which server module returns first. Both the embedded and guide-only paths ask the signed-in user's video service alongside the answer. A late result attaches to that answer and leaves existing chips in place. The chip shows a play icon, the translated title and the length. It uses the existing player, which checks access again and returns focus to the button on close. The drawer offers office videos only, because that player opens only office guides. A linked portal user calling the public method gets only employee guides. The question never goes to another AI service for matching. No recording details enter a prompt.
- **Leave approval.** Explicit English and Vietnamese requests for the steps now explain Workforce → Time Off → Approval queue → Approve. The existing checks for pending decisions run first. The pay-run approval guide still handles general pay-run approval questions.
- **N2c — Employee page.** The Ask PayAI controller checks whether the optional video service is present. This keeps both apps independent and lets the template omit the whole section if there are no results. It matches the original question after the policy answer, including no answer, a failed answer and both daily limits. Up to two buttons use the existing page player. Each click resolves a key in the employee's directory. Pressing the same button again works. Captions start off for answer buttons unless the person chose an available track. The existing page hint also uses the click hook and keeps its usual defaults. English, Vietnamese and Indonesian are covered.
- **N3 — Learn.** The office catalogue now links Run and Runs to the pay-run video, Close the week to weekly close, Time, time off and overtime to leave approval, and Employees and contracts to adding an employee. All five are lessons. The Employees screen already suggests how to add a person. The video module supplies the buttons through optional Learn actions. Only permitted guides have mappings. Each outline can show the link beside Full lesson. Library rows keep their existing three-button limit. Employees and contracts and Time, time off and overtime have room. Run, Runs and Close the week already have Guide, Watch and Try, so their video links are in the outline only.
- **Catalogue.** The private recording directory was absent. I added and ran `node tools/help-video/export-catalog.js --lessons-only`. It checks existing office screen and access details against the exporter and reuses the published recording metadata. Removing just the new mappings gives the original catalogue exactly. The normal export also writes the mappings. No Learn content, audio, captions or recordings changed.

## Files and versions

All paths below are relative to the project root.

| Area | Version | Files within the area |
| --- | --- | --- |
| `pb_help_videos` | 19.0.1.2.2 → 19.0.1.2.3 | `__manifest__.py`, `videos.py`, `data/catalog.json`, `views/videos.xml`, `static/src/office.js`, `static/src/office.scss`, `static/src/offers.js`, `static/src/videos.js`, `tests/office_offline.py`, `tests/offers.tsv`, `tests/offers.test.cjs`, `tests/player.test.cjs`, `tests/test_videos.py` |
| `pb_learn` | 19.0.20.13.64 → 19.0.20.13.65 | `__manifest__.py`, `models/learn_helper.py`, `static/src/coach/coach.js`, `static/src/journey/journey.js`, `static/src/journey/library.js`, `tests/data/onechat_route_corpus.json` |
| `pb_me_payai` | 19.0.1.2.0 → 19.0.1.2.1 | `__manifest__.py`, `controllers/portal.py`, `views/portal_templates.xml`, `static/src/scss/ask_policy.scss`, `i18n/vi_VN.po`, `i18n/id_ID.po`, `tests/test_policy_pages.py` |
| `tools/help-video` | Exporter and test | `export-catalog.js`, `test/export.js` |
| `docs/handovers/helpvideos` | Handover | `N2_N3_PAYAI_LEARN_REPORT.md` |

## Offline results

| Check | Result |
| --- | --- |
| `python3 -B pb_help_videos/tests/office_offline.py` | 12 passed. Includes 116 questions covering 24 videos, 86 positive and 30 negative, plus 256 translated titles and multiword phrases. Also checked menu access, missing recordings, screen fallback, group ties and limits. |
| `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js` | 17 passed. Includes both chat paths, all answer types, existing chips, late and failed lookups, mapping, player focus, repeated presses, captions and both export modes. |
| `python3 pb_payai_actions/tests/offline/test_onechat_oc1.py` | 39 passed, 1 failed on both runs. Both routing columns passed, including the added leave questions. The failing test was `test_1_19_contract`. |
| `node pb_payai_actions/tests/js/onechat_*.test.mjs` run one file at a time | OC2 167 passed, OC3 266 passed, rich 90 passed. |
| `node pb_learn/tests/js/*.test.mjs` run one file at a time | All passed. calm 140, calm2 109, field_help 221, guide_panel 131, guide_tab 36, lesson_panel 118, library 122, plainwords_p2b 29. |
| `python3 -B -m unittest tools/tests/test_backoffice_review.py` | 17 passed. |
| Syntax, translations and catalogue | All 9 changed Python files compiled, 2 XML and 2 JSON files parsed, 10 JavaScript files passed Node syntax checks. Both translation files passed `msgfmt --check --check-format` and parsed with polib. New page terms, formatting slots, visible wording, declared drawer actions, manifest dependencies and catalogue comparison passed. `git diff --check` passed. |
| Isolated employee controller check | Passed for an absent video module, all five answer states, no question, empty and unavailable results, and a service failure. This exercised the controller method with a stand-in environment. |
| Additional `tools/help-video/test` scripts | Captions, errors, phone and voices passed. The office script failed on a pre-existing English number-format example. Initially all five lacked local packages. The retry used cached Playwright 1.49.1 and a temporary module pointing to the cached FFmpeg 6 binary. Temporary dependencies, fixtures and logs were removed. |

The first 99-question set passed. Additional probes found false matches for payroll totals, bank details, changing shifts and cancelling overtime. I tightened those rules and expanded the set. A missing comma in a matching rule broke an intermediate run. I fixed it and reran the full set successfully.

The Learn contract checker reported the same four differences with this work and with the original files read from Git. They concern the list of lessons PayAI can open, the People filter marker, the Explorer data query and the Singapore and Thailand report checks. The separate office recording test supplies `₫50.155.500 VND` for English where the scenario expects `₫50,155,500 VND`. Running the original recording tool files from the base revision reproduced that failure. I left those unrelated checks unchanged. No live screen fault was observed or inferred from these test differences.

## Checks for the practice site

The app and browser were unavailable to this worker. Run the three module upgrades and the application tests on the isolated copy, including `TestHelpRoutes`, `TestCatalogue`, `TestPolicyPages`, `TestStaticPayai`, the Learn drawer tests and the routing corpus. The new app tests cover portal and unlinked accounts, a hidden office menu, allowed mappings and the employee result block with and without recordings. Also try the employee and Learn pages with the video module absent.

1. With a payroll administrator, open Payroll → Runs and the PayAI drawer. Ask “How do I run payroll?” Check the English length of 1 min 41 s. Press Watch, verify playback over the drawer, then press Escape once. Only the player should close and the same chip should have focus. Reopen it. Switch to Vietnamese and check the earlier chip and title.
2. With a leave officer, open Workforce → Time Off → Approval queue. Ask “How do I approve leave?” and “Làm sao để duyệt đơn nghỉ phép?” Check the leave steps and recording. Repeat on another screen and with an account missing the menu. Test “How do I lock the week?” and “How do I add an employee?” with and without the relevant access.
3. Repeat with a guide-only account. Exercise guide, missed answer, note, choice, explanation, practice and a regular PayAI reply using a test provider. Delay or fail the video lookup, send another question and clear the chat. Check that answers remain usable and links stay with the right answer. Check “What is the holiday policy?” gives no video.
4. As a linked employee, visit `/my/ask-policy` with published test policies and a test provider. Ask “How do I see my payslip?” and “How do I see my payslip and check my tax?” Check one and two buttons. Try “Tôi xem phiếu lương ở đâu?” and “Bagaimana cara melihat slip gaji?” in the corresponding languages. Exercise answered, not found, failure and both limits. Check no block on first load, no match, unavailable recording or missing module. Test Back to list, Close, focus, repeat play and saved captions on and off. Recheck the ordinary page hint and directory search.
5. In Help → Learn, open each of the five outlines named above. Check the button beside Full lesson, the two Library rows with room and a lesson with no video. Remove menu access or the test recording and reload. There should be no link, gap or error. Recheck access after opening the outline and before pressing play.
6. Review desktop, laptop, tablet and phone widths, for example 1440, 1280, 768 and 390 px, plus the narrow drawer. Check wrapping, contrast, hover, keyboard focus, final reachable item, Escape and playback against the existing Help videos screen. No visual measurements or real playback have been verified here.

Open PayAI Desk records, report questions and full-page chat bypass this router and remain outside the change. Video chips are not saved to history.

## Fix round 1

All nine fixes are in the local worktree. No commit, push, deployment, app upgrade or browser session was made for this round.

### What changed

1. The leave answer points to the Time Off lesson (`wftime`). The button is hidden if the lesson is missing. The source reads “From the guide” on Payroll → Runs and “About this screen” on Time Off.
2. The Vietnamese steps use Nhân sự → Nghỉ phép → Hàng chờ phê duyệt → Phê duyệt. I checked the Workforce menu and heading against `pb_mission/i18n/vi_VN.po`.
3. The answer now covers short requests, names, teams and common leave terms in English and Vietnamese. Pending decisions and questions about what PayAI can do still take priority. Run, payroll, overtime and trip approvals retain their previous routes.
4. Only the new employee video buttons have a 44 px minimum height. The earlier Ask buttons keep their styling.
5. The title can wrap. Non-breaking spaces and a single span keep the separator and length together.
6. The drawer and Learn pass their language when opening a recording. The player checks access again, uses the available picture for that language and honours saved voice and caption choices, including Off. If the picture is missing, it uses an available recording and looks for matching tracks on that recording.
7. Learn library rows use the play icon and “Video · <length>” in both languages. The outline keeps “Watch the video” or “Xem video” and the length.
8. Negated requests no longer offer a video. Asking about a person's bank account, address, salary, contract, photo, manager or other record details no longer suggests adding an employee. The rule treats “không” as a stop word for video offers even when it ends a question. The written leave answer can still appear.
9. The office directory, drawer and Learn share one length formatter. The employee directory, hint and answer share another. Both display the length of the selected recording. For example, 101 seconds reads “1 min 41 s”, “1 phút 41 giây” or “1 mnt 41 dtk”.

### Files changed this round

| Area | Version | Files in that area |
| --- | --- | --- |
| `pb_help_videos` | 19.0.1.2.3 → 19.0.1.2.4 | `__manifest__.py`, `videos.py`, `views/videos.xml`, `i18n/id_ID.po`, `i18n/vi_VN.po`, `static/src/office.js`, `static/src/office_logic.js`, `static/src/offers.js`, `tests/office.test.cjs`, `tests/office_offline.py`, `tests/offers.test.cjs`, `tests/offers.tsv` |
| `pb_learn` | 19.0.20.13.65 → 19.0.20.13.66 | `__manifest__.py`, `models/learn_helper.py`, `static/src/coach/coach.js`, `tests/data/onechat_route_corpus.json` |
| `pb_me_payai` | 19.0.1.2.1 → 19.0.1.2.2 | `__manifest__.py`, `i18n/id_ID.po`, `i18n/vi_VN.po`, `static/src/scss/ask_policy.scss`, `views/portal_templates.xml` |
| `docs/handovers/helpvideos` | Report | `N2_N3_PAYAI_LEARN_REPORT.md` |

### Offline results for this round

| Check | Result |
| --- | --- |
| `python3 -B pb_help_videos/tests/office_offline.py` | 14 passed. The 154 matching examples include 99 positive and 55 negative cases. Tests also covered access, language fallback, recording lengths and available tracks. |
| `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js` | 18 passed. Includes the lesson target, source label, missing station, compact and full labels, saved choices and different recording lengths. |
| `python3 pb_payai_actions/tests/offline/test_onechat_oc1.py` | 39 passed, 1 failed on both runs. The routing tests passed for the 259-row file. The only failure was `test_1_19_contract`. I compared the checker output with the base files from Git. It was identical for `payai-opens-lessons`, `c1-cockpit-anchors`, `explorer-explains-why` and `govt-reports-coming-soon-is-an-install`. |
| Additional route checks | Early checks found missed wordings for a request for a day off and Vietnamese questions. I expanded the rules and examples. All 32 checks of the lesson destination and Vietnamese menu wording passed across both chat paths. |
| `node pb_payai_actions/tests/js/onechat_*.test.mjs`, each file separately | OC2 167 passed, OC3 266 passed, rich 90 passed. |
| `node pb_learn/tests/js/*.test.mjs`, each file separately | All passed. calm 140, calm2 109, field_help 221, guide_panel 131, guide_tab 36, lesson_panel 118, library 122 and plainwords_p2b 29. |
| `python3 -B -m unittest tools/tests/test_backoffice_review.py` | 17 passed. |
| File checks | Six Python files compiled. Two XML files and the routing JSON parsed. Six JavaScript files passed Node syntax checks. All four translation files passed polib and `msgfmt --check --check-format`. The two help video files still warn about missing revision date, translator and language team headers. Employee page terms and placeholders passed. `git diff --check` passed. |

### Practice site checks still needed

Run the app tests and screen checks listed above after upgrading the three modules on the isolated copy. No live playback, phone measurements or other visual checks were possible offline. I found no further screen faults to report.

- From Payroll → Runs, ask “How do I approve leave for Lan?”, “Can I approve holiday for my team?” and “approve leave”. Check the guide label and select Open the lesson. Confirm each opens Time Off. Repeat on Workforce → Time Off and in Vietnamese. Check pending decisions and other approvals still work.
- On an English account, switch the drawer and Learn to Tiếng Việt independently. Play from the answer, library row and outline. Verify the picture, voice and captions before and after saving English voice and captions Off. Compare lengths with Help → Help videos for the same language. Check the separate Watch and Video buttons.
- Try “do not lock the week”, “how do i add an employee bank account” and their translated equivalents. Check that no video appears. Repeat with “Lock the week” and “Add a new employee” with the relevant permissions.
- On `/my/ask-policy`, check one-line and long video titles at phone and desktop widths in all three languages. Measure at least 44 px for the new buttons, check the length stays together, and compare the same recording in `/my/help-videos`. Recheck the older Ask buttons.
