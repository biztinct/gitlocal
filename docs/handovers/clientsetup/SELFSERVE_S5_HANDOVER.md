# SELFSERVE S5: the client's own administrator turns answers into settings

Owner decision, 2 January 2027: when Payobook allows a client to apply its own answers, the
person who presses the button is **the client's own administrator, signed in to the site**, not
the contact person. This replaces the contact-person path (SELFSERVE_S2 task 4 and its
send-backs 11 to 13, parked as `parked/selfserve-s2b`). Do not merge that branch.

## The outcome

1. Our team opens the client's plan and chooses "Who turns answers into settings?":
   *Our team checks all* (default) · *Client's administrator, everyday questions* ·
   *Client's administrator, all questions*. For the last two they pick one person.
2. The client's contacts answer as today. Nothing changes for them except one line on a
   confirmed answer: "Your administrator will check this" instead of "The Payobook team will
   check this".
3. The chosen administrator opens Client set-up, reviews each answer (now → after, in plain
   words), ticks what the page asks and presses "Use this on our site". They may send an answer
   back with a note, as our team can. Questions outside their permission show "The Payobook team
   will do this one".
4. Our team sees who applied what and when, and can undo as today.

## Facts to build on (read the code first)

- A new site's administrator is an internal login WITHOUT `base.group_system`
  (`pb_tenants/models/service.py` `_apply_rails_to`). Packs apply only as `base.group_system`
  (`models/packs.py` `Pack.apply`). `models/client_apply.py` already contains the narrow
  elevation: the checks, `_application_details`, the token bound to what was shown, the
  savepoint, `_apply_answer(..., pressed_by=...)`. Keep that core and change WHO the actor is.
- `_can_manage_plan` and `_review_plan` (`models/plan.py`, `models/review.py`) already let a
  Client Set-up Manager open the plan and the review without changing settings.

## Rules

R1. The chosen person must be: active, internal, in this company, a Client Set-up Manager, not
a full administrator, has signed in at least once. Check at choosing AND at every press. The
list shows only people who qualify, with a plain reason when it is empty.
R2. Only a full administrator (our team) can set or change the choice or the person. The
client's administrator can only give the permission up. No generic write, import, RPC or
default value may set these fields.
R3. The permission ends by itself, for good, when: the site goes live, the person is archived,
loses the role or the company, or becomes a full administrator; the plan changes to "our team
fills in". Ending it is recorded with its reason and shown on the plan.
R4. A press applies ONE answer of this plan, in this company, in exactly the version and with
exactly the before/after the person saw (the existing token). Anything changed meanwhile:
"This changed while you were reading. Read it again."
R5. Which questions: the existing `sensitivity` of each pack decides (everyday / pay /
approvals / access); a pack without one is always our team's. Never applied by the client, in
any mode: the questions `_allows_application` excludes today, anything that gives a person
access rights to the system, bank or AI connections, and anything shared by several companies.
R6. Before the first press, and again after 15 minutes without one, the person enters their own
password. Five wrong passwords in 15 minutes end the permission.
R7. Elevation stays inside one method. No `sudo()` result, administrator name, link, hidden
value or technical error reaches the browser. Errors say "The Payobook team needs to help with
this one."
R8. The master switch `pb_client_setup.client_apply` stays and stays OFF on every site. With it
off, no screen, query count or behaviour may differ from today.
R9. **Remove the contact-person path completely**: the confirmation link, its page, controller,
mail, password marks, identity fields, account watch-dogs in `models/access.py` that exist only
for it, and their tests. Drop the columns in a migration. Contacts can never apply anything.
Say in the report how many lines went; the module must get smaller.

## Screens

- Plan screen: the choice, the person, since when and by whom, "Stop this", and the history line.
- Review screen for the administrator: the existing review, same components and look, with
  "Use this on our site"; a counter "12 of 40 questions are in use"; empty, loading and error
  states; 390 px; keyboard focus. Sheets, tables and approvals reuse the present before/after.
- Words in very easy English, Vietnamese and Indonesian. Never the word "Odoo".

## Tests

Each rule R1 to R8, with a user who is a Client Set-up Manager but not chosen, the contact, an
HR manager, another company's administrator, and direct RPC calls to every method you touch. Query
counts with the switch off equal the parent commit. Add the tests for removed code to the list
of deleted tests in the report. Run what you can without a database; say what you could not run.

## Report and stop

`SELFSERVE_S5_REPORT.md`: what changed, what is weak, what you could not check. Then STOP. No
commit, push, deploy or agents.
