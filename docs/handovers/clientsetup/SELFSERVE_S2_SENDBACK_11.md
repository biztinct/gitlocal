# SELFSERVE S2 — send-back 11 ("client applies", ON design: before anyone switches it on)

Stage 2 is released with the master switch OFF (fifth security pass: OFF state safe). The same
pass judged the ON design: the three claims hold (a prepared account is useless; a later
takeover ends the permission; no password, no Apply), with two must-fix items and a few
should-fix. Five tests of the ON path fail on the released code. Fix all of it; nothing here
changes what runs while the switch is OFF (keep the `test_off_*` and master-switch tests
passing, and every override still starting with the OFF check). Report under "Send-back 11".

## Must fix

B1. **The confirmation link can be built on an attacker's host.** `plan.py` builds the link with
`self.get_base_url()`, which uses the company website's domain when one is set
(`website/models/ir_model.py`). A non-administrator with the website designer group can set
that domain to a host they control; the contact clicks; the host receives the token. Build the
link from the `web.base.url` parameter read with `sudo()`, never from a record's base URL.
Show the administrator the host in the "Copy link" panel. Test with a website domain set.
B2. **The five-wrong-passwords limit can be avoided with a stolen contact session.**
- Change-password page (`controllers/confirmation.py`): wrong OLD passwords are not counted,
  and a correct guess sets a new password and keeps the permission. Count failures in the same
  counter as the Apply door and end the permission at five.
- Apply door (`controllers/answers.py`): with a non-numeric `question` on an approval-path
  answer, the wrong-password path reaches `_integer(question)`, raises `BadRequest`, and the
  request rolls back — including the failure count; with a correct password the whole apply
  runs before the same 400, so timing reveals the password. Parse and validate every request
  field BEFORE the password check; the failure count must be committed even when the request
  then fails (its own cursor or a savepoint that survives the error).

## Should fix

- Support links: the savepoint in `_login` rolls back the "refused" mark written by
  `pb_tenancy/models/support.py`. Use the savepoint only for protected accounts, or drop it.
- Slow guessing: four wrong tries every 15 minutes never end the permission (about 380 a day).
  Add a daily limit (ten wrong tries in 24 hours end it).
- The administrator sees only the contact's current address: also show when it differs from
  the one typed on the plan, and when the address or sign-in changed in the last 30 days.
- Switching the master switch OFF clears pending confirmation links and permissions (reset to
  `team`, history line), so nothing comes back by itself when it is switched ON again.
- The confirmation path in the web server's own access log: document for operators (the module
  only cleans its own logs); consider moving the token to a POST body after a first GET.
- `hr.employee._compute_pb_portal_signup_url` gains `depends` decorators even while OFF:
  harmless, but move them so the field's dependencies are unchanged while OFF if that is cheap.

## Failing tests on the released code (919 run, 914 pass)

- `TestGuidedClient.test_forced_password_page_reachable_for_client` (ERROR)
  b_client_setup/tests/test_guided_client.py", line 2422, in test_forced_password_page_reachable_for_client
  `IndexError: list index out of range`
- `TestGuidedClient.test_route_cards_are_separate_and_keep_the_table_open` (FAIL)
  t_setup/tests/test_guided_client.py", line 2756, in test_route_cards_are_separate_and_keep_the_table_open
  `First has 0, Second has 1:  '423'`
- `TestClientApply.test_identity_pauses_even_if_both_earlier_checks_are_bypassed (change='user')` (ERROR)
  p/tests/test_client_apply.py", line 962, in test_identity_pauses_even_if_both_earlier_checks_are_bypassed | s/GitHub/gitlocal-worktrees/selfserve-s2-g/pb_client_setup/models/answers.py", line 398, in _answer_actor
  `DETAIL:  Key (user_id)=(5194) already exists.`
- `TestClientApply.test_interactive_rehash_preserves_only_a_matching_grant` (FAIL)
  t_setup/tests/test_client_apply.py", line 427, in test_interactive_rehash_preserves_only_a_matching_grant
  `AssertionError: '932dbfe4a50ea3102cf6164674c2a5d06a735d43f08ffabb0d46e99d9354f818' == '932dbfe4a50ea3102cf6164674c2a5d06a735d43f08ffabb0d46e99d9354f818'`
- `TestClientApply.test_manager_cannot_strip_or_restore_group_or_switch_account_type` (FAIL)
  sts/test_client_apply.py", line 455, in test_manager_cannot_strip_or_restore_group_or_switch_account_type
  `AssertionError: True is not false`

Say for each whether the test or the code was wrong. The third and fifth look like real gaps
in the ON guards (the access manager's group strip and account-type switch must be refused).

## Then

A sixth independent security pass runs on the result. The parameter is not set on any real
site until it says SOUND.
