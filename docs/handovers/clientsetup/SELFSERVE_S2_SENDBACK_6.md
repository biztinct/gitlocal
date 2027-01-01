# SELFSERVE S2 — send-back 6 (client applying: second security pass)

The second pass confirms M2, M3, S1–S4, S6 and most of S5 as fixed, and that these attacks hold:
direct write / create / defaults / copy / import of the new fields, every `change_plan` action
including question sets, token forgery and replay after a grant change, the fallback for private
packs, remote calls to the private methods, the card for contacts who are not the main contact.
One exploitable path remains (N1). Fix every item, each with a test that asserts both the
refusal and that nothing was written. Report under "Send-back 6".

## Must fix

N1. **An access manager who is not an administrator can become the authorised contact.**
`biz_access` is a dependency. Its `_password_refusal`
(`biz_access/models/account_password.py:55-75`) protects administrators but not portal contacts
whose button now runs with an administrator's rights. Anyone in
`biz_access.group_access_manager` without `base.group_system`, once an administrator has set
`all`: `pb.access.set_user_password(<contact user id>, 'NewPassword1', must_change=False)` — or
`change_sign_in(id, own address)` then `send_invitation(id)` (`account_desk.py:173, 207`) — sign
in as the contact, read the token on an answer, POST the apply route. Pay, approvals and access
packs are applied as the administrator; the history names the real contact; no field watched by
`plan.write` changes. Close it in three layers, all inside `pb_client_setup` (do not edit
`biz_access`; extend its models):
1. **At the source.** Only `base.group_system` may set the password, change the sign-in, or
   send / re-send an invitation for a user in `group_cs_client` through the access desk
   (`_password_refusal`, `change_sign_in`, `send_invitation` and any sibling that does the same).
   Everyone else gets the desk's normal refusal.
2. **A tripwire on the account.** When the `login`, `password`, `partner_id` or `active` of a
   user who is the authorised contact of a plan in `everyday` or `all` mode is written — or the
   e-mail of that user's partner — by an **internal user who is not in `base.group_system`**
   (test the real uid: these methods write with `su=True`), the plan goes back to `team` with the
   reason shown to administrators: "Client applying was switched off because the main contact's
   sign-in was changed by <name>. Choose it again." The contact changing their own password, an
   administrator, and the sign-up / reset-by-e-mail path (acting as the public user, with the
   token sent to the stored address) do not trip it.
3. **A fingerprint at the door.** With the permission, store the contact's user id, login,
   partner id and normalised e-mail. The door compares them at the press; any difference refuses
   with the team message and pauses applying (the Plan page says why).

## Should fix

N2. **The administrator cannot see whose address they authorise** (`plan.py` 425, `plan.xml`
180-182 show only names). A manager can add "Jane Client" with the manager's own address, make
her main contact and send the invitation before an administrator enables `all`. Show the main
contact's name AND e-mail beside the choice and in the notice ("The client can turn on what
<administrator> can turn on. Main contact: <name>, <e-mail>.").

N3. **Another company's name reaches the contact on page load** (`company_packs.py` 279-282
returns "This company shares its contact details with <other company>"; `client_apply.py` 65-67
passes it to the card and 205 to the error; `_safe_application_reason` at 153 filters only
technical words). Turn the rule around: a pack marks the reasons that are safe for a client; any
other reason shows only "The Payobook team needs to help with this one."

N4. **"Nobody checks" is still allowed on routes that affect pay** (`approval_route.py` 128:
`_money()` covers flagged processes plus `paychange`, `payrun`, `fnf`; not `bankchange`,
`contract`, `retro`, `runonly`, `newhire`, `overtime`, `timesheet`). Refuse `mode == 'none'` for
every route at the client door.

N5. **A constraint failure is not a clean refusal** (`client_apply.py` 219 re-raises every
`IntegrityError`; the controller, `answers.py` 635-652, does not catch it). Turn `IntegrityError`
into the team message (nothing written); keep re-raising serialisation / concurrency errors so
the normal retry happens.

## Tests to add

1. An access manager using `set_user_password`, `change_sign_in` and `send_invitation` on the
   authorised contact: refused; and, with layer 1 patched away, layers 2 and 3 each still stop
   the apply and reset or pause the permission. Nothing applied.
2. The contact's partner e-mail changed by a non-administrator, then a password reset.
3. The contact changing their own password keeps the permission; an administrator resetting it
   keeps the permission.
4. The card and the error for a company that shares its contact record: no other company's name.
5. `mode: none` on `bankchange`, `contract` and `retro`.
6. CO-02 with the same country and a new street still applies.
7. A constraint failure returns the plain refusal the page expects.
