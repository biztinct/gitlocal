# S5 · A client administrator can use confirmed answers

Updated in the selfserve-s5 worktree from f8a6efba7. The feature defaults to off. This update was checked offline. No site or database was opened or changed. This work remains uncommitted and has not been pushed or deployed.

## Sign-in and plan checks

Contacts use the Client set-up layout to choose their password and, when required, set up two-step sign-in. Both pages use the existing sign-in forms and validation. The sign-in pages are independent of the switch for applying answers. The contact can sign out or continue to Client set-up after saving. Website permissions are unchanged. Employees and full administrators keep the standard pages.

A manager who still needs to choose a password is left out of the list. The plan explains why in English, Vietnamese and Indonesian. Opening the review or saving also checks this requirement. The plan keeps private sign-in checks out of both individual and combined grouped reports.

The current company rule covers internal accounts. The new contact test simulates the rule covering a contact and leaves the actual password and app-code checks in place. This update does not expand the company rule.

## What changed

- In Client set-up, a full administrator can open the plan, choose **Who turns answers into settings?**, select an eligible person and press **Save choice**. Our team checks all by default. The other choices allow everyday questions or all eligible questions. The plan shows who was chosen and when. Only the team sees who gave permission.
- The list checks the company, role, active internal account, password and previous sign-in. Full administrators and contact accounts cannot be chosen. One person can still use separate contact and administrator accounts. The server checks the signed-in person again for each change. Ordinary writes, imports, copies and defaults cannot give permission.
- The chosen manager can press **Stop this**. Permission also ends when sign-in details change, either administrator no longer qualifies, the site goes live, the team takes over the answers, the feature is switched off or five passwords are wrong within 15 minutes. The plan shows the reason and time. Reviewing or saving checks the permission again. Once it ends, the team must make a new choice.
- Contacts still submit answers. A confirmed answer says who will check it. The note disappears once the change is in use. The contact confirmation page, link, mail, password checks for applying answers and related account tracking are gone.
- In **Configure**, the chosen manager can check an answer, compare the current and proposed settings, tick the required boxes and press **Use this on our site**. They can also send it back with a note. The review counts questions in use and identifies work for the team. English, Vietnamese and Indonesian wording is included.
- The manager enters their own password on the first press and after 15 minutes without a successful press. A new permission or session requires the password again. The server checks the exact answer, revision, company, permission, current settings, proposed settings and warnings against the preview. One operation uses the granting administrator’s usual rights. The team keeps the history and undo controls. Other readers see “Payobook team” for the person who gave permission, even when the feature is off.
- Version 19.0.22.0.0 includes an upgrade script that switches the feature off, records the end of each old permission, resets old choices and drops 11 old plan columns and one old undo column. Existing records of who applied a setting are retained. The script has not run.

## Questions the team handles

I checked the question list and approval routes for decisions about access, role holders and cover. **All questions** still leaves the following decisions with Payobook.

| Questions | Decision |
| --- | --- |
| AP-50, AP-56 | Who approves giving someone access, handing it over or allowing support access. |
| AP-57 | Who approves suspending a workspace, closing it or changing its plan. This question is hidden and stays with the team in every choice. |
| AR-03, AR-04 | Who holds an approval role, who is the backup and who can stand in. |
| HI-01, AP-20 | Recruiters, hiring leads, their cover and who approves that cover. HI-01 already stays with the team. AP-20 has no active settings pack. |
| WS-03, WS-19, WS-20 | Workspace responsibility, permanent roles and access role owners. None can be applied by the client administrator. |
| PE-05, CM-03 | Reporting lines, HR responsibility and the person who receives staff questions. These are already outside client changes. |

The approval review includes the extra notes about what changes and what can be undone. Current working weeks and late groups show how many people have settings without listing their names. An old review asks the reader to check again. If simultaneous changes still conflict after automatic retries, the page gives a short message.

## Scope and size

- Whole pb_client_setup module against efe224261, including new files, tests and translations — 3,920 lines removed, 2,227 added, 1,693 fewer lines overall.
- Module excluding tests and translations — 1,390 lines removed, 860 added, 530 fewer lines overall.
- Counts exclude the two handover test scripts and this report.
- I left staff clock and project access with Payobook because it can give people system access. I counted archived companies when checking for shared settings. For named roster assignments, the preview omits previous people’s names. These choices limit what the client can change or see.

