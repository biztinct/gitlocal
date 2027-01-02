# Leave policies implementation report

## Build and release status

All five phases and the approved routing change were merged into `19.1` at `975fb080b`. The routing commit is `5083342ce`. The release stopped at the server coordination check. The original design-pack commit was `de7fbc38c` on `leavepolicy`. Its rebased commit is `3fc21e34a`. The initial application code was `4eb26dfac`.

## Regression baseline

The local integrated QA database was copied from `updflow_p4final_updates`, along with its filestore. The custom addons path pointed to the fresh worktree. The tests ran before the product files changed.

| Module | Methods | Passed | Failed or errored | Skipped |
|---|---:|---:|---:|---:|
| pb_timeoff | 119 | 110 | 9 | 0 |
| pb_leave_setup | 47 | 45 | 2 | 0 |
| pb_updates | 271 | 269 | 0 | 2 |
| pb_new_hire | 182 | 182 | 0 | 0 |
| Total | 619 | 606 | 11 | 2 |

All 22 policy tests and both year-opening tests passed unchanged. The runner reported 619 post-install tests in 1,701 seconds. The following failures predate the studio.

- `TestHolidaysFacade.test_a_run_of_days_counts_as_a_run_of_days`
- `TestLeaveRules.test_a_kind_that_says_do_not_tell_us_does_not`
- `TestLeaveRules.test_a_leave_that_has_not_started_is_still_the_persons_own`
- `TestLeaveRules.test_sick_leave_can_be_and_says_so_on_the_record`
- `TestLeaveRules.test_the_board_shows_the_backdated_chip`
- `TestLeaveRules.test_the_hr_lead_is_told_once_and_the_to_do_does_not_mail_twice`
- `TestLeaveRules.test_turning_the_switch_off_puts_the_stock_behaviour_back`
- `TestTimeoff.test_03_approve_and_refuse`
- `TestTimeoff.test_05_balance_math`
- `TestPortalHttp.test_p4_the_page`
- `TestStarters.test_r2_nothing_on_install`

The Updates large-preview latency test needs a 2,000-person fixture. Its before-and-after workbook test needs a matching pre-change workbook. The suite skipped both.

```sh
~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin -c ~/odoo19/odoo-local.conf \
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
  -d lp_qa_20261201 -u pb_timeoff,pb_leave_setup,pb_updates,pb_new_hire \
  --test-enable --test-tags /pb_timeoff,/pb_leave_setup,/pb_updates,/pb_new_hire \
  --http-port=18761 --gevent-port=18762 --stop-after-init --log-level=test
```

## Design decisions

- The owner chose “The first day of leave determines which rules apply.” The request code selects a policy using the first requested day. The list and publish language follow that same rule.
- The owner chose “Balance history” for the action, menu and list link.
- The responsive layout follows the standard's width table. At 1180 pixels the screen has three columns. At 820 it has two. Below 760 the rail becomes a horizontal strip.

## Verified facts

- The server reported UTC with offset +0000. The date helper uses the process's local date.
- The tenant menu filter in `pb_dashboard/models/menu_rails.py` keeps the payroll root and its descendants for ordinary internal users with a visible payroll root. Designated platform users retain the full launcher. When the payroll root is unavailable the original menu tree is preserved.
- The kinds domain in F66 found the matching DEMO sick-leave kind in an isolated company. All returned records matched the expected company, country and category criteria.
- In the local ORM, an unsaved record with 20 yearly days, a service allowance of eight and an opening limit of 45 returned 24 days for year three, matching the saved record.

## Phase evidence

| Phase | Commit | Methods | Passed | Baseline failures / errors | Skips |
|---|---|---:|---:|---:|---:|
| Design pack | `3fc21e34a` | | | | |
| P1 · country list, navigation and eight locked steps | `160e4855c` | 625 | 612 | 11 | 2 |
| P2 · creating and editing a draft | `737b6a3a7` | 630 | 617 | 11 | 2 |
| P3 · playable examples and shared calculations | `180d54c5e` | 637 | 624 | 11 | 2 |
| P4 · review, publish, dated changes and recovery | `0c1022163` | 643 | 630 after one isolated repeat | 11 | 2 |
| P5 · translations, keyboard, narrow screens and navigation | `fb4ead530` | 644 | 631 | 11 | 2 |
| P5 · related-screen policy links approved by the owner | `5083342ce` | 645 | 632 | 11 | 2 |

