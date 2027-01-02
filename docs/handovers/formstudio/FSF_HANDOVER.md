# FS-F — host-seam facts for the Form builder (READ-ONLY; no code changes)

Purpose: the design (`docs/design/formstudio/FORM_STUDIO_DESIGN.md`, MAIN checkout,
§1.3, §1.4, §2.4, §2.5) was verified on 2026-11-01. Much has shipped since. Re-verify
the HOST seams at `origin/19.1` (`git fetch origin` first) so the host phases can be
written without re-discovery. Read `FORMSTUDIO_LEDGER.md` (same folder) first.

Deliver ONE file: `docs/handovers/formstudio/FS_HOST_FACTS.md`, written into the MAIN
checkout at /Users/adity/Documents/GitHub/gitlocal/docs/handovers/formstudio/ (it is
untracked there; do not commit anything; change no other file). Facts as file:line at
origin/19.1, terse, tables where possible:

A. Employee screens — full page / "Full details", side panel (drawer) and its tabs
   (`pb_people`, `pb_employee_vault`): where each gets its field payload; every
   extension point usable from ANOTHER module without editing those two (Python
   methods to `_inherit`, JS registries, components that can be `patch`ed, templates
   that can be `t-inherit`ed); how recent WDGAP work added sections from outside
   (precedents: `pb_me_tax` India/Singapore sections in Full details, the bank
   "another person's name" notice, `pb_me_details`) — these are the patterns to clone.
   ALSO: read-only over ssh alias `Payobook19v2`, compare the manifest version and a
   tree hash of `pb_people`, `pb_employee_vault`, `pb_scheme_map` (and any other
   module newer on the server than origin/19.1) in `/odoo/odoo-server/addons` against
   origin/19.1; if the server's copy is newer, read the SERVER copy's seams too
   (cat over ssh, read-only) and say where they differ. No writes on the server.
B. Contract screens — Contract side panel (`pb_contracts` `_TERMS`, `_cd_terms`,
   `_cd_writable_map`, `_cd_judge`, `_M2O_WHITELIST`, `save_contract_360`, `CdEditor`)
   and contract full page: current file:line, and what changed since the design
   (contract drawer tabs, scope tabs, renewals, FILLIN review).
C. Lists — People list, Contracts board, Pay runs board, Records Desk: card grid or
   table today? any column model? `pb_filter_kit` saved views (`pb.filter.view`)
   fields; the Updates sheets (`pb_updates*`) column handling — could they show custom
   fields?
D. Reach — for each consumer in design §1.4 (Mapping, mapping-based import, formula
   input sources, Records master fields, Explorer, Access catalogue, exports incl. the
   Updates sheets, /my "My details"): dynamic today or curated, the seam, and the
   smallest change to make a custom field appear.
E. The pay-run "being worked out" signal (what state/lock means a run is computing).
F. Risks you see for adding real columns to `hr.employee` / the contract model on
   this build (e.g. is the contract model `hr.contract` or `hr.version` here? views
   that `SELECT *`, copy-on-renew of contracts — would a custom contract field be
   copied to the renewed contract? the DB-copy/tenant-template flow — do custom
   fields survive?).
Final message: under 150 words, plain English: where the file is, and the 3–5 facts
that most change the design.
