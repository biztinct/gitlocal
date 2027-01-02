# MOBILEAPP P1: the phone shell

Read first, fully: `MOBILEAPP_PROGRAM.md`, `MOBILEAPP_LEDGER.md` (rules R1-R12 bind you), `MOBILEAPP_FACTS.md`
(verified, do not work these out again), and open `docs/design/mobile-app-poc.html` in a browser or read it: it is the
approved look. You work in this folder only: `/Users/adity/Documents/GitHub/gitlocal-worktrees/mobileapp` (branch `mobileapp`).
Do not commit, push, deploy or start other agents.

## Goal
At phone width (below 768px) every employee page under `/my` gets an app-like shell: a fixed bar of five icons at the
bottom, a compact top bar with a back arrow on inner pages, a new More page with search, and a Home that starts with
a large clock in / clock out card. At 768px and wider nothing changes at all.

## Out of scope for P1 (later stages; do not start them)
Manifest, service worker, install guide, splash, QR card, session length, bell and alerts, push, offline handling,
hiding pay amounts, breaks, any geofence wording, `/my/team/attendance` (standalone page), lessons.

## Design

### A. Where the shell lives
Render it from the layout, in `pb_me_portal_website` (F1): add a template `pbme_appbar` called from `pbme_chrome`
when `pbme_bare` is true, placed so it is the last thing inside the page wrapper. The data for it comes from ONE new
method on `pb.me.home` in `pb_me_portal`, `shell_data()`, which returns a plain dict and never raises (R10):
- `tabs`: list of five dicts `{key, label, url, icon, active, count}`
  1. `home`, "Home", `/my`, icon `home`
  2. `pay`, "Payslips", `/my/payslips`
  3. `leave`, "Leave", `/my/holidays`
  4. managers: `approvals`, "Approvals", `/my/team/approvals`, `count` = `pb.me.team.my_turn_count()`;
     everyone else: `requests`, "Requests", `/my/requests`. Manager = `pb.me.team.is_manager(emp)`; reach pb_me_team
     with `self.optional('pb.me.team', ...)` (F5, T3). If pb_me_team is absent, use Requests.
  5. `more`, "More", `/my/more`
- A tab whose target the person cannot open (module not installed, e.g. no payslips route or no pb_timeoff) is left
  out; the bar then shows fewer icons. Decide "can open" from installed models/routes, not by fetching pages.
- `active`: by request path with any language prefix removed. `/my` and `/my/home` -> home; `/my/payslips*`, `/my/pay*`
  -> pay; `/my/holidays*`, `/my/leave*`, `/my/work/leave*` -> leave; `/my/team/approvals*` -> approvals;
  `/my/requests*` -> requests; `/my/more` -> more; anything else -> no active tab.
- `back`: `False` on the five tab roots, else the URL to go back to (`/my/more` for pages reached from More is fine as
  a rule: use `/my` for pages that have a tile on the Home at phone width, `/my/more` for the rest; simplest correct
  rule: `/my/more` for every non-root page).
- `title`: not needed; inner pages keep their own `.pbme-hero` header.
- If there is no employee for the user (admin home), return tabs Home and More only.
Markup: `<nav class="o_pbme_appbar" aria-label="Main">` with `<a>` items, `aria-current="page"` on the active one,
icons via `pb_me_portal.ess_icon`, count as a small red badge with an accessible label ("3 waiting").
Add `viewport-fit=cover` for `/my` pages only (override the viewport meta in the layout when `pbme_bare`), and pad
the bar with `env(safe-area-inset-bottom)`.

### B. CSS (new file `pb_me_portal_website/static/src/scss/pbme_appbar.scss`, added to `web.assets_frontend`)
- Bar: hidden by default; shown under `@media (max-width: 767.98px)`: `position: fixed; left: 0; right: 0; bottom: 0`,
  white, top border `#E2E8F0`, z-index 1030 (above the top bar 1020, below toasts 1060 and Bootstrap modals).
  Item: column, icon 22px over a 10.5px/600 label, min height 50px, muted colour `#5B6678` (4.5:1 on white);
  active item colour `#4A3D96` with a `#EEEBFA` pill behind the icon. Copy the look from `.nav` in the mock-up.
- At phone width the page gets bottom padding equal to the bar height plus the safe area, so nothing is covered.
- Lift the things in F6 above the bar at phone width (toasts, project-time bottom sheets and sticky footers): do it
  from this one SCSS file with scoped overrides where possible; if a selector cannot be reached cleanly, make the
  smallest edit in that module's own SCSS and bump its version (R8). Hide the bar while the wall panel
  (`wall.scss:395`) or a Bootstrap modal is open if they would overlap.
- Top bar at phone width: min-height 52px; when `back` is set show a 44px back arrow (icon `chevron-left`,
  accessible name "Back") before the logo, linking to `back`; with JS it calls `history.back()` when the previous page
  is a same-origin `/my` page, else follows the link. Hide the stock breadcrumb bar on `/my` pages at phone width.
- `prefers-reduced-motion` respected; no animation is required in P1.

