# DOCSTUDIO wave 2 — merge and deploy phases A1 + A2 + B (RISKY tier)

Same ritual as waves 1a and 1b. Read `DOCSTUDIO_LEDGER.md`, then
`DOCSTUDIO_W1A_DEPLOY_HANDOVER.md` (every step, rail and "read first" document there binds
here unchanged), `DOCSTUDIO_W1B_DEPLOY_HANDOVER.md`, and both deploy reports (what worked).
REUSE the scripts in `docs/handovers/docstudio/w1a/` and `w1b/` (clone into `w2/`). Ledger
rows DS-W1A-1..5 and DS-W1B-1..3 apply. You do not add features.

White-label rule (binding): the word "Odoo" never appears in anything a user can see or
receive. Never deploy to abm. Mail is off on purpose on rize, sudima, p0clone.

## Scope

- Branches (use the tip named in the launch prompt; each is 9+ commits behind `origin/19.1`):
  `origin/docstudio-a1`, `origin/docstudio-a2`, `origin/docstudio-b`. Phase reports on the
  branches: `DOCSTUDIO_A1_REPORT.md`, `DOCSTUDIO_A2_REPORT.md`, `DOCSTUDIO_B_REPORT.md`
  (`git show origin/<branch>:docs/handovers/docstudio/<file>`). Their deploy notes are
  binding input.
- NEW modules: `pb_doc_studio_hiring`, `pb_doc_studio_me`, `pb_doc_contracts`,
  `pb_report_pdf`, `pb_report_pdf_send` (auto-install bridge — confirm it installs itself or
  name it explicitly).
- UPGRADES: `pb_doc_studio` (A1 touched one file — bump only if its manifest version
  changed), `pb_report_builder` (→ 19.0.1.1.0), `pb_explorer` (→ 19.0.2.10.0; expect rize
  "messages +6", DS-W1A-4).
- Nothing else may reach the server. Databases: payobook, payobook_template, p0clone, rize,
  sudima.
- If any new module's manifest depends on a module not installed on some database
  (e.g. the Hiring or My Payobook modules on a tenant), STOP before go-live and report — do
  not install extra modules on a tenant on your own. Decide per database from
  `ir_module_module` BEFORE the service stops.

## Steps (differences from wave 1a only)

1. **Merge** into current `origin/19.1` in a fresh sparse release worktree: a1, a2, b
   (`--no-ff` each). Conflicts expected only in docs/ledger; a code conflict → stop and
   report. Check whether the 9+ newer commits on `19.1` touched `pb_explorer`,
   `pb_report_builder`, `pb_doc_studio`, `pb_lifecycle`, the Hiring module or `pb_me*`; if
   yes, re-run that module's suite after the merge.
2. **Post-merge tests**, ONE local database (`docstudio_w2_`, dropped with its filestore
   afterwards): suites of the five new modules, `pb_doc_studio`, `pb_report_builder`,
   `pb_excel_layout`, `pb_explorer`. Baselines from the reports: Hiring suites 10
   pre-existing failures, `pb_contracts` 78/79, 3 known hub failures; "is fast" tests under
   load are noise (DS-W1B-2). Combined checks no builder could do alone:
   - PDF button and Excel-layout button both render on a built report and a saved Explorer
     view (contracts C2 + B);
   - A1's kept golden script: letters nobody edited are byte-identical before/after;
   - a contract document (A2) and an offer letter (A1) both render with the same page design.
3. **Push** merged `19.1` (scan for passwords/keys; never `outputs/`, `SUDIMA/`, `RIZE/`).
4. **Deploy, RISKY tier** — full ritual. Rehearsal on a hidden copy of ONE tenant (jobs +
   mail servers off first) including the golden letter check. Per DB, one at a time:
   `-i <new modules installed-dependency-permitting> -u pb_doc_studio,pb_report_builder,pb_explorer`.
   The orchestrator relays the deploy notice to peer sessions; you still read
   `/opt/deploy-notes.md`, take `/tmp/payobook-studio-deploy.lock`, write START/DONE.
5. **Verify** as wave 1a/1b plus: `pb.letter.template` wording checksums identical
   before/after EXCEPT rows the new modules add (list them); counts of `pb.hr.letter`,
   `pb.employee.document`, `mail.mail` identical; no new ACTIVE scheduled job
   (payobook_template ends with its jobs off); shipped contract wording carries the
   "Sample wording. Have your own lawyer check it before you use it." note on screen and
   NEVER in a PDF.
6. **Browser walk on payobook.com** (QA login, console read, leave nothing saved):
   - Settings › HR › Documents: "Hiring" group shows offer letters; preview one with a real
     offer; language choice visible; contracts group shows per-country wording with the
     sample note.
   - A contract panel: print the contract document → real PDF, two-column bilingual reads
     correctly; view-only login (if one exists) can download but not file.
   - My Payobook: request/download a certificate → PDF. Print one certificate in the
     "Clean" font in Vietnamese and look at bold names (A1 saw them squashed on the Mac —
     report what the server does, with a screenshot).
   - Insights › Build a report → PDF button → designer shows the real first page → change a
     column width → download; check a LONG report (several pages: every page has rows, one
     page number, "Printed on"). Only "Clean" and "Classic serif" are offered (owner ruling
     2026-11-24: no extra fonts installed on the server).
   - One LONG letter from the document designer (2+ pages) downloads with all text present
     (B found long PDFs losing text with web fonts — report, do not fix).
   - Explorer: saved view → PDF button; "Send regularly" shows the PDF choice.
   Other databases: automated checks only.
7. DONE line, release the lock.

## Rails

As wave 1a. Any failure during the real upgrade: restore that DB, start the service, FAILED
line, report. Usage-limit (429): never pause mid-upgrade.

## Report — `docs/handovers/docstudio/DOCSTUDIO_W2_DEPLOY_REPORT.md` (commit + push)

Same contents as wave 1a, plus the two font/long-PDF findings. Add a "Wave 2 deploy" line
to the ledger. Final message under 200 words: live on which databases, merged commit, what
was checked in a browser and as whom, anything that failed or was left undone.
