# What still needs checking

No business decision is needed for the eight fixes. The work is local. The coordinating session still needs to run the record-based tests and the three Chrome checks in the [screen report](HVFIX_C_REPORT.md). The handover reserves app, database and browser work for that session.

- **Officer access.** Verify the side menu, the board and company boundaries using a fresh Officer account with no formula permissions. A run with no live slips and no company-specific scheme still follows the existing fallback. Check for unrelated practice runs. If any appear, the owner needs to decide which company should own those unassigned runs before changing that rule.
- **Company contributions.** The tile means charges on top of gross pay. A missing line hides it. An explicit zero remains visible. Mixed currencies have no combined figure. The full payslip is available for individual amounts. No stored payroll amounts, exchange rates or past runs were changed.
- **Languages and Add employee.** Check both installed languages, a saved approval, and a completed and pending hire. Company-entered names, pay line names and optional field labels were left as entered. If examples such as Shuttle route or Uniform size remain English, confirm where the practice copy defines them before changing customer data or shared modules.
- **Layout and Ask PayAI.** The offline checks cannot prove that controls are clear at every width. Run the functional walkthrough, measure rendered text and contrast, then inspect all three screens in Chrome. Include the full-screen fallback, the open approval panel and the last payslip line.

The remote release log and daily test-copy cleanup status could not be refreshed because network access was unavailable. No release or cleanup action was taken on the server.
