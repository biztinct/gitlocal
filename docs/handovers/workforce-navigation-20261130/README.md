# Workforce navigation and overtime ceiling editor

The adopted Workforce workspace uses the standard second-column rail: Dashboard, Roster, Timesheets, Time off, Approvals, Field and Insight. Each destination respects the existing lens permissions. Roster retains Roster board / Review roster; Timesheets retains Attendance & hours / Overtime approvals / Close & send to payroll and its existing nested views. Classic navigation remains available to companies that have not adopted the unified workspace.

Workforce → Settings → Overtime Ceilings → Open now opens a premium company-focused screen and shared WfDrawer editor. All six existing engine limits are shown. Zero means unenforced. The editor updates the effective company record or creates a company override from the shared/default values; it never changes the shared fallback for other companies. Model permissions, company checks, finite/nonnegative validation and stale-edit detection apply on the server. Duplicate active company configurations block editing. Existing approvals and payroll are not recalculated by changing limits.

AGENTS.md records the owner's premium UI requirement for all screens and drawers.

Validation before deployment: 22 isolated Odoo tests passed, zero failures/errors. Mounted Owl UI test passes all six fields, drawer, invalid values, server failure, save and discard behavior. Python/JS/XML syntax and git whitespace checks pass. Isolated database has all cron tasks forced inactive. Live browser verification and deployment evidence to follow.
