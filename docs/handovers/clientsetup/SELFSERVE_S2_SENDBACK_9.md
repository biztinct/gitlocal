# SELFSERVE S2 — send-back 9 ("client applies": a master switch, and a design that does not depend on guarding every route)

The fourth security pass confirmed that the password mark holds once the permission is on, and
found three more ways to prepare the contact's account BEFORE it is switched on (MF1–MF3
below). Four passes have each found new routes, because many modules let client staff touch a
share account. Guarding routes cannot be the main defence. This round changes that:

- **Part 0** — a master switch, OFF by default, so stage 2 can be released now with "client
  applies" dormant and provably inert.
- **Part 1** — the permission becomes safe by construction: it starts only when the contact
  sets a NEW password through a one-time link issued at switch-on, and every Apply asks for
  that password. The route guards become a second layer.
- **Part 2** — the three routes found, as that second layer.
- **Part 3** — smaller points.

Report under "Send-back 9". Everything stays inside `pb_client_setup`.

## Part 0 — master switch (do this first; it decides what ships now)

0.1 A site parameter `pb_client_setup.client_apply` — absent or anything but `1` means OFF.
Only an administrator can set it (it is an ordinary `ir.config_parameter`). No settings screen
in this round.
0.2 With the switch OFF:
- `apply_mode` can only be `team`: `change_plan` refuses the other values ("This is not
  available on this site yet."); the Plan page does not show the section "Who applies the
  answers" at all; the client page never shows the Apply card; the door refuses before
  anything else; a plan that somehow holds another value is treated as `team` everywhere.
- **Every guard added for this feature is inert**: the overrides on `res.users`,
  `res.partner`, `res.groups`, sign-in link minting, `biz_access` operations, `hr.employee`
  (Part 2) and the tripwire go straight to `super()` with no refusal, no reset, no search and
  no query beyond the cached parameter read. Behaviour for every other module is exactly what
  it was before stage 2.
0.3 Tests: with the switch OFF — the section is absent from the Plan page payload; `change_plan`
refuses; the door refuses a valid-looking token; an HR officer can edit a contact's partner
phone and e-mail, an access manager can use `biz_access` on the contact, a partner import that
includes the contact works (all as before stage 2); no extra query on `res.partner.write`
beyond the cached read. The existing client-apply tests switch it ON in their set-up.
0.4 One helper decides (`_client_apply_on()`), read through the cached parameter getter; every
override calls it first.

## Part 1 — safe by construction (switch ON)

1.1 **Switching on does not give the permission. It starts a confirmation.** When the
administrator chooses `everyday` or `all`, the plan goes to "Waiting for {name} to confirm"
and the module creates a one-time confirmation link:
- its own random token (at least 32 bytes), stored only as a hash on the plan, single use,
  valid 72 hours, bound to the contact's user id, login, partner and e-mail as shown to the
  administrator (the stale check of send-back 8, S1);
- shown ONLY to the administrator who pressed, once, with "Copy link", and e-mailed to the
  contact's address when the site has outgoing mail. The e-mail must not leave the link where
  anyone else can read it: no chatter message, no stored body (`auto_delete`, no
  `model` / `res_id`), not rendered through a template a non-administrator can preview;
- never the framework's sign-up token, so no other module can mint or read it.
1.2 **The confirmation page** (public route on the allow-list, token in the path): shows the
site name, what the contact is being allowed to do in two plain sentences, and asks for a NEW
password twice (the site's password rules apply; it must not be accepted if it verifies against
the current hash). On success, in one transaction: set the password, stamp the mark, set the
mode the administrator chose, record who/when in the history, burn the token, sign the contact
in. Wrong or expired token: one plain page, no detail. Five wrong submissions burn the token.
1.3 **Every Apply asks for the password.** The Apply card has a password box ("Type your
password to apply"). The door verifies it against the stored hash (the framework's own check,
as the contact, interactive) BEFORE anything else after the master switch, under the plan lock.
A correct entry may be remembered for 15 minutes in the session (a flag bound to the session
id and the mark), not longer. Five wrong entries in 15 minutes end the permission (reset to
`team`, reason in the history) — say so on the fourth.
1.4 **Any new password not set by 1.2 or by the contact's own change with the old password
ends the permission** (send-back 8, P1 — keep). Add the client's own "Change my password" page
to the route allow-list so the own-change path can actually be reached, and re-stamp there.
1.5 Consequences to state in the report: a takeover prepared before switch-on dies at 1.2
(the attacker's password is replaced through a link only the administrator and the real
mailbox saw); a takeover after it dies at 1.4; a sign-in without the password (single sign-on
auto-link, a stolen session, an API key) dies at 1.3.
1.6 Plan page wording (administrator): before the choice, "Anyone who can sign in as {name}
will be able to change these settings. Switch it on only for a contact you trust, after
checking this is their address: {email}." After: "Waiting for {name} to confirm (link sent
{date}, valid until {date})" with "Send a new link" and "Cancel"; then "On since {date},
confirmed by {name}". en / vi / id.
1.7 Tests: the full happy path; each consequence of 1.5 with a real non-administrator staff
account doing the preparation; token single use, expiry, wrong-contact, five wrong tries; the
link is in no `mail.message`, no `mail.mail` left behind, no log line; a non-administrator
cannot read the token hash or the link; the password box: wrong, right, remembered, expired,
five wrong; going live resets to `team`.

## Part 2 — routes found by the fourth pass (second layer; only when the switch is ON)

Two causes sit behind all three: `_staff_without_admin` blocks only internal non-
administrators (portal users, public and uid 1 pass), and an account is recognised as
protected only while it holds the client group.

- **Protected account** = holds the client group OR is linked from any `pb.cs.contact.user_id`
  (archived contacts included), checked before AND after the write.
- **Allow list, not block list**: only a real administrator (`base.group_system`, uid not 1)
  or the contact themself may change e-mail, login, partner, active or groups of a protected
  account; public may write only `password`, only through token sign-up; the module's own
  paths carry the in-process marker.
- MF1 (access manager removes the client group through `pb.access.set_account_type`, sets a
  password, then restores the group through a role ability): watch `group_ids` on the user and
  `user_ids` on `res.groups`; refuse `set_account_type` on a protected account for
  non-administrators.
- MF2 (partner manager sets the contact partner's `parent_id` to a portal partner they
  control, that portal user changes the e-mail through `/my/address/submit`, then public
  reset): watch `parent_id` and `type` on the contact's partner; the allow list above stops the
  portal writer. Second route: the connected-system sync writing `work_email` as public or
  uid 1 onto a linked work contact — refused by the allow list (log it, do not crash the sync:
  skip that field for that partner).
- MF3 (the daily job, as uid 1, mails a password link for an employee whose
  `pb_portal_user_id` is the contact; the message body stays readable by HR): refuse minting
  for uid 1 too unless the marker is present; refuse linking a protected account through
  `hr.employee.user_id`, `pb_portal_user_id` or `work_contact_id` by a non-administrator.
- Compare old and new values first: a write that repeats the same e-mail (the framework writes
  phone and e-mail together) is not a change and must pass; a partner import that includes the
  contact with unchanged sign-in fields must pass.
- Single sign-on: skip protected accounts in auto-link by e-mail (or refuse non-password
  sign-in for them) — and 1.3 covers it anyway.
- Watch `oauth_uid` and `oauth_provider_id` as sign-in fields.
- A password re-hash by the framework at sign-in (hashing rounds changed) must not end the
  permission with a misleading message: detect "same password, new hash" at the moment of a
  successful password sign-in by the contact and re-stamp.
- Tests for MF1, MF2 (both routes), MF3 (both variants) with real role accounts.

## Part 3 — smaller

- The forced "must change password" flow for a contact: check there is no redirect loop
  between the first-password page and `/client-setup` (allow-list).
- None of the new refusals may raise during sign-in, during a module upgrade (columns not yet
  there, `install_mode`) or in a scheduled job; on an unexpected error inside a guard, log and
  fail CLOSED for the apply door, fail OPEN for unrelated writes only when the switch is OFF.
- Report: a short table "who can end up pressing Apply, and what stops them", and the residual
  risk in two plain sentences.

## Keep

Everything the fourth pass listed as holding.
