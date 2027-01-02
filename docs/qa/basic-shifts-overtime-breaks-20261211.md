# Basic shifts and overtime breaks

## Scope

`pb_attendance_policy` 19.0.1.4.4 adds optional unpaid breaks at clock times and an optional longer clock-out search window for automatic shift matching. Existing tenants keep their previous behaviour when these settings are empty or zero. The existing full-block calculation is reused. Submitted or approved overtime and closed attendance remain protected.

The preview now reads the selected shift's confirmed normal hours and breaks, including next-day shifts. Switching away from finish-time rules no longer makes saves depend on obsolete, archived finish-time shifts. Company checks remain in place.

## Administrator workflow

Workforce → Settings → Overtime rules:

1. Choose **Count full blocks** for each applicable group and set **Minutes in each full block** to 30.
2. Under **Which shift should be used?**, select the basic shifts used for matching.
3. Open **Long shifts and unpaid overtime breaks**. Set the late clock-out search window and add a break start time in HH:MM plus unpaid minutes.
4. Choose a shift in **Try a shift** and check day and next-day examples.
5. **Save and activate** queues affected open attendance from the start date. Reopen the screen to verify the saved settings and progress.

An attendance manager or system administrator can edit these settings. Breaks already on a shift are counted once; only the part inside the actual attendance is deducted. Early work still uses the existing employee allowance and approval workflow. Approval and all configured overtime ceilings still apply.

## Validation

- Private server clone `codex_wfrules`; dedicated loopback application and browser session.
- 29 focused Odoo tests passed with zero failures/errors, covering attendance posting, recalculation, old dates, company isolation and protected requests.
- After the archived-shift validation fix, five settings tests passed with zero failures/errors. Includes block rules with an archived, unused finish-time shift and rejection when that shift is used by finish-time rules.
- 12 pure calculation tests passed. Half-hour blocks, overlapping/partial breaks and the long-day case are covered.
- Nine configured day/night examples checked. 07:30–04:00 with 11:30–12:30 and 23:30–00:30 unpaid gives 8 normal + 10.5 overtime hours. 18:25 gives 1.5 OT; 18:54 gives 2; 19:10 gives 2.5. Night 16:30–04:30 and 19:30–07:30 each give 8 normal + 3 OT.
- Chrome used the customer administrator account on the clone. Verified add/remove break, empty break list, invalid 25:30 feedback, save/activate and full reload retaining 23:30, 60 minutes, 12-hour search and two block-based groups. The next day's arrival is excluded in the integration test.
- Inspected rendered pixels at 1440×1000 and emulated 390×844 (reported viewport and page width both 390). No horizontal overflow in the changed controls. Existing Inter and shared components used. No raw JSON or broken characters; browser console clean.
- Text contrast: labels/help 5.60:1, heading 16.78:1, secondary buttons 17.26:1, primary at rest 6.84:1. Hover/focus colours white on rgb(74,61,150); keyboard focus has a visible 3px purple outline.
- Screenshots were returned directly for inspection; no screenshot files were retained.

## Release status

Released with owner approval on 11 December 2026 at 3:54 pm Sydney. Release `pbrel-20261211-045150-25481` at combined commit `5fdfeaed6` returned OK (110 seconds down, 134 seconds total). Code commit: `3e5c70ef9`.

- Version 19.0.1.4.4 verified on payobook, payobook_template, p0clone, rize and sudima; all five upgrades had zero errors. Cron counts were preserved.
- All 216 custom module trees and installed versions matched the combined repository state. Other sessions' changes were preserved.
- Fresh backup taken for the tenant configuration update; other databases used valid nightly backups.
- Only the requested tenant adopted the new configuration. Application save/activate and shift archive methods were used, matching the administrator UI workflow above. Persisted settings readback passed. Nine day/night examples passed against the deployed module.
- Recalculation was queued automatically and observed progressing in the live database. Records requiring a shift decision or HR review remain review items. Background processing was still running at release verification; this receipt does not claim every historical report is already recalculated.
- Live availability checks passed. Dedicated Chrome verified the deployed home/sign-in page visually. Signed-in editing and save/activate were tested on the private clone, as required by the repository release procedure.
- Dedicated test Chrome was closed. No screenshots or PNG files created by this test were retained.

During a test run, Odoo's test mode started HTTP despite `--no-http` and briefly bound the shared HTTP port while another release had stopped the service. The owned test runner was terminated. Its access log contained one root GET and two websocket GETs, no POST. The successful repeat was explicitly bound to loopback port 18099 with a clone-only database filter. The shared service was not stopped or restarted by this task. The incident was also recorded in the server deployment log for the releasing operator.
