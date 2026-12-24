# Payobook help-video recorder

Run from `tools/help-video` with the installed Playwright Chromium and ffmpeg-static.
Use the local practice app on `http://127.0.0.1:8169` or set `HV_BASE` to its loopback origin.
Pin the app to `hv_demo` with its database filter. Seed it before recording.
Provide the ignored `accounts.local.json` as a map from practice login to password.
Set `config.js`’s `resetCmd` to an executable and arguments that restore the seeded
snapshot before each recording. With an empty array, restore it yourself between runs.
Use `all` for a case that changes data only when the reset is configured.

```sh
node run.js leave.ask-for-days-off --lang en
node run.js leave.ask-for-days-off --lang vi --out ./out
node run.js leave.ask-for-days-off --lang all
node catalog.js
node test/captions.js
```

## Cases

Export `{meta, run}` from `cases/<key>.js`. See `leave.ask-for-days-off.js`.
Include key, group, set, role, title, ask, pages and login in meta.
The runner calls `new Kit(meta, {lang, profile, outDir})`, `start()`, `run(kit, ctx)` and `finish()`.
The defaults are English, phone and a signed-in Home screen. A direct caller may use
`start({recordSignIn:true})` or the desktop profile. Always call `close()` if start fails.
Use `ctx.lang`, `ctx.t(en, vi)`, `kit.page` and the helpers in `cases/common.js`.
Await `step({en, vi, id})` before each action. Use `tap`, `fill`, `choose`, `setDate`,
`scrollTo`, `highlight` and `hold(ms)`. Read values with `text` and `value`.
In `check(label, async () => ...)`, return true or throw with the expected and actual values.

## Output

Each `out/<key>/<lang>/` contains `<key>.<lang>.mp4`, `<key>.<lang>.<sub>.vtt` and `run.json`.
Failed checks save `failed-<n>.png`. Failed recordings use `FAILED-` and exit 1.
The catalog reads the default output root. In `out/catalog.json`, only use recordings
with `langs[lang].passed === true`. A null result means no recording yet.

## Rules

- R1 Answer one question in about a minute. Stop by two minutes.
- R2 Use only the local practice database and invented people.
- R3 Check each result silently. Report and fix defects before publishing.
- R4 Use 390 × 844 at 2× for employees and 1280 × 720 at 1.5× for office staff.
- R5 Keep frames clean. Show a tap ring, short highlight and desktop pointer only.
- R6 Write separate WebVTT subtitles and make each step a chapter.
- R7 Run one script once per screen language, restoring the same starting data.
- R8 Use easy words and the product’s labels in each language.
- R9 Keep the forbidden brand out of everything viewers can see.
- R10 Keep passwords only in the ignored local accounts file.
- R11 Keep recordings out of Git and serve them privately to signed-in users.

## Before a recording session (read this)

- **Seed and snapshot on the same day you record.** The cases work out their dates from today. Run `seed/seed.py`, stop the local server, `dropdb hv_seeded; createdb -T hv_demo hv_seeded`, start the server, then record. `reset.sh` restores `hv_demo` from `hv_seeded` before each language; it does not reseed.
- **Known limit: `time.fix-a-clock-time` cannot be recorded on a Monday (Vietnam time).** The missing day is then last Friday and Home only counts the current week, so the first check stops the run.
- `HV_NO_PDF_MAKER=1` lets the payslip case finish on a machine without the PDF maker. The PDF check is then written to `run.json` and `catalog.json` as **unchecked**, never as a pass. Record that case on a machine with the PDF maker before it is published.
- A server error (HTTP 500) or page error during a run is logged but does not fail the run yet.
