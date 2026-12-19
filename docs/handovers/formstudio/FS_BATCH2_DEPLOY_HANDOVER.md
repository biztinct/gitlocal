# Batch 2 go-live — merge + go live ×5: FS-8, FS-9, FS-10 (+ WORKFLOW-2 P6b/P6c if ready)

Method and ALL non-negotiables: exactly `FS_DEPLOY_HANDOVER.md` (same folder, main checkout,
untracked — read there) and the proven sequences in `FS_DEPLOY_REPORT.md`,
`FS_FOLLOWUP1_REPORT.md`, `FS7_REPORT.md` on `origin/19.1`. Read `FORMSTUDIO_LEDGER.md`
(R1–R28) and the phase reports, whose go-live module lists, merge notes and gotchas are binding:
`FS8_REPORT.md` + `FS8_FACTS.md` (`origin/fs-8`), `FS9_REPORT.md` + `FS9_FACTS.md`
(`origin/fs-9`), `FS10_REPORT.md` (`origin/fs-10`), and — only if branch `origin/wf2-p6` exists
with reports marked complete — `docs/handovers/workflow2/WF2_P6B_REPORT.md`,
`WF2_P6C_REPORT.md`, `WF2_LEDGER.md` (incl. G80: an Access ability already held in a role must
stay out of upgrades).

Owner standing approval (2026-11-20): go live when ready, no approval question. Safety rules
stay: databases `payobook`, `payobook_template`, `p0clone`, `rize`, `sudima` ONLY (never `abm`);
one addons dir; clean staging; per-module scoped `rsync -a --delete` (never the addons root);
`git archive` from the pushed commit; never deploy vendored standard addons; compare server
versions first, never roll a module back; never over another deployer's open START ("Codex"
deploys often and uses `/tmp/payobook-studio-deploy.lock` — take/respect it); backups ×5;
START/DONE in `/opt/deploy-notes.md`; **before stopping the service re-read the deploy notes
for any "HOLD" line addressed to you and obey it** (lesson of FS-7); 15 minutes with no
signed-in activity on rize AND payobook (re-check every 10 minutes, up to 240 minutes this
evening — Rize finishes its day; then hold and report); never leave the service stopped;
hashes + `latest_version` ×5; asset purge + `web.assets.version`; jobs = snapshot (payobook job
156 and template jobs stay OFF); white-label (the word "Odoo" never user-visible); no
credentials; counts only; never commit `outputs/`, `SUDIMA/`, `RIZE/`; explicit-path staging,
no stash, no force-push; scope tests with `--test-tags`; bounded polls in one command; trailer
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. RISKY tier (bank display rule,
joining checklist seen by employees, demo data step, report queries, locked-field rule,
workflow engine).

## 1. Merge — branch `fs-batch2` from `origin/19.1`; order fs-10, fs-9, fs-8, then wf2-p6
- Each branch's report lists files it shares with the others (`pb_employee_form_tidy`,
  `pb_form_studio*`, `pb_learn`, manifests/versions, .po files). One version raise per module;
  union the data lists; re-run each phase's PO gate after merging .po files (the Learn
  generator wipes `pb_learn` `vi_VN.po` — verify it is intact).
- If `wf2-p6` is not complete/pushed when the three FS branches are merged and tested, go
  live WITHOUT it and say so; do not wait for it.
## 2. Seams on the merged tree (local combined run; all must hold)
1. Three payslips recomputed identical; one Vietnamese bank file and one payment list
   byte-identical.
2. Silent upgrade: nothing hidden, renamed or ticked changes by itself; no approval, mail or
   new scheduled job; FS-10 un-hide step reports 0 on a clean copy.
3. FS-9: side-panel Bank block cases (approved / waiting / none / other-name + Mark as seen),
   Home figure = shared rule, joining checklist uses the approved account, old Bank box off
   screens with values kept, Mapping no longer offers the old boxes.
4. FS-9 demo step runs ONLY on the demo world: prove the guard refuses on copies of rize and
   sudima; idempotent on a second run.
5. FS-8: split + filter by an own field, visibility refusal by direct call, delete-with-warning,
   Excel headings; five existing reports' totals identical before/after.
6. FS-10: lock only when really used + auto-show on later use (two workers); My Payobook
   labels incl. My Profile and "Marital status"; phone-width builder; lesson passes Learn's checks.
7. FS-7 features still work with all of the above merged (hide/rename, filter on "Add existing").
8. WF2 (if included): Studio test tag green vs its baseline; editor in vi/id; time off
   "Sent back" + "Ask again".
9. vi/id PO gate; grep for the forbidden word; console clean.
## 3. Rehearsal on a hidden `rize` copy (jobs + mail off first; `dropdb --force` after)
Upgrade clean; seams 1–2 on real data (211 trial payslips identical as before); joining
checklist before → after counts; the demo step refuses to run there.
## 4. Go live ×5, then
Verification as FS-7. On payobook only: run the FS-9 demo step once; report counts (expect
about 4,497 aligned, 0 deleted, 0 approvals, 0 mails). Joining checklist counts before → after
×5. Stored-value translation fixes listed by any report.
## 5. Checks on payobook.com (QA login path as before; undo what you try)
Side-panel Bank block; Home figure; Explorer split by "DEMO Shirt size" + Excel; builder on
phone width; My Payobook label after a rename (put back); the lesson; Workflow editor in
Vietnamese (if shipped); console clean. Cheap open-the-screen checks on the other four sites.
## 6. Report `docs/handovers/formstudio/FS_BATCH2_DEPLOY_REPORT.md` (commit + push 19.1)
Final message under 250 words, plain simple English, screen words only: live or held,
downtime, checks, counts, anything left out, owner questions as real-world questions.
Usage-limit error mid-deploy: finish the database you are on, START the service, DONE/FAILED in
the notes, PAUSED at the top of the report.