The first complete P4 run passed 629 methods, skipped two and had 12 failures or errors. Eleven matched the original baseline. The remaining hiring test timed five lookups while all regression workers were active. Its median was 0.338 seconds against a 0.300-second limit. The unmodified test passed on its own after the workers finished. A focused rerun of all 48 policy and studio tests also passed after fixing a stale-snapshot draft lookup. No hiring code changed.

The upstream hiring change at `dce8bbfd4` was also tested independently before including the new screens. All 182 hiring tests passed on that revision.

P1 Chrome walks covered both roles, the empty company, all eight locked steps, and the four named links from the list. The browser console recorded zero errors. The comparison included screenshots of the prototype, the studio and Add employee step 3 at 1440 pixels. The examples and publishing controls belong to later phases.

The “Set by your leave policy” information on Kinds of leave has no direct policy record identifier. Following it would require selecting a family by company, country and kind, with a choice among possible families. The existing chip remains informational under handover section 3.7.

P2 Chrome walks covered a reload with only a name entered, creating a complete draft, changing the rules on steps 2–7, adding and removing kinds, marking pay undecided, and reopening at the first amber step. The carry boxes showed 8, 16, 24 and 25. Opening two draft versions in separate tabs and entering the same start date produced the plain refusal on step 1. Both tabs stayed open. Direct links with a step and policy identifier also opened at the requested step. The browser console recorded zero errors.

## Equality of the annual-leave calculations

An independent local comparison ran the arithmetic directly from the pre-change Git source and from the extracted helpers. It covered every date in 2031 and leap year 2032, all 27 cutoffs, every joining rule with three yearly allowances, and both leaving rules with three employment starts. All 236,844 joining cases and 118,422 leaving cases matched exactly, including the cases referred to HR.

The preview in Chrome gave 15.83 days for a 20 March joiner and 16.67 for 10 March. At year three it carried 14 of 14 days, or 24 of 30. A 12 August departure with six days taken, four carried and monthly pay of ₹60,000 returned ₹21,000 for 10.5 days. The doctor’s note, event proof, request limit and overtime examples reacted to the current inputs. Both part-month review cases showed “HR decides.”

The two posting-method changes are reproduced below. Existing checks before and after these hunks retain their order.

```diff
@@ -349,14 +370,7 @@ class LeavePolicyEdition(models.Model):
             raise UserError(_('Select the policy edition effective on the annual credit date.'))
-        days = self.annual_days
-        if employment_start > start:
-            if self.joiner_proration == 'daily':
-                days *= ((end - employment_start).days + 1) / ((end - start).days + 1)
-            elif self.joiner_proration == 'half_month':
-                days *= self._half_months(employment_start, end) / 12
-            elif self.joiner_proration == 'monthly' and employment_start.day == 1:
-                days *= (13 - employment_start.month) / 12
-            elif reviewed_days is None or not review_reference:
+        days = self._joiner_days(employment_start, year)
+        if days is None:
+            if reviewed_days is None or not review_reference:
                 raise UserError(_('New-joiner proration needs HR-reviewed days and an evidence reference.'))
-            else:
-                days = float(reviewed_days)
+            days = float(reviewed_days)
         if not math.isfinite(days) or not 0 < days <= self.annual_days:
@@ -530,11 +544,8 @@ class LeavePolicyEdition(models.Model):
             raise ValidationError(_('Gross monthly salary must be finite and non-negative.'))
-        complete_months = start.day == 1 and end.day == calendar.monthrange(end.year, end.month)[1]
-        if self.exit_proration == 'half_month':
-            months = self._half_months(start, end, is_exit=True)
-        elif complete_months:
-            months = end.month - start.month + 1
-        elif reviewed_months is not None and review_reference:
-            months = float(reviewed_months)
-        else:
-            raise UserError(_('Partial-month exit proration needs HR-reviewed months and a reference.'))
+        months = self._exit_months(start, end)
+        if months is None:
+            if reviewed_months is not None and review_reference:
+                months = float(reviewed_months)
+            else:
+                raise UserError(_('Partial-month exit proration needs HR-reviewed months and a reference.'))
         if not math.isfinite(months) or not 0 <= months <= 12:
```

