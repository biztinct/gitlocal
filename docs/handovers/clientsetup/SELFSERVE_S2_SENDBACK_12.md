# SELFSERVE S2 — send-back 12 ("client applies", ON design: a narrower, simpler promise)

Sixth security pass on send-back 11: **OFF: SAFE. ON: NOT SOUND.** B1 and B2 are closed as
written. The pass found other doors, and the pattern of six passes is now clear: every remaining
hole needs an *insider who is not an administrator but holds some strong ability* (website
designer, access manager, HR officer with a sync, template editor). We stop chasing those one by
one. The feature is for a NEW site during set-up, when such people do not exist yet. Make that
the rule.

Nothing here may change what runs while the switch is OFF (every override still starts with the
OFF check; `test_off_*` and the master-switch tests pass as written). Do not change the manifest
version. Same scope rule as send-back 11 (client-apply files only; stage 3 is being built in
parallel). Report under "Send-back 12".

## 1. New precondition: "set-up only, administrators only" (the main change)

"Client applies" may be granted, kept and used only while ALL of these hold for the database:

a. the plan's site is not live (the existing live test);
b. **no active internal user** (`share = False`) exists other than full administrators
   (`base.group_system`), in ANY company of the database. The platform recovery account and
   other administrators are fine. Portal users (contacts, employee-only logins) are fine;
c. `web.base.url.freeze` is set (see 4);
d. the master switch is ON.

One method, e.g. `pb.cs.plan._client_apply_site_ok()` returning `(ok, reason_code)`, is the single
place that decides; it is called:

- before the administrator can choose "The client applies" / grant (refuse, with the reason in
  easy words and what to do);
- at the Apply door, BEFORE the password check and before anything is applied (refuse with a
  plain message to the contact: the team will check and apply the answers);
- on every create/write of `res.users` that can change the answer (a new internal user, `share`
  flips, `active` flips, administrator group removed from a user): when the condition stops
  holding, END every live permission in the database in the same transaction (same ending code
  path as a takeover: permission, link and marks cleared, a dated line in the plan's history
  saying why in easy words, administrator told on the plan screen). Use the existing plan lock
  so an Apply in flight either finishes before or is refused after.

Do not remove the existing guards (they stay as a second line), but you need not extend them to
new insider roles any more.

Screen words (very easy English, no "Odoo", no group names). Examples, improve them:
- grant refused: "The client can apply answers only while the site is being set up and only
  administrators have a staff login. 3 other staff logins exist." + a link to the list of those
  logins (the existing users list filtered to them) so the administrator can see who.
- ended: "Staff logins were added on 2 Jan 2027, so answers are now checked by your team before
  anything changes."
- contact at Apply: "Your answers are saved. The team will check them and apply them."

Tests: grant refused with one internal non-administrator; grant allowed with administrators and
portal users only; creating an internal user ends a live permission and writes the history line;
flipping a portal user to internal ends it; an archived internal user does not count; Apply door
refused (no password counted, nothing applied) when the condition is false; a second company's
internal user counts; OFF: none of this runs (query count of `res.users.create` unchanged from
parent when OFF — extend the existing OFF cost test).

## 2. Sign-in guesses on a protected account (review item 2)

Wrong passwords on `/web/login` and `/web/session/authenticate` for an account that holds a live
permission are not counted; core's limit is per address and per worker and is cleared by any
successful sign-in from that address. Add a per-account counter for protected accounts only,
stored in the database and committed on its own cursor: five wrong sign-in passwords within
15 minutes block sign-in to THAT account for 15 minutes (the page says so in easy words, same
message whether or not the password was right during the block — no oracle). Do NOT end the
permission here: a stranger must not be able to cancel it. The counter is separate from the
Apply-door counter. Only a full administrator's new grant, or the block running out, clears it.
Tests: block after five, correct password refused during the block, other accounts unaffected,
counter survives the failed request, OFF does nothing.

## 3. Passkey sign-in crashes for everyone while ON (new fault from send-back 11)

