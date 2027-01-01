# Ten Set-up guides · batch 6

**No new recordings are needed for [Round 3](#round-3).** Keep the existing takes. The recording instructions below are for earlier rounds. No task was replaced. No access policy, payroll calculation or bank processing changed.

## Run 1 fixes · 1 January 2027

[Practice run 1](B6_RUN1_failures.txt) passed eight guides in both languages. The English hand-over also passed in 81.8 seconds.

- **83 · Hand over access, Vietnamese.** Choosing People briefly selects the old control before Access Studio replaces it. The guide tried to scroll to that control before the first caption. The shared category step in `setup-story.js` now waits for the People reply and the new selection to settle. It checks the visible label against the reply before scrolling or starting the caption. The role guide uses the same step.
- **88 · Copy a pay scheme, both languages.** Formula Engine leaves the editor marked as loading behind the scheme picker until a scheme is opened. The picker itself was ready. `cases/office.set-up-a-pay-scheme.js` now waits for the exact `HV_SUNRISE_VN` card and checks the company in the title. For this guide alone, `office.js` ignores the editor placeholder only while its own picker shows a card. The picker’s loading message, other busy controls, pending requests and movement still block recording.

The two new checks in `test/b6-setup.js` simulate the board being replaced and the picker covering the editor. Both passed offline. No product module, version, seed or catalogue change was needed for these fixes. The three corrected takes still need practice verification.

With the same day's practice copies and the private app running, start at the worktree root. Leave the reset enabled. Rebuild the copies as described below if the Vietnam date has changed.

```sh
cd tools/help-video &&
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}" &&
export HV_BASE=http://127.0.0.1:8169 &&
node run.js office.hand-over-access-while-away --lang vi &&
node run.js office.set-up-a-pay-scheme --lang all
```

Check the Vietnamese category caption and the saved hand-over or approval message. On both pay screens check the company, original code, new draft code and matching pay item counts. Review all 20 takes before the batch export.

## Prepare and record

Use the [private practice setup](../../../tools/help-video/seed/README.md) and two terminals at the worktree root. Prepare fresh English and Vietnamese office copies named `hv_office_seeded` and `hv_office_seeded_vi` with the matching practice files. Rebuild them if the Vietnam date changes. Stop the practice app. Leave the private database engine on 127.0.0.1 port 5544. Keep scheduled jobs, outside connections and mail off.

Set `HV_PASSWORD` privately in terminal one. The ignored login map needs Hoa's practice login. Use the recording Mac with the local browser packages and the Samantha, Linh and Damayanti voices.

### Terminal one · build and compare both copies, then serve

```sh
sh tools/help-video/seed/b6.sh en &&
sh tools/help-video/seed/b6.sh vi &&
sh tools/help-video/seed/b6.sh serve
```

These commands replace only the disposable `hv_demo` and the two B6 snapshots. Each language must print two identical `HV SEED OK` lines including IDs before saving `hv_b6_main` or `hv_b6_main_vi`. Leave the app running at `http://127.0.0.1:8169`. The script pins the app to `hv_demo`, disables scheduled jobs and points outgoing mail at a closed local port.

There is one starting point per language. The seed checks the practice company, staff, calendar connections and Hoa's access. It sets up only the practice login for the editors, checks Vy Ho and the attendance role, and confirms there are no hand-overs in the People category. It finds or creates Linh Dao by login without sending a password link. It checks the published pay route, active practice scheme and generic bank layout. It finds or creates the welcome letter by name and type and checks the name field. The keys stay the same across a month change.

### Terminal two · record all ten

```sh
sh tools/help-video/record-b6.sh
```

The wrapper checks the private login map, uses local packages or the sibling `helpvideos` worktree and stops at the first failed guide. Each take restores its own language snapshot. Expect 20 takes, English and Vietnamese screens only. Each supports English, Vietnamese and Indonesian speech and captions. All are Back office, role `office`, set 12, wide 1280 × 720 at 1.5 scale, three chapters and a target of 60–120 seconds.

For a retry, use the first three lines and only the affected command. Replace `all` with `en` or `vi` for one screen. Keep the reset enabled.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
export HV_BASE=http://127.0.0.1:8169
node run.js office.give-someone-access --lang all
node run.js office.hand-over-access-while-away --lang all
node run.js office.change-a-sign-in --lang all
node run.js office.change-who-approves-something --lang all
node run.js office.update-company-details-and-logo --lang all
node run.js office.set-up-shifts-and-working-weeks --lang all
node run.js office.set-up-a-pay-scheme --lang all
node run.js office.update-an-insurance-rate --lang all
node run.js office.change-a-letters-wording --lang all
node run.js office.set-up-the-bank-file --lang all
```

### After reviewing all 20 takes

Stop the practice app. Start at the repository root and choose a fresh private destination outside the repository.

```sh
cd tools/help-video &&
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}" &&
node catalog.js &&
node export-catalog.js --b6-only &&
sh export-media.sh --b6-only "$HOME/help-video-b6-media"
```

Expect ten folders, 60 MP4 files and 60 VTT files. Earlier recordings are unnecessary. `node tools/help-video/export-catalog.js --prepare-b6` has already prepared the draft rows. Never publish those rows as finished recordings.

## Where to find each task and what proves it worked

The scripts start directly on the named action. Use the top search for the named screens, or the menu path below. For 82–84 use **Access & delegation** to open Access Studio. From People → Access, choose **Open Access Studio**. The embedded view keeps four tabs and the full view has seven. Use People & assignments to give a role, never Screens.

All selectors still need a running browser check. The table lists the main targets. The ten scripts named above, `setup-story.js` and `leave-story.js` contain the full selectors, including translated and data-dependent matches. Check each one in both languages. Common Access targets are `.pbva-studio-scope select`, `[data-coach="ac-tabs"] .pbva-tab`, `.pbva-plist > select`, `.pbva-plist-search input`, `.pbva-personrow`, `.pbva-pass-id h3` and `.pbva-pass-sub`.

| Guide | Screen and reason | Targets and result to check |
|---|---|---|
| 82 · Give someone access | Access Studio → People → People & assignments. Choose one attendance role for Vy Ho. | **Give a role**, `.pbva-pickable`, `.pbva-modal` and `.pbva-passrole-tx`. Check Vy and the saved role, or the pending request. |
| 83 · Hand over access | Access Studio → People → Delegation. Cover one role for seven days starting today. | `.pbva-empty button.primary`, `.pbva-pick`, `.pbva-pickable`, `.pbva-chip.is-on` and `.pbva-two input[type=date]`. Check Hoa, Vy and both dates on `.pbva-hand--active`, or the pending request. |
| 84 · Change a sign-in | Access Studio → People & assignments → Vy Ho. Show the password link without sending it. | `.pbva-desk-acts`, **Change sign-in**, `#pbva-new-login` and `.pbva-check`. Leave the name search unchanged and check `vy.ho@sunrise.example` in both the selected row and the header. |
| 85 · Change who approves a pay run | Approval Matrix → pay run. Edit the first reviewer in a draft. Leave approvals keep their own guide. | `.pbam-row`, `.pbam-bhead`, `.pbam-pstep`, `.pbam-chip-act`, `.pbam-pick`, `.pbam-search`, `.pbam-prow` and `.pbam-df .primary`. Confirm Linh Dao in `.pbam-resolved .pbam-pname`, a new draft revision and the unchanged published route. |
| 86 · Company details and logo | Your company. Use the payslip preview to check the changes together. | `.pbco-grid input.pbco-in`, `.pbco-pick`, `.pbco-file`, `.pbco-logo__box` and `.pbco-top button.primary`. Check the saved fictional logo in `.pbco-head__logo` and the name, street and city in `.pbco-head__id`. |
| 87 · Set up a shift | Workforce → Workforce setup → shifts. Make a reusable morning shift without assigning anyone. | `.pbgs-step`, `.pbws-starters` or `.pbws-starters-c`, `.pbws-shift[data-shift=new]`, time fields, `.pbws-f-brk` and `.pbws-btn--pri`. Check `.pbws-nm-t` and `.pbws-sum`. From 07:00 to 15:30 less a 30-minute break gives eight paid hours. |
| 88 · Copy a pay scheme | Formula Engine → scheme cards. Start a draft from the active monthly scheme. | `.pbfs-cfgsw .cs-title`, `.cs-card` for `HV_SUNRISE_VN`, `.cs-card-actions` and **Clone**. Compare the codes and the first component counts in `.cs-metric`. Check `.cs-state.draft` and the active original. |
| 89 · Update an insurance rate | Statutory → new policy. Use a practice rate starting in 30 days. | `[data-coach=st-new]`, `.pplw-sec`, `[data-coach=st-newpolicy-date]`, `.pplw-row2` and `.pplw-foot .primary`. Check the employee example, unchanged employer share and the created name or pending reference in `.pplw-result`. |
| 90 · Change a letter | Documents → Sunrise welcome letter. Edit the heading and second paragraph while keeping the name field. | `article.pbds-card`, `.pbds-card-t h3`, `.pbds-lang-tab`, `.pbds-subject-in`, `.pbds-ed-body` and `.pbds-dz-top button.primary`. Check `.pbds-savestate` and the saved wording. Do not send a letter. |
| 91 · Set up the bank file | Bank layouts → Generic CSV → Make our own copy. Keep the original available. | `.pbbl-row`, `.pbbl-detail-h .acts`, `fieldset.pbbl-card` and `.pbbl-col`. Check **Sunrise CSV** in `.pbbl-row.on`, the semicolon separator and first heading **Row**. No bank account, payment or transfer is needed. |

