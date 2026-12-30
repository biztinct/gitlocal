# Hiring videos · batch 4

Ten scripts are ready for their first practice run. All ten have English, Vietnamese and Indonesian screens, speech and captions. The earlier 60 catalogue entries match the original exactly. Entries 61–70 have no published tracks or durations. No app, database, recorder or browser ran here. No commit, push or deployment was made.

## Run the batch

Use the private Mac setup in [the seed guide](../../../tools/help-video/seed/README.md). Start both terminals in the root of `hv-batch4`. Stop the practice app and leave the private database engine running on 127.0.0.1 port 5544. These commands replace the disposable `hv_demo` and the named practice snapshots. Keep the matching local file store. Never use customer data or a connected copy.

Prepare today's `hv_office_seeded`, `hv_office_seeded_vi` and `hv_seeded_id` first. Use the same Vietnam date for preparation and recording. If midnight passes, rebuild for the new date. Set the private `HV_PASSWORD` in terminal one. Check that the ignored login map has both Hoa and Minh and that the Mac has Samantha, Linh and Damayanti installed. Keep all external connections and scheduled jobs off.

### Terminal one · build, compare and serve

```sh
sh tools/help-video/seed/b4.sh en &&
sh tools/help-video/seed/b4.sh vi &&
sh tools/help-video/seed/b4.sh id &&
sh tools/help-video/seed/b4.sh serve
```

The Indonesian command first makes `hv_office_seeded_id` with `HV_SCREEN=id HV_OFFICE=1`. Each language refreshes Hiring and Help videos on the disposable copy. The script compares two complete `HV SEED OK` lines including IDs before saving each snapshot. Expect `hv_b4_main`, `hv_b4_main_vi` and `hv_b4_main_id`. Leave the practice app running on port 8169.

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

## Selectors to check on the first run

These were checked against source and test doubles only. Verify all of them in each language, including any button found by its translated text. The case files are named after the commands above under `tools/help-video/cases/`.

- All cases use `/bizapp/action-pb_hiring_hub` and `pbhub.hiring.lens.v1`. Check the help button in `.pbhub:not(.pbhub-off) > .pbhub-location` and the Roles ready button `.pbhr-head-actions [data-coach=hi-raise]`.
- Role cards use `.pbhr-card-title` by translated job title, then `.pbhr-role-h1`. Candidate cards use `.pbhr-kc-nm`. Check the name in `.pbhr-cd-id h2` and stage in `.pbhr-cd-sub b`.
- Applicants use `.pbhr-p9-view.on`, the last `.pbhr-p9-view` for List, `.pbhr-p9-tr` by name, `.pbhr-p9-rolechip`, `.pbhr-p9-stage` and `.pbhr-p9-who b`. Check the updated stage once `.pbhr-toast` disappears. Dialogs use `.pbim-modal__foot button.primary` inside the active form.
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

## Offline checks and files

All 54 Python tests, 70 Node tests and five recorder helper suites passed. The new doubles exercised each script in three languages with valid and stale results. Repeat seed simulations covered 31 December 2026, 1 January and 4 January 2027. Dummy exports checked missing screens and tracks, failed and unchecked takes, branding, chapters, duration, repeated preparation and the 180-file export. These checks cannot establish real timing, database behaviour or screen appearance.

```sh
export NODE_PATH="$PWD/../helpvideos/tools/help-video/node_modules"
python3 -B pb_help_videos/tests/office_offline.py
python3 -B -m unittest tools/tests/test_backoffice_review.py
for n in 1 2 3 4; do python3 -B "tools/help-video/test/b${n}_seed.py" || exit 1; done
node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js tools/help-video/test/b*.js
(cd tools/help-video && node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js)
git diff --check
```

The five helper suites load Playwright and ffmpeg-static through the kit. The sibling worktree supplied the packages. The optional formulas library was absent, so the existing conversion test used its basic fallback. Python compilation, JavaScript and shell syntax, XML, JSON, duplicate translation checks and `msgfmt --check` passed. Existing translation headers warn about missing revision date, translator and language team. No test screenshots were created.

- `tools/help-video/` contains the ten case files, `hiring-story.js`, `hiring-studio.js`, `record-b4.sh`, `seed/b4.sh`, the additive seed in `seed/seed.py`, both READMEs, `scenarios.js`, `run.js`, `reset.sh`, `kit.js`, `office.js`, `export-catalog.js` and `export-media.sh`. Tests changed in `test/{b4-hiring.js,b4_seed.py,export.js,office.js,phone.js}`. Earlier case files and batch seed functions are unchanged.
- `pb_help_videos/` changes cover the manifest, `data/catalog.json`, `videos.py`, `static/src/{office.js,office_logic.js}`, Vietnamese and Indonesian translations and `tests/{offers.tsv,offers.test.cjs,office.test.cjs,office_offline.py,test_videos.py}`.
- `pb_hiring/` changes cover the manifest, `models/{pb_hiring.py,pb_hiring_a3.py}` and Vietnamese and Indonesian translations. The two handover files are here with [the remaining checks](B4_NEEDS.md).
