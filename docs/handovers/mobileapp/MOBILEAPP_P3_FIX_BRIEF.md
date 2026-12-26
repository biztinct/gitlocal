# MOBILEAPP P3 — fix round 1

Source: `MOBILEAPP_P3_CHECK.md` (read it fully: each finding has file:line, proof and a suggested fix) and the
stage 2 screen walk. Rules R1–R12 and traps T1–T11 in the ledger still bind. No commit, push or deploy.
White-label rule: the word "Odoo" never appears in any user-visible string.

## Must fix
- M1 Old decisions must never raise an alert, for every request type, including types whose module loads after
  this one or is installed later. Do not depend on load order: e.g. alert only on decisions made after the moment
  alerts were first switched on for the database (stored once), and/or record the baseline lazily the first time
  a source is scanned. Test: a decision dated before the baseline, touched later, raises nothing.
- M2 The scan must not skip a change committed late by a slow transaction (long pay run). Do not rely on a moving
  `write_date` high-water mark alone: e.g. rescan an overlap window and rely on the duplicate guard, or key on
  "state is decided and no alert exists yet" after the baseline. Test with two transactions as the checker did.
- M3 Fix the test that mistakes the language menu link for the bell.

## Should fix (do all)
- S1 Tapping an alert always opens the page (fall back to `clients.openWindow` when `navigate()` is not possible).
- S2 An approver whose employee record is in another company still gets the alert.
- S3 Sent-back leave says it was sent back, not "not approved". Easy English; vi_VN and id_ID too.
- S4 A large backlog drains in one run in batches, not 200 rows per 5 minutes; keep each batch cheap.
- S5 Shared phone: when another person signs in on the same phone, the device moves to them (or the first
  person's subscription is removed at sign-out); the second person can turn alerts on. Never deliver A's alerts
  to a phone B is signed in on.
- S6 A company notice alert shows the notice's own title (owner brief), never its body.
- S7 Give push messages a sensible lifetime (hours, not 60 seconds) so a phone that is asleep still gets them.

## From the stage 2 screen walk
- W1 Default maskable 512 icon: brand colour must fill the whole square (picture inside the centre 80%).
- W2 Default 180px touch icon: fill the square, no white margins or corners.
- W3 `/my` pages carry exactly one `apple-touch-icon` link (the app icon), not the website favicon as well.
- W4 Confirm with a test that the worker never serves or stores the sign-in page (a first sign-in once showed
  the "invalid security token" page).

## Report
Append a "Fix round 1" section to `MOBILEAPP_P3_REPORT.md`: one line per item with file:line, and what you could
not run.
