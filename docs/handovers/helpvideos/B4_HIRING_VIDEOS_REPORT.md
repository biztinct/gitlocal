# Hiring videos · batch 4

## Run 3 fixes

**Repeat only `office.turn-a-candidate-down` in English, Vietnamese and Indonesian.** All 27 other saved reports passed with no unchecked steps. Keep those recordings.

**Hiring 19.0.2.50.6** is the only module changed. This fix changes the scripts loaded by the browser. It requires no data change, access change or new seed. Stop the practice app and restart it from this worktree so it picks up the updated scripts. Reuse the three snapshots if the Vietnam date is unchanged. If the date has changed, prepare today's starting copies and rebuild all three Hiring snapshots using the [full setup](#full-batch-setup-and-recording). That also installs the new version in each snapshot. No repeat full upgrade of the Indonesian starting copy is needed.

For same-day retries, run this in terminal one from the worktree root after stopping the old practice process.

```sh
sh tools/help-video/seed/b4.sh serve
```

In terminal two, from the same root, keep the normal reset and use the existing private logins.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
export HV_BASE=http://127.0.0.1:8169
node run.js office.turn-a-candidate-down --lang all
```

- **Missing outcomes in English and Vietnamese.** The Applicants list has no role open. The role board was empty, but the Applicants register already held the closed stages, including those with zero candidates. The default key came from the screening stage and the footer used the register to find its name. The buttons read only the role board. This affected real users. In `hiring_board.js` and `hiring_registers_p9.js`, the buttons and footer now use the same source. A drawer without a board uses only the closed outcomes already supplied by `journey_options`. The existing move permissions and server checks still apply. No extra server request is needed.
- **Indonesian drawer.** The wrapped button sits about four screen pixels above the bottom in the still. The outline needs five. `office-cue.js` checks the drawer again after keyboard focus and layout settle, scrolls the inner panel if needed and waits for a stable position before drawing. The decline guide places the captions for the button and email checkbox at the top. All outline and overlay checks remain active.
- **Offline verification.** All 60 Python tests, 84 Node tests and five recorder helper suites passed. On the previous code, four of five new outcome tests failed and the role board passed. All five now pass. They run the board and register code with simulated server replies, including changing and saving an outcome. The office test simulates the 720-pixel window, a button ending at pixel 716 after focus and limited remaining drawer scroll. See `pb_hiring/tests/js/outcomes.test.mjs` and `tools/help-video/test/office.js`. No practice app, database, browser or recorder ran here. The [remaining checks](B4_NEEDS.md) need the practice app.

## Run 2 fixes (completed before run 3)

**Run 2 left four guides to repeat in all three languages.** The saved reports for opening a role, adding a candidate, arranging an interview, sending an offer, publishing a role and confirming a start all passed with no unchecked steps. The [failure log](B4_RUN2_failures.txt) covers the other 12 takes.

No seed, product module, version, access or translation changed this round. Reuse the three run 2 snapshots if they are still on today’s Vietnam date. If the date has changed, follow the full preparation instructions below before retrying the four guides. No repeat full upgrade is needed on the same Indonesian starting copy.

From the worktree root, run `sh tools/help-video/seed/b4.sh serve` only if the practice app is stopped. In another terminal, use the run 2 login map and run these commands from the root.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
export HV_BASE=http://127.0.0.1:8169
node run.js office.move-a-candidate-on --lang all
node run.js office.chase-interview-feedback --lang all
node run.js office.turn-a-candidate-down --lang all
node run.js office.ask-for-a-hiring-request --lang all
```

- **Applicants, step 3.** All nine failures came while outlining the stage in List, before opening the candidate. The stills show the complete stage on two lines, clear of the header, tips and scroll edges. The gap between lines can belong to the table cell. Sampling the text alone then reports a cover. `hiring-story.js` now outlines the stage cell in the named row and checks its text against the opened application. The move and decline guides outline the full line under the name and still check the stage itself.
- **Manager request, steps 6 and 7.** Learn can open field help when the recorder gives keyboard focus to Level or Requirements. The recorder remembers even a brief appearance in its final check. As in Time, `hiring-studio.js` routes the pointer around help icons and clicks inside the field before typing. The manager also uses the pointer for the form buttons. Learn and all visibility and overlay checks stay active.
- **Offline checks.** All 60 Python tests, 76 help video Node tests, three Hub Kit tests and five recorder helper suites passed. The Hiring tests cover the three languages, including a wrapped stage, a simulated obstruction, and pointer clicks before filling the request. The older `test/b1_fix1.py` still expected two rules removed in [Batch 1 fix 2](B1_FIX2.md). Its assertions now check saved journal choices and the creation and company restrictions on default lookup. No payroll behaviour changed. The practice app was unavailable. No recording, commit, push or deployment was made. Check the new recordings against [B4_NEEDS.md](B4_NEEDS.md).

