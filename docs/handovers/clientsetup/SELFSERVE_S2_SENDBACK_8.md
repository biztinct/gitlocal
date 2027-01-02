# SELFSERVE S2 — send-back 8 (third security pass on "client applies": sign-in links, and one structural layer)

The three layers of send-back 6 hold against the `biz_access` operations. The third pass found
that an internal non-administrator can still become the authorised contact **without writing to
the contact's user or partner**, by getting a set-password link minted for them. Chasing routes
one by one has now failed three times, so this round adds one layer that does not depend on
knowing the route (P1), then closes the routes found (M1, M2) and three smaller points.
Report under "Send-back 8". All changes stay inside `pb_client_setup`.

## P1 — the permission is tied to the contact's password (new, the orchestrator's call)

Whatever the route, a takeover after the permission was given ends with a NEW password on the
contact's account. So:

- When an administrator switches the setting on, store a mark of the contact's current password:
  an HMAC (database secret + a fixed label) of the stored password hash, read with a direct
  query. The field is `base.group_system` only, `copy=False`, protected like the other
  `apply_*` fields, never sent to any page.
- **Switching on is refused** unless the contact has a password and has signed in at least once:
  "Ask {name} to sign in once first. Then switch this on." (The invitation link sets the first
  password; a permission given before it would be lost at once.)
- At the door, and when the card is drawn, recompute and compare. Different → refuse, reset the
  plan to `team`, record who and why ("The contact's password changed after this was switched
  on."), and tell the client: "Your password changed. For your safety, the Payobook team must
  switch this on again." The administrator's Plan page shows the same reason.
- One exception, so ordinary use is not punished: when the contact changes their OWN password
  while signed in and knowing the old one (`res.users.change_password(old, new)` run as the
  contact in an interactive session), re-stamp the mark. No other path re-stamps: not a link,
  not a reset by e-mail, not an administrator's change. Those end the permission and the
  administrator switches it on again after checking with the contact.
- The mark joins the token binding, so a card drawn before the change is dead.
- Tests: link reset → refused and reset to team; own change with old password → still allowed;
  administrator's change → refused; mark never in any page, export or client route; switch-on
  refused for a contact who never signed in.

## M1 — anyone internal can get a set-password link for the contact

Routes found by reading (each needs a test with a REAL non-administrator account, not the
superuser):

a. Any internal user: create a `mail.template.preview` on template
   `auth_signup.portal_set_password_email` with `resource_ref='res.users,<contact id>'` and
   context `signup_force_type_in_url='reset'`; `body_html` contains a valid link. Nothing is
   written to the contact. `_get_signup_url` checks rights only for internal or portal users; a
   `group_cs_client` share user is neither.
b. HR officer: write `hr.employee.pb_portal_user_id = <contact user>`, read
   `pb_portal_signup_url` (`pb_zoho_bridge/models/hr_employee.py`).
c. Hiring / vendor manager: `pb.hiring.act('p7_agency_invite', …)` with the contact's e-mail;
   the link sits in the message body the sender can read.
d. HR manager or access manager, when the contact never signed in: link the user to an employee,
   call `pb.new.hire.invite.copy_link`.
e. Portal wizard "invite again" after an earlier grant.

Fix at the one place they all pass: override `res.partner._generate_signup_token` (check the
name and signature in the framework this repository runs on, and any sibling that mints without
it) in `models/access.py`. Refuse, in EVERY mode, when the partner has a user in the client
group (archived included) and the real caller (`self.env.uid` before any `sudo()`; use the same
real-uid test as the tripwire) is an internal user without `base.group_system`. Plain message:
"Only a Payobook administrator can send a sign-in link to a set-up contact."
- The module's own invitation (`_make_sign_in`) is exempt through a module-level sentinel
  object passed in the context and compared with `is` (a value RPC cannot forge).
- The public "reset by e-mail" asked for by the contact, and the contact's own actions, keep
  working (they then fall under P1: the permission ends and is given again).
- The refusal must not break screens that only DISPLAY a link field for many people: in a
  compute over several records it must blank the value for the contact, not crash the list.
  Check how routes b and d call it and make each degrade cleanly.

## M2 — the account can be prepared before the setting is switched on

While the plan is on `team`, someone who can write partner e-mails (partner manager; or HR via
an employee's `work_contact_id` and `work_email`, which writes the partner as superuser) sets
the contact's e-mail to their own, resets the password by e-mail, puts the old e-mail back, and
waits for the administrator to switch the setting on. The tripwire only watches plans that are
already `everyday` or `all`.

Fix: the `res.users.write` and `res.partner.write` overrides REFUSE changes to the watched
sign-in fields of a client-group account when the real caller is an internal non-administrator,
in every mode, not only reset afterwards. Include the superuser-hop case (`work_email`): decide
by the real uid, as the tripwire does. The module's own screens may still let a manager ADD a
contact, but changing the e-mail or sign-in of an EXISTING contact is an administrator's action
there too. Keep the tripwire as the second layer. Message: "Only a Payobook administrator can
change the sign-in details of a set-up contact."

## Should fix

S1. `change_plan('apply_mode', …)` must carry the contact id and e-mail the administrator was
shown; refuse when they differ from the current ones ("The main contact changed. Check and
choose again.").
S2. Going live resets the permission to `team` (with the reason in the history), so an old
permission cannot come back if "live" is later switched off.
S3. The existing `reset_by_email` test mints its link as the superuser. Add one test per route
a–e with a real staff uid, and one for M2.
S4. When an administrator switches the setting on, show one line under the choice: "Anyone who
can sign in as {name} will be able to change these settings. Switch it on only for a contact
you trust." (en / vi / id).

## Keep

Everything the third pass listed as holding: protected fields on create / write / import /
copy / defaults; door order; token binding under the lock; private packs to the team;
"nobody checks" refused; `everyday` allows only everyday packs; only the main contact, in their
own company; N3 and N5; request-local caches; no e-mail of another person to a client.
