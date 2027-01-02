# HELPVIDEOS N1: help videos inside the back office

Branch `helpvideos-next` (from origin/19.1 at the HELPVIDEOS release). Product: Odoo 19 with custom `pb_*` modules.
The owner approved this stage on 29 Dec 2026. It is the first of three (N1 back office, N2 PayAI offers the video, N3 Learn lessons link to videos); build N1 only, but do not block N2/N3 (see "Hooks").

## What exists today (read it first)
- `pb_help_videos` (19.0.1.1.0, live): employee pages only. `videos.py` (catalogue, media folder from config parameter `pb_help_videos.media_dir`, file lookup by key/screen language/voice/captions, `pb.help.videos` abstract model), `controllers.py` (`/my/help-videos`, `/my/help-videos/media/<key>/<filename>`), `views/videos.xml` (More row, "Show me how" hint on a matching page, player with Voice and Captions choices), `static/src/videos.js|scss`, `data/catalog.json` (20 employee guides), tests.
- Recorder `tools/help-video`: cases `cases/office.*.js` (four back-office guides, role `office`, wide shape, recorded with the screen in English and Vietnamese, voices and captions in en/vi/id), `export-catalog.js` and `export-media.sh` export EMPLOYEE cases only.
- The four office guides and the screen each belongs to: `office.run-a-pay-run` (Payroll > Runs, client action `pb_pay_hub`), `office.add-an-employee` (`/bizapp/add-employee`, People > Employees > Add employee), `office.approve-leave` (Workforce > Time Off > Approval queue, `pb_workforce`), `office.close-the-time` (Workforce > Close, `pb_workforce`).

## What to build
1. **Catalogue and media export include office guides.** One catalogue file with a `role` per guide (`employee` | `office`), the screen it belongs to (for office: a stable matcher the web client can evaluate, e.g. client action tag/xml id plus optional tab/lens, or route for `/bizapp/add-employee`) and the access rule (below). Office guides have screen languages en and vi only; when the user's language is id (or any other), fall back to the English screen but keep the chosen voice and caption language. `export-media.sh` exports office recordings into the same library layout; keep its safety checks (empty folder outside the repo, validate before writing, never export login or run data).
2. **"Show me how" in the back office.** On the four screens above, a small unobtrusive button in the screen's existing header/control area (reuse shared Payobook button, icon and drawer/dialog components and colour tokens; Inter; no new visual language). It opens the player in a dialog/drawer over the screen: wide video, Voice and Captions selectors (English, Vietnamese, Indonesian; captions also Off), remembers the last choices per user (same storage approach as the employee player if there is one), keyboard accessible, visible focus, closes with Esc, pauses on close. If a screen has more than one guide later, show a short list.
3. **A Help videos list for the back office.** One screen reachable from the back-office menu (place it where the existing Learn/help entry lives; do not add a new top-level app) listing all office guides the user may see, grouped, with the same player. Empty state in plain words when there is none.
4. **Who sees what (owner decision):** a back-office user sees a guide only if they can use the screen it explains. Derive this from the real access of that screen (the menu/action groups or the model access the screen needs), not from a hard-coded group list duplicated in this module; if a single source cannot be read, declare per-guide groups in the catalogue by XML id and add a test that fails when the screen's own groups change. Employees without back-office access never see office guides; the employee page behaviour must not change.
5. **Media route for office guides** behind `auth='user'` with the same access rule as (4); same file safety as the existing route (no path traversal, only files from the library, range requests if the existing route supports them).
6. **No media, no button.** If the library has no file for a guide/screen language, hide the button and the list row (as on employee pages).

## Hooks for the next stages (build now, small)
- A single server method that, given a user and optional free text or screen, returns the guides that user may see (key, title in the user's language, seconds, role, how to open it). N2 (PayAI) and N3 (Learn) will call it. The catalogue already carries `phrases` per language for matching; keep them for office guides too.
- A stable way to open the player for a given guide key from elsewhere in the web client (a client action or service), and a URL for employee pages (`/my/help-videos#<key>` or similar).

## Rules (binding)
- Do not commit, push or deploy. Do not start other agents.
- White-label: the word "Odoo" must never appear in anything a user can see or hear (labels, tooltips, captions, translations, errors). Technical identifiers stay.
- Every user-facing string in very easy English, with Vietnamese and Indonesian translations in the module's `.po` files (natural wording; the three things a PO entry needs to load are described in existing modules' i18n, follow the same form). Use "Help videos" and "Show me how", the words already live.
- Works for every tenant: no company names, no customer data, no personal paths or passwords in files.
- Follow the Payobook UI standard in `AGENTS.md` (premium look, shared components, responsive, contrast 4.5:1, focus visible). Desktop first for the back office; must not break at phone width.
- Bump `pb_help_videos` version; a migration only if stored data must change (it should not).
- You cannot reach the practice database or a browser. Add offline tests (Python and JS) for catalogue, access rule, file lookup and fallback, and the player logic. I will run the upgrade, module tests and browser checks and send failures back.
- Do not touch the modules being fixed in the parallel round (pb_approval_config, pb_mission, pb_payruns, pb_payrun_wizard, pb_timeoff, pb_new_hire, pb_dashboard, pb_time_hub and others) unless a one-line hook is unavoidable; prefer patching from `pb_help_videos` (its own assets, registry entries, template inheritance). If you must touch one, say exactly which lines so I can merge.

## Report
Write `docs/handovers/helpvideos/N1_BACKOFFICE_VIDEOS_REPORT.md`: what was built, files, how the access rule is derived, how to open the player from another module, tests run, what is unverified, and anything you needed but could not see.