### C. More page (`/my/more`, in `pb_me_portal`)
- Route `GET /my/more`, `auth='user'`, `website=True`, rendered through `portal.portal_layout` with `no_breadcrumbs`.
- It lists every page the person can open that is NOT one of the bar's tabs, in the Home's groups with the same
  names, order, icons and titles as the Home tiles, each as a full-width row (min height 54px, icon bubble, title,
  chevron). It must be the SAME set the Home shows: build it from the same source as the Home tiles (the stock
  `portal.portal_docs_entry` calls + `portal_docs_entry_pbme` + `tile_meta`), not from a second hard-coded list that
  can drift. Read `portal.portal_my_home` in `~/odoo19/odoo/addons/portal/views/portal_templates.xml` and
  `pb_me_portal/static/src/interactions/me_home.js`, then choose the cleanest way (for example: render the same docs
  region on `/my/more` and let a small Interaction regroup it as rows). Mind T2.
- A last group "This app": "Sign-in and security" (`/my/security`), "My account" (`/my/account`), "Sign out"
  (`/web/session/logout?redirect=/`). (The alert and home-screen rows arrive in P2 and P3.)
- A search box on top (`type="search"`, 16px font so iOS does not zoom, placeholder "Search, for example: tax",
  accessible name "Search all pages"): filters rows as you type, hides empty groups, shows
  "Nothing found. Try another word." when nothing matches. Interaction class, style of `my_requests.js`.
- At 768px and wider `/my/more` still works (same list, centred, max width 720px); there is no link to it on desktop.

### D. Home at phone width (`pb_me_portal` + `pb_ess_workforce`)
Order below 768px: greeting line, clock card, Needs you, Pay card and Leave card side by side, This-week card,
remaining cards. The tile sections (Me, Time, Growth, People, More) are hidden at phone width because the More page
holds them; add one row "All pages" linking to `/my/more` in their place.
Clock card (only when `pbme_home.week.clock` is set and enabled, exactly the condition that shows today's clock
control; when it is not, the Home simply starts with Needs you):
- A new template rendered above the bento, shown only below 768px (the existing control in the This-week card stays
  for desktop and is hidden below 768px so there is never a second clock button on the phone).
- Clocked out: today's date, live time (server-synced from `server_now_ms`), the big round button (148px, `#5A4BB0`,
  icon `clock`, text "Clock in"), under it "Tap to start your day". When the company keeps locations, the existing
  sentence about the place of each punch, small.
- Clocked in: a green chip "Clocked in at 8:57 am" (from `since_label`), "Worked today" with a live timer from
  `open_seconds` / `today_minutes`, and a dark "Clock out" button (min height 50px). Tapping "Clock out" opens a
  bottom sheet "Clock out now?" with "Not yet" and "Clock out"; only the sheet's button submits.
- Both submit the SAME form as today to `/my/work/clock/toggle` with the same fields and the same location
  behaviour (reuse `clock.js`; extend it rather than copy it). After the redirect the person should land back on
  `/my`, not on `/my/work/clock`: add an optional, validated `next` field accepted only when it is exactly `/my`
  (else today's behaviour), and show the result on Home as a short message ("You are clocked in. Have a good day." /
  "You are clocked out. See you tomorrow." / the existing "already" and "changed" wording). Errors show the existing
  error text on Home.
- No breaks, no "You are at ..." wording (program D1, D2).
Keep the home's "never 500" behaviour (F3).

## Files in scope
`pb_me_portal_website/**`, `pb_me_portal/**`, `pb_ess_workforce/**` (clock card and `next` only), and minimal SCSS
edits in the modules listed in F6 if a selector cannot be reached from the shell's SCSS. Tests and `.po` files of those modules.
Bump versions: pb_me_portal_website, pb_me_portal, pb_ess_workforce and any other module whose assets you touch (R8).
Must not touch: vendored standard addons, `pb_me_attendance_review`, `pb_huddle`, `docs/` (except your report), `tools/`, `ops/`.

## Tests to write (HttpCase + lxml style of F7; reuse the existing helpers)
1. `/my` as an employee without reports: the bar is in the page with tabs Home, Payslips, Leave, Requests, More in
   that order; Home has `aria-current="page"`.
2. As a manager with one waiting approval: fourth tab is Approvals with count 1; with none waiting, no badge.
3. Active tab on `/my/payslips`, `/my/holidays`, `/my/requests`, `/my/more`, and none on `/my/security`; language prefix works.
4. `back` is absent on the five roots and present on an inner page.
5. `/my/more`: lists the same tile URLs the Home renders for that person minus the tab URLs; has the "This app" group; 200 for a portal-only user.
6. `shell_data()` never raises: with pb_me_team's count patched to raise, the page still renders with Requests.
7. Clock card: present above the bento when the company switch is on; absent when off; the toggle with `next=/my`
   redirects to `/my?...`; `next=https://evil.example` or `/web` is ignored (today's redirect).
8. Source test: the bar and More templates contain no hard-coded product or customer name and every icon name is one `ess_icon` can draw.
9. Existing tests of the three modules still pass (update only pins that your version bump changes).
Write the tests even if you cannot run them (the sandbox may not reach PostgreSQL); say clearly in the report what you ran.
Python must at least compile (`python -m compileall` on changed modules) and XML must parse.

## Report
Write `docs/handovers/mobileapp/MOBILEAPP_P1_REPORT.md` (300 words or fewer): files changed, new strings added
(list them), what you ran and the result, decisions you took where the brief left a choice, anything open.
