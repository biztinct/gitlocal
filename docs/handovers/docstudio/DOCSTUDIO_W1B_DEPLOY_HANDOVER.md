# DOCSTUDIO wave 1b — merge and deploy phase F, the document designer (RISKY tier)

Same ritual as wave 1a. Read `DOCSTUDIO_W1A_DEPLOY_HANDOVER.md` (every step, rail and
"read first" document there binds here unchanged) and `DOCSTUDIO_W1A_DEPLOY_REPORT.md`
(what worked last time), and REUSE the scripts in `docs/handovers/docstudio/w1a/`. Ledger
rows DS-W1A-1..5 apply (sparse worktree, overlay addons, rize "+6 notes" is not expected
this time — there is no `pb_explorer` upgrade).

Differences from wave 1a:

- Branch: `origin/docstudio-f` (last `84237cb87`, already contains `origin/19.1` as of the
  wave 1a merge). Merge it into current `origin/19.1` (`--no-ff`). Phase report:
  `git show origin/docstudio-f:docs/handovers/docstudio/DOCSTUDIO_F_REPORT.md` — its deploy
  notes and its F-b section are binding input.
- Modules: NEW `pb_doc_studio` only (install `-i pb_doc_studio` on payobook,
  payobook_template, p0clone, rize, sudima; never abm). If its manifest depends on a module
  not installed on some database, STOP before go-live and report (do not install extra
  modules on a tenant on your own). Check wkhtmltopdf and the fonts the page design offers
  (Roboto, Open Sans, DejaVu Serif, Montserrat) exist on the server; a missing font is a
  finding to report, not a reason to install system packages.
- Post-merge tests: `pb_doc_studio` suite; the golden byte-stability test for untouched
  letters; the seven letter-related suites named in the F report at their recorded baseline.
- Extra go-live verification (this release must change NOTHING until a customer edits a
  document): on each database, checksum `name/subject/body_html` of every
  `pb.letter.template` before and after — identical; count of `pb.hr.letter`,
  `pb.employee.document`, `mail.mail` before/after — identical; no new active scheduled job.
- Browser walk on payobook.com (demo database, look-and-try allowed there, leave no saved
  changes): Settings › HR › Documents → gallery loads → open a letter → type a word → field
  chip → "Show only when…" → preview with a real demo person, switch person and language →
  Page tab → "Download a sample PDF" opens a real PDF → leave WITHOUT saving. Console errors
  read. If the only signed-in browser session is the owner's, use it look-only as last time
  and say so. Other databases: automated checks only.
- This Mac has ~2 GB free and three builders are working at the same time: one small local
  database, drop it and its filestore as soon as the post-merge tests are done.

Report: `docs/handovers/docstudio/DOCSTUDIO_W1B_DEPLOY_REPORT.md` (commit + push), same
contents as wave 1a. Add a "Wave 1b deploy" line to the ledger. Final message under 200
words: live on which databases, merged commit hash, what was checked in a browser and as
whom, anything that failed or was left undone.
