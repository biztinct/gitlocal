# SELFSERVE S2 — send-back 3 (task 4: change of design, the orchestrator's call)

Task 4 as delivered follows the brief, and the brief was wrong on one point. The rule "a pack
whose own checks need the acting person's rights stays with our team" leaves 56 of 71 packs with
the team, including every approval path, shifts, work weeks and the company details. "Client
applies everything" then applies almost nothing, which misses the owner's goal (a client sets
itself up with minimal help). The brief's sections 4.2 and 4.6 are replaced by the rules below.
Sections 4.1, 4.3, 4.4, 4.5, 4.7 stay.

## The new rule: the client acts with the rights of the administrator who switched it on

D1. **Who gave the permission.** On `pb.cs.plan`: `apply_mode_user_id` (the administrator who
last set `apply_mode` to `everyday` or `all`) and `apply_mode_date`. Setting the mode back to
`team` clears both. Only the existing `change_plan` path writes them (never from the page's
values); a direct write of `apply_mode` by anyone else is refused as today. The Plan page shows:
"Switched on by <name> on <date>. The client can turn on what <name> can turn on."

D2. **The door runs the normal apply as that administrator.** After the door's own eight checks
(4.5, unchanged, all still evaluated for the contact), it calls the existing
`_apply_answer` → `_apply_pack` → `Pack.apply` chain in the environment of that administrator
(`with_user`, the plan's company as the only allowed company, a clean context, the contact's
language for messages) — **not** `sudo`, and not the contact's user. Every existing guard
(`base.group_system`, live site, per-pack `save_access` / `review_access`, each service's own
rights check) then runs against the administrator exactly as it does when that administrator
presses Apply in the review. **Remove** whatever task 4 added to let a contact's user pass those
guards: the guards go back to the released code. The private Python argument stays for one thing
only: to record who really pressed (the contact's user) and that it came through the client door.
Still never a context key, a public parameter, or a group for the contact.

D3. **The administrator must still be able to.** At the moment of the press the administrator in
`apply_mode_user_id` must be active, internal (not share), in `base.group_system`, and allowed in
the plan's company. If not, or if any guard refuses the administrator, the client sees "The
Payobook team needs to help with this one." and nothing is written (one savepoint). When the
stored administrator no longer qualifies, the Plan page shows administrators: "Client applying is
paused: <name> can no longer change settings. Choose the setting again to take over." Choosing
the setting again makes the current administrator the new one.

D4. **Sensitivity by meaning, not by rights.** Classify every pack by what it changes, starting
from FACTS 2.10: `everyday`, `pay`, `approvals`, `access`. `team` is only for: a `shared` pack
when the database has more than one active company; a switch that can turn off a safety or
security protection (you named `clock_handling`; keep that kind, with the reason); `site_brand`;
staff roles (WS-19); anything with no pack. "It needs someone's rights" is no longer a reason for
`team`. Rewrite `SELFSERVE_S2_SENSITIVITY_TABLE.md` and `check_pack_sensitivity.py` to match, and
list in the report how many packs fall in each class.

D5. **The button is offered only when it would work.** The card's readiness check
(`blocked()`, `save_access`, the ticks, the now → new summary) is worked out in the
administrator's environment too, so the client is not offered a button that would be refused.
For a `private_current` pack the client still sees only the new value.

D6. **The record says who did what.** The decision and the history name the contact as the one
who applied and the administrator as the one whose permission was used ("Applied by the client:
<contact>, <date>. Permission given by <administrator>."). Rows written by the product's own
services will carry the administrator as writer; that is accepted and must be said in the ledger.

## Tests (replace the matrix)

- For every pack behind a visible question × the three modes, with an administrator who has every
  right: allowed or refused as the new table says.
- An administrator who lacks one pack's own right (for example no Workforce editing right): that
  pack is refused for the client with the team message, nothing written; other packs still work.
- The administrator archived / removed from `base.group_system` / not allowed in the plan's
  company: every apply refused, the Plan page shows the paused line.
- Mode back to `team` clears the administrator; another administrator choosing the mode becomes
  the new one; a contact cannot set or change either field by any route or RPC call.
- Each of the eight checks of 4.5 still refuses with its message; forged context or extra
  arguments over RPC change nothing; a contact who is not the main contact; an internal user who
  is not an administrator; live site; `shared` pack with two companies; apply, edit, apply again;
  the administrator's Undo of a client-applied row; nothing written when `Pack.apply` raises; the
  contact still cannot open any administrator route.
- The released guards are unchanged: a test that a contact's own user can never pass
  `Pack.apply` or `change_review`, with or without the private argument.