## Plain checks run one at a time

| Check | Result |
| --- | --- |
| Permission rules | 6 tests passed, covering the three choices, protected settings, exact ticks, changed previews, password timing and the rolling failure window. |
| Contact sign-in forms | Compared both contact templates with the originals. Words, fields, submit actions, form protection, error messages and sign-out links passed. Simulated initial pages, validation replies and redirects passed. |
| Manager and report checks | Simulated the password rule when absent, pending and complete. Checked private fields in grouped reports and an ordinary count. Passed. |
| Setting types and translations | 71 types and 130 visible questions passed across all three choices. The separate check for hidden question AP-57 also passed. On a single-company site, 30 questions stay with the team even in the widest choice. |
| Set-up packs | 15 tests passed. |
| Usual choices and question bands | 149 decisions in three languages and 353 question entries passed. |
| Simulated review checks | The order of checks, five reasons for ending permission, a valid action and the last retry response passed with simulated records. |
| JavaScript with simulated calls | A changed review, clearing the password, reloading and an ended permission passed. Earlier plain checks covered saving and stopping the choice, required ticks and review refresh. No screen was rendered. |
| Source checks | 133 Python files and 16 XML files passed. JavaScript syntax and whitespace checks passed. Both translation files passed with existing warnings about missing catalogue header details. |
| Answer page queue | The earlier run could not start because jsdom is missing. No dependencies were installed. |

## What still needs checking

The change needs a separate test run before anyone enables it. The following checks were outside this build’s limits.

- Run the new sign-in tests in TestGuidedClient with client application switched off. Check a given password, invalid entries, rejected form submissions, the app picture and code, successful saves, return to Client set-up and sign-out. Check the regular employee and administrator pages too. These tests need a database. The original contact error has not been retested on a running site.
- Run the upgrade on an older test copy. Check that each old permission has one ending in the history, earlier activity remains, the switch is off and the old contact path is unreachable.
- Run the account, direct request and setting tests. The new cases include the chosen manager, a second manager, a contact, an HR manager, another company’s manager and the full administrator. They cover the main plan, review and save calls and attempts to call private methods. Coverage of every method and role combination has not been established.
- Verify real sign-in, changed sign-in details, both administrators’ eligibility, idle time, five failed passwords across sessions, loss and restoration of roles, going live, stale answers, simultaneous changes and retries, sending an old page back, saved values, attribution, rollback and undo. Inspect actual responses for private names, links, hidden values and technical errors.
- Compare database query counts and screens with efe224261 while the switch is off. The added query test compares warmed calls with the switch check bypassed and a user write with the inherited method. It cannot prove equality to the parent revision. With the feature on, certain role and company edits lock all plans in order to prevent a simultaneous grant. Check the cost on a busy site.
- Run the screen tests and inspect the plan, contact note and review at 390 px and wider sizes. Include the contact sign-in screens. Check keyboard focus, contrast, translations, empty, loading and error states, tables, approval routes, the last row and the progress count. No browser, screenshots or visual measurements were used here.

## Deleted tests

These 81 test names from efe224261 are absent from the revised files. The list includes retired contact tests and cases rewritten under new names. Tests adapted in place keep their names and are excluded.

### pb_client_setup/static/tests/review.test.js

- `The Plan shows the address before asking and stays with the team until confirmation`
- `A refused choice refreshes the main contact without submitting again`

### pb_client_setup/tests/test_client_apply.py