## Run 1 fixes (completed before run 2)

Run 2 used the rebuilt Hiring snapshots and the upgraded Indonesian starting copy.

- **What failed.** All 30 takes stopped before the first caption. The saved results show 29 timeouts after the target became visible. The English manager attempt failed earlier with a refused connection to port 8169. It never reached Hiring. Check that the practice app stays up through the last take.
- **Repeated checks.** The shared tab resolver used to ask once for every eligible tab. Overview, Roles, Applicants, Interviews and Offers all use the same question. Recruiters also get Resume bank and Insights. The hub and Learn resolve these separately. This accounts for all 398 calls in [the run log](B4_RUN1_failures.txt) — 27 recruiter loads × 7 tabs × 2 passes plus 2 manager loads × 5 tabs × 2 passes. Job boards has its own question, asked 29 × 2 times. These are finite checks during loading. The board does not poll for access.
- **Hub Kit 19.0.1.13.5.** In `pb_hub/static/src/js/hub_gates.js`, tabs that passed their own group check now share a single pending answer for each model and method within one pass. The next pass asks again. Failures still deny access. With the same two passes, expect two general Hiring checks per load and two separate Job boards checks.
- **Why recording waited.** The old sign-in redirect began loading the home screen just before the recorder left it. The recorder kept counting requests from both pages. The 29 timeouts report 12 single and 17 double waits, totalling 46. The server logged exactly 46 notification worker downloads. This is a likely explanation. The old results did not identify pending URLs, so they cannot prove which requests stayed open.
- **Recorder.** Only Hiring changes. `kit.js` uses the normal sign-in form with a script-free local redirect to `/web/health`. It starts counting requests before opening Hiring, with no second home screen. `office.js` excludes the notification worker bundle, group checks and the two Hiring permission checks from the quiet timer. The active tab already waits for its own permissions. Server errors are still checked throughout. Board reads, actions, saves, assets, visible loading indicators and moving targets still block filming. Timeouts now identify the pending methods or resource types without private request details.
- **Two candidate access errors.** Only the Vietnamese and Indonesian manager takes reached the hub. The summary lacks user IDs and tracebacks, so the attribution is likely. The manager can request a hire through the department they head. The interview preview in `pb_hiring/models/pb_hiring.py` also searched applicant records to exclude merged applications. That search requires direct applicant read access. The board caught the error and returned an empty preview. **Hiring 19.0.2.50.5** checks read access first and keeps the same empty preview for those users. It grants no new access and keeps the original company and merge filters for authorised readers.
- **Practice roles.** The Recruiter role in `pb_vendor_access/hooks.py` maps to `pb_hiring.group_hiring_user`, which already includes the standard recruitment officer group. Hoa had this grant in run 1. The revised `seed/seed.py` removes unrelated office duties on this disposable copy. Hoa has internal access and Recruiter. Minh has only internal access and heads Sales. The seed checks Hoa can read and create applications, Minh cannot, and both can load the board in their own language. It also checks Hoa sees Linh’s interview. `seed/b4.sh` refreshes Hub Kit as well as Hiring and Help videos.
- **Verification.** 55 Python tests, 72 help-video Node tests, all five recorder helper suites and all three Hub Kit Node checks passed offline. New tests cover the two permission passes, rejected checks, normal sign-in with a stranded old request, a busy worker, repeated background requests, blocked reads and saves, both role profiles and the interview preview. See `pb_hub/tests/js/gates.test.mjs`, `tools/help-video/test/b4-start.js` and `tools/help-video/test/b4_seed.py`. The database-backed test in `pb_hiring/tests/test_board_p1.py` was added but could not run offline. Actual request counts, account checks and recording results still need the practice run.

## Full batch setup and recording

Use the private Mac setup in [the seed guide](../../../tools/help-video/seed/README.md). Start both terminals in the root of `hv-batch4`. Stop the practice app and leave the private database engine running on 127.0.0.1 port 5544. These commands replace the disposable `hv_demo` and the named practice snapshots. Keep the matching local file store. Never use customer data or a connected copy.

Prepare today's `hv_office_seeded`, `hv_office_seeded_vi` and `hv_seeded_id` first. Use the same Vietnam date for preparation and recording. If midnight passes, rebuild for the new date. Set the private `HV_PASSWORD` in terminal one. Check that the ignored login map has both Hoa and Minh and that the Mac has Samantha, Linh and Damayanti installed. Keep all external connections and scheduled jobs off.

