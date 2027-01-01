# SELFSERVE S2 — send-back 13 ("client applies", ON design: last narrow gaps)

Seventh security pass on send-backs 11 + 12 (snapshot `5ed662628`): **OFF: SAFE. ON: NOT SOUND,
narrowly** — claims 1–3 hold for portal users and outsiders; the precondition can be slipped
on one path. Tests on a real database: 946 run, 942 pass. Fix what is below; nothing may change
what runs while the switch is OFF; do not change the manifest version; same scope rule. Report
under "Send-back 13".

## Must fix

1. **Some group edits never end the permission** (`models/access.py` about lines 551–564,
   `Groups.create` / `Groups.write`; there is no `unlink` override). The watch list has
   `user_ids`, `all_user_ids` and `implied_ids` but not `implied_by_ids` (the group form's
   "Inherited" tab writes it); deleting a group, and creating one with `implied_by_ids` but no
   members, are also missed. Attack: S is an administrator only through a custom group that
   implies `base.group_system`; an administrator removes that link or deletes the group; S is
   now an internal non-administrator but the permission stays stored; when S is later archived
   the check passes again and the OLD permission works without a new grant.
   Fix: add `implied_by_ids` to the watch list; override `unlink` to call the ending method;
   in `create` call it unconditionally; and make "ended" final: a permission that was ended
   because the precondition failed never comes back by itself (only a new grant by an
   administrator). Test: demote through `implied_by_ids`, then archive S → still ended; delete
   the custom group → ended.
2. **Changes made while a module upgrade loads skip every hook** (`_client_apply_on()` needs
   `registry.ready`). After an upgrade finishes (post-load of the registry for this module, or
   the module's `_register_hook`), re-check the precondition once for every live permission
   and end those that fail. It must do nothing (no query beyond the cached parameter read) when
   the switch is OFF.

## Should fix

3. **An outsider can slow set-up work** (`access.py` about line 477, before the block check at
   about 485): every password sign-in naming the contact's login takes the plan row lock, even
   during a block; parallel bad sign-ins make each other and the contact's saves fail
   serialization and retry. Check the block BEFORE locking (no lock at all while blocked), then
   again after taking the lock.
4. **"Portal" does not always mean weak** (`plan.py` about line 239 counts only
   `share = False`): core's `website.group_website_designer` (and the restricted editor, and
   `mail.group_mail_template_editor`) do not imply `base.group_user`, so a share user given one
   of them passes the precondition while able to edit pages or templates. Count as "other staff
   login" any active user who is not a full administrator and either is internal or holds a
   group that gives write access to `ir.ui.view`, `ir.asset`, `mail.template` or
   `ir.actions.server` (compute it from `ir.model.access`, do not hard-code group names beyond
   a fallback list), and re-check when such groups gain a member.

## Test results (run by me on snapshot `5ed662628`)

Three groups, 946 tests: group A 166 pass; group B 356 with 2 failures and 1 error; group C 424
with 1 error. Decide for each whether the code or the test is wrong and say which:

a. `TestClientApply.test_user_creation_cost_with_switch_off_matches_parent` — `156 != 153`
   (test line 284). With the switch OFF, creating a user now costs three more queries than the
   parent. OFF must add nothing beyond one cached parameter read: find the three queries and
   move them behind the OFF check. This one is a code fault by definition.
b. `TestClientApply.test_change_while_off_warns_even_without_tracking` — line 552 expects
   'sign-in changed on' but the text is "We cannot tell if the email or sign-in changed in the
   last 30 days. Check with the contact before sending a link."
c. `TestClientApply.test_manager_cannot_transfer_or_restore_the_grant` — line 1590 raises
   `ValidationError: Choose a member of staff who can work in this company.`
d. `TestCompanyPacks.test_client_cannot_change_another_company_visibility` — error from the
   helper `tests/common.py` line 99 (`application_offer`): "Row 1. Enter the full name or email
   of someone with a staff sign-in in this company." This class is NOT a client-apply test: a
   helper you changed broke it. No test outside the client-apply classes may need a change.

## Note for the report (no code)

On a standard new site the provisioning removes `base.group_system` from the customer's own
administrator but keeps that login internal (`pb_tenants/models/service.py` about lines 1129,
1380). Under precondition 1 such a site always has one "other staff login", so the grant is
always refused there. Do NOT add an exemption. The owner will decide whether "the client
applies" should instead mean "the client's own administrator confirms on the plan screen".
State in the report exactly what the grant panel says on such a site.