For 82 and 83 the script checks the exact waiting message in `.o_notification_content` against the pending request if another person must approve it. For immediate saves it closes the success notice and checks the result. Confirm no Learn card, notification or caption covers the next control. Review the [Access Studio and wording findings](B6_NEEDS.md) before approving the takes.

## Help and permissions

**Show me how** follows the active editor, including embedded views. Check it on the full screen and in the relevant hubs and Settings panels. Settings home should have no Set-up guide. Check the compact button, focus, drawers, last item and captions on desktop, laptop, tablet and phone. Check labels and contrast against an existing Payobook screen.

The catalogue, suggestions and media checks use the screen permissions. Test a permitted editor and an employee, manager, HR officer and payroll officer missing each required permission. A full internal user who can open personal delegation may see that guide without being an access manager. Check locked actions too. The 105 added matching examples cover three languages and distinguish pay runs from leave. Learn links use `access` for 82–84, `matrix` for 85, `formula` for 88, `statutory` for 89 and `docstudio` for 90. No close station was used for 86, 87 or 91.

## Files and offline checks

- `pb_help_videos/` · `__manifest__.py`, `data/catalog.json`, `videos.py`, `i18n/{vi_VN,id_ID}.po`, `static/src/{office.js,office_logic.js,office.scss}` and `tests/{office.test.cjs,offers.test.cjs,offers.tsv,office_offline.py,test_videos.py}`.
- `tools/help-video/` · the ten `cases/office.*.js` files listed in the retry commands, `setup-story.js`, `seed/{b6.sh,seed.py,README.md}`, `record-b6.sh`, `reset.sh`, `run.js`, `kit.js`, `office.js`, `office-cue.js`, `export-catalog.js`, `export-media.sh`, `README.md` and `test/{b6-setup.js,b6_seed.py,b5-leave.js,export.js,office.js,phone.js}`.
- `docs/handovers/helpvideos/` · this report and `B6_NEEDS.md`.