### Terminal one · build, compare and serve

```sh
sh tools/help-video/seed/b4.sh en &&
sh tools/help-video/seed/b4.sh vi &&
sh tools/help-video/seed/b4.sh id &&
sh tools/help-video/seed/b4.sh serve
```

The Indonesian command first makes `hv_office_seeded_id` with `HV_SCREEN=id HV_OFFICE=1`. Each language refreshes Hub Kit, Hiring and Help videos on the disposable copy. The script compares two complete `HV SEED OK` lines including IDs before saving each snapshot. Expect `hv_b4_main`, `hv_b4_main_vi` and `hv_b4_main_id`. Leave the practice app running on port 8169.

### Terminal two · record all ten

```sh
sh tools/help-video/record-b4.sh
```

The script uses local packages and the private account map when present. Otherwise it looks in the sibling `helpvideos` worktree and links the ignored map. It checks both practice logins and stops on the first failed guide. Each take restores the matching snapshot. Never skip the reset.

For a retry after that setup, run the first three lines and only the case commands you need. Use a single language such as `--lang id` to repeat just that screen.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
export HV_BASE=http://127.0.0.1:8169
node run.js office.open-a-role --lang all &&
node run.js office.add-a-candidate --lang all &&
node run.js office.move-a-candidate-on --lang all &&
node run.js office.arrange-an-interview --lang all &&
node run.js office.chase-interview-feedback --lang all &&
node run.js office.send-an-offer --lang all &&
node run.js office.turn-a-candidate-down --lang all &&
node run.js office.publish-a-role --lang all &&
node run.js office.confirm-someone-joined --lang all &&
node run.js office.ask-for-a-hiring-request --lang all
```

### After reviewing all 30 takes

Stop the practice app in terminal one. From the worktree root, use an empty private destination outside the repository.

```sh
cd tools/help-video &&
node catalog.js &&
node export-catalog.js --b4-only &&
sh export-media.sh --b4-only "$HOME/help-video-b4-media"
```

Expect ten folders and 180 files. Each of 30 screen recordings has three voiced videos and three caption files. Earlier recordings need not be on this Mac. The draft command `node tools/help-video/export-catalog.js --prepare-b4` has already run from the root. Use it only for draft preparation.

## What to look for

Each guide starts in **Hiring**. The table gives the shortest route to the result the viewer needs to see. All are wide Back office guides with role `office`, set 10, 1280 × 720 at 1.5 scale, 3–4 chapters and a 60–120 second target. Each step allows at least 4.5 seconds and waits for the longest caption and voice.

| Guide | Screen and reason for using it | Last visible check |
|---|---|---|
| 61 Open a role | Roles → Open a role. The guided form lets Hoa name Minh as the manager for Sales trainer and use the usual settings. | The new role and its request status. |
| 62 Add a candidate | Roles → Sales assistant → Add a candidate. Starting on the role keeps Vy Dao tied to the right job. | Reopen Vy and check the contact details and role. |
| 63 Move a candidate on | Applicants → List → An Bui → Advance. The row identifies the right application. | The stage under An’s name changes to the shortlist. |
| 64 Arrange an interview | Roles → Sales assistant → An Bui → Arrange an interview. The role’s Interviews tab shows the saved appointment. | Next Tuesday at 10 am in Hanoi. Also check 45 minutes and Minh on the panel. |
| 65 Chase feedback | Applicants → List → Linh Vu. The feedback panel identifies the person who still owes a response. | Minh’s late response remains pending and shows one reminder. |
| 66 Send an offer | Roles → Sales adviser → Offers → offer details. Check Nam Do, approval, 18 million VND a month and the start date together. | Marked sent, awaiting a decision. Email is off. |
| 67 Turn a candidate down | Applicants → List → An Bui → Not this time. Record the retail experience reason, leave email unchecked and suggest a personal thank-you call. | The same application shows a closed outcome. The saved reason is checked too. |
| 68 Publish a role | Roles → Sales assistant → Publish → Careers page. This row keeps the action on the practice careers page. | The row is live with a matching link. Other channels stay unchanged. No link is followed. |
| 69 Confirm someone joined | Offers → Ha Vo → confirm arrival. Check the signed Sales coordinator offer and first day before creating the employee. | The confirmed first day on Ha’s record. The employee and joining record must match. |
| 70 Ask to hire | Roles → Raise a hiring request. Minh uses the manager form for Sales planner with a yearly budget of 216 million VND, a target in 30 days and Hoa as interviewer. | The actual confirmation and sign-off status. No approval is assumed. |

## Selector checklist

Use this list when reviewing a recording, including any button found by its translated text. The case files are named after the commands above under `tools/help-video/cases/`.

- All cases use `/bizapp/action-pb_hiring_hub` and `pbhub.hiring.lens.v1`. Check the help button in `.pbhub:not(.pbhub-off) > .pbhub-location` and the Roles ready button `.pbhr-head-actions [data-coach=hi-raise]`.
- Role cards use `.pbhr-card-title` by translated job title, then `.pbhr-role-h1`. Candidate cards use `.pbhr-kc-nm`. Check the name in `.pbhr-cd-id h2` and stage in `.pbhr-cd-sub b`.
- Applicants use `.pbhr-p9-view.on`, the last `.pbhr-p9-view` for List, `.pbhr-p9-tr` by name, `.pbhr-p9-rolechip`, `td:has(.pbhr-p9-stage)` and `.pbhr-p9-who b`. Check the updated stage once `.pbhr-toast` disappears. Dialogs use `.pbim-modal__foot button.primary` inside the active form.
- Both guided forms use `#pbor-f-` followed by `title`, `department_id` with `option:checked`, `country_id` with the Vietnam option and `location`. Check `.pbor .pbgs-nav button.pbgs-btn--pri`, person buttons or inputs by field ID, `.pbor-opt b`, `.pbor-person .pbor-person-t b`, `.pbor-open-copy h3`, `.pbor-open .pbgs-btn--big:enabled` and the confirmation in `.pbor .pbgs-fail` with `h1` and `p`.

