# DOCSTUDIO wave 1a — merge and deploy phases R + X (RISKY tier)

You are the merge-and-deploy agent. You do not add features. Phase F (document designer) is
still being built and is NOT part of this release.

## Read first

1. `/Users/adity/Documents/GitHub/gitlocal/docs/handovers/docstudio/DOCSTUDIO_LEDGER.md`
2. Phase reports on the branches: `git show origin/docstudio-r:docs/handovers/docstudio/DOCSTUDIO_R_REPORT.md`
   and `git show origin/docstudio-x:docs/handovers/docstudio/DOCSTUDIO_X_REPORT.md` — their
   "deploy notes" sections are binding input.
3. The deploy ritual, do not re-derive: repo `CLAUDE.md` ("Deploy contract"),
   `docs/handovers/formstudio/FS16_HANDOVER.md` lines 82-104 (fullest written ritual),
   `docs/handovers/wdgap/WDGAP_PR_DEPLOY_HANDOVER.md` + `WDGAP_PR_DEPLOY_REPORT.md`
   (structural precedent for a merge-deploy of parallel branches), and these memory files in
   `/Users/adity/.claude/projects/-Users-adity-Documents-GitHub-gitlocal/memory/`:
   `payobook-deploy.md`, `deploy-notes-file.md`, `tiered-deploy-rule.md`,
   `parallel-session-deploy-etiquette.md`, `cron-snapshot-boolean-trap.md`,
   `copy-db-runs-live-crons.md`, `tenant-module-sync-rule.md`, `payobook-qa-login.md`,
   `payobook-first-deploy.md` (script traps: use `~/pb_upgrade.sh`), `never-deploy-abm.md`,
   `tenants-not-yet-in-use.md`, `nightly-backups.md`.

## Scope

- Branches: `origin/docstudio-r` (last `993195e9f`), `origin/docstudio-x` (last `5ccdfd664`).
- Modules: NEW `pb_report_builder`, NEW `pb_excel_layout`, UPGRADE `pb_explorer`
  (→ 19.0.2.9.0). Nothing else may reach the server.
- Databases: payobook, payobook_template, p0clone, rize, sudima. NEVER abm.

## Steps

1. **Merge** in a fresh release worktree cut from current `origin/19.1` (fetch first; other
   assistants push often): merge `docstudio-r`, then `docstudio-x` (`--no-ff`). Conflicts are
   expected only in docs; a code conflict → stop and report. If `origin/19.1` moved
   `pb_explorer` since the branch point, re-run the `pb_explorer` suite after the merge.
2. **Post-merge tests** on ONE local database (`docstudio_w1a_`, live module set, dropped
   after): suites of `pb_report_builder`, `pb_excel_layout`, `pb_explorer`,
   `pb_insights_hub`, `pb_insights`, `pb_people_reports`. Failure set must equal the
   baselines recorded in the two reports (3 known hub failures). Then one combined check the
   builders could not do alone: with BOTH modules installed, the report builder toolbar shows
   the Excel-layout button (contract C2) and "Try it" fills a workbook from a saved built
   report (contract C1). A failure here → fix only if it is a small contract mismatch (list
   the edit), otherwise stop and report.
3. **Push** the merged `19.1` (scan the unpushed diff for passwords/keys first; never commit
   `outputs/`, `SUDIMA/`, `RIZE/`). No force-push.
4. **Deploy, RISKY tier** (new module installs): full ritual from the precedents — read
   `/opt/deploy-notes.md` and stop if another START has no DONE; announce to other live
   sessions (ListAgents → SendMessage) and take the lock; confirm no signed-in owner activity
   / demo in progress; START line; backups of all five DBs; rehearsal on a copy of ONE tenant
   with jobs and mail servers switched off BEFORE anything else (copy-db trap), copy dropped
   afterwards; cron id snapshot per DB before/after (boolean trap) and switch off any job the
   upgrade re-activated (payobook_template must end with its jobs off); clean staging dir;
   stage with `git archive` of the three named modules from the merged commit; per-module
   scoped `rsync --delete` into `/odoo/odoo-server/addons/<module>/`; check the server has the
   Python libraries the modules import (lxml, openpyxl) before stopping the service; stop;
   per DB `-i pb_report_builder,pb_excel_layout -u pb_explorer`, one DB at a time, stop at
   first failure; asset purge + assets version bump per DB; start; warm each site with curl.
5. **Verify**: every deployed module tree byte-identical on both sides (skip `__pycache__`,
   `*.pyc`, `.DS_Store`); manifest version == `ir_module_module.latest_version` in all five
   DBs (normalise the `19.0.` prefix); log clean of tracebacks; both new modules `installed`
   ×5; no new active cron; nothing mailed.
6. **Browser walk on payobook.com** (Chrome MCP, QA login, console errors read):
   Insights → Build a report: open an example, add a field, group, save, Excel download;
   Explorer: save a view → Use my Excel layout → upload a small generated workbook → click a
   cell → Try it → file downloads; scheduled-send drawer shows the "Send as" choice. Then as
   an HR-officer-level user (find or use an existing demo HR login; do not create logins on
   tenant databases): Insights button visible, only "Build a report" tab, no payroll tabs.
   Other DBs: automated checks only (files, versions, served JS contains the new code).
7. DONE line in `/opt/deploy-notes.md`; release the lock.

## Rails

- White-label: nothing you write to a screen, file name or email may contain "Odoo".
- Any failure during the real upgrade: restore that DB from its backup, start the service,
  write FAILED in the deploy notes, report. Do not leave a database half-upgraded.
- Do not touch anything not named here. Do not "tidy" other sessions' worktrees or branches.
- Usage-limit (429): never pause mid-upgrade — finish the current DB, start the service,
  write where you stopped, end with PAUSED.

## Report — `docs/handovers/docstudio/DOCSTUDIO_W1A_DEPLOY_REPORT.md` (commit + push)

Merge result and commit hashes; post-merge test table; rehearsal result; per-DB table
(installed versions, cron counts before/after, backup file); verification evidence; browser
walk findings (with any defect found, even cosmetic); anything left undone. Final message
under 200 words, stating plainly: live on which databases, what was checked in a browser and
as whom, and anything that failed.
