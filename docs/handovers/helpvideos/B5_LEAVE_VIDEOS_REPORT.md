# Leave help videos · batch 5

**Ten scripts are ready for a practice run.** The catalogue contains 70 unchanged guides and 10 drafts. The drafts have no duration or tracks and stay hidden until the recordings pass export and the media is available. No app, database, browser, recorder or speech engine was run. No commit, push or deployment was made.

**One substitution.** The back-office queue has no supported way to shorten or cancel approved leave. Guide 76 covers downloading leave records. The refusal guide uses **Approvals** so the reason goes with the decision. See [the screen findings and remaining checks](B5_NEEDS.md).

## Record on the private practice Mac

Start both terminals at the worktree root. Use the [practice setup](../../../tools/help-video/seed/README.md) to prepare today's English and Vietnamese office copies, `hv_office_seeded` and `hv_office_seeded_vi`. Use the same Vietnam date for preparation and recording. Rebuild the copies after a date change. Keep the matching practice file store. Stop the practice app and leave the private database engine running on 127.0.0.1 port 5544.

Use only the disconnected practice company and invented people. Keep mail, calendar connections, scheduled jobs and external integrations off. Set the private `HV_PASSWORD` in terminal one. The ignored login map needs Hoa's practice login. The recording Mac needs the existing browser tools and the Samantha, Linh and Damayanti voices.

### Terminal one · seed, compare, save and serve

These commands replace the disposable `hv_demo` and the two Leave snapshots. They do not change the source copies.

```sh
sh tools/help-video/seed/b5.sh en &&
sh tools/help-video/seed/b5.sh vi &&
sh tools/help-video/seed/b5.sh serve
```

The script refreshes the Hub, Time Off, Leave set-up and Help videos packages on the practice copy. Each language must print two identical complete `HV SEED OK` lines, including IDs, before its snapshot is saved. Expect `hv_b5_main` and `hv_b5_main_vi`. Leave the app running on 127.0.0.1 port 8169. The seed checks the actual database, connection, practice company, staff, officer, permissions, dates, approval seat, calendar entries and remaining allowance. The local mail destination is a closed loopback port.

There is one starting point per language. The seed checks the original open-ended grants for Lan, Mai and Minh and never adds another annual grant at New Year. Lan's original 12 annual days cover the three days taken earlier. January 2027 adds approved annual leave for Lan on 5 and 19 January and waiting requests for Mai on 8 and 22 January. The dates move with the month. The seed checks the calendar through Hoa's account. Her assigned sick leave request is on the third Thursday of the next month. Filing annual leave uses Thursday of the next week. The new holiday uses the first Friday in December of the displayed year. All examples reset between takes.

### Terminal two · record all ten

```sh
sh tools/help-video/record-b5.sh
```

The wrapper checks the private login map, uses local packages or the sibling `helpvideos` worktree and stops on a failed guide. Every take restores the right snapshot. Expect 20 pictures, English and Vietnamese only. Each has English, Vietnamese and Indonesian voice and captions. Each story uses the Back office group, role `office`, set 11, wide 1280 × 720 at 1.5 scale, three to six chapters and a 60–120 second recording limit.

