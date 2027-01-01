# Payobook help-video recorder

Run from `tools/help-video` with Playwright Chromium and ffmpeg-static. Use `http://127.0.0.1:8169` or set `HV_BASE` to the practice app’s loopback origin.
Pin the app to `hv_demo` with its database filter. Keep practice logins and passwords in the ignored `accounts.local.json` map.

## Before a recording session (read this)

- **Seed and snapshot on the same day you record.** Follow the private database commands below. The shared Postgres copy of `hv_seeded` is stale and unused.
- The default `resetCmd` runs `reset.sh` before each case and language. It restores `hv_demo` from the matching phone or office snapshot for the screen language. [Prepare the five original snapshots](seed/README.md#screen-languages), [the four N4 copies](../../docs/handovers/helpvideos/N4_SIX_OFFICE_VIDEOS_REPORT.md), [the four Pay copies](../../docs/handovers/helpvideos/B1_PAY_VIDEOS_REPORT.md), [the two Time copies](../../docs/handovers/helpvideos/B2_TIME_VIDEOS_REPORT.md), [the two People copies](../../docs/handovers/helpvideos/B3_PEOPLE_VIDEOS_REPORT.md), [the three Hiring copies](../../docs/handovers/helpvideos/B4_HIRING_VIDEOS_REPORT.md), [both Leave copies](../../docs/handovers/helpvideos/B5_LEAVE_VIDEOS_REPORT.md), [both Set-up copies](../../docs/handovers/helpvideos/B6_SETUP_VIDEOS_REPORT.md) and [both Across areas copies](../../docs/handovers/helpvideos/B7_ACROSS_AREAS_VIDEOS_REPORT.md) before running `all`. The policy case uses `pdftotext` and `pdftoppm` from Poppler to check and film the actual guide. Allow several minutes on a busy Mac.
- Use `--no-reset` only for a quick phone retry when the starting data is still correct. Office runs require a fresh copy.
- `time.fix-a-clock-time` cannot be recorded on a Monday in Vietnam. Home counts only this week and the missing day is last Friday.
- `HV_NO_PDF_MAKER=1` lets the payslip case finish after a 422 response without a PDF maker. The PDF check remains **unchecked** in both JSON files. Record again with a PDF maker before publishing.
- Check `say -v '?'` for Samantha (English), Linh (Vietnamese) and Damayanti (Indonesian). Set each optional `rate` in `config.js` in words per minute. A null rate uses the Mac default.

## Commands

```sh
PGHOST=127.0.0.1 PGPORT=5544 node run.js leave.ask-for-days-off --lang id
PGHOST=127.0.0.1 PGPORT=5544 node run.js leave.ask-for-days-off --lang en --voices id --out ./out/quick
PGHOST=127.0.0.1 PGPORT=5544 node run.js pay.open-your-payslip --lang vi --no-reset --out ./out
PGHOST=127.0.0.1 PGPORT=5544 node run.js all --lang all
node catalog.js
node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js
```

Use a case key or `all`. The `--lang` option chooses the screen language. Use `en` (default), `vi`, `id` or `all`.
Phone and Hiring cases use all three screens. All other office cases, including Leave, use English and Vietnamese screens and skip `--lang id`. For an office video with Indonesian speech on an English screen, use `--lang en --voices id`.
Each screen gets all three voices and all three caption tracks by default. For a quick test, use `--voices id` or a comma-separated list such as `--voices en,vi`. All three caption tracks are still written. Use a separate output folder for tests because a retry replaces all earlier tracks for that case and screen.
Batches continue after failures, print a table and exit 1 if any run fails.
Set `meta.parked` to a reason to skip a case in full batches. A named run still works. Full batches list parked cases. Every run refreshes the catalog in the output folder.

## Leave guides

Follow the [Leave recording and export instructions](../../docs/handovers/helpvideos/B5_LEAVE_VIDEOS_REPORT.md). Prepare both same-day office copies, then use the Leave seed and `record-b5.sh`. The eleven Leave scripts share one starting point per language. Keep the draft catalogue until both pictures and all tracks pass review.

## Set-up guides

Follow the [Set-up recording and export instructions](../../docs/handovers/helpvideos/B6_SETUP_VIDEOS_REPORT.md). Build the two practice copies with `seed/b6.sh` from the repository root as shown there. Each guide starts with a fresh copy. Run `sh record-b6.sh` here, then review the 20 takes before exporting with `--b6-only`. Keep recordings and the login map private.

## Across areas guides

Follow the [batch 7 instructions](../../docs/handovers/helpvideos/B7_ACROSS_AREAS_VIDEOS_REPORT.md). Use the two private B7 copies with AI and email off. Run `sh record-b7.sh` here. Review all 20 takes before using `--b7-only` for the catalogue and media.

## Cases

Export `{meta, run}` from `cases/<key>.js`. Include key, group, set, role, title, ask, pages and login.
Provide titles, search phrases and step captions in all three languages.
`meta.browser` may set `userAgent`, `permissions`, `channel` and `serviceWorkers`. The handbook, Hiring, Leave and Set-up block service workers. Hiring, Leave and Set-up also block browser requests outside the practice origin.
For phone cases the runner signs in at `/web/login`, opens Home under the language prefix (none, `/vi` or `/id`) and checks the HTML language.
To film sign-in, set `meta.recordSignIn = true` and supply `meta.intro = {en, vi, id}`. Its subtitles and speech start at zero while the kit types the login and masked password. Otherwise recording starts on Home.
Use `ctx.lang`, `ctx.t(en, vi, id)`, `kit.page` and the helpers in `cases/common.js`. Older two-value calls use English for Indonesian.
Await `kit.step({en, vi, id})` before each action. Use `tap`, `fill`, `choose`, `setDate`, `scrollTo`, `highlight` and `hold(ms)`.
Read with `text` and `value`. In `check(label, async () => ...)` return true or throw with expected and actual values.
Wrap the exact control names in `{ui:…}` in the same order in each sentence. For example, use
`kit.step({ en: 'Tap {ui:Leave}.', vi: 'Chạm {ui:Nghỉ phép}.', id: 'Ketuk {ui:Cuti}.' })`.
On English screens the Indonesian voice and captions say “Ketuk Leave.” Other words stay in the chosen language.
Each step allows at least 2.5 seconds, enough time to read the longest caption at 15 characters per second and enough time for the longest selected voice plus 0.4 seconds. Phone actions count toward this time.

Office cases use `shape: 'wide'` and `role: 'office'`. The kit signs in off camera, checks the practice login (Minh for a hiring request, otherwise Hoa), sets the screen language, opens `pages[0]`, follows any `menu` buttons by name, and waits for `ready`. It restores the language on exit. Use `kit.step(captions, { chapter: titles })` at the start of each of 3–6 chapters. Every step still gets speech and subtitles. The default wide step allows 5.5 seconds. Individual batches set a reading time and still wait for the longest voice and caption. The whole recording must last 60–120 seconds.

## Output and failures

Look in `out/<key>/<screen>/` for `<key>.<screen>.silent.mp4`, one `<key>.<screen>.<voice>.mp4` per selected voice, and all three `<key>.<screen>.<caption>.vtt` files.
Each movie uses the same picture and timing. The run needs the selected Mac voices. Speech generation errors, a changed movie duration or any line more than 0.15 seconds over its slot fail the run.
`run.json` lists the caption languages in `captions` and each voice's name and overruns in `voices`.
The error check covers every tab and popup. It reports the first three uncaught page errors, HTTP 5xx document or API responses, or same-origin XHR/fetch JSON errors returned with HTTP 200.
Check results such as `PASS (1 unchecked)` before publishing. The catalog keeps each case’s parking reason in `parked`.
Failed checks save `failed-<n>.png`. A failed phone recording prefixes its voiced movies with `FAILED-`. A failed office run leaves diagnostics and removes its playable output and subtitles.
`node catalog.js` reads the default output root and writes `out/catalog.json`. Check each language’s
`passed`, `unchecked`, `voices` and `captions`. The `files` and `subs` maps give filenames by language. Only supported screens with a passing run and a playable movie appear in `langs`. See the individual `run.json` files for failed checks.

## Rules

- R1 Answer one question in about a minute. Stop by two minutes.
- R2 Use only the local practice database and invented people.
- R3 Check each result silently. Report and fix defects before publishing.
- R4 Use 390 × 844 at 2× for employees and 1280 × 720 at 1.5× for office staff.
- R5 Show only a tap ring, short highlight and desktop pointer.
- R6 Write separate English, Vietnamese and Indonesian WebVTT files for every screen language.
- R7 Run one script once per screen language, restoring the same starting data.
- R8 Use easy words and the product’s labels in each language.
- R9 Keep the forbidden brand out of everything viewers see or hear.
- R10 Keep passwords only in the ignored local accounts file.
- R11 Keep recordings out of Git and serve them privately to signed-in users.

## Private database engine

Use only the private practice engine in `~/odoo19/hv-pg`. It has durability switched off.
From the repository root, stop the practice app and export `HV_PASSWORD` privately. The first command below
starts the engine and replaces `hv_demo` from the existing private snapshot. If that snapshot is missing,
restore a current neutralised practice snapshot on port 5544 first.

```sh
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER
PGHOST=127.0.0.1 PGPORT=5544 sh tools/help-video/hvpg.sh
```

These commands build the English phone copy. For the other languages and the office cases, follow [Screen languages](seed/README.md#screen-languages) before starting the practice app. Run the seed twice and compare the two `HV SEED OK` summaries before refreshing each snapshot.

```sh
PGHOST=127.0.0.1 PGPORT=5544 ~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin shell -c ~/odoo19/odoo-local.conf \
  --db_host=127.0.0.1 --db_port=5544 --db_user="$USER" \
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
  -d hv_demo --db-filter='^hv_demo$' --max-cron-threads=0 --no-http < tools/help-video/seed/seed.py
```

With the app still stopped, replace the private snapshot. Start the practice app only after creation succeeds.

```sh
PGHOST=127.0.0.1 PGPORT=5544 dropdb hv_seeded &&
  PGHOST=127.0.0.1 PGPORT=5544 createdb -T hv_demo hv_seeded
```

```sh
PGHOST=127.0.0.1 PGPORT=5544 ~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin -c ~/odoo19/odoo-local.conf \
  --db_host=127.0.0.1 --db_port=5544 --db_user="$USER" \
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
  -d hv_demo --db-filter='^hv_demo$' --max-cron-threads=0 \
  --http-interface=127.0.0.1 --http-port=8169 --gevent-port=8170
```

After stopping the practice app, stop the engine with `PGHOST=127.0.0.1 PGPORT=5544 pg_ctl -D ~/odoo19/hv-pg stop`.