After the run 1 fixes, 108 JavaScript tests, 30 offline help tests, 28 seed tests, 17 review tests and the five recorder helper checks below passed. The helper checks load Playwright and ffmpeg-static from the local packages. The case tests simulate the screens. They cannot measure the finished recordings.

```sh
export NODE_PATH="$PWD/../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
python3 -B pb_help_videos/tests/office_offline.py
python3 -B -m unittest discover -s tools/help-video/test -p 'b*.py'
python3 -B -m unittest tools/tests/test_backoffice_review.py
node --test pb_help_videos/tests/*.cjs tools/help-video/test/b*.js tools/help-video/test/export.js
(cd tools/help-video && node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js)
```

Also checked Python, JavaScript and shell syntax, XML action tags, JSON, both translation files, stylesheet compilation and whitespace. The translation checker reported existing missing header details for revision date, translator and language team. Earlier seed helpers and the first 81 rows match the starting revision. The original script work used offline checks only. The orchestrator ran the practice recordings separately. No test screenshots remain.

## Check fixes

Rebuild both practice copies before the next recording. Use these changes in the same worktree as the [independent check](B6_FIX_ROUND_CHECK.md). Keep the ten unaffected takes. The earlier Run 1 section is history.

### What changed

| Item | Change and files | Verification |
|---|---|---|
| 1 · Shift patterns | `pb_help_videos/videos.py` now separates patterns and rotations from a single shift. The previous filter removed every older guide when any Set-up term matched. Only conflicting pay-run and shift actions are filtered now. | Checked all existing multiword titles, search phrases and the full `tests/offers.tsv` list. Added English, Vietnamese and Indonesian examples. `tests/office_offline.py` checks planners with and without Set-up access and denies the pattern guide without planning permission. |
| 2 · Letter access | `tools/help-video/export-catalog.js` and `pb_help_videos/data/catalog.json` now use the internal account group. The existing Documents check requires write access to letter templates. No optional hiring group is required. | Tested listing, current-screen help, suggestions and private media with write access granted and refused, including a hiring administrator and a copy without Hiring. Locked screens and portal accounts stay excluded. |
| 3 · Company toolbar | `pb_settings/static/src/scss/company_profile.scss` lets the toolbar wrap, removes the spacer on narrow screens and lets the heading shrink. **Show me how** keeps its round 44 × 44 px size. | The style test covers the reported 369 px of controls in a 330 px bar. Compiled the company and help styles together. Still measure the button and check for sideways scrolling at 390 px with saved and unsaved changes. |
| 4 · Second hand-over | `biz_access/static/src/xml/access_studio.xml` adds **Hand my access over** when the Delegation list has entries. The empty list keeps its existing button. Both use `openDelegate`. Taking back expired access is still restricted. | `tools/tests/test_access_studio_ui.cjs` opens the same dialog for past and active entries in the full and embedded views. The empty view still has one button. Guide 83 starts there, so its action and position are unchanged. |
| 5 · Sign-in | `biz_access/static/src/js/access_studio.js` updates the matching login in both list copies from the refreshed person. `office.change-a-sign-in.js` checks the row and header without typing another search. | The simulated save kept the search and every other login intact. The case test rejects an old list address even when the header is correct. |
| 6 · Give a role | `office.give-someone-access.js` and `setup-story.js` finish the role lookup and category change before capture. The recorder prepares all three voices in advance for both possible endings. Button names are still read from the screen. | Compared the previous caption files. The Vietnamese first cue started at 9.294 seconds versus 3.041 in English. Later delays also occur on fixed text. See the timing check below. |
| 7 · Company details | `office.update-company-details-and-logo.js` enters Hà Nội in City, then checks the save request and reads the city back. The B6 seed clears only the practice company’s stock logo so the English placeholder image does not appear. | Case tests check the city field and saved profile. Seed tests preserve a custom logo. |
| 8 · Pay configuration | `seed/seed.py` adds a separate employee code at the end of the B6 practice configuration. Pay inputs need an identity column. No pay formula changes. `office.set-up-a-pay-scheme.js` uses the visible Payroll configurations, Operational schemas, VN, VND, Regular and components labels in the recording language. | The seed requires zero errors. The case checks both cards and both validation results, then compares the count of components. Tests reject a faulty copy, a non-draft copy and a seed with errors. |
| 9 · Company cars | `pb_help_videos/videos.py` excludes vehicle requests from company profile help. | Added negative English, Vietnamese and Indonesian examples in `offers.tsv`, including “update company car details”. |
| 10 · Translations | Added or corrected Vietnamese and Indonesian screen labels in the five screen modules below. Changed literal text inside expressions to translatable labels. The role, hand-over and pay captions use the translated screen names. Save and other button captions use the live wording. | Checked each requested label, translation source and placeholder count, including the hint count and the new **Sao chép** button. The approval editor displays translated default names and preserves custom names and saved text. No requested label was skipped. |

