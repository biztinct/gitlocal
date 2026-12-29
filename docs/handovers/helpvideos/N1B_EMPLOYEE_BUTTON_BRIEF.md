# HELPVIDEOS N1b: employee-page help button on every page, easier to see, with the full list

Owner request, 29 Dec 2026 (a live user could not find the button). Same branch and rules as `N1_BACKOFFICE_VIDEOS_BRIEF.md` (no commit/push/deploy; the word "Odoo" never visible to a user; very easy English with Vietnamese and Indonesian translations; no personal paths; shared Payobook components and tokens; contrast 4.5:1, visible focus; offline tests). Build on top of your N1 work in `pb_help_videos`.

## Today (live)
`views/videos.xml` template `page_help` puts one small ghost pill ("Show me how", play mark, seconds) on its own line under the employee top bar, right-aligned, only on pages that have a matching guide in `data/catalog.json` (`pages`). The first page after sign-in, `/my/wall`, has no guide so it shows nothing. The full list is only under More > Help videos (`/my/help-videos`).

## Build
1. **The first page after sign-in gets the button.** `/my/wall` (and `/my`, which redirects there or to Home depending on the tenant) shows "Show me how" for the first Start-here guide (`start.sign-in-and-home`). Do it in the catalogue (`tools/help-video/cases/*.js` meta pages are the source; `export-catalog.js` writes `catalog.json`) so recorder and product stay in step; keep `guideOrder` as the priority.
2. **A help control on EVERY employee page** (every page that renders the employee top bar, `pb_me_portal_website.pbme_topbar`), whenever the library has any guide the user may see:
   - page has a matching guide: the "Show me how" button for it (as now), plus a clear second action **"All help videos"**;
   - page has no matching guide: only **"All help videos"**.
   "All help videos" opens the full grouped list WITHOUT leaving the page (the same dialog/sheet the player uses: list with the search box already in the library template, tap a row to play, back to the list, Voice and Captions choices kept). The existing `/my/help-videos` page and the More row stay and keep working; a plain link fallback to that page when scripts are off.
3. **Easier to spot, especially on a wide screen.** From 768 px up, make the control a solid, clearly visible pill using the primary colour token (filled or strongly tinted, white/primary text meeting 4.5:1), with the play mark and the words; keep it aligned with the page content's right edge, directly under the top bar, never covering page controls and never inside the sticky row (the language and account controls need their space). On phones keep it compact (44 px touch target) and do not push page content down by more than one row. Hover, keyboard focus and pressed states. No animation beyond what `prefers-reduced-motion` allows.
4. **Deep link.** `/my/help-videos#<guide key>` (and the same hash on any employee page with the control) opens that guide's player straight away, with captions; unknown or not-permitted keys just show the list. This is the URL the owner will hand out, so keep it stable and documented in the report. Also accept the short form without the group prefix only if unambiguous is NOT required: use the full key.
5. Nothing shows when the library is empty or the user is not an employee (as now). A failure in help must never break the host page (keep the savepoint/try pattern). Keep the per-page cost low: no extra query per page beyond what exists; the catalogue and file index are cached.
6. Recorder: employee recordings run on practice copies that have no media folder set, so nothing new appears in them. Do not change cases other than the `pages` meta for item 1 and regenerate `pb_help_videos/data/catalog.json` by hand-editing consistently if you cannot run the exporter (say which).

## Report
Append a section "N1b" to `docs/handovers/helpvideos/N1_BACKOFFICE_VIDEOS_REPORT.md`: what changed, files, the exact deep-link form, tests run, what is unverified.
