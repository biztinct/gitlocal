# FORM STUDIO ("Form builder") go-live — merge, go live ×5, verify (FS-1 … FS-6)

Method: EXACTLY as `docs/handovers/wdgap/WDGAP_S2_DEPLOY_HANDOVER.md` (MAIN checkout)
and the chain it names; proven sequence in `WDGAP_S2_DEPLOY_REPORT.md` and
`docs/handovers/formstudio/TIDY_E_DEPLOY_REPORT.md` on `origin/19.1`. ALL its
non-negotiables apply unchanged (five databases only — `payobook`,
`payobook_template`, `p0clone`, `rize`, `sudima`; never `abm`, `pbf_preview`,
`recruit_connect_20261023`; ONE addons dir; scoped rsync, never `--delete` into the
addons root; `git archive` from the pushed commit; backups ×5; hashes +
`latest_version` ×5; asset purge + `web.assets.version` bump; `/opt/deploy-notes.md`
START/DONE; never over another deployer's open START; never roll a module back;
15 quiet minutes on rize/payobook before stopping the service (a customer is testing
on rize); never leave it stopped; white-label "Odoo" rule; no credentials; counts
only, no employee data; explicit-path staging; no stash; no force-push; never
`pb_lifecycle/`, `pb_pack_*`; `pb_me_portal` only pinned test lines a report names;
tenant email off on purpose; demo data add-only; trailer `Co-Authored-By: Claude
Opus 5.5 <noreply@anthropic.com>`; bounded polls, never end a turn on "waiting").
RISKY tier: adds real database columns at run time, an approval path, an
employee-facing change path, edits `pb_filter_kit` (≈30 boards), `biz_access`,
`pb_theme` (two core forms).

Read: `FORMSTUDIO_LEDGER.md` (rulings R1–R16 + Fable defaults), `FS1_HANDOVER.md`,
`FS_HOSTS_HANDOVER.md` incl. both ADDENDA, `FS_HOST_FACTS.md`; and the reports —
merge-time tasks, deploy notes and Follow-up sections are binding: `FS1_REPORT.md`
(`origin/fs-1`), `FS2_REPORT.md` (`fs-2`), `FS3_REPORT.md` (`fs-3`), `FS4_REPORT.md`
(`fs-4`), `FS5_REPORT.md` (`fs-5`), `FS6_REPORT.md` (`fs-6`, cut from `tidy-e`),
`TIDY_E2_REPORT.md` (`tidy-e2`).
§0: TIDY-E must already be live and on `origin/19.1` (its DONE line in the deploy
notes + `TIDY_E_DEPLOY_REPORT.md`); every report must be free of "PAUSED"; else STOP.

## 0b. Also in this go-live: `tidy-e2` (`TIDY_E2_REPORT.md` on `origin/tidy-e2`, ruling R17)
Merge it first. After the upgrade, as a real HR-manager user press "Fill Country of
Work" again on `sudima` and `payobook` (preview first; the "from company" part should
decide sudima's ~650 as Vietnam and payobook's 66; do not confirm a preview that
looks wrong — report). Confirm the Vietnamese label of Country of Work on a fresh
install path (source fix), and that sudima's employee pages show the Vietnamese
boxes again after the fill (view-render check, counts only).

## 1. Merge (branch `fs-merge` from `origin/19.1`; order tidy-e2, fs-1, fs-2, fs-3, fs-4, fs-5, fs-6)
Apply every merge-time task the six reports list (file/lines in your report), incl.:
the engine diffs hosts asked for; FS-3's one-line fix for the older contract check
that fails once custom contract fields are published; FS-5's "once the real hosts
are merged" checks (formula inputs, Records/Updates, Mapping lane, My details,
Access, timeline against the REAL employee and contract hosts — replace its
test-only host assumptions); FS-4 custom columns against the real hosts; FS-6 with
the "Company details" pages FS-2/FS-3 add. One version line per module.
Seams on the merged tree (all must hold; combined run on `fs_m_t`; failure set =
union of recorded baselines; drop your databases after):
1. End to end as the administrator: add one field of each kind on the employee
   record and on the contract; publish; HR fills them (side-panel tab / contract
   panel); values identical on the page, Full details, table column, Excel, Updates
   sheet; a formula reads a ticked field; delete is refused while used, works after.
