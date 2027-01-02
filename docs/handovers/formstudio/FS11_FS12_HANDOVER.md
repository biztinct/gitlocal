# FS-11 (see the fields inside "Drawn by the screen" sections) + FS-12 (My Payobook page builder)

Owner request 2026-11-20 (evening), with two screenshots: (1) in the Form builder (Employee) the
sections Profile, Personal, Job, Pay & tax, Documents, Timeline carry a lock chip "Drawn by the
screen" and only a sentence — he cannot see which fields are in which section; (2) the employee
"My Profile" page on My Payobook (/my): he wants to add fields from a list, move them around and
remove them, "something like a web page editor … or you decide", and "maybe a background or
images". Bottom line in his words: add or remove any field on the My page from a list of fields,
move them around, remove them. He delegated the design ("you recommend what is the best way").

Architect decision (R29, R30 — record in the ledger):
- **R29** Locked sections show their fields. No free placement inside them (the screen draws
  them), but every field is listed in its section, and the allowed per-field actions (hide /
  rename per Country of Work from FS-7, My Payobook ticks) are reachable right there.
- **R30** My Payobook gets its own page builder, opened ON the page ("Edit this page" for tenant
  administrators), using the same Form builder overlay and vocabulary — NOT the free-form
  website editor. Reason: these pages are data pages with access, approval and locked-field
  rules; a guided builder (sections, fields, order, width, headings, banner image) cannot break
  them, a free-form editor can. Inspiration from the stock portal/web editor is fine for
  interaction (edit in place, drag, snippets), nothing of it is exposed to users, and its name
  never appears (white-label).

Read first (binding; main checkout `docs/handovers/formstudio/`, untracked — read there):
`FORMSTUDIO_LEDGER.md` (R1–R28; R14 portal ticks, R19/R25/R26 standard boxes on My Payobook,
R27 labels on My Payobook, locked list), `FS_HOST_FACTS.md`, `FS_HOSTS_HANDOVER.md` + addenda
(ADDENDUM 2 = R14 design), `FS7_HANDOVER.md`, `FS_DEPLOY_HANDOVER.md`,
`FS_BATCH2_DEPLOY_HANDOVER.md` (deploy method + non-negotiables). On `origin/19.1`:
`FS1..FS7_REPORT.md`, `FS_FOLLOWUP1_REPORT.md`, `FS10_REPORT.md`, `FS_BATCH2_DEPLOY_REPORT.md`,
`docs/handovers/workflow2/WF2_P6_DEPLOY_REPORT.md` (the My Leave incident lesson). MEHOME /
TIERS closeouts on `origin/19.1` for how /my pages are built (`pb_me_portal` and friends).

## FS-11 — fields visible inside locked sections (builder, Employee and Contract)
1. Each "Drawn by the screen" section expands (open by default on desktop, collapsed on phone)
   to list the fields that screen section really shows, in on-screen order, with label, kind
   icon, and small state chips: Hidden / Hidden for <countries> / Renamed / On My Payobook /
   Locked (with the reason, incl. FS-10's "Used by pay formula: <scheme>").
2. Clicking a listed field opens the same right-hand settings the "Standard fields" tab uses
   (hide, rename, Country of Work, My Payobook ticks where allowed). No drag, no remove; the
   chip text changes from "Drawn by the screen" to "Fixed layout — fields can be hidden or
   renamed" (vi/id). Legend line updated.
3. The list must be TRUE: derive it from what the side panel actually renders for that host
   (one declared map per host section → fields, kept beside the panel code through the
   bridge, with a test that fails if the panel shows a field the map lacks or vice versa).
   Country-of-Work-specific fields show with their country chip.
4. Same for the full pages (Full details / full contract form): the builder opened from those
   pages shows their tabs as fixed sections with their fields (derive from the view arch).
5. Search box in the canvas header ("Find a field on this screen") that highlights and scrolls
   to a field in any section, fixed or open.
Non-goals: moving standard fields between fixed sections (owner declined moving, R23).

## FS-12 — My Payobook page builder
**Scope, first release:** the "My Profile" page (the screenshot) and the "Company details" card
— i.e. the employee's own-details surface. Other /my pages (leave, payslips, requests, home
tiles) are NOT editable in this release; list them in the report as candidates.

