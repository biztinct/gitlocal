# WDGAP — rules for every builder in the side-by-side waves (from 2026-11-15)

The owner chose speed: steps are built SIDE BY SIDE by separate builders, each step goes
live ONCE when all its phases are done. Up to eight builders work at the same time in
separate worktrees. You are one of them: implementer AND tester/self-reviewer. You do
NOT deploy and never touch the live server.

Read first, in this order: `WDGAP_LEDGER.md` (origin/19.1), this file,
`WDGAP_OWNER_RULINGS_2026-11-15.md`, your step's FACTS document (verified plumbing with
path:line — do not re-derive; re-locate by name if a line moved), then your phase section
in the step handover. These files live in the MAIN checkout and are NOT in git:
`/Users/adity/Documents/GitHub/gitlocal/docs/handovers/wdgap/` — read them from that
absolute path.

## Binding rules

1. White-label: the word "Odoo" never appears in anything an end user can see (labels,
   help, errors, emails, PDFs, exports, `.po` msgstr). "Payobook" never appears in
   generic `biz_*` modules. Technical identifiers and comments are untouched.
2. Stay in your lane. You may create your phase's NEW modules and edit ONLY the existing
   files your phase section lists. Everything else is extended by inheritance from your
   own module (`_inherit`, view inheritance, existing extension hooks, the probe pattern
   for optional modules — never a hard dependency on another builder's new module).
   Never edit: `pb_lifecycle/` (another programme is building there), `pb_pack_*`
   (postponed), `pb_me_portal` (use its hooks), anything another phase owns. If you
   believe an out-of-lane edit is unavoidable: STOP that item, finish the rest, and
   report exactly which file/lines and why.
3. Nothing that changes a payslip figure unless your phase section says so; where it
   does, existing regular/top-up/extra runs with no new data must stay byte-identical
   (golden test) and every new input follows the paid-once reservation pattern.
4. Silent install on every tenant (module-sync rule): a new module installs with empty
   boards, no job that emails anyone, no demo data, nothing switched on for a customer
   until they set it up. New crons: safe on an empty database and quiet.
5. Design mandate (verbatim, binding): "extreme WOW, best in class". Cockpit pattern,
   quiet board (grey at zero, colour only to act), filter kit, Lucide icons — no emoji,
   no gradients, locked palette. Test every board INSIDE its hub.
6. Plain screen words: short, no internal vocabulary; reuse words already on screen.
7. Translations: `vi_VN.po` + `id_ID.po` for every new string (three things a PO entry
   needs — memory `po-translation-loading-rules.md`); PO parse gate.
8. Rights: least access; portal (employee) users only reach their own records through
   controllers/record rules you test with a real portal user; multi-company rules;
   never add two currencies.
9. Tests: numbered in your report; write them for every item and safety rail; run the
   full suites of every module you edited — failure set must equal the recorded
   baselines in the ledger/reports. Browser walk on a local copy (Chrome MCP, console
   clean) for every new screen. Static gates.
10. Disk is tight and shared with seven other builders: ONE local test database at a
    time, prefix `wdgap_<phase>_` (e.g. `wdgap_s5a_`), drop it when done; do not leave
    filestore copies. Never touch another builder's database.
11. Never wait silently on a background run — poll with a bounded loop.
12. Git: branch `wdgap-<phase>` (e.g. `wdgap-s5a`) from current `origin/19.1`, your own
    worktree, feature-scoped commits with explicit paths (never `git add -A`, never
    stash, never force-push), no passwords or customer data, never commit `outputs/`,
    `SUDIMA/`, `RIZE/`. Push your branch. No merge, no deploy. Commit messages end with
    `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
13. Usage-limit (429) error: WIP commit + push, write "Where I stopped" in your report,
    end with PAUSED. Do not retry in a loop.
14. Deferred items go into your report under "Left for later" (the orchestrator keeps
    `WDGAP_DEFERRED.md`). Do not silently drop scope.

## Report — `docs/handovers/wdgap/WDGAP_<PHASE>_REPORT.md` on your branch (commit it)

What was built per item; files edited outside new modules; test table vs baseline;
rails; contracts other phases rely on (method names, field names, return shapes);
deploy notes (install/upgrade order, anything touching pay → rehearsal note, data
migrations); owner questions written as plain real-world questions; left for later;
gotchas → ledger rows. Final message under 250 words.
