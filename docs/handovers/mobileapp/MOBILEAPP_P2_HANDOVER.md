# MOBILEAPP P2: home-screen app (manifest, worker, install guide, desktop scan card)

Start only after P1 is committed on this branch (the orchestrator will say so). Read first, fully:
`MOBILEAPP_PROGRAM.md`, `MOBILEAPP_LEDGER.md` (R1-R12 bind you), `MOBILEAPP_FACTS.md`, `MOBILEAPP_FACTS_HUDDLE.md`
(verified, with the Huddle files to copy the pattern from and its five traps), the P1 handover and report, and the
approved look in `docs/design/mobile-app-poc.html` (the install sheet, the home-screen scene, the laptop view).
Work folder: `/Users/adity/Documents/GitHub/gitlocal-worktrees/mobileapp`. Do not commit, push, deploy or start agents.

## Goal
An employee can put the employee pages on their phone's home screen with their company's name and logo, opening
full screen at the personal Home. A guide explains how, on iPhone and Android only. On a laptop a small card offers
a code to scan. No alerts yet (P3) and no offline data yet (P4).

## Out of scope
Push, bell, badge count, offline queue or cached personal pages, session length (the orchestrator does that), lessons.

## Design
All in `pb_me_portal_website` unless stated. `pb_me_portal` must not gain a dependency on `website`.

