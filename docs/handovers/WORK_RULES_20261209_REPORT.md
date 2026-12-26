# Dated work and overtime settings — 9 December 2026

## Status

Implemented and checked on the isolated server clone `codex_wfrules`. Live release and tenant configuration are pending. This is not a payroll-readiness certificate.

## User workflow

- Workforce → Settings → Overtime rules: staff groups; shift, daily or weekly basis; exact minutes, full blocks or finish-time bands; eligibility; effective date; examples; save draft or activate.
- On that same page, expand Employee arrangements: dated overtime group, shorter paid day, early-work cap, probation worked-day tracking, or a reasoned overtime change for one day.
- On that page, expand Review attendance: inspect published roster days, recalculate open attendance, or confirm a shift when automatic matching is ambiguous. Completed payroll and submitted/approved overtime retain their existing safeguards.
- Workforce → Settings → Overtime Ceilings remains the authority for caps. The new eligibility rules do not approve overtime or turn above-limit hours into payroll.
- Settings → Approval Matrix → relevant workflow → People: an optional manager-review step can pass to the next approver if no manager is assigned. It requires an unconditional final approval; it cannot silently approve a request.
- Payroll configuration: existing Formula Studio input, source-binding and formula controls expose the attendance-allowance factor. Existing People → Records and contract components supply entitlement amounts, with the normal approval/audit workflow.

All configuration writers used in the rehearsal are the same methods called by these screens. No customer identifiers, rates or names are embedded in shared calculation code. Tenants without active dated work rules retain the existing path.

## Checks

- Isolated clone upgrade of all six modules completed successfully.
- Attendance and approval suite: 59 post-install tests, zero failures/errors. Tests now create isolated companies so tenant configuration cannot change their assumptions.
- Additional dated-version suite: four tests, zero failures/errors, including a backdated save when a later version exists.
- Pure rule calculations: nine tests passed. Includes exact/block/band overtime, unknown finishes, daily/weekly thresholds, strict actual-work credit, early caps, two-break overnight work and fractional probation days.
- Configuration rehearsal used UI methods for dated settings, employee arrangements, workflow drafts/publication, a copied payroll configuration and Records changes/approval. Existing payroll configuration was preserved. Contract allowance values and the resulting zero/full-allowance formula were checked separately; a full payroll was not run.
- Chrome: dedicated page 5 on private clone port 8097. Standalone empty/populated settings and the actual Workforce → Settings embedded route checked at 1440×1000 and 390×844. Checked employee arrangement editing, save/activate, examples, expandable sections, history, and the manager fallback drawer. The fallback persists after reopening. Unknown finish previews say HR review, not zero approved overtime.
- Rendered text contrast: muted label 5.15:1, badge 7.39:1, primary white/purple 6.84:1, example white/dark 15.08:1. Primary hover uses white/#4a3d96; keyboard focus is a visible 3px outline. No horizontal page overflow at either width. The mobile setting selector no longer covers the active setting. No console warnings/errors in the final settings walkthrough.
- Test screenshots were viewed inline as JPEG, not saved to the filesystem. No user images or product assets were removed.

## Limits to report, not hide

- Complete finish-time band coverage and unclear employee-group assignments still require business decisions. Uncovered cases are held for HR review, never rounded by an invented rule.
- Automatic probation pay-rate transition, end-of-joining-month completion, and separate probation/official report rows are not implemented by this change. Worked-day tracking is available; contract dates and pay changes use existing UI workflows.
- The separate cash-payment mechanism for above-limit hours remains outside this change. Existing monthly inputs can record separately approved amounts; this release does not automatically pay them.
- Automatic shift matching operates on published roster days. It does not create a roster for an employee with no assigned working week.
- Missing employee master records and approval routes with no independent final approver remain visible setup issues. No extra authority is silently granted.

## Release scope

`pb_attendance_policy` 19.0.1.3.0; `pb_settings` 19.0.1.20.3; `pb_hr_payroll_formula` 19.0.1.176.3; `biz_approval_workflow` 19.0.1.9.3; `pb_approval_config` 19.0.1.10.9; `pb_guided_studio` 19.0.1.9.3.

Upgrade where installed on payobook, payobook_template, p0clone, rize and sudima. Business configuration changes apply only to the requested tenant. Use the latest combined origin/19.1, preserve other sessions, and obtain a specific owner release approval outside the ordinary release window.