| Guide | Additional controls and results to verify |
|---|---|
| 61 | `.pbgs-choice:has(.pbgs-usual)`, `#pbor-f-requested_by_id`, `.pbor-usual` |
| 62 | `.pbhr-role-acts button`, `.modal-dialog:has(.o_field_widget[name=partner_name])`, widgets for `partner_name`, `email_from`, `partner_phone` and read-only `job_id`, `.modal-footer button.btn-primary`, `.pbhr-cd-kv b` |
| 63 | `.pbhr-cd-acts button.primary` and the newly returned stage |
| 64 | `.pbhr-cd-acts button`, `.pbhr-dialog:has(input[type=datetime-local])`, number input, second select, first and last text inputs, `.pbhr-person`, `.pbhr-picked-one`, `.pbhr-cd-x`, `.pbhr-role-tabs [data-help=interviews] svg`, `.pbhr-ivcard .pbhr-ivcard-date` |
| 65 | `.pbhr-p5-in`, `.pbhr-p5-grid tr.is-pending .pbhr-p5-who b`, `.pbhr-p5-wait > span:first-child`, first `.pbhr-p5-wait-acts button` |
| 66 | `.pbhr-role-tabs [data-help=offers]`, `.pbhr-sec .pbhr-cur`, `.pbhr-path-chip` at the offer index, `.pbhr-offer-head .pbim-badge`, `.pbhr-offer-n`, `.pbhr-offer-sub`, `.pbhr-panel-foot button.primary` |
| 67 | `.pbhr-cd-acts .pbhr-no`, `.pbhr-dialog:has(.pbhr-outcomes)`, `.pbhr-outcome.on b`, textarea and unchecked checkbox |
| 68 | `[data-coach=hb-publish]`, `.pbhr-p7-sheet .pbhr-p7-row[data-key=careers]`, `.pbhr-p7-name`, `.pbhr-p7-state`, `.pbhr-p7-note`, `.pbhr-p7-acts button.primary` and `.pbhr-p7-acts a` |
| 69 | `[data-coach=hi-offer-row]` by name, `.pbhr-p9-who-tx b`, `.pbhr-p9-rolechip`, first `.pbhr-p9-pill`, `.pbhr-p6-hero-tx b`, first `.pbhr-p6-hero-acts button`, `.pbhr-p6-dialog input[type=date]`, `.pbhr-drawer-sub` |
| 70 | `#pbor-f-` fields `pb_role_level`, `requirements`, `budget_cost` with its inner input, `pb_target_close_date`, `iv_person_0` and `iv_focus_0` |

Use the pointer on the Interviews icon and Careers action. Enter can activate the selected person or channel instead. Check the captions near the bottom of each form and confirm the last highlight shows the saved result.

## Practice data and safety

One starting state per language covers all ten tasks. Hoa Pham is a recruiter without system administration rights. Minh Tran heads Sales and can request a hire without recruiter access. These account changes apply only to the practice copy. Practice addresses use the reserved sunrise.example domain. Linh’s outstanding feedback dates from the previous Monday. Nam’s offer starts on Monday of the week after next. Ha starts today. Dates use Vietnam time.

