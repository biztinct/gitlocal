# P2 kit brief: Indonesian screens, voice, stricter runs

You wrote `tools/help-video/kit.js`, `run.js`, `config.js`, `captions.js`, `catalog.js` (P1A). Read `HELPVIDEOS_LEDGER.md`
(run log of 25 Dec, traps T5-T9) and `tools/help-video/README.md`, `reset.sh`, `voice.py` first. Do this brief only.
Do not start other agents, commit, push, deploy, install packages, or touch `cases/`, `seed/` or product modules.
You cannot reach the app or a browser; the orchestrator runs everything. The word "Odoo" must never appear in any
text a user can see or hear.

Owner decisions (26 Dec 2026): every video gets a spoken voice from the Mac's built-in voices (Samantha en, Linh vi,
Damayanti id), and Indonesian becomes a full third language with real Indonesian screens (the employee pages are
translated on main since 25 Dec; language url code `id`).

## Changes
1. `config.js`: add language `id` (screens: prefix `/id`, html lang as the kit already checks for vi; subtitles for an
   `id` recording: id and en). An `en` recording keeps en, vi, id subtitle files. Sign-in stays on the plain `/web/login` (T6).
2. Voice-ready timing. Before recording, the runner asks for the spoken length of each caption of the screen language
   (`say -v <voice> [-r rate] -o file text`, length read with the kit's ffmpeg). `kit.step()` must keep each step on
   screen at least that long plus 0.4 s before the next caption starts (count from the caption's start; the actions in
   the step already use part of it; add a hold at the end of the step only for what is missing). The last step also
   holds for its whole spoken length. Because captions are declared inside the case as it runs, do this in a way that
   needs no change to existing cases (for example measure inside `step()` and cache by text). If `say` is missing,
   print one warning and record silent.
3. After a passing or failing recording, build the voiced file in the same run: fold `voice.py`'s logic into the kit
   (Node, no Python needed) or call it; the published file `<key>.<lang>.mp4` is the VOICED one and the silent one is
   kept as `<key>.<lang>.silent.mp4`. `run.json` gains `voice: {name, rate, overruns: [...]}`; any line that still runs
   past its slot by more than 0.15 s fails the run. Remove `voice.py` if it is no longer used.
4. A server error (HTTP 500 or more) on a page or XHR/fetch request, or an uncaught page error, fails the run with a
   check named "No server or page errors" (list the first three). Allow-list nothing by default; `config.js` may hold
   an `ignoreErrors` list of URL patterns, empty.
5. `catalog.js`: one entry per case with per-language files, seconds, `passed`, `unchecked`, titles and ask phrases in
   the three languages.
6. `run.js`: `node run.js <case|all> --lang en|vi|id|all`; with `all` continue after a failure and end with a table
   (case, language, PASS/FAIL, seconds) and exit 1 if anything failed. `--no-reset` skips the reset for a quick retry.
7. README: update for all of the above, keep the "Before a recording session" section.

## Checks to run and report
`node --check` on every changed file; the unit tests in `test/` pass (add tests for the timing rule and the overrun
rule with fake lengths); `node catalog.js` runs on the existing `out/` folder.

## Report
At most 250 words as your final message: files changed, checks, anything the orchestrator must verify by running.