- `test_off_restores_partner_import_and_desk_without_tripwire`
- `test_off_does_not_intercept_link_group_employee_or_live_changes`
- `test_off_partner_write_query_cost_matches_parent`
- `test_confirmation_private_once_no_message_no_password_reuse`
- `test_confirmation_mail_delivery_is_private_and_after_commit`
- `test_confirmation_respects_site_password_policy`
- `test_confirmation_expiry_resend_cancel_live_and_wrong_contact`
- `test_confirmation_bound_to_displayed_identity`
- `test_five_wrong_confirmations_and_failed_login_roll_back`
- `test_staff_password_change_ends_permission_even_if_route_guards_are_missed`
- `test_prepared_password_and_passwordless_session_cannot_apply`
- `test_guard_failure_cannot_apply_or_expose_details`
- `test_password_required_each_time_and_failure_window`
- `test_interactive_rehash_preserves_only_a_matching_grant`
- `test_manager_cannot_strip_or_restore_group_or_switch_account_type`
- `test_newly_protected_group_write_rolls_back_and_token_marker_cannot_be_forged`
- `test_partner_parent_portal_public_and_unchanged_import`
- `test_daily_employee_message_gets_no_link_even_as_root`
- `test_non_password_provider_cannot_override_the_login_result`
- `test_employee_links_sync_and_scheduled_link`
- `test_template_preview_cannot_mint_or_forge_the_invitation_exception`
- `test_employee_list_hides_only_contact_links`
- `test_agency_invite_cannot_send_contact_link`
- `test_new_hire_copy_link_refuses_before_first_login`
- `test_portal_invite_again_refuses_after_portal_grant`
- `test_link_guard_in_every_mode_and_archived_accounts`
- `test_contact_and_administrator_can_still_request_links`
- `test_manager_can_invite_a_new_contact_only`
- `test_partner_manager_and_hr_cannot_prepare_or_change_an_account`
- `test_desk_refuses_password_login_invitation_and_batch`
- `test_account_writes_trip_even_if_desk_check_is_bypassed`
- `test_partner_email_then_public_password_reset_cannot_restore_permission`
- `test_public_link_reset_ends_permission`
- `test_admin_password_change_ends_permission`
- `test_contact_without_old_password_cannot_refresh_the_mark`
- `test_old_password_without_a_signed_in_session_cannot_restamp`
- `test_signed_in_change_requires_old_password_and_invalidates_old_cards`
- `test_password_check_independent_of_write_hook`
- `test_mark_excluded_from_pages_exports_copy_and_import`
- `test_requires_password_and_first_sign_in`
- `test_stale_or_missing_contact_details_cannot_enable`
- `test_going_live_then_back_does_not_restore_permission`
- `test_existing_live_flag_is_covered_on_update`
- `test_identity_pauses_even_if_both_earlier_checks_are_bypassed`
- `test_admin_sees_the_actual_address_before_and_after_choosing`
- `test_modes_admin_only_and_history`
- `test_direct_writes_and_forged_defaults`
- `test_same_choice_transfers_permission_and_team_clears`
- `test_paused_until_another_administrator_takes_over`
- `test_all_visible_packs_in_each_mode`
- `test_cannot_enable_without_a_main_contact`
- `test_manager_cannot_transfer_or_restore_the_grant`
- `test_direct_changes_also_revoke_and_old_cards_do_not_transfer`
- `test_real_shared_setting_stays_with_team`
- `test_only_main_contact_before_answer_lookup`
- `test_foreign_or_omitted_answer_before_mode`
- `test_live_before_analyst`
- `test_analyst_before_permission`
- `test_team_and_plain_before_confirmation`
- `test_shared_override_and_service_rights`
- `test_hiring_rights_still_required_for_an_administrator`
- `test_missing_right_blocks_only_that_pack`
- `test_unchecked_before_revision`
- `test_stale_before_block`
- `test_blocked_before_ticks_and_permissions_preserved`
- `test_exact_ticks_and_private_preview`
- `test_current_value_tick_wording_and_revision_key_are_bound`
- `test_staff_change_needs_client_confirmation`
- `test_admin_progress_never_becomes_a_client_status`
- `test_retriable_errors_escape_without_a_failed_decision`
- `test_apply_edit_apply_undo_and_attribution`
- `test_forged_flags_do_not_bypass_either_guard`
- `test_administrator_can_still_apply_in_every_mode`
- `test_confirmed_edit_invalidates_the_previous_page`
- `test_failure_after_real_write_rolls_everything_back`

### pb_client_setup/tests/test_guided_client.py

- `test_apply_post_csrf_scope_and_no_administrator_routes`
- `test_default_off_has_no_client_password_page_or_apply_route`
- `test_route_cards_are_separate_and_keep_the_table_open`

### docs/handovers/clientsetup/check_answer_queue.cjs

- `Only the offered ticks and one answer are sent and the result replaces the button`
