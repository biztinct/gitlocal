# HVFIX: screen faults found while recording the help videos (owner asked for them to be fixed, 28 Dec 2026)

You fix product faults in this worktree (branch from origin/19.1). You do not commit, push, deploy, start the app or
touch a database. The orchestrator tests on a local practice copy and in Chrome and sends failures back.

## Hard rules
- **White-label: the word "Odoo" never appears in anything a person can see** (labels, help, errors, translations,
  emails, exports). Technical identifiers stay as they are. When you touch a file that has such a string, fix it.
- All user-facing text in very easy English, short sentences. Vietnamese and Indonesian go in the module's
  `i18n/vi_VN.po` and `i18n/id_ID.po`. A `.po` entry only loads when its reference comment, its msgid and the source
  term match exactly: copy the pattern of existing entries in the same file (`#. odoo-javascript` / `#. odoo-python`
  code entries, `model_terms` for templates). Strings built in JS or Python must go through `_t` / `_()` first.
- Shared screens must work for every company: never hard-code a customer or the practice company.
- Follow the existing Payobook look (Inter, tokens, existing components). Contrast 4.5:1, visible focus, no sideways
  scroll at phone width, nothing cut off or overlapping at 1280 px wide.
- Never xpath into a stock (framework) template. Do not touch standard addons. Do not change security so that people
  see MORE than before, except where the fix below says so.
- Smallest change that fixes the fault. Add or extend a test for every logic fix. Bump the manifest version of every
  module you change (patch level). Do not touch `docs/deploy/PENDING.md`.
- Stay inside the modules your brief names. If a fault needs a change elsewhere, write it in your NEEDS file instead.
- If a fault turns out to be intended behaviour or needs an owner decision, do not guess: explain in the NEEDS file
  what the choice is in plain words.

## Report
`docs/handovers/hvfix/HVFIX_<LETTER>_REPORT.md`: per fault: cause (file:line), what you changed, the test, how to
see it on screen (path, role, language, width), and what you could not verify without a running app.
`docs/handovers/hvfix/HVFIX_<LETTER>_NEEDS.md`: open questions and anything left unfixed, with the reason.