**What the administrator can do** (tenant administrators only; button "Edit this page" on
/my/profile visible only to them; also reachable from Settings › System › Form builder →
"My Payobook page"):
1. See the page as sections (cards). Add a section, rename it (per language), reorder
   sections, choose one or two columns per section, remove an empty custom section.
2. From a left list "Fields" with the FS-7 search/filters, drag any ELIGIBLE field into a
   section, reorder within/between sections, set width (half / full), remove it from the page
   (removing = no longer shown on My Payobook; never deletes data). Eligible = own fields +
   the openable standard fields (R19 list incl. FS-follow-up additions, minus R25), plus the
   fields the page shows today (work email, work phone, private phone, private email, address,
   emergency contact, emergency phone …).
3. Per field (right-hand column, same as today): label override (R27), "Employee can change
   it", and "HR approves" / "Saves at once" within the existing rules (R14; R26 sensitive
   fields always "HR approves"; locked list — pay, bank, tax, Country of Work, company, manager,
   job, access — never changeable by the employee and offered look-only or not at all exactly
   as today). Placing a field on the page IS ticking "Show on My Payobook": one truth — the
   tick in the employee builder and presence on this page are the same stored fact; changing
   one shows in the other.
4. The "Request a change" form follows automatically: it lists exactly the changeable fields
   on the page, in page order; fields with "Saves at once" save directly as today's R14 path.
5. Page header: heading text and sub-line (per language), an optional banner image (upload,
   max 2 MB, jpg/png/webp, stored as an attachment; cropped to the header; alt text), and a
   choice of header tint from the locked palette. No free HTML, no scripts, no external URLs.
   Fixed blocks that stay and cannot be removed: the person card (photo, name, department),
   "My requests", and the "Family, ID papers, photo and bank account" door — they can be
   reordered only where the layout allows; say which.
6. Draft → preview (as a chosen employee, look-only) → Publish, history and undo — the engine's
   existing draft/publish/history. "Reset to the standard page" restores today's page exactly.
7. Country of Work: a field limited to countries shows only for those employees (R10); a
   section with no visible field for an employee is not drawn.

**Architecture (seams; verify at `origin/19.1`, clone precedents):**
- A new host in the engine's `_pbfs_hosts()`: "My Payobook page" (purpose `portal_page`) for
  the employee model, with its own `pb.form.layout` (sections, order, columns, widths, header
  settings). Reuse layout/draft/publish/history; add only what the layout JSON lacks.
- Rendering: `pb_me_portal`'s My Profile template gains ONE render seam: if a published
  `portal_page` layout exists for the company → render from it through an engine helper
  (`portal_page_render(employee)` returning sections → fields with value, label, changeable,
  mode); if none → today's template byte-identical. This is the only permitted edit inside
  `pb_me_portal` (owner asked for this page to be editable; keep its pinned tests passing; list
  exact lines). All values go through the existing `portal_values` / `portal_check` /
  `portal_apply` so no new read or write path exists; the page can never show a field the
  engine would refuse.
- The builder on /my: load the overlay assets on the portal page for tenant administrators only
  (lazy bundle; employees download nothing new). If the overlay cannot run in the portal
  (frontend bundle limits), open the builder in the app on the "My Payobook page" host with a
  live preview frame of /my/profile — decide after a spike, say which and why.
- New module `pb_form_studio_portal` (bridge, depends on engine + `pb_me_portal`); no edits to
  standard addons, `pb_lifecycle/`, `pb_pack_*`.

**Safety rails**
- Silent install ×5: no layout exists → My Profile byte-identical for 3 employees per site
  (rehearsal copies); no approval, mail or job.
