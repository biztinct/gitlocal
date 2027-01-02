# MOBILEAPP facts for P1 (verified by reading; do not work these out again)

Read at origin/19.1 ebf47e098 on 2026-12-22. "UNVERIFIED" = could not be proven by reading. Paths are from the repo root.
Stock Odoo 19 source is outside the repo at `~/odoo19/odoo/addons/`. Facts for P2 to P4 are in `MOBILEAPP_FACTS_HUDDLE.md`.

## F1 Page wrapper
- Every `/my` page calls `portal.portal_layout` -> `portal.frontend_layout` -> `web.frontend_layout`; `website.layout` inherits it.
  `#wrapwrap` gets class `o_portal`.
- `pb_me_portal_website/views/pbme_chrome.xml:17` (`pbme_chrome`, inherits `website.layout`, priority 60) sets `no_header`
  and `no_footer` and renders `pbme_topbar` when `website._pbme_bare_page()` is true
  (`pb_me_portal_website/models/website.py:9,15`; regex matches `/my`, `/my/...`, also behind a language prefix).
  This is the one place that wraps ALL `/my` pages, including stock ones (`/my/account`, `/my/security`) and other modules'.
- `pbme_topbar` (same file): logo link to `/my`, language switch, account dropdown. SCSS
  `pb_me_portal_website/static/src/scss/pbme_topbar.scss`: sticky, top 0, z-index 1020, min-height 64px.
- No class is set on `<body>`. Inner pages carry a hand-written `<div class="pbme ...">`; the home uses
  `.o_portal_my_home.pbme-home` instead. Pages with no `.pbme`: home, `/my/wall`, stock pages, some pages of
  pb_helpdesk, pb_lifecycle, pb_training, pb_pay (UNVERIFIED list). So the shell must hang off the layout, not `.pbme`.
- `/my/team/attendance` (`pb_me_attendance_review/portal.xml:15-31`) is a standalone `<html>` with its own fixed bars.
  It does not use the layout. Leave it alone in P1.
- Inner pages show the stock breadcrumb (`portal/views/portal_templates.xml:148`) and their own `.pbme-hero` header
  from `pb_me_portal.ess_hero` (`pb_me_portal/views/portal_templates.xml:597`).
- The page viewport is `width=device-width, initial-scale=1` (`web/views/webclient_templates.xml:40`): no
  `viewport-fit=cover`, so `env(safe-area-inset-*)` is 0 until that is added.

## F2 Assets and JS style
- Bundle `web.assets_frontend`. `pb_me_portal/__manifest__.py:55-69`; version `19.0.3.9.2` (line 30).
  `pb_me_portal_website/__manifest__.py`: version `19.0.1.1.0`, depends `pb_me_portal`, `website`.
  `pb_ess_workforce/__manifest__.py`: version `19.0.1.7.9`, assets at `:97-105`.
- All portal JS is `Interaction` classes from `@web/public/interaction`, registered in
  `registry.category("public.interactions")`. Example to copy: `pb_me_portal/static/src/interactions/my_requests.js` (48 lines).
  `me_home.js` MOVES tile nodes (stock counters hold references); never clone them.
- Tokens: `pb_import_kit/static/src/scss/import_tokens.scss:9-41`, CSS variables `--pbim-*` via the mixin at `:58`,
  scoped under `.pbme` in `pb_me_portal/static/src/scss/me_portal.scss:7`. Primary `#5A4BB0`, hover `#4A3D96`,
  ink `#1B1733`, muted `#64748B`, line `#E2E8F0`, background `#F5F6FA`. Font Inter (`pb_import_kit/static/src/scss/fonts.scss`).
- Icons: `pb_me_portal.ess_icon` (`pb_me_portal/views/portal_templates.xml:526`) draws inline SVG by Lucide name.
  `test_portal_icons.py` checks icon names.
- Every asset change needs a manifest version bump. `test_06_font` pins the pb_me_portal manifest version (MEHOME ledger M31).

## F3 Home
- Route: stock `portal/controllers/portal.py:184-188`. `pb_me_portal/controllers/portal.py:97` overrides
  `_prepare_portal_layout_values`; home data is built only for `_PBME_HOME_PATHS = ('/my', '/my/home')` (`:39`).
  `pbme_employee_only` is set on every page. Failures are caught: the page falls back to the stock home (`:122-125`).
- `pb.me.home.get_home_data(emp)` (`pb_me_portal/models/pb_me_home.py:312`): `person, pay, leave, week, needs_you, docs,
  extra_cards, tiles`. Optional sources go through `self.optional(model_name, fn)` (`:245`).
- Tiles: `_TILE_ROWS` (`:94-156`) rows are `(url, group, icon, tone, extras)`; groups `('me','time','growth','people','more')`
  (`:52`); `_TILE_WORDS` (`:159`); `tile_meta(url)` (`:230`). Which tiles a person sees is decided by the stock
  `portal.portal_docs_entry` calls in each module's template plus `portal_docs_entry_pbme`
  (`pb_me_portal/views/portal_templates.xml:111-130`), not by one Python list. `me_home.js` sorts them into groups.
- Bento: `pbme_bento` (`:225`): Pay card `pbme_card_pay` (`:280`), Leave card `pbme_card_leave` (`:337`), This-week card
  `pbme_card_week` (`:388-424`), Needs card `pbme_card_needs` (`:210`), then tile sections.