`models/access.py` (`_login`, about line 390) reads `credential['login']` before `super()`. The
passkey form sends no login (`auth_passkey` fills it in inside super; `auth_passkey` is
installed on all six live databases). Use `credential.get('login')` and skip the lookup when it
is empty; the later `_check_credentials` refusal for protected accounts must still hold. Test
with a credential dict of type `webauthn` without a login (no KeyError; protected account still
refused).

## 4. Links and the site address (review items 3 and the `web.base.url` note)

- One helper (e.g. `pb.cs.plan._site_url()`) returns the `web.base.url` parameter read with
  `sudo()`, validated as in `plan.py` lines 472–482. Use it for EVERY link this module puts in
  an e-mail or shows to copy: `ongoing.py` about line 175, `answers.py` about line 1140,
  `document.py` about line 266, `plan.py` about lines 156 and 934, and any other
  `get_base_url()` / request-host use in the module (grep and list them in the report). This
  part is not behind the switch (it is a plain correction), so keep behaviour identical when no
  website domain is set; add one test with a website domain set.
- Core rewrites `web.base.url` from the address an administrator signs in on unless
  `web.base.url.freeze` is set. Precondition 1c: refuse the grant while it is not set, and give
  the administrator a control in the grant panel: it shows the current address, the text "Links
  in e-mails will always use this address", and a button "Keep this address" that sets the
  freeze parameter (administrators only; record who and when in the plan's history).

## 5. Left from send-back 11

- The 30-day sign-in warning does not know about changes made while OFF. With precondition 1
  this matters less; add the plain rule: at grant time, if the contact's e-mail or login was
  changed in the last 30 days (`write_date` is not enough: use the fields' own tracking where it
  exists, else say "changed recently: unknown" and show the warning), show the warning.
- The five formerly failing tests and the ones you added have still not been run by you. I am
  running them; failures will follow in this file under "Test results".

## Test results of send-back 11 (run by me on the snapshot)

Snapshot `dd641bfd9`, local database, 398 tests (TestGuidedClient, TestClientApply, TestSetupPlan,
TestUsualChoices, TestQuestionPacks, TestApprovalRoute, TestClientWelcome, TestMenuAccess; the
browser tests left out): **396 pass, 1 failure, 1 error.** The five tests that failed before now
pass; the `test_off_*` and master-switch tests pass. The two below did not fail before send-back
11's base was moved onto the released sign-in link fix, so decide for each whether the code or
the test is wrong, and say which:

1. `TestClientApply.test_agency_invite_cannot_send_contact_link` — `AccessError not raised` at
   `env['pb.hiring'].act('p7_agency_invite', …)` (test line 744). Note the released fix in
   `pb_hiring/models/agency_p7.py` (`_pb_signup_url`): an account that is internal or has
   already signed in now gets the plain `/my/agency` address and NO token is prepared, so the
   guard in this module may no longer be reached on that path. Decide what must hold: an agency
   invitation must never send a set-up contact a password-setting link, and must never link the
   protected account to the agency (`portal_user_ids`) or send it mail through this path. If the
   plain-address case is harmless, assert that (no token, no link to the agency, sign-in state
   unchanged) instead of an AccessError; if it still links or mails the protected account,
   refuse it.
2. `TestClientApply.test_manager_can_invite_a_new_contact_only` — error at test line 806:
   `contact.with_env(env).sudo()._make_sign_in('/client-setup')` as a set-up manager raises
   "Only a Payobook administrator can change the sign-in details of a set-up contact." A set-up
   manager must still be able to invite a NEW contact who holds no permission (that is ordinary
   set-up work and it runs with the switch ON too). With precondition 1 of this send-back, a
   non-administrator set-up manager and a live permission cannot exist together, so the guard
   only has to protect accounts that hold a live permission.

Not run by anyone yet: the browser tests of the module on this snapshot, `static/tests/
review.test.js` and the queue check (no jsdom here).