For individual retries after the wrapper has checked the map, run the setup lines below, then only the command you need. Substitute `--lang en` or `--lang vi` to retry one screen. Always reset.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
export HV_BASE=http://127.0.0.1:8169
node run.js office.apply-leave-for-someone --lang all
node run.js office.check-a-leave-balance --lang all
node run.js office.see-who-is-off --lang all
node run.js office.add-leave-days --lang all
node run.js office.refuse-a-leave-request --lang all
node run.js office.download-leave-records --lang all
node run.js office.add-public-holidays --lang all
node run.js office.change-who-approves-leave --lang all
node run.js office.add-a-kind-of-leave --lang all
node run.js office.set-leave-rules-for-a-group --lang all
```

### After reviewing all 20 takes

Stop the practice app. From the worktree root use a fresh, empty private destination outside the repository.

```sh
cd tools/help-video &&
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}" &&
node catalog.js &&
node export-catalog.js --b5-only &&
sh export-media.sh --b5-only "$HOME/help-video-b5-media"
```

Expect ten folders with 60 voiced videos and 60 caption files. No previous recordings are needed for this batch export. The draft command `node tools/help-video/export-catalog.js --prepare-b5` has already run. It preserves earlier rows and completed takes.

## What to check in each guide

Every selector below was checked against source only. The full locators are in the matching `tools/help-video/cases/office.*.js` files and `leave-story.js`. Recheck all of them on both screens, including the spelling of the live labels. The five Time Off stories start on the Workforce overview and use the real tabs. The shared starting checks use `#pbto-tab-overview.on`, `wf-tabs`, `wf-leave-filters` and the optional `wf-needs` dock.

| Guide | Where to go and why | Targets and final check |
|---|---|---|
| 71 · Apply for someone | Workforce → Time Off → Apply for leave. Use the employee picker to file one day for Lan. | `.pbto-hero`, `.emp-opt`, `.kc button`, `.ap-form`, `.ap-stack`, `.pbto-apply .m-f`, `.q-card`. Check the saved employee, dates, one day and waiting state. |
| 72 · Check a balance | Time Off → Balances → Lan. The drawer explains the total and each deduction. | `.pbto-scope`, `.pbto-bal tr.click`, `.lcard`, `.g2`, `.rec`. Match the last deduction's running total to the annual record. |
| 73 · Who is off | Time Off → Leave calendar → By person. Filter to people with leave, then open Lan. | `.cal-month`, `.pbto-wall .vt`, `.wall .cnt`, dated `td.lv`, `button.who`, `.sent .st.validate`. Match month, employee, approved cell, request ID and dates. |
| 74 · Add days | Time Off → Leave records → Change a balance. Preview a one-day addition and explain it. | `.recs .panel-h`, `.pbto-change` picker, direction, amount, reason, preview and footer. Read back the balance and compare the signed change in `td.pos`. |
| 75 · Refuse a request | Workforce → Approvals → Lan's assigned sick leave → Turn it down. This drawer records the reason for the sender. | `.pbam-req.is-mine`, `.pbam-dh`, `ai-sendback`, `ai-turndown`, `.pbam-modalbox`, `.pbam-mf`, `.pbam-decisions`. Match the refusal, reason and original leave ID. |
| 76 · Download records | Time Off → Leave records → Every entry → Download. Compare the two sheets before sharing. | `.recs .yr`, `.seg`, `table.entries`, `.panel-h`. Check both row counts, no truncation, file name, workbook signature and every downloaded byte against the response. End on Lan's entry. |
| 77 · Add a public holiday | Leave set-up → Holidays → Vietnam → Change holidays → Add a day. This opens the editable calendar. | `ls-rail`, `.pblsu-hol`, `.pbhd-year`, `.pbto-hol`, `.pbhd-form`, `.pbim-modal__foot`, `.hl`. Read back one public day with the chosen name and date. |
| 78 · Change approvers | Leave set-up → Kinds of leave → Annual leave. The row saves a new route for that kind. | `.pblk-row`, visible `.pblk-pathsel`, drawer heading and path selector. Reopen and verify manager followed by HR. |
| 79 · Add a kind | Leave set-up → Kinds of leave → Add a kind. Save Study leave switched off for review. | `.pblk-head-actions`, `.pblk-drawer` names, country, units, route, pay and Save. Check all three names, country, day unit and inactive badge. |
| 80 · Group rules | Leave policies → Add a policy. Make a full-time group draft without applying it to staff. | `.pblp-home`, named fields for group, country, start date, full-time switch and source, `.pbgs-nav`, `.pbgs-big`, `carry_cap`, `.pbgs-steps`. Revisit and read back 14 days and draft status. |

