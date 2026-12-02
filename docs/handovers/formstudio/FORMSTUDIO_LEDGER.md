# FORM STUDIO — programme ledger (conventions, rulings, gotchas, phase rows)

Started 2026-11-19 (design 2026-11-01: `docs/design/formstudio/FORM_STUDIO_DESIGN.md` +
POC `FORM_STUDIO_POC.html`, both in the MAIN checkout — the POC is the look to build).
Shared conventions: everything in `docs/handovers/wdgap/WDGAP_WAVE_RULES.md` and the
gotcha rows of `WDGAP_LEDGER.md` (origin/19.1) applies here too.

## Owner rulings (do not re-ask)
- R1 Storage = REAL manual fields (`ir.model.fields`, `state='manual'`), not Properties.
- R2 Only the tenant administrator (`base.group_system`) may use the Studio.
- R3 Self-service (/my): custom fields marked "Everyone" are SEE ONLY.
- R4 (2026-11-19) Screen name for users: "Form builder" (the owner's words). Module /
  code name stays `pb_form_studio`.

- R5 (2026-11-19) First go-live = ALL of: employee record, contract, lists and columns
  (People + Contracts), and reach everywhere (imports, exports, Updates sheets, pay
  formulas, reports, see-only My Payobook). One go-live ×5 at the end.
- R6 (2026-11-19) Restyle the employee and contract "advanced form" pages to the current
  look as part of this work.
- R7 (2026-11-19) On contract renewal, custom contract field values are ALWAYS copied to
  the new contract (no per-field switch).

- R8 (2026-11-19) Employee side panel gets an editable "Company details" tab for custom
  fields (HR types and saves there); standard fields stay look-only in the panel.
- R9 (2026-11-19) Custom contract fields follow the SAME approval as other contract terms
  (where a contract approval route is published, a change waits for the approver).

- R10 (2026-11-20, owner) A custom field can be limited by **Country of Work**: the
  administrator picks "All countries" or one/several countries; the field is shown
  (panel, full page, Full details, lists, sheets, My Payobook) only for employees /
  contracts whose Country of Work is one of them. Same country list and meaning as the
  People list's "Country of Work" filter.
- R11 (2026-11-20, owner) Direction: NO new built-in country-specific fields on the
  employee form. Legacy country fields that pay does not use and whose value lives in
  contract components are to be hidden/removed after an audit (FIELD AUDIT, below);
  customers add what they need with the Form builder.

- R12 (2026-11-19, owner, after the audit) Employee Full details clean-up: the 26 unused
  boxes AND the 5 unsure ones leave the screen (stored values kept, nothing deleted);
  the 40 still-used country boxes show only where Country of Work matches;
  "Payroll-ready" / "Bank details" read the APPROVED bank account and the old Account
  Number box leaves the screen; empty Country of Work is filled from each person's pay
  set-up (only empties) — AND Country of Work must be mappable from the payroll Excel
  in Mapping like any other field.
- R13 (STANDING, owner) Whatever we do from the backend, the user must be able to do
  from the screen too (configurable, future-proof). Unclear or impossible → ask him.

- R14 (2026-11-19 evening, owner — REPLACES R3) In Form builder mode on the employee
  record every field (standard AND custom) has two ticks: "Show on My Payobook" and
  "Employee can change it", plus per field "HR approves the change" (default) or
  "Saves at once". Any field may be ticked except the locked list (pay/wage/contract
  terms/anything a pay formula reads, bank account, tax numbers and status, Country of
  Work, company, manager, job, login/access): those can never be employee-changeable;
  wage and pay figures can never be shown. Country of Work limit applies on the page.

- R15 (2026-11-19 night) A custom MONEY field is shown to whoever the field's own "who
  can see it" allows — no extra wage-style masking.
- R16 (2026-11-19 night) A custom money field MAY be ticked "Show on My Payobook" (never
  employee-changeable). Wage and payslip figures still never shown there.
- Fable defaults (told to the owner, not asked): custom contract fields wait for the
  contract approver where a route is published (R9 as built); renewal copies files too
  (R7); employees cannot change a link to a person/contact; limiting a field to
  countries never clears existing values (they are only hidden); the two lists stay on
  cards until a person switches; "For everyone" columns do not overwrite a person's own
  choice.

- R17 (2026-11-20) "Fill Country of Work": second rule — when a person has no pay
  set-up, use the country of their company. Then press it on sudima (651) and
  payobook (66). Ships with the Form builder go-live (branch `tidy-e2`).

## Rules for every phase
- White-label: the word "Odoo" must never appear in anything an end user can see (UI,
  help, errors, exports, .po msgstr) — including the technical-name helper: show
  "Field code", never "x_" explanations that name the platform. "Payobook" must not
  appear in generic `biz_*` modules.
- Plain screen words; design mandate ("extreme WOW, best in class"), Payobook tokens,
  Lucide icons (no emoji), quiet-board pattern, phone width works; vi/id PO entries for
  every new string (PO gate).
- Do not edit `pb_people`, `pb_employee_vault`, `pb_scheme_map`, `pb_contracts`,
  `pb_records`, `pb_updates`, `pb_me_details` (other sessions ship them; two modules
  have tests that assert on the vault's source text — FS_HOST_FACTS §A.4), and NEVER
  `pb_lifecycle/`, `pb_pack_*`, `pb_me_portal`. Reach those screens from OUR bridge
  modules by `_inherit` (Python) and `patch` / registries / `t-inherit` (JS/XML) — the
  seams and precedents are in `FS_HOST_FACTS.md`. If a seam truly cannot be reached
  from outside, make the SMALLEST hook edit, list it file:line in the report as a
  merge risk, and say why. (FS_HOST_FACTS §0: the server equals origin/19.1 today.)
- Builders branch from `origin/19.1`, never from the main checkout's HEAD.
- No credentials or test passwords anywhere; never commit `outputs/`, `SUDIMA/`,
  `RIZE/`; explicit-path staging; no `git stash`; no force-push. Demo/test names
  prefixed DEMO, never "RIZE".
- Worktree branch from `origin/19.1`; own database `fs_<phase>_t`, own port; drop it
  after. Long jobs in ONE command with a bounded poll that checks the process is alive
  — never end a turn on "waiting". Do NOT deploy; do NOT touch the live server.
- Tests: numbered cases + full suites of touched modules; failure set = baseline
  recorded on origin/19.1 first. Browser walk on the local copy (desktop + phone),
  console clean.
- Commit per feature, trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`;
  push the branch. Usage-limit (429): commit WIP, PAUSED at the top of the report, stop.
- Report `docs/handovers/formstudio/FS<N>_REPORT.md` on the branch: verified facts
  (file:line), what was built, tests vs baseline, version raises, merge-time tasks,
  deploy notes, new gotchas, owner questions as plain real-world questions. Final
  message under 250 words, plain simple English, screen words only.

## Gotchas
(add rows FS-n as hit)

## Phases
| Phase | What | State |
|---|---|---|
| FS-1 | Engine `pb_form_studio` | BUILT on `fs-1` (FS1_REPORT.md there; its gotchas are part of this ledger) |
| FS-F | Host-seam facts at origin/19.1 | DONE → FS_HOST_FACTS.md |
| TIDY-E | Employee Full details clean-up | LIVE ×5 2026-11-20 (TIDY_E_DEPLOY_REPORT.md on 19.1; its §7 notes are part of this ledger) |
| TIDY-E2 | Fill button company-country rule + vi label in source | building on `tidy-e2` |
| FS-2..5 | Hosts: employee, contract, lists, reach | BUILT on `fs-2`..`fs-5` (reports on each branch); Explorer not done (needs a change inside pb_explorer) |
| FS-6 | Old pages restyle | launched from `origin/tidy-e` |

## Owner rulings 2026-11-20 (after FS go-live)
- **R18** Custom fields show for ALL companies on BOTH employee and contract screens (contract side was per-company).
- **R19** Open more standard employee boxes to the My Payobook ticks (beyond the 5); locked list unchanged; nothing ticked by default; My details flow not bypassed.
- **R20** Rize's 3 people with no Country of Work: do not press Fill; private list for Rize HR in `outputs/rize-country-of-work-2026-11-20/`.
- **R21** "Payroll-ready" keeps the TIDY-E2 meaning (running contract AND approved bank). Sudima 0 % until contracts run — accepted.
- Follow-up build: branch `fs-followup-1` (Learn lesson, hide Contract Type/Pay Category, vi/id tab names, R18, R19).
- **R22** "Form builder" button on the two FULL pages (employee Full details, full contract form), administrators only — added to `fs-followup-1`.
- **R23** Standard boxes: administrator can HIDE and RENAME per Country of Work; no moving; pay/statutory boxes locked — phase FS-7 (`FS7_HANDOVER.md`, branch `fs-7`), deploys after the follow-up.
- **R24** Filter on the Form builder field list (search as you type + chips Own / Standard / Hidden / On My Payobook + Country of Work) — added to FS-7.
- **R25** Spouse name / spouse birthday NOT tickable for My Payobook (My details › Family is the one way) — in FS-7.
- **R26** Blood type / religion tickable but always "HR approves" (no "Saves at once") — in FS-7.
- Follow-up 1 LIVE ×5 2026-11-20 01:33 UTC; its gotchas are at the end of `FS_FOLLOWUP1_REPORT.md` (part of this ledger).
- FS-7 LIVE ×5 2026-11-20 06:05 UTC (went live before an owner hold reached the builder — holds must ALSO be written to /opt/deploy-notes.md and the deploy loop must re-read the notes before stopping the service). Gotchas: end of `FS7_REPORT.md`.
- **R27** My Payobook shows the administrator's label for a renamed standard field — FS-10.
- **R28** Contract: only five standard fields hideable, rest locked — accepted by the owner.
- FS-10 (build only): R27, phone-width builder fixes, lesson wording, locked-list gap ("Place of Birth" read by a formula but hideable). FS-8/FS-9: `FS8_FS9_HANDOVER.md`. No go-live without the owner's word.
- Batch 2 LIVE ×5 2026-11-20 09:23 UTC (FS-8, FS-9, FS-10). Gotchas: end of each phase report + `FS_BATCH2_DEPLOY_REPORT.md`.
- **R29** Locked ("Drawn by the screen") sections list their fields; hide/rename/My Payobook reachable there — FS-11.
- **R30** My Payobook page builder ("Edit this page" on My Profile; guided builder, not a free-form web editor; sections, fields from a list, move/remove, headings, banner image) — FS-12. Handover `FS11_FS12_HANDOVER.md`, branch `fs-11-12`.
- Deploy lesson (2026-11-20, My Leave broken 8 min after the WF2 go-live): rehearse on copies with the LIVE module set; open every changed page before and right after go-live.
- **R31** (2026-11-21) Built-in country rule and removed list become defaults an administrator changes on screen — FS-15, LIVE ×5 2026-11-21 07:32 UTC.
- **R32** (2026-11-22, owner) Fields that must stay off the screens are not listed in the Form builder at all; the 15 dead Vietnam employee fields are deleted; Add employee's bank details go through the bank change path (one second person). FS-16 LIVE ×5 2026-11-22 00:16 UTC (479 s down); report `FS16_REPORT.md` on 19.1 (gotchas FS16-1..5: approval engine counts a record's creator as a maker — create follow-on requests as the real proposer; `create_employee` must return `applied`; deleting fields a view draws changes its markup by those nodes and `on_change` only; evidence folder needs `sudo test -f`; Codex leaves its lock file behind). Old Bank / Account Number boxes: delete in a later phase — list and order in FS16_REPORT §4.
