# MOBILEAPP P1 independent check, round 2

Checked 22 Dec 2026 against the uncommitted diff in the `mobileapp` worktree (base `d9607d3d6`), after fix round 1.
New checker; round 1 is `MOBILEAPP_P1_CHECK.md`.

Verdict: **pass**. No must-fix items. All six items in the fix brief are done. One small should-fix item and some
notes follow. None of them block P1.

## The six fix-brief items

| Item | Result | Evidence |
|---|---|---|
| 1 No JS bounce; Home tab -> `/my/home`; Home active on `/my` and `/my/home` | done | `appbar.js` (whole file, 35 lines) only measures the bar and handles Back. No `location.replace`, `assign` or `href=` appears anywhere in the changed JS (grep of the diff). `pb_me_home.py:254` Home url `/my/home`; `:244` active when `path == url` or `path == '/my'`. `/my` keeps the wall redirect (`pb_me_portal_comm/controllers/wall.py:17-25` untouched). Test `test_employee_and_roots` opens every tab and checks each one is active on its own page. |
| 2 Sign out before checking `/` | done | `test_phone_shell.py:59-62` `self.authenticate(None, None)` then fetches `/`. The test passes. |
| 3 Wall: no Back, no active tab; wall row on More | done | `pb_me_home.py:270` treats `/my/wall` as a root (no Back); no tab url or prefix matches `/my/wall`, so no tab is active. Row: `portal_templates.xml:54-58`, title "The wall" (the wall's own name, `pb_me_portal_comm/views/wall.xml:4`), group People from `pb_me_home.py:144`. Shown only when `pbme_wall`, set at `controllers/portal.py:118` from `'pb.wall.post' in request.env` and only inside `if emp:` from `_ess_employee()`, the same check the wall route uses (`wall.py:29`). `pb_me_portal/__manifest__.py` depends are unchanged: no dependency on `pb_me_portal_comm`. Tests: wall row present and opens the wall with no active tab (`test_phone_shell.py:106-112`); absent for a person with no employee (`:134-138`). |
| 4 More hides what the Home hides; test counts visible tiles only | done | `portal_templates.xml:179` drops tiles with the hidden flag and tab urls (`pbme_omit`, `controllers/portal.py:159`); the Home rules for invoices and project pages still apply because `pbme_home` is set on `/my/more`. Test `test_phone_shell.py:100` uses `not(@data-pbme-hidden)` on both sides, `:114` asserts no hidden tile or bento slot on More, `:115-116` asserts `/my/pay`, `/my/work/leave`, `/my/payslips` are not linked. |
| 5 Clock-out sheet without `<dialog>` | done | Markup `portal_templates.xml:486-496`: the "Clock out" button is `type="submit"` (submits directly with no JS); the sheet is a plain `div` backdrop with `hidden` and a panel `role="dialog" aria-modal="true" aria-labelledby`. JS `clock.js:222-234`: first submit is stopped, the sheet is shown and focus moves to "Not yet"; `:175` Not yet closes, `:176-178` backdrop click closes, `:180-183` Escape closes, `:184-186` Tab stays between the two buttons, `:188-190` focus cannot leave the open sheet, `:205-212` closing returns focus to "Clock out". `SubmitEvent.submitter` and `showModal` are no longer used. The confirm button uses `form="pbme-phone-punch"`, so it still submits after the sheet is moved to `body`. Location then follows the old path (`this.el.submit()` does not fire a second submit event, so the sheet cannot reopen). |
| 6 Stand-in tests | done | Real waiting approval: `test_phone_shell.py:64-80` creates one through `pb.approval.inbox.ask` with a real approver seat and checks "1 waiting". Real language prefix: `:118-130` activates a second website language if needed and requests `/<code>/my/payslips`, checks the final URL kept the prefix and Payslips is active. |

## Findings

| # | Severity | Where | Evidence | What "done" looks like |
|---|---|---|---|---|
| S1 | should-fix | `pb_me_portal/models/pb_me_home.py:258` | The Payslips tab is active for any path starting with `/my/pay`. That also matches the stock "payment methods" page `/my/payment_method` (`payment` is installed in the test database; route at `odoo/addons/payment/controllers/portal.py:193`). On that page the Payslips tab lights up. The brief's own rule says `/my/pay*`, so the builder followed it literally. | Match `/my/pay` exactly or `/my/pay/...` (prefix `'/my/pay/'`), plus `/my/payslips*`. Add one line to the active-tab test. |
| N1 | note | `pbme_appbar.scss:10`, `:65`; `phone_home.scss:74` | These rules use `:has()`. In browsers older than Safari 15.4, one unknown selector drops the whole rule, so on those phones the stock sub-menu bar is not hidden (line 10 also contains the plain `.o_portal_submenu`) and the bar is not hidden under the wall drawer. Only looks are affected. Odoo 19's own frontend JS needs a recent browser anyway. | Optional: split line 10 into two rules so `.o_portal_submenu` is hidden everywhere. |
| N2 | note | `pb_ess_workforce/controllers/portal.py:339,361-363` | After a punch from Home the address is `/my` (the brief asked for exactly `/my`). The page is right, but on a wall tenant a later reload of `/my` goes to the wall, not to the personal home. | Decide later whether `next=/my/home` should also be accepted. |
| N3 | note | `portal_templates.xml` (clocked-out card, `data-pbew-now`) | The large time on the clocked-out card is empty until JS fills it. Without JS the card shows a date and the button but no time. | Optional: render the server time as the starting text. |
| N4 | note | `pb_me_portal/i18n/id_ID.po` | All new strings have vi_VN and id_ID entries. I checked this with the system's own term splitter over every new or changed template, plus the Python tab labels. id_ID lacks some older Home strings ("Profile", "Documents", "My requests", "Tax Sheet", the expiry texts). They were already missing at the base commit, so this diff did not cause it. | Later translation pass. |
| N5 | note | whole diff | No user-visible "Odoo" anywhere: strings, `.po` msgstr or new templates. No customer names. The English is simple. Desktop: every new rule is under `max-width: 767.98px`, is `display: none` at 768px and wider, or belongs to the new More page only. The tile sections and punch fields were moved into sub-templates that produce the same markup. Versions: pb_me_portal 19.0.3.10.1, pb_me_portal_website 19.0.1.2.1, pb_ess_workforce 19.0.1.8.1, with the `test_06_font` pin updated. The badge now uses the `--pbim-rose` token (round 1 N9 is fixed). Code changes stay inside the three modules. | None. |
| N6 | note | `docs/handovers/mobileapp/` | `MOBILEAPP_LEDGER.md` and `MOBILEAPP_PROGRAM.md` are modified and `MOBILEAPP_P2_HANDOVER.md` is new, all with times of 12:42. They are the orchestrator's edits, not the builder's. | None. |
| N7 | note | `test_phone_shell.py:112` | On the wall page, `_check_active(page, None)` would also pass if the bar were missing. The bar is still proven on the wall, because `test_employee_and_roots` reads all five tabs from `/my`, which lands on the wall in this database. | Optional: assert the tabs are present on the wall page. |

## Tests

- **Database.** `mob_p1` was dropped and recreated from `ts_s5_walk`. The published privacy notice (id 2) was set to
  `replaced`. The filestore was copied from `ts_s5_walk` (587 MB). The wall module is installed.
- **Command.** `odoo-bin -d mob_p1 --addons-path=<odoo>/odoo/addons,<odoo>/addons,<worktree> -u pb_me_portal,pb_me_portal_website,pb_ess_workforce --test-tags=/pb_me_portal,/pb_me_portal_website,/pb_ess_workforce --stop-after-init`.
- **Result.** **15 failed, 6 errors, 253 tests.** Round 1 had 251 tests and the base commit had 244. This diff adds 9 tests.
- **New tests: 9 of 9 pass, none skipped.** The 7 `TestPhoneShell` tests pass, plus
  `test_home_punch_return_and_confirmation` and `test_home_clock_disabled`. `test_06_font` passes.
- **New failures: 0.** All 21 failures are the same 21 tests on round 1's base-commit list. Round 1's base-commit log
  (`mob_base`, 16 failed, 6 errors of 244) is still in the scratchpad. I compared the final error line of every
  failing test in that log with this run: all 21 match exactly. The one difference is `test_06_font`, which failed at
  base and now passes. The causes:
  - The wall redirect on `/my` (11 tests): `test_t2_2`, `t2_2b`, `t2_5`, `t2_5b`, `test_10`,
    `test_page_draws_the_cards`, `test_t3_9b`, `test_t3b_4`, `t3b_4b`, `test_clock_out_immediately_from_both_pages`,
    `test_http_page_ask_again`.
  - `test_08_needs_you`: data left in the template database (`'tax_number_missing' is not in list`).
  - `/` redirecting a signed-in person: `test_my_pages_get_the_top_bar_and_no_footer`, `test_t1_7` (`/bizapp`).
  - The `cssselect` package is missing: `test_admin_home_without_employee`.
  - Old markup: `test_05_grid`, the same `substring not found`.
  - Data left in the template database: `test_01_registry_covers_every_tile` (pages from other modules, not
    `/my/wall`), `test_01_profile_change_flow_and_audit` (no read access), and `TestWdgapQf3` 02, 05 and 09
    (leave days and working schedule).
- **Other checks.** The frontend bundle builds on `mob_p1`: the CSS has the new rules and no errors, and the JS has
  the shell and home-form code. `node --check` passes on `appbar.js`, `clock.js` and `me_home.js`.
- **`mob_p1` is left in place**, upgraded to the current code (versions above match the manifests).

## Not checked

- No Chrome walk. Not seen in a browser: the 390px look, the desktop look at 768px and wider, contrast on rendered
  pixels, and the iOS safe area.
- The sheet's keyboard and focus behaviour, the live timer, the More search and location prompts were read in the
  code only. They were not run in a browser or on an old iPhone.
- Translations were checked in the files, not seen in a vi or id session.
- I did not rebuild the base database. The comparison uses round 1's base-commit log
  (`/private/tmp/claude-502/s/319898256514/scratchpad/mob_base_test3.log`).
