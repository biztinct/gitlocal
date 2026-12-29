# Back-office help videos · N1

29 December 2026 · Local work on `helpvideos-next` based on `0ffcfea5b`

N1 is ready for the practice-site checks. Nothing was committed, pushed or deployed. No database or installed media folder was changed. The upgrade, signed-in access tests and Chrome review are still open.

## What people will see

**Help → Help videos** opens a list grouped by Payroll, People and Workforce. The list uses the existing Help menu. It explains when there are no videos, and offers **Try again** if loading fails.

**Show me how** opens the same player in the current screen. If more guides are added to one screen, the button first shows a short list. The player uses the shared dialog, Inter, buttons, icons and colours. It stops playback on close and asks the browser to return focus to the previous control.

| Where the button appears | Guide key | Screen used for matching |
|---|---|---|
| Payroll → Runs | `office.run-a-pay-run` | `pb_pay_hub` / `runs` |
| People → Employees → Add employee | `office.add-an-employee` | `pb_new_hire_studio`, the action behind `/bizapp/add-employee` |
| Workforce → Time Off → Overview → Approval queue | `office.approve-leave` | `pb_workforce` / `timeoff` / `overview` |
| Workforce → Close | `office.close-the-time` | `pb_workforce` / `close` |

**Voice** and **Captions** offer English, Vietnamese and Indonesian. Captions can also be **Off**. Choices are remembered for each database and user in that browser. When storage is blocked, the choices last until the web client closes. Changing voice keeps the playback position and paused state. The Vietnamese recording is preferred for Vietnamese. Indonesian and other languages use the English picture. If the Vietnamese picture is missing, the English one is used. Only tracks for the selected picture are offered. Without a playable picture the guide is hidden.

## Who has access

The list, button and private media requests use the same server checks. An account must be internal and pass the employee portal's own `_pb_portal_only()` check. The actual menu entry and its section must both be open in `pb.sidebar.item.visibility_for(user)`. This includes the site's menu restrictions. Missing menus and missing optional screens hide their guides.

| Screen | Menu entry and further checks |
|---|---|
| Runs | `pb_payhub.item_pay_run`, the pay runs board and read access to `hr.payslip.run` |
| Add employee | `pb_people_hub.item_people` and the studio's `pb.new.hire._gate()` |
| Approval queue | `pb_mission.item_workforce`, the Time Off tab groups and `pb.timeoff._require_officer()` |
| Close | The Workforce entry, the Close tab groups, `pb.close._require_officer()` and `pb.wf.lock._pb_can_manage()` |

The Workforce tabs declare their groups in browser code. The server checks the matching group IDs in the catalogue because the underlying models can admit a wider set of users. A test compares both lists with the actual definitions in `pb_mission/static/src/js/pb_mission.js`. Changing either tab's groups requires that test to pass again. Access to a guide confers no rights over a particular leave request or pay run.

The signed-in route `/help-videos/media/<key>/<screen>.<language>.<mp4|vtt>` checks permission again on each request, including byte ranges. It uses the existing private streaming code, requires exact tracks and rejects links below the media root, invalid filenames and crossed roles. The employee route only accepts employee keys. No login details or recorder logs go into the library.

## How other modules can use it

For trusted server code, pass a user record to `_guides`. Text, screen and role are optional. A screen is an employee page path or an office screen dictionary matching the catalogue. Text uses the local title and search phrases, ignoring case and accents. Without a role filter the result can include both kinds of guide.

```python
videos = env['pb.help.videos']
matches = videos._guides(env.user, text='approve leave', role='office')
on_screen = videos._guides(env.user, screen={
    'tag': 'pb_workforce', 'lens': 'timeoff', 'tab': 'overview',
})
employee = videos._guides(env.user, screen='/my/work/leave')
```

Each result has a key, translated title, seconds, role, group and an `open` instruction. The browser can request only its own office list through `office_guides()`. The service checks that a key is still available before opening it and returns true or false.

```js
await this.env.services.pb_help_videos.open("office.approve-leave")
```

Employee links use `/my/help-videos#leave.ask-for-days-off`. The page looks up the key among the rows already allowed for that user. Unknown and office keys do nothing. No PayAI offers or lesson links were added in N1.

## Files and media