### Product versions and files

Each version is in its module’s `__manifest__.py`. The five screen modules use `i18n/vi_VN.po` and `i18n/id_ID.po`. The Indonesian Statutory file is new. Screen paths below start at `static/src/`.

| Module | Version | Main files |
|---|---|---|
| `pb_help_videos` | `19.0.1.9.1` | `videos.py`, `data/catalog.json`, `tests/offers.tsv`, `tests/office_offline.py` |
| `biz_access` | `19.0.1.15.2` | `js/access_board.js`, `js/access_studio.js`, `xml/access_board.xml`, `xml/access_studio.xml` |
| `pb_settings` | `19.0.1.22.13` | `js/company_profile.js`, `xml/company_profile.xml`, `scss/company_profile.scss` |
| `pb_approval_config` | `19.0.1.18.10` | `js/builder.js`, `xml/builder.xml` |
| `pb_statutory` | `19.0.1.5.6` | `xml/statutory_wizards.xml` |
| `pb_formula_studio` | `19.0.1.218.6` | `js/formula_studio.js`, `xml/studio.xml` |

The helper, exporter, seed and case files above are under `tools/help-video/`. Its updated tests are `test/b1-retries.js`, `test/b6-setup.js`, `test/b6_seed.py` and `test/b6-check.js`. The loan test now allows the role guide to prepare speech too. No earlier case or seed changed.