The seed checks the database, loopback connection, private port, company, staff and accounts. It rejects connected practice calendars, turns off outgoing mail servers, Hiring mail options, connections and automatic rules, and makes practice letters locally. The local server disables scheduled jobs and points mail at loopback port 1. The Hiring browser blocks other origins and service workers. Calendar events and queued reminders can exist locally. Never enable delivery or process that queue. No signing provider or outside job board is needed.

## Access, matching and product fixes

- **Help videos 19.0.1.7.0** adds Hiring to the library and the existing **Show me how** header control on Roles, Applicants and Offers. Learn uses `hiring` for 61, 68 and 70, and `hiringrole` for the other seven. Earlier office guides retain two screen languages.
- Existing internal access, menu, section, enabled Hiring and `can_open()` checks apply. Recruiter guides need recruiter rights. Adding also needs permission to create candidates. The two stage decisions also allow eligible line managers under the existing move setting. The request guide is for eligible non-recruiters. Candidate and offer access rules are unchanged.
- Added 121 matching examples. Each guide has four English, three Vietnamese and three Indonesian questions. The remaining examples cover refusals, unrelated questions and neighbouring People guides. A new hire request is distinguished from asking a starter for details. The corpus has 757 lines.
- **Hiring 19.0.2.50.4** fixes two misleading confirmations. When candidate email is off, saving an interview no longer claims everyone has an invitation. When offer email is off, the confirmation says the offer was marked sent and email is off. The tests cover both switch positions. No sending, security or pay calculation changes.
- Translated both new messages into Vietnamese and Indonesian. In Indonesian, “How it happens” now reads “Format wawancara” and “Send it to them” reads “Kirim ke kandidat”. The translation test checks those labels. No other missing action label was confirmed in the source review. Email, LinkedIn and Google may appear unchanged. Practice names, places and existing staff job titles can remain in their original language.
- Cosmetic items to check during filming include year-first dates on the offer and contract confirmation, long translated text wrapping, and horizontally scrolling cards or grids. Keep the relevant value in view. “Sent” is still the business status when mail is off. The caption explains this. No visual layout change was made for these items.

## Original offline checks and files

All 54 Python tests, 70 Node tests and five recorder helper suites passed. The new doubles exercised each script in three languages with valid and stale results. Repeat seed simulations covered 31 December 2026, 1 January and 4 January 2027. Dummy exports checked missing screens and tracks, failed and unchecked takes, branding, chapters, duration, repeated preparation and the 180-file export. These checks cannot establish real timing, database behaviour or screen appearance.

```sh
export NODE_PATH="$PWD/../helpvideos/tools/help-video/node_modules"
python3 -B pb_help_videos/tests/office_offline.py
python3 -B tools/help-video/test/b1_fix1.py
python3 -B -m unittest tools/tests/test_backoffice_review.py
for n in 1 2 3 4; do python3 -B "tools/help-video/test/b${n}_seed.py" || exit 1; done
node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js tools/help-video/test/b*.js
node --test pb_hub/tests/js/*.test.mjs pb_hiring/tests/js/*.test.mjs
(cd tools/help-video && node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js)
git diff --check
```

The five helper suites load Playwright and ffmpeg-static through the kit. The sibling worktree supplied the packages. The optional formulas library was absent, so the existing conversion test used its basic fallback. Python compilation, JavaScript and shell syntax, XML, JSON, duplicate translation checks and `msgfmt --check` passed. Existing translation headers warn about missing revision date, translator and language team. No test screenshots were created.

- `tools/help-video/` contains the ten case files, `hiring-story.js`, `hiring-studio.js`, `record-b4.sh`, `seed/b4.sh`, the additive seed in `seed/seed.py`, both READMEs, `scenarios.js`, `run.js`, `reset.sh`, `kit.js`, `office.js`, `export-catalog.js` and `export-media.sh`. Tests changed in `test/{b4-hiring.js,b4_seed.py,export.js,office.js,phone.js}`. Earlier case files and batch seed functions are unchanged.
- `pb_help_videos/` changes cover the manifest, `data/catalog.json`, `videos.py`, `static/src/{office.js,office_logic.js}`, Vietnamese and Indonesian translations and `tests/{offers.tsv,offers.test.cjs,office.test.cjs,office_offline.py,test_videos.py}`.
- `pb_hiring/` changes cover the manifest, `models/{pb_hiring.py,pb_hiring_a3.py}` and Vietnamese and Indonesian translations. The two handover files are here with [the remaining checks](B4_NEEDS.md).
