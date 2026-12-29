# P1A brief: the help-video recorder ("learning mode")

You are a worker for the HELPVIDEOS programme. Read `docs/handovers/helpvideos/HELPVIDEOS_PROGRAM.md`
(decisions D1-D5, rules R1-R11) and `docs/handovers/helpvideos/HELPVIDEOS_FACTS.md` first. Do this brief,
do not start other agents, do not commit, push, deploy or install packages. Work only inside this worktree.

## Goal

Turn the acceptance-evidence recorder that was copied into `tools/help-video/` into a recorder for
short how-to videos of Payobook's employee pages, and write the first case with it.

## Verified facts (do not work these out again)

- `tools/help-video/` is a verbatim copy of a kit written for another product (a healthcare app). Files:
  `kit.js` (463 lines: Playwright + CDP screencast + ffmpeg), `run.js`, `config.js`, `cases/common.js`,
  `cases/EXAMPLE-01.js`, `combine.js`, `sheet.py`, `rpc.py`, `scout_shots.js`. `node_modules` is installed
  (playwright 1.49.1 with its Chromium, ffmpeg-static). `package.json` and `package-lock.json` must not change.
- How the kit works today: viewport 1280x720 at scale 1.5; frames arrive from CDP `Page.startScreencast`
  with timestamps and are joined by ffmpeg concat with per-frame durations (`_encode`, kit.js:419-450);
  an overlay script is injected with `context.addInitScript` and keeps its state in `sessionStorage`
  (kit.js:23-100); `step()` records caption cues with timestamps (kit.js:213-221); `proof()` boxes elements,
  checks them and shows a banner (kit.js:300-335); `brandCheck()` looks for the forbidden brand word in
  visible text (kit.js:404-416).
- The employee pages are server-rendered pages under `/my` (templates in `pb_ess_workforce/views/portal_templates.xml`,
  `pb_me_portal/views/portal_templates.xml` and the other `pb_me_*` modules). At phone width they show a
  bottom bar with Home, Payslips, Leave, Requests (or Approvals for a manager) and More
  (`pb_me_portal/models/pb_me_home.py` `shell_data`, `pb_me_portal_website/views/phone_app.xml`).
- Sign-in page: stock `/web/login` with `#login`, `#password` and a primary submit button.
- The orchestrator runs the local app, the seed and the recorder. You cannot reach them from your sandbox:
  write code that reads its targets from `config.js`, and make every failure message say exactly what was
  expected and what was seen, because the orchestrator will paste those messages back to you.
- Language, logins and the practice people: see `HELPVIDEOS_FACTS.md` sections F-LANG and F-PEOPLE.

## What to build

1. **`config.js`** for Payobook: `base` from env `HV_BASE` (default `http://127.0.0.1:8169`), `timezone`
   `Asia/Ho_Chi_Minh`, `brandWord: /odoo/i`, `outRoot` = `tools/help-video/out`, a `profiles` map
   (`phone`: viewport 390x844, deviceScaleFactor 2, isMobile and hasTouch true; `desktop`: 1280x720,
   scale 1.5, no touch), a `langs` map as FACTS F-LANG says (screen language code, browser locale, URL
   prefix), `subs` = the subtitle languages written for each screen language (`en` recording: en, vi, id;
   `vi` recording: vi, en), and an optional `resetCmd` (array, run with `execFileSync` before each recording;
   skipped when empty).
2. **`kit.js`** in learning mode (rules R4-R7):
   - `new Kit(meta, {lang, profile, outDir})`. `meta` = `{key, group, set, role, title:{en,vi,id},
     ask:{en:[],vi:[],id:[]}, pages:[], login}`.
   - Sign-in happens **before** recording starts by default (`await kit.start()` signs in and lands on the
     start page in the chosen language, then starts the screencast). `kit.start({recordSignIn:true})` records it.
   - Overlays: remove the badge, the caption bar, the title card, the end card and the green proof boxes.
     Keep a tap marker (a ring that fades at the touch point; draw it from the kit at the coordinates it
     taps, do not rely on mouse events) and add `highlight(locator, ms=900)`: an orange `#E8590C` 3px outline
     box around the element, shown before it is used, removed after. In the `desktop` profile keep the
     pointer arrow; in the `phone` profile there is no arrow.
   - `step(texts)` where `texts = {en, vi, id}`: starts a cue and a chapter. No on-screen text. It records
     the time. The step lasts at least `max(2.5 s, characters of the longest caption of this recording's
     subtitle languages / 15 per second)`; `kit.endStep()` (called by the next `step` and by `finish`) waits
     out whatever is left of that minimum.
   - `tap(locator)`, `fill(locator, text)` (types at a human pace), `choose(locator, label)` for a native
     `<select>`, `setDate(locator, isoDate)` for `input[type=date]` (set the value and dispatch `input` and
     `change`; show the highlight first), `scrollTo(locator)`, `hold(ms)`. Each scrolls the element into
     view (centered when possible) and highlights it first. In the phone profile use touch taps.
   - `check(label, fn)`: a silent assertion. `fn` is async and returns true or throws; a failure is stored
     with the label, the message and a screenshot `out/<key>/<lang>/failed-<n>.png`. Helpers:
     `kit.text(locator)` (innerText, spaces collapsed) and `kit.value(locator)` (inputValue).
   - `brandCheck` stays and runs at every step; a hit is a failure.
   - Console: print server errors (HTTP 500 pages, `pageerror`, failed JSON-RPC answers) as they happen.
   - `finish()`: stops the screencast and encodes `out/<key>/<lang>/<key>.<lang>.mp4` (H.264, yuv420p,
     25 fps, crf 26, `+faststart`, **no subtitle stream**, even pixel dimensions = viewport x scale). Writes
     one WebVTT file per subtitle language `out/<key>/<lang>/<key>.<lang>.<sub>.vtt` (cue = step text, from
     step start to next step start; cue settings `line:88% position:50% align:center size:90%`) and
     `out/<key>/<lang>/run.json` = `{key, lang, passed, seconds, checks:[{label, ok, detail}], brandHits,
     chapters:[{start, title:{...}}], recordedAt, commit}` (`commit` = `git rev-parse --short HEAD`).
     When any check failed or a brand hit exists: `passed:false`, the MP4 is renamed `FAILED-...mp4`, and
     `run.js` exits 1. A run longer than 120 s prints a warning (rule R1).
   - Remove the healthcare-only code (nurse app banner, `area()`, `fieldValues`, `switchUser` pwa branch,
     release toast, `datetime`). Keep the code small and readable; no new dependencies.
