# Payobook help-video recorder

Run from `tools/help-video` with Playwright Chromium and ffmpeg-static. Use `http://127.0.0.1:8169` or set `HV_BASE` to the practice app’s loopback origin.
Pin the app to `hv_demo` with its database filter. Keep practice logins and passwords in the ignored `accounts.local.json` map.

## Before a recording session (read this)

- **Seed and snapshot on the same day you record.** The cases calculate dates from today. Run `seed/seed.py`, stop the local server, run `dropdb hv_seeded && createdb -T hv_demo hv_seeded`, then start the server.
- The default `resetCmd` runs `reset.sh` before each case and language. It restores `hv_demo` from `hv_seeded` without reseeding. Allow several minutes on a busy Mac.
- Use `--no-reset` only for a quick retry when the starting data is still correct. A previous run can change records, language and time zone.
- `time.fix-a-clock-time` cannot be recorded on a Monday in Vietnam. Home counts only this week and the missing day is last Friday.
- `HV_NO_PDF_MAKER=1` lets the payslip case finish after a 422 response without a PDF maker. The PDF check remains **unchecked** in both JSON files. Record again with a PDF maker before publishing.
- Check `say -v '?'` for Samantha (English), Linh (Vietnamese) and Damayanti (Indonesian). Set each optional `rate` in `config.js` in words per minute. A null rate uses the Mac default.

## Commands

```sh
node run.js leave.ask-for-days-off --lang id
node run.js pay.open-your-payslip --lang vi --no-reset --out ./out
node run.js all --lang all
node catalog.js
node test/captions.js && node test/errors.js
```

Use a case key or `all` with `--lang en` (default), `vi`, `id` or `all`. Batches continue after failures, print a table and exit 1 if any run fails.

## Cases

Export `{meta, run}` from `cases/<key>.js`. Include key, group, set, role, title, ask, pages and login.
Provide titles, search phrases and step captions in all three languages.
The runner signs in at `/web/login`, opens Home under the language prefix (none, `/vi` or `/id`) and checks the HTML language.
Use `meta.recordSignIn = true` to include sign-in. Otherwise recording starts on Home.
Use `ctx.lang`, `ctx.t(en, vi, id)`, `kit.page` and the helpers in `cases/common.js`. Older two-value calls use English for Indonesian.
Await `kit.step({en, vi, id})` before each action. Use `tap`, `fill`, `choose`, `setDate`, `scrollTo`, `highlight` and `hold(ms)`.
Read with `text` and `value`. In `check(label, async () => ...)` return true or throw with expected and actual values.
Each step uses the longest of 2.5 seconds, subtitle reading time at 15 characters per second, and speech plus 0.4 seconds. Actions count toward this time.

## Output and failures

In `out/<key>/<lang>/`, `<key>.<lang>.mp4` has speech. The original is `<key>.<lang>.silent.mp4`.
Without `say`, the runner warns once and both files are silent. Verify `run.json` has a voice name before publishing.
Each run records the voice name, rate and overruns. Any line more than 0.15 seconds over its slot fails the run.
HTTP 500 or higher on a document, XHR or fetch, and uncaught page errors fail “No server or page errors”. It lists the first three. No URLs are ignored by default.
Failed checks save `failed-<n>.png`. A failed recording prefixes the main MP4 with `FAILED-`.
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

`sh hvpg.sh` makes (once) and starts a small Postgres just for the practice data in `~/odoo19/hv-pg`, on
127.0.0.1:5544 with durability switched off, copies `hv_seeded` into it from the shared local Postgres if it is not
there yet, and restores `hv_demo`. A reset then takes seconds even when other work is loading the shared Postgres
(there a drop or create waits minutes for a checkpoint). Start the local app against it with `--db_host=127.0.0.1
--db_port=5544 --db_user=$USER`; run the seed the same way. Stop it with `pg_ctl -D ~/odoo19/hv-pg stop`.
