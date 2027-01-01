# Ten Set-up guides · batch 6

**Keep the 17 passing takes and retry three.** Guides 82–91 remain drafts in the catalogue until the reviewed recordings are exported. The first 81 catalogue entries are unchanged. No task was replaced. Only **pb_help_videos** changed, from **19.0.1.8.3** to **19.0.1.9.0**. No change to product permissions, access policy, pay calculations or bank processing.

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
| 84 · Change a sign-in | Access Studio → People & assignments → Vy Ho. Show the password link without sending it. | `.pbva-desk-acts`, **Change sign-in**, `#pbva-new-login` and `.pbva-check`. Search again and check `vy.ho@sunrise.example` in both the selected row and the header. |
| 85 · Change who approves a pay run | Approval Matrix → pay run. Edit the first reviewer in a draft. Leave approvals keep their own guide. | `.pbam-row`, `.pbam-bhead`, `.pbam-pstep`, `.pbam-chip-act`, `.pbam-pick`, `.pbam-search`, `.pbam-prow` and `.pbam-df .primary`. Confirm Linh Dao in `.pbam-resolved .pbam-pname`, a new draft revision and the unchanged published route. |
| 86 · Company details and logo | Your company. Use the payslip preview to check the changes together. | `.pbco-grid input.pbco-in`, `.pbco-pick`, `.pbco-file`, `.pbco-logo__box` and `.pbco-top button.primary`. Check the saved fictional logo in `.pbco-head__logo` and the name and street in `.pbco-head__id`. |
| 87 · Set up a shift | Workforce → Workforce setup → shifts. Make a reusable morning shift without assigning anyone. | `.pbgs-step`, `.pbws-starters` or `.pbws-starters-c`, `.pbws-shift[data-shift=new]`, time fields, `.pbws-f-brk` and `.pbws-btn--pri`. Check `.pbws-nm-t` and `.pbws-sum`. From 07:00 to 15:30 less a 30-minute break gives eight paid hours. |
| 88 · Copy a pay scheme | Formula Engine → scheme cards. Start a draft from the active monthly scheme. | `.pbfs-cfgsw .cs-title`, `.cs-card` for `HV_SUNRISE_VN`, `.cs-card-actions` and **Clone**. Compare codes and `.cs-metrics`. Check `.cs-state.draft` and the active original. |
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

Also checked Python, JavaScript and shell syntax, XML action tags, JSON, both translation files, stylesheet compilation and whitespace. The translation checker reported existing missing header details for revision date, translator and language team. Earlier seed helpers and the first 81 rows match the starting revision. No app, database, Chrome walkthrough, recorder, real export, commit, push or deployment was run. No test screenshots remain.