After extraction, the definitions in `pb_timeoff/models/rize_policy.py` are at lines 118 (carry limit), 140 (half months), 146 (joiner days), 159 (exit months), 355 (annual credit), 525 (exit assessment), 877 (effective-date lookup), and 1081 (request validation). The stock action and menu remain at lines 61 and 67 in the original view file. The two new actions and the menu override are at lines 12, 17 and 23 in `pb_leave_setup/views/leave_setup_actions.xml`.

## Publication and recovery evidence

The local Chrome walk published a policy with warnings, set a prospective end date, refused a bad change date, and reopened the same draft on a second visit. Two changed numbers and one changed pay decision produced exactly three difference rows. Publishing ended the preceding version on the day before the new start. The list showed the scheduled change immediately. Advancing the date for a read of the same family by one day put the previous version under “Show ended” and made the next version current. A separate draft was deleted through the confirmation dialog.

The final review displayed each warning and blocker. The two combinations the model prevents from being saved (missing required identity fields and 300 overtime hours without authority) were rendered from server checks on an unsaved local fixture. The duplicate-date, existing overlap, missing kinds and missing workflow approval paths were exercised with actual draft records. A forced failure in the existing publish method rolled back the preceding version’s end date.

Chrome also exercised a failed save, the leave-without-saving warning, retry, a failed example with its previous result still visible, concurrent editors, publication from a second tab, loading skeletons and recovery from a failed load. No browser exception occurred in these walks.

## Browser evidence

Captures below use the path `docs/handovers/leavepolicy/shots/`. After review, the completion instructions required their removal. The 56 phase screenshots, two follow-up link screenshots, and 13 temporary reference and comparison images from this run were removed. The final pre-merge walks regenerated 55 phase captures, which were also removed after review. The paths in the table identify what was inspected.

| Walk | Observed result | Capture during the walk |
|---|---|---|
| W1 | Kinds of leave opened the country list. A company with no policy saw the empty state. | `P1-manager-list.png`, `P1-empty.png` |
| W2 | An incomplete first step survived refresh. Completing the required fields created a draft. | `P2-who.png` |
| W3 | Changing joiner and exit choices revealed their respective controls. Service limits updated as the inputs changed. | `P2-carry.png` |
| W4 | Adding kinds, changing pay and removing a kind updated the counts. The country-specific maternity note appeared. | `P2-kinds.png` |
| W5 | The overtime authority and request-channel approval were required only for the choices that needed them. | `P1-step-6.png`, `P1-step-7.png` show the locked counterparts. |
| W6 | All five examples responded to their inputs. The joiner, carry and exit results agreed with the three hand calculations. | `P3-example-{join,carry,exit,ask,ot}.png` |
| W7 | The last step displayed each blocker and warning. A jump opened the corresponding step. A successful publish showed the done card and changed the list. | `P4-blockers.png`, `P4-review.png`, `P4-done.png` |
| W8 | The live rules stayed locked, the examples remained usable, and the end date could be set. Starting a change twice opened the same draft. | `P4-change.png` |
| W9 | Two rule changes and a kind's pay appeared as three differences. The next version took over on its start day. | `P4-changes.png`, `P4-same-policy-next-day.png` |
| W10 | Reopening a draft went to the first step needing attention. Confirming deletion returned to the list. | `P2-kinds.png` shows the amber step. |
| W11 | The reader could see published rules and run examples. The management controls were hidden. | `P1-reader-list.png` |
| W12 | Separate tabs tried to use the same family start date. The second save displayed the plain-language reason against step 1. | `P2-collision.png` |
| W13 | A keyboard-only draft reached publication. Three languages at five widths passed for every step with reduced motion. | `P5-{manager,vi,id}-{1440,1180,1024,820,390}-2.png` |
| W14 | All eight editable and live steps were compared with the prototype and Add employee step 3 at desktop width. | `P5-draft-{1..8}.png`, `P5-manager-1440-{1..8}.png` |
| W15 | The four related screens opened with the new names. From the grant dialog, selecting a DEMO policy and following its existing internal link opened the old form. No grant was submitted. The design also limits changes to these screens to renaming them. The owner approved changing the existing policy links. Chrome verified the grant dialog and an editable year opening open the selected live policy in the studio in a second tab. Returning preserves the original form. A read-only year-opening list link opened the same studio in its own tab. “Create and edit” opened the new studio with the entered name. It saved nothing. | `W15-grant.png`, `W15-year.png` |

## Questions for the owner

- Should an HR manager who is not a leave administrator see Leave policies?
- Should we change the rules that currently ignore a setting? These include the “ten working days” wording, the ten-day notice rule, fixed maternity days in three countries, and counting months as working days.
- Should Add employee and Workforce setup move onto the shared layout in a later release?

