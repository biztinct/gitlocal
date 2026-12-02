# FS-8 (reports by own fields) and FS-9 (bank on the side panel) — BUILD ONLY, no go-live

Owner chose both on 2026-11-20 as "meanwhile" work while the FS-7 go-live is held until Rize
finishes testing for the day. **Neither phase deploys.** Each ends with a pushed branch and a
report; the go-live is batched later on the owner's word.

Read first (binding, main checkout `docs/handovers/formstudio/`, untracked — read there):
`FORMSTUDIO_LEDGER.md` (rules + rulings R1–R26; R15/R16 on money fields and "who can see it"
matter for FS-8), `FS_HOST_FACTS.md`, `FS_HOSTS_HANDOVER.md` (+ addenda), `FS_DEPLOY_HANDOVER.md`
(non-negotiables; its deploy steps are NOT for you). On `origin/19.1`: `FS1..FS6_REPORT.md`,
`FS_DEPLOY_REPORT.md`, `FS_FOLLOWUP1_REPORT.md`; on `origin/fs-7`: `FS7_REPORT.md` (FS-7 is
built, not live: do not depend on it, do not conflict with it — if you must touch a file FS-7
changes, branch from `origin/fs-7` instead and say so). `docs/handovers/wdgap/WDGAP_DEFERRED.md`
lines on "Split pay reports" and "Side panel and Home 'paid with bank'".

Common rules: worktree branch from a fresh `origin/19.1`; no server change of any kind
(read-only ssh is allowed for facts; never restart, never upgrade, never write); scope tests
with `--test-tags`; the word "Odoo" never in anything an end user can see (UI, files, file
names, .po msgstr); "Payobook" never in generic `biz_*` modules; no credentials/passwords;
counts only, never employee data, never full account numbers (last 4); explicit-path staging,
no `git stash`, no force-push; never commit `outputs/`, `SUDIMA/`, `RIZE/`; never edit
`pb_lifecycle/`, `pb_pack_*`, `pb_me_portal` (pinned test lines only), standard addons. Design
mandate (verbatim): "extreme WOW, best in class"; Lucide icons, no emoji, no gradients, locked
palette. Standing owner rule R13: whatever is possible from the backend must be doable on
screen. Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Bounded polls, never
end a turn on "waiting". Usage-limit error: commit WIP, push, PAUSED at the top of the report.

---
## FS-8 — Reports split and filtered by the customer's own fields (branch `fs-8`)

**Goal.** In Insights / the report Explorer (`pb_explorer`: fact tables + lenses), an own field
made in the Form builder on the employee or the contract and marked "show in lists/reports"
can be used as (a) a "Split by" dimension and (b) a filter, on every employee-grained and
payslip-grained report. Example the owner gave: headcount by "DEMO Shirt size".

**Non-goals.** No new report; no own field as a measure/sum (money own fields: split/filter by
them is NOT offered — numbers and money are filter-only by range in a later phase; say so); no
change to built-in dimensions, totals or to any payroll figure; no change to the Form builder
engine's data model beyond one opt-in flag if `list_ok` is not the right one.

