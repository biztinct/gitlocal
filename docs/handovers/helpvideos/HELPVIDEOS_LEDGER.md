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
