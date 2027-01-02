# FS-16 — New hire writes bank details to the right place; dead fields leave the builder and the product

Owner 2026-11-22: (1) keep the 19 "stay off" fields off AND do not list them greyed in the
Form builder ("causes confusion"); (2) asked whether they are used anywhere / better removed;
(3) "the new hire screen — why does it write it here; cannot it be changed to write it at the
correct place as per our workflow code — is it not in the Bank model?"

## Facts (verify at `origin/19.1`; do not re-derive)
- New-hire screen: `pb_people_advanced/models/people_wizards.py` `create_employee`
  (~l.60–130): after `Emp.create`, writes `emp.account_number` / `emp.bank_name` — the two OLD
  free-text boxes on `hr.employee` (defined in `pb_hr_payroll_formula`). Nothing pays from them
  (bank files / payment list read the approved account); both are off every screen since
  TIDY-E / FS-9. So a bank typed on the new-hire screen today is saved where nobody sees it
  and no file reads it — a live defect. The new-hire proposal fact `has_bank` reads
  `vals['account_number']` (`people_wizards.py` + `newhire_approval.py`).
- The right place ("the Bank model"): the employee's bank ACCOUNT (`res.partner.bank` on the
  work contact, `bank_account_ids[:1]`) + the four `vietnam_bank_*` bank-file fields, written
  ONLY through the bank change path: `pb.bank.change.request` (`pb_bank_ocr`), import door
  `_pb_hold_from_import(employee, vals, hold)` (`pb_bank_import_hold.py`; `Hold(key, label,
  proposer)`), approval kind `records_bank`, applied by `_apply_to_master` →
  `_pb_mirror_to_accounts` (`pb_bank_two_stores.py`). Updates joiners / Records Desk use
  `pb.records.desk._write_bank`. Read `docs/handovers/wdgap/WDGAP_S6A_REPORT.md` (BK1/BK2) and
  `WDGAP_W3C_REPORT.md` on `origin/19.1` for the rulings (HR's own bank screen needs a second
  person too).
- The 19 "stay off" rows: `FS15_REPORT.md` §3. 15 are dead Vietnam fields of
  `pb_hr_payroll_vietnam` (`hr_employee_vietnam.py`): 9 inputs with 0 values ×5 sites and 0
  readers (`vn_foreign_insurance_exempt`, `vn_si_number`, `vn_si_effective_date`,
  `vn_hi_number`, `vn_hi_effective_date`, `vn_ui_number`, `vn_ui_effective_date`,
  `vn_tax_table_id`, `vn_tax_effective_date`) and 6 non-stored computes
  (`vn_employer_insurance_cost`, `vn_employee_insurance_cost`,
  `vn_total_insurance_contribution`, `vn_personal_tax_rate`, `vn_monthly_tax_allowance`,
  `vn_dependent_tax_allowance`). 2 are native (`contract_type_id`, `structure_type_id`): keep,
  never show. 2 are the old bank boxes (`account_number`, `bank_name`): ~30 mentions remain
  (grep at `origin/19.1`: pb_records, pb_pay_delivery layouts, application_domain_sources,
  pb_formula_studio, import batch/mapping, pb_hr_payroll_base, pb_people, pb_payroll_mapping_vn,
  vault, pb_demo, pb_bank_ocr hold …); payobook demo holds 4,500 values.