Open **Leave set-up** from Workforce settings or search. The recorder uses its standalone address `/bizapp/leave-set-up` and `/bizapp/leave-policies` for the policies board. All other guides open `/bizapp/action-pb_workforce` with the relevant section selected. The scripts read named actions from the screen, scroll after focus, avoid marked help labels, move captions above low controls and finish with visible evidence. The recorder still checks outlines at 35% and 85%, errors, branding and unexpected overlays.

## Product changes

Only **pb_help_videos** changed, from **19.0.1.7.1** to **19.0.1.8.0**. No changes to leave, approval, payroll or training logic. No customer roles or permissions were changed.

- **Learning → Help videos** opens **Help → Help videos**. The optional button attaches to the active Learning header only when the permitted list contains an office video. No training package import or installation is required. It uses the shared ghost button, play icon and existing translations **Video hướng dẫn** and **Video panduan**. Calculated text contrast is 8.75:1 on white and 7.39:1 on hover. The 3 px focus outline has 15.08:1 contrast against white. These are colour calculations, not browser measurements.
- **Show me how** uses the actual Time Off tab, Approvals header, Leave set-up breadcrumb or embedded Settings heading, and Leave policies breadcrumb. The five Time Off guides link to the existing `wftime` lesson and refusal to `approvals`. The four setup guides have no matching lesson. They appear on their screens and under Workforce in Help.
- The server checks menu and section visibility, the Workforce feature and the relevant screen permissions. Filing needs create access, corrections need the leave officer group, and refusal needs inbox access and leave write access. The actual approval still requires an assigned decision. Setup needs the existing administrator gate, plus holiday edit or policy management rights as applicable. Hidden tasks do not fall back to an unrelated personal guide.

## Files and offline checks

- `pb_help_videos/` changes cover `__manifest__.py`, `data/catalog.json`, `videos.py`, `static/src/office.{js,xml,scss}`, `static/src/office_logic.js`, and `tests/{offers.tsv,offers.test.cjs,office.test.cjs,office_offline.py,test_videos.py}`.
- `tools/help-video/` adds the ten case files above, `leave-story.js`, `record-b5.sh`, `seed/b5.sh`, `test/b5-leave.js` and `test/b5_seed.py`. Updates cover both READMEs, `seed/seed.py`, `run.js`, `reset.sh`, `kit.js`, `office.js`, `office-cue.js`, `export-catalog.js`, `export-media.sh` and `test/{export,office,phone}.js`. Earlier case files and batch seed functions are untouched.
- The two handover files are this report and [B5_NEEDS.md](B5_NEEDS.md).

**Passed offline** — 67 Python tests, 104 Node tests and five recorder helper suites. These include 910 matching examples, permitted and denied access, Learning link visibility and navigation, both screen languages with valid and stale outcomes, repeated in-memory seeds across New Year, all month boundaries for 2026–28, and a dummy 120-file export. The export test rejects missing or failed takes, unchecked results, branding, incomplete tracks, invalid duration and missing chapters. The first 70 catalogue rows compare equal to the original. Syntax, XML, JSON and whitespace checks passed. Both translation files passed their format checks with existing translator metadata warnings.

```sh
export NODE_PATH="$PWD/../helpvideos/tools/help-video/node_modules"
python3 -B pb_help_videos/tests/office_offline.py
python3 -B -m unittest tools/tests/test_backoffice_review.py
python3 -B -m unittest discover -s tools/help-video/test -p 'b*.py'
node --test pb_help_videos/tests/*.cjs tools/help-video/test/{b*,export}.js
node --test pb_hub/tests/js/*.test.mjs pb_hiring/tests/js/*.test.mjs pb_timeoff/tests/*.test.mjs
(cd tools/help-video && node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js)
git diff --check
```

The app-backed suite, real seed comparison, recordings, playback and visual review remain open. No test screenshots were created.
