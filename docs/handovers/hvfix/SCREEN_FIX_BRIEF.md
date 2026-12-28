# HVFIX screen-check fix round (branch `hvfix-all`)

You are a builder. Work only in this worktree. Do not commit, push, deploy, start
services or other agents. Rules of `HVFIX_COMMON.md` apply (white-label: the word
"Odoo" never in anything a user can see or hear; very easy English; vi and id for new
strings; bump the manifest version of each module you change; no home-directory paths,
passwords or customer data in files).

The orchestrator upgraded a practice database to this branch and walked the employee
pages in a real browser (en, vi, id; 390 and 1280 px). Three faults remain.

## S1 · Corrected translations of existing stored terms never reach the screen (must fix)

Proof: after the upgrade, `/id/my/work/clock` still says "Anda kehabisan waktu. Jam
kerja Anda ada di lembar waktu Anda." and "Anda sudah masuk jam masuk. Pengatur waktu
terus berjalan sampai Anda keluar", although `pb_ess_workforce/i18n/id_ID.po` now holds
the corrected words. Cause: a module upgrade loads `.po` files without overwrite
(`odoo/modules/loading.py`: `overwrite_existing_translations` is off), so a changed
`msgstr` for an unchanged `msgid` whose reference is `model:` or `model_terms:` (stored
in the database, e.g. `ir.ui.view,arch_db`) keeps the old stored value. New msgids and
`code:` terms are not affected. The same will happen on every live database.

Do this for the whole fix programme, not only the clock page:
1. Compare every `.po` under the changed modules between commit `d8a3e3fd2` and the
   working tree (`git diff d8a3e3fd2 -- '*.po'`). List every entry whose `msgid` existed
   before with a different non-empty `msgstr` and that has a `model:` or `model_terms:`
   reference. Put the list (module, language, reference, old words, new words) in the report.
2. For each module with at least one such entry, add a **targeted** post-migration under
   `migrations/<new manifest version>/` that replaces only those old stored words with
   the new ones, for that language, on that module's own records. Follow the existing
   pattern in `pb_ask_hr/migrations/19.0.1.2.0/post-nav_p3d_reload_terms.py` and
   `pb_ess_workforce/migrations/19.0.1.7.2/post-migrate.py`. Do NOT use
   `_update_translations`, `_load_module_terms` or `overwrite=True` (a module-wide
   overwrite rewrites shared records; `pb_ask_hr/tests/test_board_p3d.py::test_17`
   explains why). The migration must be safe to run twice, must do nothing when the
   language is not installed or the old words are not present, and must leave a value
   alone when it is neither the old nor the new words (someone edited it).
3. For view terms, replace inside the stored arch for that language only (the per-language
   key of `arch_db`), never the English source.
4. Add a test per module that fails if the migration contains the forbidden calls and
   checks the old-to-new pairs are the ones from the `.po` diff.

## S2 · Payslip list shows the status "Done" in English on vi and id pages

`/vi/my/payslips` and `/id/my/payslips`: each slip row reads e.g. "tháng 10 2026 Done".
Show a translated status for every state the employee can see there (vi and id), without
changing what the state key controls.

## S3 · Resignation page prints a raw date

`/my/resignation`: "The Vietnam policy applies to you, so the earliest last working day
is 2027-02-11." Show it like the other employee pages now do (the shared day formatter
used by fix A7: "11 Feb 2027" in the page language). Check the rest of that page and its
confirmation and history for other raw dates.

## Checks and report
Run the JS and offline Python checks you can; compile changed Python; parse changed XML;
`msgfmt -c` on changed `.po`. Write `docs/handovers/hvfix/SCREEN_FIX_REPORT.md` (what
changed per item, the S1 list, tests and results, what must be checked on a database and
in the browser). Open questions go in `SCREEN_FIX_NEEDS.md`.