## Scope
A. **New hire → bank change path.** The new-hire screen's bank section asks for bank, account
   number and account holder name (holder defaults to the person's name; bank is a pick from
   the bank list the bank check knows, free text allowed as today's path allows). On create
   (direct or after the new-hire proposal is approved) the details go through the SAME bank
   change path as every other door: one `pb.bank.change.request` for the new employee via the
   import/hold door with origin "new hire", landing in the approver's inbox as a bank-detail
   request (second person, BK1) — never written straight, never to the old boxes. The result
   toast/line says "Bank details sent for approval". `has_bank` fact = details were entered.
   If the bank change cannot be created (bad number format etc.), the employee is still
   created and the screen says plainly what to fix; nothing is silently dropped (today's bare
   `except: pass` goes). Demo seeding (`pb_demo`) and any other writer of the two old boxes:
   list them; repoint the ones that are live doors (R13), leave demo data as is.
B. **Builder list.** "Taken off the screens" lists only fields that can come back. The 19 are
   not listed at all (no greyed rows, no chip count including them); server still refuses them.
C. **Delete the 15 dead Vietnam fields** from `pb_hr_payroll_vietnam` and the form sections
   that drew them (and their rows in `FORM_RULES`, tests' verdict csv, translations). Before
   deleting, re-prove on all five live databases (read-only): 0 stored non-empty values for
   the 9 inputs, 0 references in formula sources / mappings / import mappings / saved filters /
   Explorer views / Form builder meta rows / custom views. Any hit → keep that field and
   report. Leave the DB columns to the ORM's normal handling (no manual DROP).
D. **Old bank boxes: prepare, do not delete.** Produce in the report the full list of the
   remaining mentions of `account_number` / `bank_name` with a verdict each (dead / repoint to
   approved account / must stay), fix the trivially dead ones, and leave the two fields in
   place, hidden. Deleting them is a later phase.
E. vi/id strings; Lucide icons, no emoji, no gradients, locked palette; design mandate
   (verbatim): "extreme WOW, best in class". Update the Learn lesson / replica for the new-hire
   screen if one shows the bank section (lessons follow screen changes).

Non-goals: no change to bank approval rules, bank files, payment lists; never edit
`pb_lifecycle/`, `pb_pack_*`, standard addons, `pb_me_portal`.

## Tests (number in the report)
1 new hire with bank → employee created, ONE waiting bank change, approver sees it in the
inbox, old boxes empty, nothing payable until approved; approve → approved account + bank-file
fields set exactly as a Records Desk bank change does (field-by-field compare); 2 new hire via
proposal approval → same; 3 bad account number → employee created, clear message, no bank
change; 4 new hire without bank → no bank change; 5 builder list shows 16 (rize) / 13
(others), direct call for any of the 19 refused; 6 after deleting the 15 fields: Full details
+ side panel markup identical for 3 Vietnam employees per site on copies, `-u` clean ×5, no
view error, saved filters open; 7 three payslips identical; Vietnam social-insurance report
and one bank file byte-identical; 8 silent upgrade: no approval, mail or job created;
9 vi/id PO gate, forbidden-word grep, console clean, 390 px on the new-hire screen.

## Deploy (owner standing approval: go live when ready, no approval question)
Branch `fs-16` from a fresh `origin/19.1`, in a worktree. The OWNER MAY BE DEPLOYING HIS OWN
WORK (and "Codex"/"ChatGPT" deployers are active): read `/opt/deploy-notes.md` and respect
`/tmp/payobook-studio-deploy.lock`; never go live over an open START; re-read the notes for a
HOLD line addressed to Claude right before stopping the service and obey it; rebase on the
then-current `origin/19.1` and never roll a module back (compare server versions first).
REMOVE the lock file you take when you finish (FS-15 left one behind). Everything else exactly
as `FS15_HANDOVER.md` "Deploy": databases `payobook`, `payobook_template`, `p0clone`, `rize`,
`sudima` ONLY (never `abm`); one addons dir; clean staging; per-module scoped
`rsync -a --delete` (never the addons root); `git archive` from the pushed commit; no vendored
standard addons; backups ×5; START then ALWAYS a closing DONE/FAILED/HELD line; 15 minutes
with no signed-in activity on rize AND payobook AND sudima; never leave the service stopped;
hashes + `latest_version` ×5; asset purge + `web.assets.version`; jobs = snapshot (payobook job
156 and template jobs stay OFF; an upgrade of a base module re-activates dependents' jobs —
switch back); rehearse on copies with the LIVE module set (jobs + mail off first;
`datistemplate=false` before `dropdb --force`); open People › new hire, Full details, the
side panel, the Form builder, the Approvals inbox before and right after ×5; bracketed
`pkill -f` patterns. RISKY tier (touches the Vietnam payroll module and the new-hire door).
White-label: the word "Odoo" never in anything an end user can see (UI, emails, files, file
names, .po msgstr); "Payobook" never in generic `biz_*` modules. No credentials; counts only,
never employee data or account numbers; never open or commit `RIZE/`, `SUDIMA/`, `outputs/`;
explicit-path staging, no stash, no force-push; `--test-tags`; bounded polls in one command;
never end a turn on "waiting". Usage-limit error: finish the database you are on, START the
service, close the notes, PAUSED at the top of the report. Trailer
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Report — `docs/handovers/formstudio/FS16_REPORT.md` (commit + push 19.1)
Per test; the D list (plain-words table: where the old bank boxes are still mentioned and
what to do with each); fields kept after the re-proof, if any. Final message under 200 words,
plain simple English, screen words only.