2. Visibility: a field hidden from HR users leaks nowhere (panel, page, Full
   details, table, Excel, Updates sheet, Records, formula catalogue, My details,
   plain data-tool read) — as each role (administrator, HR manager, HR user, payroll
   manager, line manager, employee/portal).
3. Country of Work: a field limited to India is absent for a Vietnam employee on
   every surface; existing values are kept, only hidden.
4. My Payobook (R14–R16): ticked standard + custom fields show; "Saves at once"
   saves + history; "HR approves" → request in Approvals + My requests → approve
   writes / refuse leaves; locked and pay fields refused even by a forged request;
   another employee's record refused; a custom money field shown but not changeable.
5. Contract: change waits for the approver where a route is published; renewal by
   Renew and by "Make it permanent" copies custom values (files too); import-driven
   replacement agrees.
6. Lists: cards unchanged and default; table = same rows/counts under every filter;
   columns per user and company default; the other boards on the filter kit
   unaffected (kit suite = baseline).
7. Restyled employee + contract full forms: field/button/page dump per role and per
   Country of Work identical to before except styling; TIDY-E's country hiding
   unchanged; create/edit/save/discard work; five other native forms unchanged.
8. Safety: add/delete refused while a pay run is being worked out, with the plain
   message, bounded to 15 minutes; two workers both see a new field without restart;
   `-u` of every touched module keeps fields, values, layouts, native pages;
   silent install (no field, layout, view content, job, mail, approval row).
9. Payslips: one per country recomputed identical before/after install AND after
   adding/deleting a custom field. vi/id PO gate; grep: no "Odoo" user-visible.

## 2. Rehearsal on a `rize` copy (jobs + mail off; `dropdb --force` after)
Upgrade/install clean; no employee, contract, payslip, bank or saved-view row
changed by the upgrade (counts + checksums); old-vs-new recompute of one recent
rize run identical line for line; then ON THE COPY ONLY run seam 1 briefly with one
field on the employee record and one on the contract (names prefixed DEMO), time
the add-field step against rize's real table sizes (report seconds; it must not
hold a lock that blocks readers for more than a few seconds), delete them, confirm
the columns are gone. Any payslip difference or seam failure → do NOT go live.

## 3. Go live ×5
`-i` the new modules the reports name (`pb_form_studio`, `pb_form_studio_people`,
`pb_form_studio_contracts`, `pb_form_studio_lists`, `pb_form_studio_reach`,
`pb_form_native_look` if it exists) and `-u` the edited ones, dependency order.
After: silent-install proof ×5; cron counts equal the snapshot; nothing mailed;
Sudima's waiting bank batch untouched; NO custom field created on any customer
database by us.

## 4. Checks on payobook.com (QA/administrator path as in the S2 report)
As the administrator: Settings shows the "Form builder" card; on a demo employee the
wand opens the Form builder; add ONE demo field "DEMO Shirt size" (choice), publish,
fill it for one demo employee, see it in the side-panel tab, Full details, the
People table column and Excel; tick it for My Payobook and check it as a demo
employee; KEEP it (demo data is add-only; it doubles as a showcase). Contract side
panel: Company details group present after adding "DEMO Parking bay" (text); keep.
Restyled employee and contract full forms open, save, look right on desktop and
phone; People and Contracts lists: cards default, Table view works; console clean.
Other four sites: open-the-screen checks only, add nothing (rize: read-only checks,
do not sign in as a customer user).

## 5. Report — `docs/handovers/formstudio/FS_DEPLOY_REPORT.md` (commit + push to 19.1)
Final message under 300 words, plain simple English, screen words only: live or
held, downtime, what was checked, rehearsal timings, anything held or not confirmed,
owner questions as real-world questions.
