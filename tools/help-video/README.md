# Payobook help-video recorder

Run from `tools/help-video` with Playwright Chromium and ffmpeg-static. Use `http://127.0.0.1:8169` or set `HV_BASE` to the practice app’s loopback origin.
Pin the app to `hv_demo` with its database filter. Keep practice logins and passwords in the ignored `accounts.local.json` map.

## Before a recording session (read this)

- **Seed and snapshot on the same day you record.** Follow the private database commands below. The shared Postgres copy of `hv_seeded` is stale and unused.
- The default `resetCmd` runs `reset.sh` before each case and language. It restores `hv_demo` from `hv_seeded` for phone cases and `hv_office_seeded` for wide cases. [Prepare both snapshots](seed/README.md#back-office-snapshot) before running `all`. Allow several minutes on a busy Mac.
- Use `--no-reset` only for a quick phone retry when the starting data is still correct. Office runs require a fresh copy.
- `time.fix-a-clock-time` cannot be recorded on a Monday in Vietnam. Home counts only this week and the missing day is last Friday.
- `HV_NO_PDF_MAKER=1` lets the payslip case finish after a 422 response without a PDF maker. The PDF check remains **unchecked** in both JSON files. Record again with a PDF maker before publishing.
- Check `say -v '?'` for Samantha (English), Linh (Vietnamese) and Damayanti (Indonesian). Set each optional `rate` in `config.js` in words per minute. A null rate uses the Mac default.

## Commands

```sh
PGHOST=127.0.0.1 PGPORT=5544 node run.js leave.ask-for-days-off --lang id
PGHOST=127.0.0.1 PGPORT=5544 node run.js pay.open-your-payslip --lang vi --no-reset --out ./out
PGHOST=127.0.0.1 PGPORT=5544 node run.js all --lang all
node catalog.js
node test/captions.js && node test/errors.js && node test/office.js
```

Use a case key or `all` with `--lang en` (default), `vi`, `id` or `all`. Batches continue after failures, print a table and exit 1 if any run fails.
Set `meta.parked` to a reason to skip a case in full batches. A named run still works. Full batches list parked cases and refresh the catalog in the output folder.

## Cases

Export `{meta, run}` from `cases/<key>.js`. Include key, group, set, role, title, ask, pages and login.
Provide titles, search phrases and step captions in all three languages.
For phone cases the runner signs in at `/web/login`, opens Home under the language prefix (none, `/vi` or `/id`) and checks the HTML language.
To film sign-in, set `meta.recordSignIn = true` and supply `meta.intro = {en, vi, id}`. Its subtitles and speech start at zero while the kit types the login and masked password. Otherwise recording starts on Home.
Use `ctx.lang`, `ctx.t(en, vi, id)`, `kit.page` and the helpers in `cases/common.js`. Older two-value calls use English for Indonesian.
Await `kit.step({en, vi, id})` before each action. Use `tap`, `fill`, `choose`, `setDate`, `scrollTo`, `highlight` and `hold(ms)`.
Read with `text` and `value`. In `check(label, async () => ...)` return true or throw with expected and actual values.
Each step uses the longest of 2.5 seconds, subtitle reading time at 15 characters per second, and speech plus 0.4 seconds. Actions count toward this time.

Office cases use `shape: 'wide'` and `role: 'office'`. The kit signs in off camera, checks Hoa's practice session, sets her language, opens `pages[0]`, follows any `menu` buttons by name, and waits for `ready`. It restores the language on exit. Use `kit.step(captions, { chapter: titles })` at the start of each of 3–6 chapters. Every step still gets speech and subtitles. Wide steps have a 5.5 second minimum and the whole recording must last 60–120 seconds.

## Output and failures

In `out/<key>/<lang>/`, `<key>.<lang>.mp4` has speech. The original is `<key>.<lang>.silent.mp4`.
Without `say`, the runner warns once and both files are silent. Verify `run.json` has a voice name before publishing.
Each run records the voice name, rate and overruns. Any line more than 0.15 seconds over its slot fails the run.
The error check covers every tab and popup. It reports the first three uncaught page errors, HTTP 5xx document or API responses, or same-origin XHR/fetch JSON errors returned with HTTP 200.
Check results such as `PASS (1 unchecked)` before publishing. The catalog keeps each case’s parking reason in `parked`.
Failed checks save `failed-<n>.png`. A failed phone recording prefixes the main MP4 with `FAILED-`. A failed office run leaves diagnostics and removes its playable output and subtitles.
`node catalog.js` reads the default output root and writes `out/catalog.json`. Check each language’s
`passed`, `unchecked`, `voice` and filenames. A null result means unrecorded. Older runs have no voice metadata.

## Rules

- R1 Answer one question in about a minute. Stop by two minutes.
- R2 Use only the local practice database and invented people.
- R3 Check each result silently. Report and fix defects before publishing.
- R4 Use 390 × 844 at 2× for employees and 1280 × 720 at 1.5× for office staff.
- R5 Show only a tap ring, short highlight and desktop pointer.
- R6 Each step is a chapter. Write separate WebVTT files for en/vi/id on English screens, vi/en on Vietnamese and id/en on Indonesian.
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

Run the seed twice and compare the two `HV SEED OK` summaries before refreshing the snapshot.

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