- The clock control today sits inside the This-week card: a form POSTing to `/my/work/clock/toggle` inside
  `div.pbme-clock[data-pbew-live]`. It shows only when `week.clock` is set.
- Needs list: `_pbme_needs` (`pb_me_home.py:690`), hook `_pbme_needs_extra` (`:774`); pb_me_team adds `team_approvals`
  (`pb_me_team/models/pb_me_home.py:21-33`).
- Home CSS uses container queries on `.pbme-home` with a duplicated `@media (max-width: 700px)` fallback
  (`me_portal.scss:780`).

## F4 Clock (pb_ess_workforce)
- `GET /my/work/clock` (`controllers/portal.py:318`) page `portal_my_work_clock` (`views/portal_templates.xml:735`).
- `POST /my/work/clock/toggle` (`:326`, http, csrf): fields `csrf_token, lat, lng, accuracy, action (in|out), attendance_id`.
  Redirects to `/my/work/clock?done=<in|out|already|changed>`; on refusal re-renders with `error`.
- `/my/work/clock/state` (`:359`, jsonrpc) returns `get_my_clock()` (`models/ess_workforce.py:1302-1440`):
  `enabled, state ('in'|'out'), since, since_label, since_ms, open_attendance_id, attendance_id, open_seconds,
  today_minutes, week[...], last_punch, tracking, server_now_ms, today` and more.
- Company switch: `portal_clock_enabled(company)` (`ess_workforce.py:1272`), parameter
  `pb_ess_workforce.portal_clock.<company_id>` (`:73`). Off: the toggle raises a UserError and the home clock is hidden.
- Location: asked only when `data-tracking="1"` (company keeps locations). `static/src/interactions/clock.js`
  (4s timeout; the form submits either way). No geofence. No breaks.
- Punches: stock `hr.attendance`; `pb_entry_source='portal'` set on check-in (`ess_workforce.py:1524`).
- Existing words to reuse: "Clock in", "Clock out", "Tap to start your day", "You are clocked in. The timer keeps
  going until you clock out.", "Your company keeps the place of each punch. If you say no when your browser asks,
  the punch still goes through."

## F5 Approvals, requests, manager
- `/my/team/approvals` (`pb_me_team/controllers/portal.py:122`). Waiting count: `pb.me.team.my_turn_count()`
  (`pb_me_team/models/pb_me_team.py:86`; returns 0 on error). Manager test used by the team pages:
  `pb.me.team.is_manager(emp)` (`:100`).
- `/my/requests` (`pb_me_portal/controllers/portal.py:315`), rows from `pb.me.home.get_my_requests` (`pb_me_home.py:953`).
- pb_me_team depends on pb_me_portal, not the reverse: reach it with `self.optional('pb.me.team', ...)`.
- Leave page: `/my/holidays` (`pb_timeoff/controllers/portal.py:75`). Payslips: `/my/payslips`.

## F6 Things a fixed bottom bar collides with
- Toasts fixed at `bottom: 24px`, z-index 1060: `me_letters.scss:53`, `expense.scss:223`, `me_details.scss:149`,
  `privacy_portal.scss:74`, `me_trip.scss:52`.
- `project_time.scss:347,425`: fixed bottom sheets at phone width (bottom 12px); sticky footers `:144,162,277`.
- `pb_me_portal_comm/static/src/wall/wall.scss:395-401`: fixed `100dvh` panel.
- z-index in use: components 0-5, top bar 1020, toasts 1060.
- Breakpoints in use: 560, 700, 768, 767.98 (Bootstrap md), 575.98.

## F7 Tests and local running
- `pb_me_portal/tests/`: `TransactionCase` for models, `HttpCase` for pages (`self.url_open('/my')` + `lxml.html`), all
  tagged `@tagged('post_install', '-at_install')`. No browser tours. Helpers: `_make_share`, `_pin_dbfilter`
  (`test_portal_accounts.py`; needed because `dbfilter = %h`), `_make_people`, `PASSWORD` (`test_portal_only.py`).
  Source tests: `test_me_home_source.py`, `test_portal_icons.py`. Top bar: `pb_me_portal_website/tests/test_pbme_chrome.py`.
  Clock: `pb_ess_workforce/tests/test_t3b_clock.py`.
- Local run (orchestrator or checker runs it; the Codex sandbox may not reach PostgreSQL):
  `createdb -T or8_walk mob_p1` then
  `~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin -c ~/odoo19/odoo-local.conf --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" -d mob_p1 -u <modules> --test-enable --test-tags /<module> --stop-after-init --http-interface=127.0.0.1 --http-port=<free> --gevent-port=<free> --max-cron-threads=0 --log-level=test`
  Never `--test-tags` without a scoping `-u`. The log must say "of N tests" with N > 0.

## F8 Languages and lessons
- `pb_me_portal/i18n`: `id_ID.po`, `vi_VN.po`. `pb_ess_workforce/i18n`: `id_ID.po`, `vi.po`, `vi_VN.po`.
  pb_me_portal_website has no i18n folder (UNVERIFIED).
- No lesson in `pb_learn/static/content/learn_content.json` covers the `/my` home or its clock card.
