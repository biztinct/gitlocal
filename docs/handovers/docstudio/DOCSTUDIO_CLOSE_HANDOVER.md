# DOCSTUDIO close-out wave — lessons (L), leftover fixes (Z), then one merge-deploy-and-walk (D)

Owner 2026-11-26: "continue and complete implementation and checks". Everything of the
department is live x5 (see `DOCSTUDIO_LEDGER.md`, reports W1A / W1B / W2 / PDFFIX on
`origin/19.1`). This wave closes what is still owed. Read the ledger (rules bind unchanged),
`WDGAP_WAVE_RULES.md`, and the reports named below. Branch from the LATEST `origin/19.1`
(other sessions push hourly). Builders never touch the live server.

Binding: "Odoo" never in anything a user can see or receive. Design mandate (verbatim):
"extreme WOW, intuitive, out-of-this-world experience, best in class." Plain screen words.
vi_VN + id_ID for every new string, PO parse gate. Never commit passwords, `outputs/`,
`SUDIMA/`, `RIZE/`. Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
The live PDF engine is now wkhtmltopdf 0.12.6.1 with patched Qt: old WebKit, NO flex/grid in
printed templates; this Mac has no wkhtmltopdf (PDF proof happens on the server, in D).

## Stream L — lessons for the new screens (branch `docstudio-close-l`)

Standing rule "lessons follow screen changes". Read `docs/handovers/PBLEARN_LEDGER.md`,
`docs/handovers/learnrev/` closeout + ledger and `docs/handovers/learnrefresh/` for how
lessons, paths, anchors and replicas are authored in `pb_learn` (and the trap: the
generator wipes `pb_learn/i18n/vi_VN.po` — restore it). Clone the nearest existing lesson of
each kind; do not invent a new lesson format.

New lessons (short, task-shaped, each ends with the learner having made something):
1. Build your own report (Insights › Build a report): pick data, add fields, group, save.
2. Fill my own Excel layout (from a built report and from a saved Explorer view).
3. Design a letter (Settings › HR › Documents): wording, fields, "Show only when…",
   preview with a real person, language versions, page design, a company's own copy.
4. Offer letters and certificates in the designer (Hiring group; language of an offer).
5. Contract documents per country (the sample-wording note; print from the contract panel).
6. Design the PDF of a report (PDF button; column widths; "Send regularly" as PDF).
Also: check every EXISTING lesson, tour anchor and replica that touches a screen this
department changed (Insights toolbar, Explorer toolbar + scheduled-send drawer, Settings ›
HR cards, Hiring offer panel, contract panel, My Payobook certificates) and update them.
Place the new lessons in the fitting existing path(s); English + vi + id. Tests: the
pb_learn suite at its baseline + anchors resolve (existing anchor checker). Walk each new
lesson once in Chrome MCP on a local database (if the Chrome MCP profile is held by another
session, say so — do not kill it). Report `DOCSTUDIO_CLOSE_L_REPORT.md`.

## Stream Z — leftover fixes (branch `docstudio-close-z`)

1. Indonesian (and Vietnamese if also missing) "Every month" / "One-off" in the pay table of
   built-in offer letters nobody has edited. The rule against editing the Hiring module is
   lifted for THIS string fix only: smallest possible change (translation entries or the
   string source), no logic. See `DOCSTUDIO_A1_REPORT.md` on `origin/19.1`.
2. Three Insights PDFs fail with "template not found": analytics headcount, personnel
   costs, statutory contributions (pre-existing; `DOCSTUDIO_PDFFIX_REPORT.md` §"not fixed").
   Find the cause. If the fix is small and local (wrong template id, missing data file in a
   manifest), fix it with a test. If these reports are dead legacy buttons, do NOT build
   them: report which screen exposes them and propose hide vs repair (owner decides).
3. Offer-letter names stay English on Vietnamese screens ("Offer letter — Vietnam"), and the
   designer title box shows the English name while the gallery card is translated: make both
   follow the screen language (W2 deploy report §8).
4. Contract preview for a Vietnamese person on the Vietnam copy defaults to "English (US)
   (their language)" with an odd line — make the designer preview pick the same language
   the contract panel picks (W2 report §8).
5. Report PDF, patched engine: reopen "Friendly" and "Modern" for report PDFs ONLY if the
   PDFFIX report shows they now print real text with correct spacing at report sizes; else
   leave two fonts and say why. (No fonts installed on the server — owner ruling.)
Tests per fix, version bumps, vi/id. Suites of touched modules at their recorded baselines.
Report `DOCSTUDIO_CLOSE_Z_REPORT.md`.

## Stream D — merge, deploy, and the owed checks (after L and Z; orchestrator launches)

Ritual = `DOCSTUDIO_W2_DEPLOY_HANDOVER.md` (and what it references), scripts cloned from
`docs/handovers/docstudio/w2/` and `pdffix/`. Then the owed checks on payobook.com as the QA
login with a REAL browser (Chrome MCP; console read; nothing left saved):
- every new studio screen and every PDF kind (letter sample, contract document, long report
  page 1 + a middle page, Explorer PDF, standard + themed payslip);
- the offer language choice beside "Which letter" in the Hiring offer panel;
- a real HR-officer-level login: Insights button visible, only "Build a report", no payroll
  tabs — use an existing demo HR login on payobook (demo database; do not create logins on
  tenant databases);
- view-only person on a contract: download only, cannot file — if payobook has no such
  login, create one demo person + login on payobook ONLY, named with the DEMO prefix, check,
  then archive the login (demo data may be added, never deleted);
- each new lesson opens and its anchors land on the real screens.
If the Chrome MCP profile is held by another session: wait and retry for up to 30 minutes,
then report it as not done — never use the owner's own Chrome profile for a QA sign-in.
Finally write `docs/handovers/docstudio/DOCSTUDIO_CLOSEOUT.md`: what shipped per study line,
owner rulings, open items, traps for the next department. Commit + push.
