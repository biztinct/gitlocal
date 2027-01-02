# FS-15 — Standard fields: change the country rule on screen, bring back removed fields, country picker

Owner 2026-11-21 (four screenshots of the Form builder, Employee, on rize): (a) "why is it
locked" (Job title, chip "Locked"); (b) wants the list of fields taken off the screens;
(c) fields show "Only Vietnam" but "I cannot find any place to change the country for a
field … how to edit such fields"; (d) "Hidden in some countries" shows a box asking to type —
"not a drop-down … is it not using Country of Work?" (the People filter lists Vietnam 70,
Indonesia 126, India 29, Singapore 2, Not recorded 3).

## Facts (verify at `origin/19.1`; do not re-derive)
- Built-in country rule and removals: ONE code table `pb_employee_form_tidy/models/
  form_rules.py` `FORM_RULES` (field → `REMOVE` | ISO code): 35 removed, 42 one-country
  (VN 29, ID 5, IN 5, SG 3). Applied in `_get_view`; read by the builder through
  `pb_form_studio_people` `_pbfs_people_tidy_rules()`. Not editable on screen (R13 gap).
- Administrator rule (FS-7): `std_hidden`, `std_hidden_country_ids`, `std_label` on the meta
  row; combined "hidden if either says hidden"; admin cannot force-show (rule 6).
- Locks: `_pbfs_standard_locked` (`pb_form_studio_people/models/standard_fields.py:121`,
  contracts twin) + FS-10 "really used" (`pb_form_studio/models/form_standard.py:104-170`).
  Locked = cannot be hidden; label editable unless `label_lock`.
- Country picker: `pb_form_studio/static/src/js/studio_overlay.js:372 stdCountryMatches`,
  `field_library.js:250/318`, templates `studio_overlay.xml:279/321`, `field_library.xml:
  142/196` — matches appear only after typing, from `data.countries`.
Read: `FORMSTUDIO_LEDGER.md` (R10, R12, R23, FS-10 ruling), `FS7_HANDOVER.md`,
`FS7_REPORT.md`, `FS10_REPORT.md`, `TIDY_E_REPORT.md` (on `origin/19.1`), `FS14_HANDOVER.md`
Deploy section (handovers in the main checkout
`/Users/adity/Documents/GitHub/gitlocal/docs/handovers/formstudio/`, untracked — read there).

## Architect ruling R31 (record in the ledger)
The product's country rule and its removed list become DEFAULTS an administrator can change
on screen. Widening where a field shows is always allowed (screen only). Narrowing/hiding
keeps today's lock rule.

## Scope
1. **Countries a field shows for — editable.** In the right-hand column of a standard field
   (overlay and Field library) the "On screen" block becomes one clear control:
   Shown for: `All countries` | `Only these Countries of Work: [chips]` | `Hidden for everyone`.
   - A field with a built-in country opens as "Only these: Vietnam" with a small note
     "Built-in setting" and "Reset to built-in". The administrator may add countries or
     choose All countries (stored as an override on the meta row; `_get_view` rule and the
     panels read the override first). Removing the last country = Hidden for everyone.
   - Locked fields: may be widened; may NOT be narrowed below the built-in set or hidden
     (control disabled with the reason, server refuses).
   - The existing "Hidden in some countries" data (FS-7) migrates into the same model with no
     visible change (show-set = all minus hidden) — silent upgrade, 0 rows changed in effect.
   - Chips in the fixed-section lists follow ("Only Vietnam", "Vietnam + Indonesia", …).
2. **Removed fields can come back.** Standard fields tab gains a group "Taken off the
   screens" (the 35 `REMOVE` rows present on that database, with their on-screen names and
   original tab) and each has "Show again" → same control as 1 (default it to the countries
   that make sense: `vn_*`/Vietnamese ones propose Vietnam). Shown again = drawn in its
   original place on Full details (and the side panel where it had a place; else Full details
   only — say which). Fields that would be WRONG to show (duplicates of a live source, e.g.
   `account_number`, `bank_name` whose truth moved to the approved account; computed
   summaries) are listed greyed with the reason and no button — decide per field from
   `TIDY_E_REPORT.md` §2–3 and say so in the report.
