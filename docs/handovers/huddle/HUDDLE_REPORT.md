# Huddle implementation report

## Build and release status

The approved design pack is on main in `3f2d45286`. Phase 1 was paused at the owner’s request during local testing on 3 December 2026. Phases 2–6 and all production releases are pending.

## Tests

The baseline ran against `6a6196ab3` custom code and the local version 19 framework. The first template clone stopped during registry loading because it lacked the payroll-period-input table. A fresh clone of the newer local test fixture ran all seven suites. Counts below are executed test methods, excluding suite setup and teardown.

| Module | Baseline tests | Failures | Errors | After Huddle |
| --- | ---: | ---: | ---: | --- |
| Payroll AI Insights | 132 | 1 | 0 | Pending |
| My Payobook portal | 93 | 19 | 2 | Pending |
| Access | 260 | 0 | 0 | Pending |
| Branded routing | 14 | 1 | 4 | Pending |
| Sidebar | 36 | 1 | 0 | Same pre-existing Calendar rail assertion. |
| Tenants | 386 | 2 | 0 | Same two machine-capacity assertions. |
| Learn | 422 | 4 | 1 | All eight rail reachability tests passed. |
| **Total** | **1,343** | **28** | **7** | |

The combined Phase 1 run executed 440 tests with three baseline failures and zero errors. A separate Huddle-only run passed all 17 test methods.

## Design decisions

The owner approved reading previously saved chat while offline after membership ends. Reconnection requires a membership check before any queued message can be sent. The detailed access specification and the owner's brief give members read-only model access behind membership rules. The API controls writes. Platform administrators explicitly join before reading. A database superuser can read the underlying tables.

## Shared edits in the Phase 1 worktree

| File | Purpose |
| --- | --- |
| `pb_tenants/models/sync_rules.py` | Exclude Huddle from tenant installation. |
| `pb_tenants/tests/test_tenant_sync.py` | Check that a tenant never receives Huddle through sync. |
| `pb_sidebar/static/src/js/pb_sidebar.js` | Add the chat-bubble rail icon. |
| `pb_sidebar/tests/test_ia_c5.py` | Include the Huddle entry in the expected rail on databases with Huddle installed. |

## Browser checks

Walked the Option 3 design prototype in Chrome, including Catch me up, all three example messages, Keep, Not needed, both decision-change choices, both voice languages, voice recording, sending, task toggles, Calendar, Brief, all four Ask starters and the three-column frame. This walk covers the design reference. On the local clone, two signed-in Chrome windows passed the invitation, chat, reply, edit, removal, attachment and offline-send walks at 390×844 and 1440×900. At both widths a non-member could open the normal web app, saw no Huddle rail entry, and saw the private page at /huddle. The embedded room opened from the desktop rail and resized at both widths with zero horizontal overflow. Its primary action measured 6.84:1 at rest and 8.75:1 on hover, with a visible 3 px keyboard-focus outline.

Reopening Huddle with the phone offline still fails. Chrome reached the saved page and JavaScript bundle, then stopped because the translation service had not loaded. On resume, fix offline startup and repeat removal while disconnected, including the queued-message and cache-clearing checks. Also finish the older-message browser walk and Phase 1 acceptance before the first release.

## Deployment

The initial read-only inventory found no Huddle module entry in any of the five active databases. Sidebar is installed in all five. Tenants is installed on payobook. No Huddle deployment has run. On 3 December 2026 the owner narrowed the supporting Sidebar and Tenants release to the payobook database as well. Both release commands require `DBS=payobook`. The signed-in standard web client mounted on payobook and Rize before release. Rize is a read-only check.

## Quality score

Pending product walkthroughs and acceptance tests.

## Ledger

G26 records the baseline clone requirement. G27 records the owner's offline reading decision.

## AI usage

No Huddle provider calls during the prototype walk or the baseline.

## Owner decisions

The offline reading decision is recorded above. Live sign-in and real-device checks remain ahead.
