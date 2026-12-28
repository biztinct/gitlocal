# HVFIX test fixes

All four fixes are in the local `hvfix-all` worktree on top of `6aa688c5f`. Only `pb_payhub` changed product behaviour. Its version is now **19.0.1.7.2**. The other changes are tests only. Nothing was committed, pushed or deployed. No service, database or browser was used.

## T1 and T2 · Employee translation tests

The test library inspected the current web request before replacing it. Outside a web page that request is unbound, so both tests stopped before checking the translations.

- **T1** · `pb_ask_hr/tests/test_ask_hr.py:73` now supplies a ready-made request with `new=MagicMock()`. The test checks all six topic names and their original keys.
- **T2** · `pb_me_portal/tests/test_me_home.py:284` uses the same fix. Only the standard Gross heading should be translated. A company heading and a different pay code must keep their wording.
- Across the 23 test files changed since `d8a3e3fd2`, the only other request patch was at `pb_me_portal/tests/test_phone_polish_source.py:150`. It already passed a replacement. It now names the same argument explicitly.

## T3 · Font check

`pb_me_portal/tests/test_me_home_cards.py:449` required exactly 19.0.3.12.3. The current version is 19.0.3.12.5. The test now compares the five numbers and accepts 19.0.3.12.3 or higher. It still checks the font files, loading order, weights and display setting. A scan of 200 Python test files in the 21 modules with version changes found no other broken exact version checks.

## T4 · Payroll missing for Payroll Officer

The record is **`pb_payhub.item_pay_run`** on `pb.sidebar.item`, with action tag `pb_pay_hub`. The fresh installation data in `pb_payhub/data/pb_sidebar.xml:43–47` already adds both groups. The file allows updates (`noupdate="0"`).

The earlier upgrade in `biz_access/migrations/19.0.1.5.0/pre-preserve_gates.py:5` marked every existing entry as customised. During an XML upgrade, `biz_access/models/pb_sidebar_item_ext.py:64–78` removes `groups_id` from writes to those entries. That explains how the name could update while the group stayed unchanged. The practice copy's flag still needs confirmation.

`pb_payhub/migrations/19.0.1.7.2/post-migrate.py:5` runs after the XML load. It uses a normal write to add only `pb_hr_payroll_base.group_payroll_base_officer` when the old `om_hr_payroll.group_hr_payroll_user` is still present and Officer is missing. It keeps all other groups, roles and upgrade protection. If an administrator removed the old payroll group, the repair leaves the entry alone. A repeat run adds nothing. No user memberships or formula permissions change.

The original menu test now also checks the record's identity. The new test at `pb_payhub/tests/test_payhub.py:219` recreates a protected entry when the access module is installed, tries the XML-style write, runs the repair twice, checks the extra group and protection, then checks a replacement group chosen by an administrator.

## Offline results

- Reproduced both request failures with an unbound stand-in. The corrected test methods passed against the controller methods. The payslip badge test passed in Vietnamese and Indonesian with a simulated request. The font test passed against the actual manifest and files.
- Confirmed both group additions in the fresh installation XML. The migration passed with simulated records, with and without access protection. A separate run used the actual access write method with a simulated parent writer. The old group alone gained Officer, existing groups survived, a second run made no further addition, and entries without the old group were unchanged.
- All seven changed Python files compiled. The XML parsed and whitespace checks passed. No screenshots were created.

## What the orchestrator must run

1. On the isolated practice copy, start from the failing version of `pb_payhub` (19.0.1.7.1 or earlier). Before upgrading, check the record below. Expect the old group, no Officer and, with `biz_access` installed, `access_customized=True`. Record any other groups and roles for comparison.
2. Upgrade `pb_payhub` to **19.0.1.7.2** with the combined fixes. Confirm the post-migration ran. Repeat the read-only check in a fresh application shell. Expect the same active record, both group IDs by name, all earlier groups and roles, and the same protection flag. Also check a fresh installation for both groups and a single Payroll entry.

```python
item = env.ref('pb_payhub.item_pay_run')
assert item == env['pb.sidebar.item'].with_context(active_test=False).search([
    ('action_tag', '=', 'pb_pay_hub')])
print(item.active, getattr(item, 'access_customized', None))
print(item.groups_id.get_external_id(), item.groups_id.ids)
print(item.role_ids.ids if 'role_ids' in item._fields else [])
for key in ('om_hr_payroll.group_hr_payroll_user',
            'pb_hr_payroll_base.group_payroll_base_officer'):
    print(key, env.ref(key) in item.groups_id)
```

3. Run the following test selectors, then repeat the original before-and-after suite comparison. Check for zero new failures.

```text
/pb_ask_hr:TestAskHrModel.test_employee_topic_words_use_the_page_language
/pb_me_portal:TestMeHome.test_only_standard_gross_label_is_translated
/pb_me_portal:TestMeHomeCards.test_06_font
/pb_me_portal:TestPhonePolishSource.test_payslip_badges_keep_the_key_and_show_the_page_language
/pb_payhub:TestPayHubStatic.test_the_hub_has_no_menu_and_exactly_one_rail_item
/pb_payhub:TestPayHubStatic.test_payroll_officer_upgrade_preserves_existing_access
/pb_payruns:TestRunScreen.test_officer_board_without_formula_rights
```

4. In Chrome at 1280 and 390 px, sign in as a Payroll Officer without the older payroll group or formula rights. In English, open **Payroll → Runs** and check that the board loads. Repeat as Payroll Manager. Confirm a staff member without payroll access cannot open it. Check that Officer still cannot open or edit formulas.
5. As an employee at the same widths, switch between English, Vietnamese and Indonesian. Check all six topics at `/my/ask-hr/new`, standard and custom headings at `/my/taxsheet`, the Inter font on `/my`, and the completed and cancelled badges at `/my/payslips`.