## Module versions

| Module | Before | Release candidate |
|---|---|---|
| pb_guided_studio | New | 19.0.1.0.0 |
| pb_leave_setup | 19.0.1.1.1 | 19.0.1.2.0 |
| pb_timeoff | 19.0.1.14.0 | 19.0.1.15.0 |

## Shared shell

The shell supplies the rail, grouped steps, responsive columns, progress, step transitions, navigation, confirmation, keyboard shortcuts and example components. Each adopting screen still supplies its field bindings, validation, draft persistence, resume point, recovery from conflicts and example calculation. The differences view and the date dialog currently live in Leave policies. Before moving the older screens, compare their save and resume behavior and identify which shared controls they actually need.

## New ledger entries

LP21 and LP22 record the owner's wording choices. LP23 describes how to preserve translations when adding a template catalog. LP24 documents the floating-point order in the yearly calculation. LP25 covers the reactive policy identifier shared by template callbacks. LP26 explains why concurrent requests starting a change need a fresh, permission-checked read under the family lock. LP27 records the original stock-form route. LP28 records the owner’s approval to direct those policy links to the studio.

## Studio review

| Standard item | Self-assessment and evidence |
|---|---|
| 1. Step structure | Pass. Five required steps, two optional steps and “Check and publish” appear in the rail. |
| 2. Live rail status | Pass. Changing yearly days, carry rules, pay decisions or the request channel updated the rail and the summary in the same edit. |
| 3. Question and lead | Pass for draft steps. The live policy uses short titles and removes the lead as required by DESIGN 12. |
| 4. Choices | Pass. Rule choices use tiles and the specified usual choice is marked. The 200/300 hours control uses the segmented choice specified for overtime. |
| 5. Summary and examples | Pass. The summary follows edits, and five distinct examples cover all eight steps. Yearly and exit examples share the calculations used by the existing operations. |
| 6. Saving and navigation | Pass under the leave-specific design. Draft changes save on leaving a step. An incomplete, new first step survives a browser reload. The other steps unlock after the first successful save. |
| 7. Final review | Pass. Blockers have destinations and disable publishing. Warnings allow publishing. The before-and-after list was checked against three deliberate changes. |
| 8. Live policy | Pass. The same studio shows locked rules with change-from-date, and a leave administrator can set the prospective end date. |
| 9. Recovery and fit | Pass locally at 1440, 1180, 1024, 820 and 390 pixels. The error, empty and loading states were exercised in Chrome. |
| 10. Visual system | The shell uses the product type, indigo, Lucide cache and the specified layout tokens. The progress ring is an SVG stroke. Narrow translated controls wrap. |
| 11. Language | English labels and the two translation catalogs are checked by static tests. Locale-specific Chrome sessions exercised translated headings and controls. The related operations retain their existing body copy under the scope ruling. |
| 12. Browser use | Chrome covered all eight steps, including a complete keyboard-only publish. Across three languages and five widths, the 120 step/width/language checks passed with reduced motion and no console errors. |

**R3.** Choices have a short title and one explanation. The longer explanation for overtime approval and the monthly timesheet opens from an info button. Four tile explanations exceed eight words. The whole-month joining rule and HR-reviewed exit rule use nine words each. The joining and leaving cutoff rules use ten and twelve words respectively. Longer field guidance includes the live-policy lock hint, the first-day-of-leave explanation, request proof and the existing-policy closure message. These retain the meaning of the binding screen design. The narrowest translated labels wrap.

**R5.** The worked examples are interactive in both draft and locked policies. The user can change the inputs with the keyboard. Publishing and recovering from errors were exercised. The subjective visual judgment remains with the owner.

**Prototype differences.** The product resolves the real company, family, date, people count and currency. It includes the document-page fold, mixed-pay share, save and conflict states, and real read-only behavior. The request example uses “Within the limits” or “Over the limit” with the prescribed footnote. Draft list rows say “Draft”. Step 1 gates creation. The product uses its existing type and omits the prototype mode switcher. These differences are specified in DESIGN 15.

A catalog cross-check found translations in both languages for all 22 shared-shell entries, 351 policy entries and five renamed actions. The two pre-existing duplicate entries in the time-off language catalogs were outside the changed terms.

## Numbered tests and full-suite command

