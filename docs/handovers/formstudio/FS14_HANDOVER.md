# FS-14 — My Profile: "Employee can change it" switch for the page's own private fields

Owner 2026-11-21: "finish off" the item offered after FS-12: a look-only switch for private
phone, private email, address and emergency contact (name + phone) on My Profile.

## Background (verify at `origin/19.1`; read `FS11_FS12_HANDOVER.md`, `FS11_FS12_REPORT.md`,
FS-13 commits, `FORMSTUDIO_LEDGER.md` R14/R19/R25–R27/R30 — handovers are in the main checkout
`/Users/adity/Documents/GitHub/gitlocal/docs/handovers/formstudio/`, untracked, read there)
The My Payobook page builder (`pb_form_studio_portal`, host purpose `portal_page`) lets an
administrator place fields on My Profile. The fields the stock page always showed — work email,
work phone, private phone, private email, address lines, emergency contact, emergency phone —
are placed as "page fields" whose changeability is fixed by the stock page (the employee edits
them through `pb_me_portal`'s own form). The builder shows no "Employee can change it" switch
for them. Find exactly how they are represented and written (FS-12 report says).

## Scope
1. In the page builder's right-hand column, each of: private phone, private email, private
   address (as one switch for the address block if the page treats it as one), emergency
   contact name, emergency contact phone gets the same control own fields have:
   "Employee can change it" on/off; when on, "Saves at once" (today's behaviour, the default)
   or "HR approves" (through the existing R14 approval path — only if that path can carry
   these fields without a new write path; if not, ship on/off only and say so).
2. Off = look-only: the value is shown, no input on My Profile or on "Request a change", and
   the server refuses a write by direct call/URL from the employee (test it). HR editing on the
   employee record is unchanged.
3. Default = exactly today (changeable, saves at once): silent upgrade, no layout rewritten;
   pages without a published layout stay byte-identical. Draft → Preview → Publish → history
   as the rest of the builder; per-company layout respected.
4. Work email / work phone: look-only for the employee today? Keep whatever today is; do not
   widen. Say in the report.
5. vi/id strings; Lucide icons, no emoji, no gradients, locked palette; design mandate
   (verbatim): "extreme WOW, best in class". R13: the switch is the on-screen way; no backend-only path.
6. `pb_me_portal`: touch only the FS-12 render seam / the write controller guard strictly
   needed to refuse a look-only field; list exact lines; keep its pinned tests passing. Never
   edit `pb_lifecycle/`, `pb_pack_*`, standard addons.

## Tests (number in the report)
1 switch visible for the five fields, absent/locked for locked fields; 2 off → Publish →
employee sees value without input, "Request a change" omits it, direct POST refused, value
unchanged; 3 on again → works as before; 4 "HR approves" (if shipped) lands in the approver's
inbox, value unchanged until approved; 5 silent upgrade on copies ×5: My Profile markup
byte-identical for 3 employees per site, showcase page on payobook unchanged; 6 Preview shows
the draft state; 7 access matrix (HR manager non-admin cannot switch; other employee
unreachable); 8 three payslips identical; 9 vi/id PO gate, forbidden-word grep, console clean
on /my (employee downloads no builder code), 390 px.

## Deploy (owner standing approval: go live when ready, no approval question)
Branch `fs-14` from a fresh `origin/19.1`, in a worktree. ANOTHER OF OUR BUILDERS
("INBOX-BULK-BANK", modules `biz_approval_workflow`, `pb_approval_config`) is deploying today:
fetch and rebase on the then-current `origin/19.1` before deploying, never go live over an open
START, and if its DONE appears while you rehearse, re-check versions (never roll a module
back). Method and every non-negotiable exactly as `FS_BATCH2_DEPLOY_HANDOVER.md` and the
"Deploy" section of `FS11_FS12_HANDOVER.md`: databases `payobook`, `payobook_template`,
`p0clone`, `rize`, `sudima` ONLY (never `abm`); one addons dir; clean staging; per-module
scoped `rsync -a --delete` (never the addons root); `git archive` from the pushed commit; no
vendored standard addons; backups ×5; START then ALWAYS a closing DONE/FAILED/HELD line in
`/opt/deploy-notes.md`; re-read the notes for a HOLD line right before stopping the service;
15 minutes with no signed-in activity on rize AND payobook AND sudima (the owner is working on
sudima today); never leave the service stopped; hashes + `latest_version` ×5; asset purge +
`web.assets.version`; jobs = snapshot (payobook job 156 and template jobs stay OFF); rehearse
on copies with the LIVE module set (jobs + mail off first; `datistemplate=false` before
`dropdb --force`); open /my, /my/profile, My Leave, the page builder before and right after
×5; bracketed `pkill -f` patterns. White-label: the word "Odoo" never in anything an end user
can see (UI, emails, files, file names, .po msgstr); "Payobook" never in generic `biz_*`
modules. No credentials; counts only, never employee data; never open or commit `RIZE/`,
`SUDIMA/`, `outputs/`; explicit-path staging, no stash, no force-push; `--test-tags`; bounded
polls in one command; never end a turn on "waiting". Usage-limit error: finish the database you
are on, START the service, close the notes, PAUSED at the top of the report. Trailer
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Report — `docs/handovers/formstudio/FS14_REPORT.md` (commit + push 19.1)
Final message under 200 words, plain simple English, screen words only.
