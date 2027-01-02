# MOBILEAPP facts: what Huddle and the platform already have (stages 2 to 4)

Collected 2026-12-22 by a read-only finder at origin/19.1 ec06af243. Verified in the repo unless marked.
Core Odoo (`odoo/`, `mail/`, `bus/`) is not in this repo; core claims are doc-cited from `docs/handovers/huddle/HUDDLE_FACTS.md`.

## Manifest (`pb_huddle/controllers/app.py:55-63`)
- `/huddle/manifest.webmanifest`, `auth='public'`, `application/manifest+json`, `max-age=3600`.
- Fields: id, name, short_name, start_url, scope (`/huddle`), display standalone, theme `#5A4BB0`, background `#F4F5FB`, four static PNG icons (192, 512, maskable 512, apple-touch 180; `app.py:15-17`). No `shortcuts`. Branding is hard-coded.
- Head tags: `pb_huddle/views/huddle_page.xml:7-14` (theme-color, mobile-web-app-capable, apple-mobile-web-app-capable, apple-mobile-web-app-title, manifest link, apple-touch-icon). No status-bar-style, no splash images.
- `pb_huddle/models/ir_http.py:4-22` exempts manifest and worker paths from the `biz_access` first-password and two-step redirects. A `/my` manifest and worker need the same. `biz_access/models/ir_http.py:33-51` holds `OPEN_PREFIXES`.

## Service worker
- `/huddle/service-worker.js` public (`app.py:65-69`); serves `static/src/worker/huddle_sw.js` with `__HUDDLE_BUILD__` replaced by the module version; headers `Service-Worker-Allowed: /huddle`, `Cache-Control: no-cache`.
- Registered from the app: `static/src/app/alerts.js:52`, `static/src/app/updates.js:112` (`updateViaCache:"none"`). `pb_driver_checkin/views/driver_pwa_templates.xml:31` shows an inline register.
- Caches (`huddle_sw.js:1-5`), install (`:18-24`), fetch (`:83-123`): same-origin GET only; navigation network-first with 4s timeout; offline returns cached shell; redirect or 401/403 wipes the cached shell; static cache-first.
- Update flow: `/huddle/version` (`app.py:45-48`), `updates.js:9-30`, `huddle_sw.js:38-81`.
- Push and click handlers `huddle_sw.js:134-177`, tied to the `/huddle#...` URL pattern and `push_check` on `/huddle/api`.
- The core worker is switched off under `/odoo` by `biz_deroute/static/src/js/deroute_sw.js`.

## Web push
- Models: `pb.huddle.push.device` (`models/push.py:28-38`), queue `pb.huddle.alert` (`:41-59`).
- Subscribe through JSON-RPC on `/huddle/api` (`push_key`, `push_subscribe`, `push_unsubscribe`, `push_check`; `push.py:75`, `models/api.py:26-29`). `_op_push_subscribe` (`:107-139`) checks https, an allow-list of push hosts, key lengths, and refuses an endpoint owned by another user.
- VAPID: `ir.config_parameter` `mail.web_push_vapid_private_key` / `mail.web_push_vapid_public_key` (read `push.py:95,196`). Core `mail.push.device.get_web_push_vapid_public_key()` creates them (doc-cited). Never print the values.
- Sender: core `odoo.addons.mail.tools.web_push.push_to_end_point`, `DeviceUnreachableError` (`push.py:17`); `DeliverySession` (`:62-70`) maps 404/410 to unreachable and non-201 to retry.
- Send path: `_alert()` (`:146-171`) -> cron `pb_huddle.cron_send_alerts` -> `_deliver` (`:198`) -> `_send_push` (`:191`). Payload `:210-211`. Unreachable devices deleted (`:217-218`), 3 retries (`:225-227`).
- Reuse: the core helper and VAPID are generic. The device model, queue and worker handlers are tied to Huddle. `pb_huddle` depends on `pb_me_portal`, so `pb_me_portal` must not depend on `pb_huddle`. `/my` needs its own device and queue models or a shared lower module.

## Install prompt (`pb_huddle/static/src/app/huddle_root.js`)
- Detection `:142-146`: Apple = UA iPhone/iPad/iPod or MacIntel with touch points > 1; installed = `display-mode: standalone` or `navigator.standalone`.
- `beforeinstallprompt` `:190`, handler `:147-151`, `install()` `:972-985`. iOS sheet `huddle_root.xml:278`.
- Snooze key `pb.huddle.install.dismissed` (permanent). Alerts "Not now" snoozes 7 days (`alerts.js:33-36`).

## Badge and shortcuts
- `navigator.setAppBadge` at `huddle_root.js:70-74`, from in-app state only. No custom manifest has `shortcuts`.

## Sessions
- Core: sliding 7 days of inactivity, parameter `sessions.max_inactivity_seconds` (doc-cited `odoo/http.py:305-308,452-462`; UNVERIFIED in this repo).
- No custom module changes it. `biz_access/models/idle_rule.py:30-60`: `biz_access.idle_minutes`, default 0 (off). `/my` pages send no heartbeat.

## Branding
- Brand name: `biz_debrand.brand_name` or `env.company.name` (`pb_me_portal/views/portal_templates.xml:152,601`).
- Logo: `res.company.logo` at `/web/image/res.company/<id>/logo`. No per-company colour field and no per-company app icon field exists.
- Backend manifest: `biz_debrand/controllers/webmanifest.py:27-51`.

## Offline and other installable pages
- No IndexedDB and no Background Sync in any `pb_*` / `biz_*` module.
- `pb_training/static/src/js/portal_lesson.js:19-28`: localStorage queue replayed when back online.
- `pb_training` already serves `/my/training/manifest.webmanifest` (`pb_training/controllers/portal.py:814-842`, `views/portal_l7.xml:23`): a `/my` scope contains it. Plan for the overlap.
- `pb_driver_checkin` + `biz_geo_tracking/controllers/pwa_shell.py` (`GeoPwaShell`), `biz_geo_tracking/static/src/js/geo_sw.js`.

## Traps (from `docs/handovers/huddle/HUDDLE_LEDGER.md`)
1. Choose the scope once; changing scope or start URL orphans installed apps (G3).
2. Manifest and worker routes are public, reveal nothing, and bypass the `biz_access` redirects (G4, G7).
3. The shared push sender returns normally on some HTTP errors: check the response, retry, delete 404/410 devices (G40).
4. Publish a cached shell only after the page mounted the same bundle; never restore a cached page after a login redirect (G81).
5. iPhone: alerts need the installed app and a tap; `beforeinstallprompt` never fires; store the tapped target before navigating (G14, G42).
