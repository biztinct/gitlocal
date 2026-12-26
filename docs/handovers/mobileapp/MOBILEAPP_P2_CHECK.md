# MOBILEAPP P2 independent check

Checked 22 Dec 2026 against the uncommitted diff in the `mobileapp` worktree (HEAD 9a9696f3f).
Verdict: **send back** (3 must-fix; M3 needs an orchestrator decision first, because the brief itself causes it).
All paths are under `pb_me_portal_website/` unless another module is named.

## Findings

| # | Severity | Where | Evidence | What "done" looks like |
|---|---|---|---|---|
| M1 | must-fix | `tests/test_phone_app.py:6,34-36` | `TestAppAssets` extends plain `unittest.TestCase`. The framework's runner needs its own `BaseCase`. The run aborts with `AttributeError: type object 'TestAppAssets' has no attribute '__unittest_skip__'` (`odoo/tests/suite.py:94`), "Failed to initialize database", exit 255 and "0 failed, 0 error(s) of 0 tests". Every module's tests after it are lost too. | Extend `odoo.tests.BaseCase` and drop the hand-written `test_module`. Also tag `-at_install`: with the base class fixed, the class runs twice. The brief's command ends with "of N tests", N > 0. |
| M2 | must-fix | `models/ir_http.py:28-35` | The privacy-notice exemption does not work. `pb_me_privacy` and this module have the same dependency depth (27) and load by name, so `pb_me_privacy` loads later and its `_pb_privacy_door` runs first. It never calls `super()`. Class order on a normal start: `['pb_me_privacy', 'pb_me_portal_website']`. The builder's own test fails: `test_pending_notice_still_gates_home`: `303 != 200 : /my/app-icon/512.png`. Effect: for a signed-in person with an unanswered notice, the icon and worker addresses answer with a redirect to the notice. The report claims this exemption works. The first-password and two-step exemptions do work (this module wins over `biz_access`; `test_access_doors` passes). | The six exact paths return 200 with a notice pending, `/my/home` still goes to the notice, and the test passes. This probably needs a small change in `pb_me_privacy` (exact paths, not a prefix), which is outside the brief's scope: the orchestrator must allow it or choose another way. Do not rely on load order. |
| M3 | must-fix (decision) | `controllers/app.py:79`, `static/src/interactions/phone_app.js:33`, `static/src/worker/app_sw.js:32` | The scope `/my` does not cover people who use a second language. With a phone browser and the Vietnamese language cookie, `GET /my/home?source=app` answers `303 Location: /vi/my/home?source=app`, and so do the shortcuts. `/vi/my/...` is outside the scope. By the web app rules the installed app then shows a browser address bar, and the worker does not handle those pages, so there is no offline page. `/web/login` is outside the scope too. The test database has en, vi and id on its website. The builder followed the brief, but the brief also says the scope can never change after release. | Decide before the first release: either a wider scope (`/`, with the worker still acting only on employee pages, prefixed or not), or employee pages in the app without a language prefix. Add a test with a second language. |
| S1 | should-fix (decision) | `views/res_config_settings_views.xml:7-9`, `models/res_config_settings.py:8,12,20,22` | The customer's own administrator cannot set the name or icon. The block sits inside the Attendances settings, which need the Attendances administrator right, and the fields and the settings form need the system administrator right. Checked on `mob_p1`: the Tenant administrator role has **neither**. An HR administrator without Attendances access cannot reach it either. The guided Settings page does not offer the fields (`pb_settings/models/native_sections.py`, `employee_self_service`). The builder followed the brief ("same group as that block"), but this conflicts with owner decision OD3 ("uploaded by its administrator") and the administrator self-service rule. | The orchestrator decides who may change it and where. If it is the customer administrator: a control on the guided Settings page with its own server check, tested with that role. |
| S2 | should-fix | `static/src/worker/app_sw.js:33` | `fetch(req, { cache: "no-store" })` rebuilds the page request. Measured in headless Chrome with the real worker: the server receives `Sec-Fetch-Dest: empty`, `Sec-Fetch-Mode: same-origin` and `Referer: .../my/app-sw.js`. Without the worker it is `document` / `navigate`. `biz_access/models/idle_rule.py:75` counts a page as activity only when the destination is `document` or missing, so page loads under `/my` stop counting for "sign out when idle". That rule is off by default, and the browser's own "still here" call covers most cases. This also affects laptops. | Use plain `fetch(req)`: measured, this restores the mode and the Referer, but the destination stays `empty`. So the idle rule must also accept `Sec-Fetch-Mode: navigate` (in `biz_access`, outside this scope), or the worker must use navigation preload. Test with the idle rule on. |
| S3 | should-fix | `models/res_config_settings.py:19-22`, `controllers/app.py:60` | Settings saves to the company chosen in the company switcher. The app always uses the website's company. In a database with several companies, an administrator can save a name and icon that never appear, with no message. | Say on the setting which company the phone app uses, or save to the website's company. |
| S4 | should-fix | `controllers/app.py:97-102` | Every icon answer has `public, max-age=31536000, immutable`, also with no `v` or a wrong `v`. An address without a version can stay stale for a year. | Long cache only when `v` matches the current version; otherwise a short cache. |
| S5 | should-fix | `views/phone_app.xml:17,22` | On `/my/training` pages that have their own head tags, there are now two `theme-color` tags (`#5A4BB0` and the training page's `#1E1B2E`) and two `apple-touch-icon` tags. The brief only asked to skip the manifest link there. | On training pages, leave out our theme colour and touch icon as well. |
| N1 | note | `models/website.py:19-25,87-92` | QR picture: made in the page by the `qrcode` library, sent as a `data:` picture. There is **no route**, so nobody can ask for a code with their own text. `qrcode` is in the platform's `requirements.txt` and is already used by `pb_huddle`, `pb_training` and `biz_access`, so it is not new. It is imported at the top of the module without `external_dependencies`; if it were missing, the module would not load. | Optional: declare it in the manifest. |
| N2 | note | `models/website.py:89` | QR address: the website's domain, else the request's Host header. `mob_p1` has no domain set, so Host is used there. The card is only on a signed-in person's own page, so an attacker cannot change what another person sees. | Optional: fall back to `web.base.url` instead of Host. Check that each live website has its domain set. |
| N3 | note | `controllers/app.py:33-56,97-102` | Each public icon request decodes and resizes the picture again (about 0.13 s for 512 px locally) with no server cache. Every `/my` page also reads and hashes the full logo (`models/website.py:72-77`). | Optional: cache by version. |
| N4 | note | all public routes | Answers marked `Cache-Control: public` also carry `Set-Cookie: frontend_lang=...`. The framework adds it for visitors with no language cookie. No session cookie is set. | Optional: remove the cookie on these answers. |
| N5 | note | `phone_app.js:136-140,155-162` | "Not now", a tap outside the sheet and Escape each count as one of the three snoozes, also when the person opened the guide from the More page. | Optional: count only the automatic showings. |
| N6 | note | `models/res_config_settings.py:11-13` | A picture smaller than 512 by 512 is accepted and enlarged, with no warning. Pictures over 1024 are reduced to 1024 (tested). | Optional: a short message. |
| N7 | note | `phone_app.js:31-38`, `views/phone_app.xml:17-22` | The worker and head tags are also active on laptops, as the brief asks. Nothing new is drawn there except the scan card, but see S2. | None. |

## What is right

- **Public addresses.** They use the current website only. `?company=2&website_id=2&id=5` returned the same picture. Sizes come from a fixed list. The manifest holds only the name, colours, language, icon paths and shortcuts. A made-up Host returned the same single website, so it cannot be used to look for companies.
- **Exemption.** Exact match on six paths, not a prefix, like Huddle. `/my/app...anything` is not freed.
- **Worker, run in headless Chrome.** A dead page under `/my` shows the offline page. A 500 and a redirect to sign-in pass through. A dead page outside `/my` is untouched. A POST stays a POST. Only the offline page and four icons are stored. Old caches are deleted by our own prefix only (Node test).
- **Other pages.** Sign-out is outside the scope. Training keeps its own manifest. `/my/team/attendance` does not register the worker; the worker would only add the offline page there.
- **Install guide.** Read in code and Node tests: iPhone, iPad and Android only; not when opened from the home screen; `/my/home` only, after 1.5 s; 14 days, three times; storage in try/catch; words match the brief; the sheet has a title, focus trap, Escape and focus return.
- **Rules.** Easy English, no "Odoo", product or customer name in new strings. All new strings have vi_VN and id_ID entries. Version 19.0.1.3.0. Page lookups are wrapped, so a failure hides the feature and does not break the page. Only `pb_me_portal_website` and the report changed. The added `hr_attendance` dependency was already required through `pb_me_portal`, so it installs nothing new.

## Tests

- **Database.** `mob_p1` was dropped and rebuilt from `ts_s5_walk`: privacy notice set to `replaced`, filestore copied (587 MB). It is left in place, upgraded to 19.0.1.3.0.
- **Run 1, the builder's files as they are.** Crashed at `TestAppAssets` (M1). Result line: **0 tests**.
- **Run 2.** Same command, with a scratch copy of the module where only the base class of `TestAppAssets` was changed to `BaseCase`. The worktree was not edited. **271 tests: 16 failed, 6 errors.**
- **Already failing: 21** (15 failed, 6 errors). Same tests and same error messages as the stage 1 run (253 tests); only a record number differs in one message.
- **New: 1.** `TestEmployeeApp.test_pending_notice_still_gates_home` (M2).
- **New P2 tests.** 13 test methods: 12 pass, 1 fails, none skipped. The 5 in `TestAppAssets` pass only with the scratch change.
- **Node file.** `node --test pb_me_portal_website/tests/phone_app.test.cjs`: 4 of 4 pass, standalone. It covers the worker (what is stored, old caches, which requests it handles, offline answer) and the guide (devices, snooze, More row, Android prompt) with stand-in browser objects, not a real browser.
- **Test gaps.** No test for a second language (M3), the customer administrator role (S1), or an icon address without a version (S4).

## Requests without signing in (server on `mob_p1`, now stopped)

| Address | Status | Type | Headers and result |
|---|---|---|---|
| `/my/app.webmanifest` | 200 | `application/manifest+json` | `public, max-age=3600` |
| `/my/app-sw.js` | 200 | `text/javascript` | `Service-Worker-Allowed: /my`, `no-cache`; build 19.0.1.3.0; no `cache.put` |
| `/my/app-icon/180.png` | 200 | `image/png` | 180 x 180, `public, max-age=31536000, immutable` |
| `/my/app-icon/192.png` | 200 | `image/png` | 192 x 192, same cache |
| `/my/app-icon/512.png` | 200 | `image/png` | 512 x 512, same cache |
| `/my/app-icon/maskable-512.png` | 200 | `image/png` | 512 x 512, same cache |
| `/my/app-icon/64.png`, `/99999.png`, `/maskable-192.png` | 404 | html | |
| `/my/app-icon/..%2f..%2fetc%2fpasswd.png` | 500 | html | No file is read. Any unknown address with `..` does the same (`/xx/..%2f...` too), so it is not from this stage. |
| `/my/home` | 303 | | to `/web/login?redirect=%2Fmy%2Fhome%3F` |
| `/my/home?source=app`, Vietnamese phone | 303 | | to `/vi/my/home?source=app` (M3) |

Manifest: `id` and `scope` `/my`, `start_url` `/my/home?source=app`, `name` and `short_name` "DEMO Farms", `standalone`,
`portrait`, `#5A4BB0`, `#F5F6FA`, `lang` `en-US`, three shortcuts (Clock in, Ask for leave, Latest payslip), three icons with `?v=`.

## Not checked

- No signed-in browser walk. Not seen on screen: the scan card on the Home at 768px and wider, the install sheet at 390px, contrast, the More row, and the settings block. The QR code was not scanned with a phone.
- No real iPhone or Android install. The address bar in M3 follows from the web app rules and the redirect; it was not seen on a device.
- Vietnamese and Indonesian texts were checked in the files, not on screen.
- The live server was not touched: website domains, website languages and the idle setting there are unknown.