| Handover cases | Coverage |
|---|---|
| T-01–T-03 | Family list selection, reader visibility and allowed-company access, base version, dates, and linked kinds. |
| T-04–T-08 | Four required answers before creation, configurable field allowlist, matching yearly days to the annual kind, write gates and plain-language refusals. |
| T-09–T-10 | Reusing a proposed change and committing both dates together. Forced refusal rolls back the first write. |
| T-11–T-13 | Unsaved-record helpers, joining and exit parity including review paths. Existing annual credit and exit tests remained intact. |
| T-14–T-17 | The three hand calculations, invalid inputs, other examples, and a database write count before and after preview. |
| T-18–T-20 | Each review row and destination, warnings versus blockers, effective end date and draft deletion. |
| T-21 | Full regression suites. Counts and baseline failure names are recorded separately. |
| T-22–T-23 | Visible words, both language files, registered actions, icon names and the shell's independence from leave. |

The pre-change command above used one local database. For each phase the same runner used five disposable, independent QA copies and class-qualified test selections covering the same modules. The runner checked the union of method names against the complete baseline. The effective invocation per worker was:

```sh
~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin -c ~/odoo19/odoo-local.conf \
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
  -d "$worker_database" -i pb_guided_studio \
  -u pb_guided_studio,pb_timeoff,pb_leave_setup,pb_updates,pb_new_hire \
  --test-enable --test-tags "$worker_module_and_class_selectors" --stop-after-init \
  --http-interface=127.0.0.1 --http-port="$worker_http_port" \
  --gevent-port="$worker_gevent_port" --max-cron-threads=0 --log-level=test
```

| Distinct methods | Baseline | P1 | P2 | P3 | P4 | P5 |
|---|---:|---:|---:|---:|---:|---:|
| Shared shell | 0 | 2 | 2 | 2 | 2 | 2 |
| Leave setup | 47 | 51 | 56 | 61 | 67 | 68 |
| Time off | 119 | 119 | 119 | 121 | 121 | 121 |
| Updates | 271 | 271 | 271 | 271 | 271 | 271 |
| Add employee | 182 | 182 | 182 | 182 | 182 | 182 |

At 1440 pixels the live browser measured 236 / 736 / 328 pixels for the three columns inside the product chrome. The editable comparison caught a full-width cutoff field and a publish card whose color was overridden by the generic card. The cutoff now follows the prototype’s 220-pixel maximum. Chrome measured 220 pixels for the cutoff field and RGB (237, 234, 248) for the publish card, versus white for the checklist. The action sits beside the explanatory list at wide widths. Both the leave manager and reader passed the command-palette check. The first test incorrectly expected the reader to have no search results at all. The corrected check confirmed that the Leave policies entry was absent for the reader while other global search options remained available.

## Release and live proof

The approved links were committed and pushed at `5083342ce`. The routing suite and the independent pre-merge rerun each exercised 645 methods. Each run passed 632, with 11 named baseline failures or errors and two baseline skips. The hiring timing check passed. The module counts were 2 for the shared shell, 69 for leave setup, 121 for time off, 271 for Updates and 182 for Add employee. Chrome repeated the list, creation, editing, examples, publishing, date changes, both roles, keyboard, languages and widths. The compiled-view test checked all six places displaying a policy reference. The grant, year-opening and read-only list links were also verified in Chrome.

The tested changes were merged without rewriting history and pushed to `19.1` at `975fb080b`. The preflight compared the two existing leave modules to the base branch before deployment. All 64 time-off files and 28 leave-setup files matched. All five databases had a verified nightly backup, seven hours old.

At 13:52 Sydney time on 1 December, payobook and rize showed recent user activity. While waiting for a 15-minute quiet period, the server notes acquired an unmatched START at **13:56 Sydney time (02:56 UTC)** for **CodexSingaporeOffer**. That release named `pb_guided_studio,pb_leave_setup,pb_timeoff,pb_new_hire` across payobook, payobook_template, p0clone, rize and sudima. Its commit `80ddf3d27` includes the Leave policies merge. Its upgrade list names leave setup, time off and Add employee.

Under handover section 8.2, the Leave policies release stopped before invoking the release script. No separate OK result, verification NOTE or post-release tree, version, asset, log or HTTP verification exists for this release. The other session had recorded START when this release stopped. Its outcome was unverified. The payobook DEMO publication, the three read-only India examples on rize and the sudima list check remain pending. No live policy was created or changed by this session.