**Facts pass first (write `FS8_FACTS.md` on the branch before coding):** how `pb_explorer`
builds its fact tables (SQL view vs stored rows vs on-the-fly read), where dimensions and
filters are declared, how the Excel export names columns (known leftover: file shows
"department_id" — fix it here: headers must be on-screen labels), how access is applied, and
how a dimension would be added at run time without a module upgrade (an own field is created
on a live database with no restart — FS-1's two-workers-no-restart property must hold here too).

**Design constraints.**
1. Eligible kinds: choice, yes/no, text (short), date (split by month/quarter/year), link to a
   record. Not long text, files, numbers, money.
2. Visibility: a person sees an own-field dimension only if the engine says they may see that
   field (`fields_for` / `vis`, R15). Enforced server-side in the query path, not only in the
   picker. A field limited by Country of Work (R10) shows "—" for other countries.
3. Deleting a field in the Form builder must not break a saved report view that used it: the
   view opens without that split and says so once; add the report use to the engine's
   `field_references` finders so delete warns first.
4. Contract fields apply at the contract in force for the payslip/period; employee fields at
   the current value (state this limit on screen in the picker help).
5. No currency is ever added across currencies (existing rule) — unchanged.
6. Performance at Rize size (230 people) and demo size (4,581 people): a split by an own field
   within 1.5× the time of a built-in split; no schema change per query.

**Tests (numbered in the report).** 1 split headcount by a choice field; 2 filter by it; 3 date
field by quarter; 4 contract field on a payslip-grained report; 5 visibility: restricted field
absent for a non-entitled role in picker AND by direct call; 6 country-limited field; 7 delete
while a saved view uses it; 8 Excel export headers = labels (incl. the "department_id" fix);
9 new field usable on a second worker without restart; 10 totals of 3 existing reports
unchanged before/after install (silent install: nothing new appears until a field exists);
11 vi/id PO gate, grep for the forbidden word, console clean, 390 px.

**Report** `docs/handovers/formstudio/FS8_REPORT.md` on the branch: test results, limits in
plain words, gotchas, exact go-live module list (`-i`/`-u`), owner questions as real-world
questions. Status line "BUILT, NOT LIVE".

---
## FS-9 — Bank on the employee side panel and Home reads the approved account (branch `fs-9`)

**Background.** Since WDGAP IDB1/S2-C the truth for "where is this person paid" is the approved
bank account (the one bank files and "Payroll-ready" read, TIDY-E/E2). The employee side panel
and the Home "paid with bank" figure still read the old free-text Bank box. Deferred item:
"move to the approved account, then remove the Bank box."

**Goal.**
1. Employee side panel: a compact "Bank" block showing the approved account — bank name,
   holder name, account number masked to the last 4, status chip (Approved / Waiting for
   approval / None), and the "In another person's name" flag with the existing "Mark as seen"
   action (BL4: HR only; records who/when; do not build a second seen-mechanism — reuse S2-C's).
   A waiting change shows "Change waiting for approval" with a link to the request. Same gate
   as today's bank visibility (who may see bank details) — screen AND direct call.
2. Home "paid with bank" (and any other place found by the facts pass that still reads the old
   Bank box — list them all) reads the approved account instead. One shared helper, the same
   one "Payroll-ready" uses (one-rule principle; no second definition).
3. The old Bank box: take it OFF the screens (hide via `pb_employee_form_tidy`'s mechanism);
   do NOT drop the column or clear values; Mapping/import destinations that write the old box
   keep working but the facts pass must say what they write and whether a customer file still
   fills it — if a live import still writes the old box and not the approved account, STOP
   that part and raise it as an owner question (R13: an on-screen way must exist).

**Non-goals.** No change to bank approval rules, bank files, payment lists, layouts, or
"Payroll-ready" maths; no data migration; no change on My Payobook.

**Facts pass first (`FS9_FACTS.md`):** every reader of the old Bank box (grep + live read-only
counts ×5: how many employees have the old box filled, an approved account, both, neither —
counts only), the helper "Payroll-ready" uses, the BL4 notice/seen model, who may see bank
details today.

**Tests.** 1 approved account shown masked; 2 waiting change; 3 none; 4 other-name flag +
Mark as seen (HR only, recorded); 5 role without bank visibility sees no block and the call
refuses; 6 Home figure equals the count from the shared helper on a local copy, before/after
numbers reported; 7 old Bank box gone from side panel/Full details, value still in the
database, import still works; 8 silent install: no employee, bank or approval row changed
(counts + checksums); 9 three payslips and one bank file byte-identical; 10 vi/id, forbidden
word grep, console clean, 390 px.

**Report** `docs/handovers/formstudio/FS9_REPORT.md` on the branch: results, the Home figure
before → after per live database (read-only preview), the list of every place changed, go-live
module list, owner questions. Status line "BUILT, NOT LIVE".
