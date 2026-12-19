# Workforce navigation and overtime ceiling editor

The adopted Workforce workspace uses the standard second-column rail: Dashboard, Roster, Timesheets, Time off, Approvals, Field and Insight. Each destination respects the existing lens permissions. Roster retains Roster board / Review roster; Timesheets retains Attendance & hours / Overtime approvals / Close & send to payroll and its existing nested views. Classic navigation remains available to companies that have not adopted the unified workspace.

Workforce → Settings → Overtime Ceilings → Open now opens a premium company-focused screen and shared WfDrawer editor. All six existing engine limits are shown. Zero means unenforced. The editor updates the effective company record or creates a company override from the shared/default values; it never changes the shared fallback for other companies. Model permissions, company checks, finite/nonnegative validation and stale-edit detection apply on the server. Duplicate active company configurations block editing. Existing approvals and payroll are not recalculated by changing limits.

AGENTS.md records the owner's premium UI requirement for all screens and drawers.

Validation before deployment: 22 isolated Odoo tests passed, zero failures/errors. Mounted Owl UI test passes all six fields, drawer, invalid values, server failure, save and discard behavior. Python/JS/XML syntax and git whitespace checks pass. Isolated database has all cron tasks forced inactive. Live browser verification and deployment evidence to follow.

## Deployment and live verification

- Implementation commit: `3291a8198`. Final UI revision: `4e40e185b` (includes discard guard, server-compatible Sass, isolated component styles, the shared light back control and accessible drawer actions).
- Normal release: `/tmp/pbrel-20261130-010324-78869` — OK. Synced `pb_workforce_workspace,pb_workforce_setup`; upgraded workspace to `19.0.1.2.0` on payobook, payobook_template, p0clone, rize and sudima. Existing cron counts restored: 61 / 42 / 51 / 94 / 92.
- Final asset release: `/tmp/pbrel-20261130-011519-86748` — OK on the same five databases. All changed stylesheets compile with the server Sass implementation.
- Final inventory: all 213 custom module trees and installed custom-module versions match the combined repository. Existing runtime connector ZIP preserved; no standard addon changes.
- Live Chrome, Sudima: all seven rail destinations open; Roster board and Review roster work; Timesheets retains Attendance & hours, Overtime approvals and Close & send to payroll, with Timeline / Hours grid / Exceptions / Import / Time clocks. No old horizontal primary-group tabs remain.
- Workforce Settings → Overtime Ceilings opens the new screen, not a native list. Six limits match existing configuration. Drawer renders with Inter and primary #5A4BB0, takes focus, edits and discards correctly. Shared light back control returns to Workforce. At 900×800, drawer has no horizontal overflow and Save does not overlap the floating help button. No browser console errors or style-compilation banners in the final build.
- Production limits were not changed. Persistence and role/company validation were exercised in the isolated database and mounted UI test.
- Temporary QA account disabled and signed out; browser emulation reset. Isolated database `pb_workforce_nav_test_20261130` and its dump files removed. Test screenshots were inspected inline as JPEGs, with no screenshot or PNG files saved to the repository.