### Offline results and timing

All 116 JavaScript tests and 76 Python tests passed. The five recorder helper checks and the separate Access Studio simulation also passed. The simulation used cached jsdom with XML name validation supplied by xmlchars because the separate validator package was unavailable. XML was independently parsed with lxml. JavaScript, Python, JSON, translation and stylesheet checks passed. The app, database and recorder were not run for this fix round. The standalone browser check could not start, so the actual phone layout still needs verification. No screenshots were created.

No wait for an English button was found. The two role takes have 11 cues with similar reading times. The old recorder prepared speech for each cue while it waited for the screen. The old report did not log those times separately, so the exact share of machine load, speech and screen delays is unknown. Both endings now have matching prepared lines in all three languages. The new `run.json` records `beforeCue`, `voice`, `screen` and `display` times per cue. Compare the new Vietnamese length and first cue with the 77-second English take. Inspect any remaining gap over four seconds. Reading times, outline checks and approval checks remain in force.

### Ten replacement takes

Use the private password and fresh office copies described above. From the root in terminal one, with the practice app stopped, run

```sh
sh tools/help-video/seed/b6.sh en &&
sh tools/help-video/seed/b6.sh vi &&
sh tools/help-video/seed/b6.sh serve
```

Check the two matching seed results per language. Use terminal two from the root. Keep reset enabled. These are the only replacement takes needed.

```sh
cd tools/help-video &&
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}" &&
export HV_BASE=http://127.0.0.1:8169 &&
node run.js office.give-someone-access --lang vi &&
node run.js office.hand-over-access-while-away --lang vi &&
node run.js office.change-a-sign-in --lang all &&
node run.js office.change-who-approves-something --lang vi &&
node run.js office.update-company-details-and-logo --lang all &&
node run.js office.set-up-a-pay-scheme --lang all &&
node run.js office.update-an-insurance-rate --lang vi
```

Keep both screens for 87, 90 and 91 and the English screens for 82, 83, 85 and 89. For 83 the practice take uses the original empty list and ends on the pending request. The new button appears only after a hand-over is listed. Check that case separately with an existing entry. Review the 20 takes together, then follow the batch-only export instructions above with a fresh destination. The three findings left unchanged are in [B6_NEEDS.md](B6_NEEDS.md).

