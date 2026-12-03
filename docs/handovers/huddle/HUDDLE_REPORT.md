# Huddle implementation report

## Build and release status

The approved design pack is on main in `3f2d45286`. Phase 1 resumed from parked checkpoint `76d3bc053` and passed local acceptance on 3 December 2026. Phases 2–6 and all production releases are pending.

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

The final combined Phase 1 run executed 441 tests. The 18 Huddle tests passed, including the check for a change entry after every Phase 1 mutation. All three failures matched the baseline, with zero errors. The separate Learn reachability run passed eight of eight.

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

Both widths passed offline reopening, removal of the disconnected member, and reconnection. Chrome reopened the saved chat offline and held the queued text. On reconnect the member saw the private screen, the saved room and outbox were cleared, and the browser issued zero post attempts. Both widths loaded older messages. The install card exercised both Install and Later with a simulated browser prompt. Real-device checks are scheduled for Phase 6.

Temporary visual evidence was reviewed under `docs/handovers/huddle/shots/`, using `p1-{empty,chat,room,embedded}-{390,1440}.jpg`. Testing screenshots are removed after review. The PWA uses offline English source terms and a user id rendered into the page to reopen the correct room. The test fixture needed its empty signup-page asset restored from the matching local bundle.

## Deployment

The initial read-only inventory found no Huddle module entry in any of the five active databases. Sidebar is installed in all five. Tenants is installed on payobook. No Huddle deployment has run. On 3 December 2026 the owner narrowed the supporting Sidebar and Tenants release to the payobook database as well. Both release commands require `DBS=payobook`. The signed-in standard web client mounted on payobook and Rize before release. Rize is a read-only check.

## Quality score

Phase 1 local score so far: 7/10. Chat and the room drawer passed the tested layouts. Later phases supply the record, voice, minutes and alerts, and device acceptance is still pending.

## Ledger

G26 records the baseline clone requirement. G27 records the owner's offline reading decision.

## AI usage

No Huddle provider calls during the prototype walk or the baseline.

## Owner decisions

The offline reading decision is recorded above. Live sign-in and real-device checks remain ahead.