### A. Per-company settings (administrator self-service)
- New fields on `res.company`: `pbme_app_name` (Char, optional; empty = company name), `pbme_app_icon` (Image, max 1024,
  optional). Exposed in Settings as related fields in a block titled "Employee phone app" next to the existing
  self-service clock switch (pattern: `pb_ess_workforce/models/res_config_settings.py:14-33`,
  `pb_ess_workforce/views/res_config_settings_views.xml:7-18`). Labels in very easy English:
  "Name under the icon" (help: "Shown under the icon on the employee's phone. Leave empty to use the company name.
  Keep it short, about 12 letters.") and "Icon picture" (help: "A square picture, at least 512 by 512. Leave empty to
  use the company logo."). Only settings administrators can change them (same group as that block).

### B. Manifest, icons, head tags
- `GET /my/app.webmanifest`: `auth='public'`, `website=True`, `application/manifest+json`, `Cache-Control: public, max-age=3600`.
  Fields: `id` `/my`, `name` and `short_name` (the app name; short_name cut to 12 characters on a word boundary where
  possible), `start_url` `/my/home?source=app`, `scope` `/my`, `display` `standalone`, `orientation` `portrait`,
  `theme_color` `#5A4BB0`, `background_color` `#F5F6FA`, `lang` from the website, `icons` (192 any, 512 any, 512
  maskable), `shortcuts`: "Clock in" -> `/my/work/clock?source=app` (only when the company's clock switch is on),
  "Ask for leave" -> `/my/holidays?source=app` (only when pb_timeoff is installed), "Latest payslip" ->
  `/my/payslips?source=app` (only when the payslip page exists). The company is the current website's company.
  It is public: it must reveal only the name, colours and icon paths, nothing about any person.
- `GET /my/app-icon/<int:size>.png` (sizes 180, 192, 512 only; anything else 404) and
  `/my/app-icon/maskable-512.png`: public, long cache with a version query built from the image's write date.
  Source: `pbme_app_icon`, else the logo the top bar uses (`website._pbme_logo_url()` logic), else a neutral
  built-in icon you add under `static/img/` (a plain purple `#5A4BB0` rounded square with a white person outline;
  no product name in it). Always output a square PNG on a white background, logo fitted inside with padding (the
  maskable one keeps the logo inside the centre 80 percent). Use `odoo.tools.image` helpers; never trust the size parameter.
- Head tags on `/my` pages only (when `pbme_bare`): manifest link, `theme-color`, `mobile-web-app-capable`,
  `apple-mobile-web-app-capable`, `apple-mobile-web-app-title` (the app name), `apple-mobile-web-app-status-bar-style`
  `default`, `apple-touch-icon` (180). Skip the manifest link on `/my/training*` (pb_training serves its own manifest; ledger T4).
- Exempt the manifest, icon and worker paths from the `biz_access` first-password and two-step redirects, the way
  `pb_huddle/models/ir_http.py:4-22` does.
- The scope `/my` and the start URL are chosen once and must never change later (Huddle trap 1). Say so in a code comment.

### C. Service worker (small on purpose)
- `GET /my/app-sw.js`: public, `Service-Worker-Allowed: /my`, `Cache-Control: no-cache`, build stamp = module version.
- It caches only: one static offline page and the icons. Fetch handler: same-origin GET navigations under `/my` are
  network-only; if the network fails, answer with the offline page. Everything else is untouched. It never caches a
  personal page or any JSON in P2. `skipWaiting` + `clients.claim`; delete old caches on activate.
- Offline page: self-contained HTML (inline CSS, no external files), the company-neutral words
  "No internet" / "Check your signal and try again." / button "Try again" (reloads). Easy English, translated at
  render time for the three languages by serving one small page per language is NOT needed: keep English, Vietnamese
  and Indonesian lines switched by `navigator.language` inside the page.
- Registered from an Interaction on `/my` pages only, scope `/my`, `updateViaCache: "none"`. Never register on the
  public website or in the back office. If registration fails, nothing visible happens.

### D. Install guide
- An Interaction, mounted from the layout on `/my` pages. It shows a bottom sheet (plain elements, same accessible
  pattern as the P1 clock-out sheet) ONLY when all are true: the device is a phone or tablet (iPhone / iPad / Android by
  the Huddle detection, `MOBILEAPP_FACTS_HUDDLE.md` "Install prompt"); the page is not already running from the home
  screen (`display-mode: standalone` or `navigator.standalone`); not snoozed. Never on a desktop browser, whatever its width.
- First showing: 1.5 seconds after load on `/my/home` only, not on other pages.
- Words (use exactly; translate in the `.po` files):
  Title "Put {app name} on your home screen". Line "It opens like any other app. No address to type."
  iPhone steps: "1 Tap the Share button at the bottom of the screen." "2 Scroll down and tap Add to Home Screen."
  "3 Tap Add at the top right." Small line: "Using Chrome on your iPhone? The Share button is at the top, next to the address."
  Buttons "Not now" and "I have added it".
  Android: one primary button "Add to home screen" that calls the stored `beforeinstallprompt` event; a collapsed
  "The button did nothing?" with steps "1 Tap the three dots at the top right." "2 Tap Add to Home screen."
  "3 Tap Install."; button "Not now". If the event never fired, show the three steps open instead of the button.
- "Not now": snooze 14 days (localStorage, with try/catch); after three snoozes never show by itself again.
  "I have added it" and the `appinstalled` event: never show by itself again.
- More page: a row "Put on home screen" in "This app" that opens the same sheet at any time; hidden on desktop and
  when already running from the home screen. (The row is rendered by pb_me_portal_website into the More page through
  a template inheritance, so pb_me_portal stays free of it.)

### E. Desktop scan card
- On the Home at 768px and wider only, one small card after the existing cards: title "Take {app name} with you",
  line "Point your phone's camera at this code to open it on your phone.", and a QR picture of the absolute URL of
  `/my/home` for the current website (use the platform's barcode image route
  `/report/barcode/?barcode_type=QR&value=<url-encoded>&width=160&height=160`; confirm it is reachable for a
  portal user and returns an image, else render the QR server-side another safe way). `alt` text "Code to open the
  employee pages on your phone". The card must fit the bento grid without moving the existing cards' order.

## Tests (HttpCase + lxml style; plus plain unit tests)
1. Manifest: 200 without sign-in, right content type, name = app name / falls back to the company name, scope and
   start URL exact, shortcuts depend on the clock switch, no personal data keys.
2. Icons: 180/192/512/maskable return PNG of the right size; 64 or 5000 -> 404; fallback order (app icon, logo, built-in).
3. Head tags present on `/my/home`, absent on `/` and on a back-office page; no manifest link on `/my/training`.
4. Worker route: 200, headers exact, body contains the build stamp and no `cache.put` of navigation responses.
5. biz_access redirects do not catch the three public paths (follow the Huddle test `pb_huddle/tests/test_http.py:102-113`).
6. Settings: an administrator can save the name and icon; a normal employee cannot write them.
7. Scan card: in the Home markup, carries the absolute `/my/home` URL; hidden class at phone width (source test).
8. Source tests: every new user-visible string has vi_VN and id_ID entries; no product or customer name hard-coded.
Run what you can; say exactly what you could not run.

## Files in scope
`pb_me_portal_website/**` (bump its version). `pb_me_portal/**` only if a hook is needed for the Home card or the
More row (bump its version and the pinned-version test if so). Nothing else.

## Report
`docs/handovers/mobileapp/MOBILEAPP_P2_REPORT.md`, 300 words or fewer: files, strings added, what ran, choices taken, anything open.
