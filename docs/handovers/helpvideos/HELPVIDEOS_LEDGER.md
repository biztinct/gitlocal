# HELPVIDEOS ledger: run log, conventions and traps

Every brief points here. Add a trap as soon as it is found.

## Conventions

- C1 Worktree `gitlocal-worktrees/helpvideos`, branch `helpvideos`; parallel workers get their own worktree cut from it.
- C2 Workers never commit, push, deploy, install packages or start agents. The orchestrator commits after checks.
- C3 Video files and `tools/help-video/out/` are never committed. Passwords live only in the git-ignored
  `tools/help-video/accounts.local.json` and in the `HV_PASSWORD` environment variable of a run.
- C4 Viewer-visible words (captions, titles, search phrases, page text): very easy English, the words on the
  screen, never "Odoo". Vietnamese uses the labels in the modules' `i18n/vi_VN.po`.
- C5 Local database names: `hv_demo` (working copy), `hv_seeded` (snapshot). Never record on `rize`, never on a server.
- C6 A screen that cannot do a step is a product defect: report it with evidence, do not script around it.

## Traps

- T1 (from MOBILEAPP T6) Stale or future-dated open `hr.attendance` rows make the portal clock answer "changed" / "already".
- T2 (from MOBILEAPP T14) With several local databases a request without a session cookie has no database and gets 404:
  run the local app with `-d hv_demo --db-filter '^hv_demo$'`.
- T3 (from MOBILEAPP T21) The server's core is older than the local one; never xpath into a stock template.
- T4 The Indonesian translation of the employee pages is far from complete (leave/clock/timesheet about one third):
  no Indonesian screen recordings until that is fixed (decision D2).

## Run log

| When (Sydney) | Task | Who | Model, effort | Checked | Result |
|---|---|---|---|---|---|
| 25 Dec 00:28 | Plan page `docs/design/help-videos-plan.html` | orchestrator | Fable 5.2 | Chromium 1280 and 390 px, no overflow, no script errors | owner chose route, languages, no voice |
| 25 Dec 01:00 | Facts for the seed | finder | Explore, Sonnet 5.5 medium | read by orchestrator, copied to FACTS | done |

## Run log, 25 Dec 2026 (Sydney), phase 1 samples

- P1A (recorder, Codex gpt-6.3-astra high), P1B + follow-up (seed, same), P1C (two cases, Codex gpt-6.2-sol medium) done. Independent check by a new Opus agent: verdict "fix first"; fixed the same night: PDF skip is now recorded as unchecked (never a pass), `reset.sh` pinned to `hv_demo`/`hv_seeded` on the local socket, old failure pictures cleared on each run, English caption "Choose the time", Vietnamese run types a Vietnamese reason, absolute paths removed from reports.
- Six recordings pass on `hv_demo` (three cases, English and Vietnamese screens): 30 s, 18 s, 28 s. Owner review page: artifact slug bb3483d7-8c3a-480f-87e3-b7420f6f0869 (private).
- T5: a recording in another language saves that language and the browser time zone on the login. The seed puts both back; `reset.sh` restores the snapshot before each language.
- T6: sign in on the plain `/web/login`; `/vi/web/login` answers 404 here. After sign-in the `/vi` prefix works for `/my` pages.
- T7: `t-att-value` with 0 drops the attribute, so the minutes dropdown's first real option has value "00" (its text), not "0".
- T8: no PDF maker on the owner's Mac. Record the payslip case with the PDF check on a machine that has one before publishing.
- T9: `createdb -T` takes 30 s on a quiet machine and several minutes when other sessions are busy.
- Open (not fixed): time case cannot record on a Monday; HTTP 500 / page errors do not fail a run; "request goes to the manager" check proves only the button label.
- Product findings for the owner: ISO dates in My requests; Vietnamese "View" = "Chế độ xem"; untranslated "Needs you", "My Payobook", "Done", month names; Vietnamese greeting uses the family name; Home leave card adds annual and sick days; "Request a fix" link clipped on a phone.

## Run log, 26 Dec 2026 (Sydney), phase 2: the first set

- Owner decisions: built-in Mac voice on every video (Samantha, Linh, Damayanti); Indonesian is a full third language with real Indonesian screens.
- Built by Codex: kit P2 (gpt-6.3-astra high), seed P2 (same), cases A/B/C (gpt-6.2-sol medium), then one consolidated fix round (`P2_FIX_BRIEF.md`) after four independent reviews (Opus on scripts and captions; three Sonnet agents on frame sheets, one per language).
- Result: 20 cases x 3 languages = 60 recordings pass on the private practice engine. `start.turn-on-alerts` is parked (`meta.parked`): turning alerts on needs a real push service.
- Unchecked: the payslip PDF (no PDF maker on this Mac). No one has listened to the audio; frame sheets after the fix round were spot-checked by the orchestrator only (sign-in, tax sheet, holidays).
- T10: when every command seems to take 15 minutes with little CPU time, the Mac is asleep (lid closed on battery). `pmset -g log | grep -E "Sleep|Wake"`.
- T11: drop/create database on the shared local Postgres waits minutes for a checkpoint when other sessions load it. The practice databases live in their own engine (`hvpg.sh`, 127.0.0.1:5544).
- T12: the default headless browser reports notifications as blocked; `meta.browser.channel = 'chromium'` gets the offer, but subscribing still needs a push service.
- T13: with two databases visible, `/web/login` redirects to the database chooser; use `/web/login?db=hv_demo`.
- Product findings (not fixed, reported to the owner): Indonesian clock-out message "Anda kehabisan waktu"; "View" = "Chế độ xem" / "Tampilan"; overtime status shows raw "Submitted"; Public holidays page untranslated and lists other companies' calendars; untranslated Done, month and day names, Ask HR categories, Clock-in/Clock-out, Gross, YTD; Vietnamese greeting uses the family name; three date styles; timesheet and overtime tables clipped on a phone; language name clipped in the top bar; Home adds annual and sick days.