3. **`run.js`**: `node run.js <key> [--lang en|vi|all] [--out <dir>]`; `all` records each screen language in
   turn (running `resetCmd` before each). Loads `cases/<key>.js`, which exports `{meta, run(kit, ctx)}`
   where `ctx = {lang, t(en, vi)}` and `t` picks the screen-language word for locating visible text.
   Exit code 0 only when every requested language passed.
4. **`catalog.js`**: `node catalog.js` reads every `cases/*.js` `meta` plus any `out/<key>/<lang>/run.json`
   and writes `out/catalog.json`: one entry per video with key, group, set, role, titles, ask phrases,
   pages, and per screen language: file names, seconds, chapters, passed, recordedAt, commit.
5. **`cases/common.js`**: the people from FACTS F-PEOPLE (logins from there; passwords from the git-ignored
   `accounts.local.json` via a `pw(login)` helper that throws a clear error when the file or the login is
   missing), date helpers in `Asia/Ho_Chi_Minh` (`isoDate(offsetDays)`, `nextWeekday(isoWeekday, weeksAhead)`),
   and locators for the bottom bar tabs by `href`.
6. **`cases/leave.ask-for-days-off.js`** (replaces `EXAMPLE-01.js`): the worked example. Person: the
   employee from F-PEOPLE. Steps (captions in FACTS F-CASE1, use them as written):
   open Leave from the bottom bar; read the balance; in "Request time off" choose the type and the first
   and last day (the Monday to Wednesday of the week after next); read "days left after this request";
   press "Send for approval"; see the request under "My requests". Checks: the balance card shows the
   seeded number; after choosing dates the preview shows the seeded number minus 3; after sending, the
   list contains a request with those dates and the waiting state; the URL is still under `/my/work/leave`.
   Take every selector from `pb_ess_workforce/views/portal_templates.xml` (the leave page template and
   `static/src/interactions/leave_form.js`); prefer `name=` attributes, `data-*` attributes and `href`
   over visible text, because the same case runs on English and Vietnamese screens.
7. Delete what no longer applies: `combine.js`, `sheet.py`, `rpc.py`, `cases/EXAMPLE-01.js`. Keep
   `scout_shots.js` only if you adapt it to `config.js`; otherwise delete it.
8. **`README.md`** in `tools/help-video/` (for engineers; at most 60 lines): how to run, the case API,
   the output layout, the rules R1-R11 in one line each.

## Safety limits and scope

- Files in scope: `tools/help-video/**` only (not `node_modules`, not `package*.json`).
- Do not touch any product module, `docs/`, `.gitignore`, or anything outside `tools/help-video/`.
- No passwords, tokens or real people's names anywhere. The practice people are invented.
- Text a viewer can see (captions, titles, ask phrases): very easy English, the words on the screen,
  never the word "Odoo" (rule R9). Technical identifiers in code are fine.
- Out of scope: the seed (brief P1B), other cases, any in-product page.

## Checks to run yourself (numbered; report each)

1. `node --check` on every `.js` file in `tools/help-video/` (not `node_modules`).
2. `node -e "require('./tools/help-video/kit.js')"` loads without error.
3. `node tools/help-video/catalog.js` writes `out/catalog.json` containing the leave case (no run data yet).
4. A dry unit check of the VTT writer and the minimum-step-time rule with fake cues (a small script under
   `tools/help-video/test/`, run with `node`), printing PASS lines.
5. `grep -ri odoo tools/help-video --include=*.js --include=*.md -l` lists only files where the word is a
   technical identifier or the brand guard itself; say which.

## Report (at most 300 words, to the report file)

What changed (files), what you ran and the result of checks 1-5, the selectors the leave case depends on
(with template line numbers), and anything open or uncertain.
