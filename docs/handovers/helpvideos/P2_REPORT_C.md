Batch C is ready for the orchestrator’s practice recordings. All six files in `tools/help-video/cases/` passed `node --check` and catalog validation.

| Case file | Steps | What it checks |
|---|---:|---|
| `pay.understand-your-payslip.js` | 6 | Base salary, four deductions and net pay on the latest payslip |
| `pay.see-your-tax.js` | 4 | Tax in all three pay periods and the total for the latest tax year |
| `time.clock-in-and-out.js` | 6 | Clock-in starts a new attendance with a timer. Clock-out closes that same attendance and shows both times. |
| `time.see-and-confirm-shifts.js` | 5 | Five shifts with the expected times remain confirmed after reload. |
| `time.read-your-timesheet.js` | 5 | Last week’s totals and Monday’s scheduled hours, clock hours and difference |
| `time.ask-for-overtime.js` | 6 | A two-hour request for the chosen date remains awaiting approval after reload. |

The existing seed covers payslips, shifts and timesheets. The clock recording needs a snapshot without today’s imported punches. The overtime case needs a clean request list, and the tax case needs PIT included in the tax columns. No recorder changes are needed. The current `t` helper accepts all three languages. [Batch C data requirements](docs/handovers/helpvideos/P2_NEEDS_C.md)

**Caption sources.** In `pb_me_portal/i18n/{vi_VN,id_ID}.po`, the msgids are `More`, `Payslips`, `Show amounts`, `View`, `Net pay` and `Tax Sheet`. In `pb_ess_workforce/i18n/{vi_VN,id_ID}.po`, they are `Clock out`, `My Schedule`, `My Timesheet`, `Previous week`, `My Overtime` and `Send for approval`. `Clock in` comes from the combined clock button and hint msgid in those same workforce files.

**Product findings.** The overtime table displays the raw `submitted` state. Timesheet clock hours include the lunch span while scheduled hours exclude it. The Vietnamese payslip button renders `View` as `Chế độ xem`.

Browser behavior, spoken timing and overtime approval routing remain unverified. No commit, deployment or screenshots were produced in this worker pass.