- `pb_help_videos/__manifest__.py` sets version `19.0.1.2.0` and loads the back-office assets. No stored data changed and no migration is needed.
- `pb_help_videos/videos.py`, `controllers.py` and `data/catalog.json` cover lookup, permissions, available tracks and streaming. The 20 existing employee entries were preserved. The four new entries match the recorder export.
- `pb_help_videos/static/src/office.js`, `office_logic.js`, `office.xml` and `office.scss` provide the Help tab, button, service and player. The button follows the current action, hub tab and header as it loads or changes. It uses existing header elements. No parallel project module was edited.
- `pb_help_videos/views/videos.xml` and `static/src/videos.js` add employee links by key. Both files in `pb_help_videos/i18n/` include the new interface text.
- `tools/help-video/export-catalog.js` and `export-media.sh` share the same validation. `tools/help-video/test/export.js` tests both exports. Module tests are in `pb_help_videos/tests/`.

The recorder workspace had newer employee recordings than its index. I refreshed the index in a private temporary copy. I kept the checked-in employee entries unchanged because regenerating the entire catalogue from that copy would also change employee track lists and timings. The existing payslip guide reported unchecked steps on all three screens. Review its PDF step before replacing employee media. No office recording reported unchecked steps.

For a fresh library, run `node tools/help-video/catalog.js` with the current recordings, then `node tools/help-video/export-catalog.js`. Review any employee changes before accepting them. Run `tools/help-video/export-media.sh "$NEW_PRIVATE_FOLDER"` with an empty folder outside the repository. Give the application account read access. The existing `pb_help_videos.media_dir` setting selects the library. A site with only the employee media will show no office guides until the office files are supplied.

## Offline checks

| Check | Result |
|---|---|
| `python3 -B pb_help_videos/tests/office_offline.py` | 5 passed with simulated users and menu permissions. Covered portal-only accounts, hidden or locked menus and sections, model checks, tab restrictions, missing files, links, fallback, search and direct requests. |
| `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js` | 10 passed. Covered both players, employee links, catalogue text and roles, the real Workforce group lists, screen matching, separate user choices and export safeguards. Invalid captions and incomplete English sets failed before writing. |
| Existing recorder suites | Captions, errors, phone, office and voices all passed offline. |
| Temporary full export | 24 guides and 408 files. The four office guides contributed 24 voiced videos and 24 caption files. All 24 movies decoded with picture and audible sound. No silent masters, logs or other unexpected files were exported. |
| Language and branding checks | Both translation files compiled. All 19 interface terms had both translations and the required references. Catalogue text, captions, translations and recorder branding checks passed. No independent frame-by-frame review or listening review was done. |
| Simulated page | All five templates and the styles compiled. The bundled component framework ran against a simulated page with substitute services, dialog shell and media controls. Grouped rows, four buttons, tab changes, multiple choices, reopen, voice, captions, close, empty state and retry passed. |
| Source checks | Python and XML parsed. The repository whitespace check passed. No screenshots were created. |

## Still to check on the isolated site

1. Upgrade the module and run its database and HTTP tests, including real permissions, signed-out refusal, byte ranges and response headers. Check the library with a payroll manager, an HR user, a leave officer, a Close manager, a portal-only employee and a user with no guides. Confirm that changing access also blocks a previously copied media link.
2. **Chrome workflow** remains unverified. Open the four screens and **Help → Help videos** in each language. Check loading, retry, missing media, changing tabs, keyboard navigation, Escape, focus return, captions, playback position and saved choices after signing in again. Check the existing employee library and a direct employee link. Review the recordings for any unwanted visible or spoken branding.
3. **Chrome measurements** remain unverified at 1440, 1280, 768 and 390 pixels. Check wrapping, focus, zoom, scrolling, the last row and the player controls. The colour tokens give 8.75 to 1 for the hint on white, 14.57 to 1 for row text on hover and 6.24 to 1 for the duration on the pressed background. These are calculated contrasts. Rendered contrast and actual layout still need measurement.
4. **Chrome design review** remains open. Compare with Help → Lessons and each host header at all four widths. Check the grouped list, player, empty state and translated labels. The approval queue is the most crowded header.

The local fetch was blocked. I read the current shared release log through GitHub. Server access was unavailable, so I could not check the daily test-copy cleanup report. I created no server copy.

## N1b

The first page after sign-in now offers **Show me how** for the Home tour. The same first guide applies on `/my/wall`, `/my`, `/my/home` and `/my/more`. The order in the recorder still decides which guide comes first.

Every employee page with the shared top bar now shows **All help videos** when the employee has an available guide. Pages with a matching guide also show **Show me how**. Without a match, **All help videos** is the only action. Both controls sit below the sticky bar. The main action is a solid indigo pill. Phones keep one row with 44-pixel targets and omit the duration from the button.