3. **Country picker = real drop-down, driven by Country of Work.** On focus it opens a list:
   first the Countries of Work in use on this site with the number of people (same figures
   as the People filter), then "Other countries" searchable by typing (accent-insensitive).
   Keyboard: arrows/Enter/Escape. Same component in all four places (own fields + standard
   fields, overlay + library) and in the My Payobook page builder if it has one.
4. **Wording.** Chip "Locked" → "Always shown" (vi/id) with the reason on hover/tap; the
   panel note stays "Cannot be hidden. <reason>" and adds "You can still rename it." when
   the label is not locked. Contract builder too.
5. R13: nothing here needs the backend. vi/id strings (PO gate; stored-value check). Lucide
   icons, no emoji, no gradients, locked palette. Design mandate (verbatim): "extreme WOW,
   best in class". Update the Learn lesson "Add your own fields" / FS-7 lesson if a
   screenshot or step names the old control.

Non-goals: no change to which fields are LOCKED; no moving fields between sections; no
change to Mapping, Updates sheets, formulas, reports; never edit `pb_lifecycle/`, `pb_pack_*`,
standard addons; `pb_me_portal` untouched.

## Tests (number in the report)
1 silent upgrade on copies ×5: Full details + side panel markup identical for 3 employees per
Country of Work per site; FS-7 rules in place keep their effect; 2 widen a Vietnam-only
field to Indonesia → Publish → shown for an Indonesia employee, two workers no restart;
Reset to built-in; 3 locked field: widen OK, narrow/hide refused (screen + direct call);
4 "Show again" a removed field for Vietnam → appears in its place; greyed ones refuse by
direct call; undo via history; 5 picker: opens on focus with in-use countries + counts =
People filter counts, typing finds others, keyboard; 6 upgrade of `hr`,
`pb_employee_form_tidy`, `pb_form_studio*` with overrides in place keeps them; 7 three
payslips identical; 8 non-administrator refused; 9 vi/id PO gate, forbidden-word grep, console
clean, 390 px.

## Deploy (owner standing approval: go live when ready, no approval question)
Branch `fs-15` from a fresh `origin/19.1`, in a worktree. Method and every non-negotiable as
`FS14_HANDOVER.md` "Deploy" + `FS_BATCH2_DEPLOY_HANDOVER.md`: databases `payobook`,
`payobook_template`, `p0clone`, `rize`, `sudima` ONLY (never `abm`); one addons dir; clean
staging; per-module scoped `rsync -a --delete` (never the addons root); `git archive` from the
pushed commit; no vendored standard addons; never roll a module back; never over another
deployer's open START; backups ×5; START then ALWAYS a closing DONE/FAILED/HELD line in
`/opt/deploy-notes.md`; re-read the notes for a HOLD line right before stopping the service;
15 minutes with no signed-in activity on rize AND payobook AND sudima; never leave the
service stopped; hashes + `latest_version` ×5; asset purge + `web.assets.version`; jobs =
snapshot (payobook job 156 and template jobs stay OFF); rehearse on copies with the LIVE
module set (jobs + mail off first; `datistemplate=false` before `dropdb --force`); open the
Form builder (employee + contract), Full details, the side panel, /my/profile before and
right after ×5; bracketed `pkill -f` patterns. White-label: the word "Odoo" never in anything
an end user can see (UI, emails, files, file names, .po msgstr); "Payobook" never in generic
`biz_*` modules. No credentials; counts only, never employee data; never open or commit
`RIZE/`, `SUDIMA/`, `outputs/`; explicit-path staging, no stash, no force-push; `--test-tags`;
bounded polls in one command; never end a turn on "waiting". Usage-limit error: finish the
database you are on, START the service, close the notes, PAUSED at the top of the report.
Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Report — `docs/handovers/formstudio/FS15_REPORT.md` (commit + push 19.1)
Per test; which removed fields can come back and which are greyed (plain-words table);
ledger line R31. Final message under 200 words, plain simple English, screen words only.