- Access matrix: employee (own page only, another employee's values unreachable by URL or
  call), HR manager non-administrator (no "Edit this page", calls refused), tenant
  administrator (edit), portal user without employee link (stock page as today).
- A field placed on the page but later locked (FS-10 rule or hard list) stays visible
  look-only at most; "Employee can change it" is switched off with an audit line.
- Uploads: type and size checked server-side; image served only to signed-in users of that
  company; no SVG.
- Multi-company: the layout is per company with a site default (R18 says fields are for all
  companies; the PAGE may differ per company — default "same page for all companies", a
  per-company override is offered only on sites with more than one company).
- White-label: the word "Odoo" never in anything an end user can see (UI, files, file names,
  .po msgstr); "Payobook" never in generic `biz_*` modules; on tenant sites the page keeps the
  tenant's own name ("My Rize") as today. Design mandate (verbatim): "extreme WOW, best in
  class"; Lucide icons, no emoji, no gradients, locked palette. R13: everything doable on screen.

## Numbered tests (report each)
FS-11: 1 every fixed section lists its real fields (map = screen test) for employee side
panel, contract panel, Full details, full contract form; 2 chips correct (hidden, renamed,
country, My Payobook, locked + reason); 3 click → settings → hide → Publish → field gone on the
screen; 4 "Find a field" search; 5 phone width.
FS-12: 6 no layout → page byte-identical; 7 add a section, drag 3 fields (own, standard,
country-limited), reorder, half/full width, Publish → page shows them in order for an entitled
employee and hides the country-limited one for another country; 8 presence on page ⇄ "Show on
My Payobook" tick stay in step both ways; 9 "Request a change" lists exactly the changeable
fields; approve-mode lands in the approver's inbox, value unchanged until approved; instant
saves with audit; sensitive field refuses instant; 10 locked field cannot be made changeable
(screen + direct call); 11 access matrix; 12 banner upload (ok / too big / wrong type), tint,
headings vi/id; 13 preview as an employee is look-only; 14 history, undo, "Reset to the
standard page"; 15 two workers see a Publish without restart; 16 three payslips identical;
upgrade of `pb_me_portal` with a layout in place keeps the page; 17 vi/id PO gate, forbidden
word grep, console clean on /my (employee downloads no builder code), 390 px walk of the page
and of the builder.

## Deploy (owner standing approval: go live when ready, no approval question)
Branch `fs-11-12` from a fresh `origin/19.1`. Two go-lives are fine if FS-11 is ready much
earlier; otherwise one. Method and every non-negotiable exactly as
`FS_BATCH2_DEPLOY_HANDOVER.md` (databases payobook, payobook_template, p0clone, rize, sudima
ONLY; backups; never over another START; never roll back; re-read the deploy notes for a HOLD
line addressed to you immediately before stopping the service; 15 quiet minutes on rize AND
payobook; never leave the service stopped; hashes + versions ×5; jobs = snapshot). LESSON of
2026-11-20 (binding): rehearse on copies that have the LIVE installed module set and open
every changed page there first; right after the restart open /my, /my/profile, My Leave, the
employee side panel, Full details and the Form builder on all five sites and confirm no error.
On payobook.com: build a demo My Profile layout (one DEMO section with "DEMO Shirt size" and
two standard fields, a banner) and KEEP it as the showcase; nothing on customer sites.
Scope local tests with `--test-tags`. Usage-limit error mid-deploy: finish the database you are
on, START the service, DONE/FAILED in the notes, PAUSED at the top of the report.

## Report — `docs/handovers/formstudio/FS11_FS12_REPORT.md` (commit + push 19.1)
Results per test; exact `pb_me_portal` lines changed; which fixed blocks can move; the spike
decision (builder on the page vs in the app with preview); candidates for the next pages;
gotchas; owner questions as real-world questions. Final message under 250 words, plain simple
English, screen words only. Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