## Round 2

The screen code already marked all nine labels for translation. When the server read the Vietnamese and Indonesian files, the module templates dropped eight labels. They also listed “Payroll check” only for the server. The browser now receives all nine labels. No translations were removed or skipped.

- **85 · Change who approves a pay run.** `pb_approval_config` **19.0.1.18.11**. In `i18n/pb_approval_config.pot`, added the pay run title, draft version, version comparison and “Who sent it?” from `builder.js` and `builder.xml`. Added the browser reference for “Payroll check” and kept its server reference.
- **86 · Company details and logo.** `pb_settings` **19.0.1.22.14**. In `i18n/pb_settings.pot`, added “Save changes”, “Saving…”, “Your logo” and “not filled in” from `company_profile.xml` and `company_profile.js`. Both version changes are in the modules’ `__manifest__.py` files.

The unchanged `test_t1_every_entry_readable` passed offline with the five local modules. The source extractor and browser translation reader matched all 32 labels in each language, including those in `biz_access`, `pb_statutory` and `pb_formula_studio`. All 24 batch JavaScript tests and two seed tests passed. The new `tools/help-video/test/b6-templates.js` checks both templates. All ten language files passed `msgfmt --check` with only existing Indonesian header warnings. The practice app, database and recorder were not run in this round.

With the practice app stopped and the private login set, rebuild the Vietnamese copy and start the practice app from the worktree root.

```sh
sh tools/help-video/seed/b6.sh vi &&
sh tools/help-video/seed/b6.sh serve
```

From the root in a second terminal, record these two takes. Keep all other takes and use the batch export instructions above after review.

```sh
cd tools/help-video &&
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}" &&
export HV_BASE=http://127.0.0.1:8169 &&
node run.js office.change-who-approves-something --lang vi &&
node run.js office.update-company-details-and-logo --lang vi
```

## Round 3

1. **Search · `pb_help_videos` 19.0.1.9.2.** In `videos.py`, plural searches for shifts and working weeks now find the setup guide. Shift patterns still lead to the pattern guide. Added 14 examples in English, Vietnamese and Indonesian to `tests/offers.tsv`. Extended `tests/office_offline.py` to check pattern searches with and without setup access.
2. **Approvals · `pb_approval_config` 19.0.1.18.12.** In `static/src/js/builder.js` and `static/src/xml/builder.xml`, the Name box reads the typed value. The box, heading and step title save a changed name once when the user leaves the field or presses Enter. Leaving a translated default untouched preserves the stored name.
3. **Delegation · `biz_access` 19.0.1.15.4.** In `static/src/js/access_board.js`, `static/src/xml/access_board.xml` and both language files, date ranges and start dates without an end date now use Vietnamese or Indonesian wording. In `static/src/xml/access_studio.xml` and `static/src/scss/access_studio.scss`, the hand-over bar has the same 12 px gap as the cards. All three versions are in the respective `__manifest__.py` files.
4. **Access Studio test.** `tools/tests/test_access_studio_ui.cjs` now reports a skip when the documented `NODE_PATH` lacks jsdom. To run it with an existing installation, set `STUDIO_NODE_MODULES` to the folder containing jsdom. An invalid explicit path or a broken installation still fails.

**Offline checks.** 119 JavaScript and 76 Python tests passed. Only the Access Studio simulation skipped because jsdom was unavailable. The checks in `tools/help-video/test/b6-check.js` covered name edits, unchanged translations, date wording and the gap without jsdom. The translation reader loaded both date formats in both languages. The XML, stylesheets and language files passed validation with existing Indonesian header warnings. No app, database or recorder was run. The remaining wording issues are listed in [B6_NEEDS.md](B6_NEEDS.md).

**Recordings.** Keep every take. Guide 83 points to the dates without quoting the separator. Guide 85 changes a reviewer without renaming the flow. No caption names a changed label.
