# DOCSTUDIO PDFFIX — PDFs print no letterhead / footer / page numbers; "Clean" text is not selectable (RISKY tier, server change)

Owner asked 2026-11-24: "fix the PDF faults". Source: `DOCSTUDIO_W2_DEPLOY_REPORT.md` §7c + §8
(`git show origin/19.1:docs/handovers/docstudio/DOCSTUDIO_W2_DEPLOY_REPORT.md`). Read it, the
ledger, and the deploy ritual documents named in `DOCSTUDIO_W1A_DEPLOY_HANDOVER.md`.

## Verified facts (do not re-derive)

- Live server (`ssh Payobook19v2`, Ubuntu 24.04.4, x86_64) has `wkhtmltopdf 0.12.6` from the
  Ubuntu package `0.12.6-2build2` at `/usr/bin/wkhtmltopdf` — the build WITHOUT patched Qt.
  That build silently ignores `--header-html` / `--footer-html` (so no company header, footer
  or page numbers in ANY PDF since the server was built) and draws web fonts as outlines (no
  selectable text, files up to 40x bigger). This is the working diagnosis; confirm it in step 1.
- `fc-list` has DejaVu only; no Roboto / Open Sans / Montserrat system fonts. Owner ruling
  2026-11-24: do NOT install extra fonts on the server. That ruling stands.
- `web.base.url` = https://payobook.com on payobook; the server reaches its own address.
- This Mac has no wkhtmltopdf; do not install one here. All PDF proof is made on the server.

## Fix

Install the upstream build **with patched Qt** (wkhtmltopdf/packaging release `0.12.6.1-3`,
`wkhtmltox_0.12.6.1-3.jammy_amd64.deb`; if a noble build exists prefer it) from the official
GitHub release only; record its sha256 and compare with the release's published checksum.

1. **Prove side by side first, change nothing live.** Unpack the .deb into a scratch folder
   (`dpkg-deb -x`, no install). Confirm `--version` says "with patched qt" and it runs
   (missing shared libraries → list them; installing ordinary dependency packages such as
   `xfonts-75dpi`/`xfonts-base` is allowed, fonts for the designer are not). With BOTH
   binaries render the same inputs and compare: (a) a minimal page with `--header-html` /
   `--footer-html`; (b) through the application in a server shell with the binary path
   pointed at the scratch copy for that process only (rolled back, nothing stored): one
   payslip, one letter with letterhead, one contract document, one report PDF of 80+ pages,
   one Explorer PDF, on payobook; and one payslip + one letter on rize and sudima (they are
   the real customers — their payslip must not get worse). Draw pages with `pdftoppm`, check
   `pdffonts` / `pdftotext`. Keep before/after pictures in
   `docs/handovers/docstudio/evidence_pdffix/` (NO real employee pay or names from rize or
   sudima in committed pictures or text — demo data from payobook only; tenant evidence
   stays on the server under `/odoo/backups/docstudio-pdffix-<stamp>/`).
2. **Judge the after-pictures before switching.** Every existing document type now gains a
   header and footer it never printed before. Look for: header overlapping the body, doubled
   page numbers (report PDF: exactly one "Page x of N" and one "Printed on" line), margins
   that push a one-page payslip onto two pages, a letterhead printed twice (page frame plus
   company layout), right-most column of the long report still cut at the page edge. Fix in
   OUR modules only (`pb_doc_studio`, `pb_report_pdf`, `pb_doc_contracts`, bridges) by
   branch `docstudio-pdffix` from `origin/19.1`, with tests, version bump, vi/id strings if
   any. A fault in a module outside the studio (payslip layout etc.) → do NOT edit it; list it
   with a picture. If a rize or sudima payslip gets worse and it is not ours to fix, STOP
   before switching and report.
3. **Fonts after the fix.** Check whether "Clean" now embeds real text (`pdffonts` lists a
   font, `pdftotext` returns the words) and whether Vietnamese bold names and a 2-page letter
   are intact. Report plainly for each of the four on-screen fonts whether it now prints
   correctly. Do not widen the font choices B and A2 narrowed; report what could be reopened.
4. **Switch (RISKY tier, full ritual):** `/opt/deploy-notes.md` read, no open START / HOLD,
   lock `/tmp/payobook-studio-deploy.lock` (if another session holds it, wait), START line,
   15-minute quiet check on rize / payobook / sudima, backups x5 only if a module upgrade
   ships with it. Keep the old binary restorable: note the exact Ubuntu package version, and
   prefer making the application use the new binary without removing the old package (the
   .deb installs to `/usr/local/bin`; verify which one the service's PATH resolves, and that
   `/etc/odoo-server.conf` is not changed unless needed — if it is, back it up first).
   Restart the service once; warm the five sites. Module changes from step 2 ship in the same
   window per the normal per-module rsync + per-DB `-u`, cron snapshot, asset purge.
5. **Verify on all five:** the running service reports the patched build; one real PDF per
   database through the site code path shows header, footer, page numbers; rollback command
   written in the report and in the DONE line.
6. **Browser walk on payobook.com (QA login, nothing left saved):** download a letter sample,
   a contract document, a long report PDF and a payslip; look at page 1 and a middle page.

## Rails

White-label: "Odoo" never in anything a user sees or receives. Never abm. Mail is off on
rize / sudima / p0clone on purpose. NEVER `rsync --delete` into the addons root. Never commit
passwords, `outputs/`, `SUDIMA/`, `RIZE/`; scan before pushing; no force-push. No upgrade or
restart during signed-in owner/demo activity. Failure after the switch → put the old binary
back, restart, FAILED line, report. 429: never pause mid-switch. Trailer:
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Report — `docs/handovers/docstudio/DOCSTUDIO_PDFFIX_REPORT.md` (commit + push)

Diagnosis confirmed or not; before/after table per document type per database; what changed
in code; font table; rollback; everything not fixed or not verified, stated plainly. Ledger
row + "PDFFIX" line. Final message under 200 words.