**All help videos** opens the searchable, grouped list over the current page. Choose a video, then use **Back to list** to return to the filtered results. Voice and caption choices carry over. **Close** or Escape stops playback. The existing **More → Help videos** page remains available. The **All help videos** link goes to that page if scripts are off.

### Links to share

Use the full key after the hash on the employee's own site.

- The standard form is `/my/help-videos#<guide-key>`.
- The Home tour is `/my/help-videos#start.sign-in-and-home`.
- To keep a person on the Wall while showing the leave guide, use `/my/wall#leave.ask-for-days-off`.

The same hash works on any employee page with the control. A recognised link opens the player with captions when a track is available. If the person normally keeps captions off, the shared link enables them for that viewing and leaves the saved choice alone. Short, unknown and unavailable keys open the permitted list. Existing page anchors still work. The player only takes media addresses from authorised rows.

### Changes and checks

- `tools/help-video/cases/start.sign-in-and-home.js` changed only in its page list. The full recorder export could not finish because the newer recording snapshot had no usable English duration for Add employee. I ran the exporter on the Home tour in a private copy and copied only the exported page list into `pb_help_videos/data/catalog.json`. The N1 office entries, other guides, durations and track lists are unchanged. The export test compares the generated list with the supplied catalogue.
- `pb_help_videos/videos.py` and `controllers.py` share the approved list between the header, More and the library for one request. It uses the existing catalogue and file cache, membership check and database savepoint. A failed lookup, an empty library or a nonemployee account leaves the control out.
- `pb_help_videos/views/videos.xml`, `static/src/videos.js`, `static/src/videos.scss` and both translation files contain the controls, shared list, player navigation and new wording. The full library page reuses its existing list in the sheet. `__manifest__.py` now sets version `19.0.1.2.1`. No migration is needed.
- `python3 -B pb_help_videos/tests/office_offline.py` passed all 9 checks. These include one lookup per request, matching and unmatched pages, the fallback link, empty and unavailable help, and the N1 access checks.
- `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js` passed all 14 checks. These include search, returning to a result, playback, captions, full keys, invalid keys, focus return, the standalone page and the export. The recorder phone suite passed too.
- A temporary template simulation with substitute page and media controls passed 12 scenarios covering the Wall, Home, Security and the full library in all three languages. Python and XML parsed, the styles and both translation files compiled, the branding checks passed and the repository whitespace check passed.
- Calculated contrast for white text on the main button is 6.84 to 1 at rest, 8.75 to 1 on hover and 15.08 to 1 when pressed. The second action is at least 6.24 to 1 across the same states.

### Still unverified

The practice-site upgrade, real page rendering and HTTP tests in `pb_help_videos/tests/test_videos.py` remain open. Check both sign-in destinations, the no-script link, real permission changes, keyboard and Escape behaviour, caption playback and the final list item in Chrome. Compare the button row with the employee top bar and the existing **More** page at 1440, 1280, 768 and 390 pixels, including the longer translated labels. The contrast figures above use source colours. Actual spacing, rendered contrast and database query counts need live measurement on the isolated copy.

No commit, push or deployment was made. No server copy or screenshot was created.

## N1c

At widths up to 1000 px, **Add employee** and **Workforce → Time Off → Overview** use a round 44 × 44 px play button. The tooltip uses the translated **Show me how** label. Screen readers still get the label and the guide name.

- **Add employee** takes the button's 50 px of space, including the gap, from the progress bar. On phones, where the bar is already hidden, the step count can wrap within the row to make room for **Skip to the end**.
- **Approval queue** keeps the play button beside the heading. The controls for approving several requests can use the full next row.

Only the office button and its styles changed in `office.js`, `office.xml` and `office.scss`. The module version is `19.0.1.2.2`. Pay runs, Close, the employee player, translations and refreshed catalogue keep their previous behaviour.

All 9 Python and 14 JavaScript checks passed. The existing tests do not depend on the button markup. A separate offline check rendered the button and applied the compiled styles for all four screens, three languages and ten width settings from 320 to 1440 px. It checked the tooltip, screen reader text, click action and which buttons became compact.

**On-screen retest still needed.** The dedicated Chrome session was busy and the local test browser could not start. The offline checks cannot measure the final layout. At 900 px, check that **Add employee** stays at 52 px with **Skip to the end** on the same row. At 768 px, check that the populated **Approval queue** stays at 92 px with no third row. Also check phone widths, keyboard focus and touch targets. No commit, push or deployment was made.
