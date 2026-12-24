Added [Open and download your payslip](tools/help-video/cases/pay.open-your-payslip.js) and [Ask to fix a wrong or missing clock time](tools/help-video/cases/time.fix-a-clock-time.js), with English, Vietnamese, and Indonesian captions.

1. **Syntax passed.** `node --check` passed for both files.
2. **Catalog passed.** It lists exactly three cases, including the existing leave case.
3. **Selectors checked.** Both scripts cite the template lines for every selector, including the bottom navigation, payslip detail, week controls, fix form, and confirmation.
4. **Vietnamese labels checked.** `pb_me_portal/i18n/vi_VN.po` supplies `Payslips`, `Show amounts`, `View`, `Net pay`, `Download PDF`, `Home`, `Needs you`, and `Timesheet`. `pb_ess_workforce/i18n/vi_VN.po` supplies `My Timesheet`, `Previous week`, `Request a fix`, `Send to my manager`, and the success message.

**Product findings.** Payslip cards open through **View**, and the detail button says **Download PDF**. Clock times use dropdowns. The English captions retain the brief’s wording. The PDF step highlights the control and checks the response using the signed-in session.

**Timesheet gap.** Home counts missing time for the current week only, so the walkthrough can fail at Home when the seeded missing day falls in the previous week. The timesheet shows scheduled hours, zero worked hours, and a shortfall for that day, with no dedicated missing-time badge.

The orchestrator still needs to verify both screen languages, the PDF response, correction submission, and runtimes under 60 seconds. No browser recordings, screenshots, commits, or deployments were made.