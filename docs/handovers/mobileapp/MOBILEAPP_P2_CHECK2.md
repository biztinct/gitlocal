# MOBILEAPP P2 independent check, round 2

Checked 22 Dec 2026 against the uncommitted diff in the `mobileapp` worktree (HEAD 2e0964a91), after fix round 1.
Verdict: **send back, for one line in a test**. No fault was found in the product code of the nine items.
Paths are under `pb_me_portal_website/` unless another module is named.

## Findings

| # | Severity | Where | Evidence | What "done" looks like |
|---|---|---|---|---|
| M1 | must-fix | `tests/test_phone_app.py:337-338,345` | `TestEmployeeApp.test_tenant_admin_phone_settings` ends in `TypeError: 'bool' object is not subscriptable`. The test adds `role.membership_group_id` to the user, but that group is only created on first use (`biz_access/models/role_assignments.py:260-264`). It is empty for every role in `ts_s5_walk`, so the user is not a Tenant administrator and `phone_app` is `False`. The product is right: with `role._ensure_membership_group()` added before line 337 in a scratch copy, all 16 P2 tests pass. | Add that call to the test. All 16 pass on a fresh `ts_s5_walk` copy. |
| S1 | should-fix (decision, outside the three modules) | `biz_access/models/idle_rule.py:75` with `static/src/worker/app_sw.js:35` | Item 5 is done as asked, but round 1's S2 is only partly solved. Real Chrome with the real worker: page loads now arrive with `Sec-Fetch-Mode: navigate` and the right Referer, but `Sec-Fetch-Dest: empty`. `is_page_navigation` accepts only `document` or a missing value. With "sign out when idle" on, page loads under `/my` do not count as activity. The rule is off by default. | The idle rule also accepts `Sec-Fetch-Mode: navigate`, with a test. Or the orchestrator accepts the gap and logs it. |
| S2 | should-fix (decision before the first release) | `controllers/app.py:88-91`, `models/website.py:79-83` | The default-language app has scope `/my`. If the language cookie is another language, or there is none and the phone is Vietnamese, `/my/home?source=app` answers 303 to `/vi/my/home?source=app`, outside that scope. This happens when a person installs in English and later switches language in the app. It could also happen if the installed app starts without the browser's cookies (not tested on a device). The page still works; by the web app rules an address bar would show. `/vi/my` has no such problem: its prefix always wins. This follows from the fix brief, not from a builder error, and the start address cannot change after release. | The orchestrator accepts it knowingly, or picks another rule before release. |
| N1 | note | `controllers/app.py:66-68`, `models/ir_http.py:22-23` | The default language's own code also answers: `/en/my/app.webmanifest` and `/en/my/app-sw.js` give 200 with scope `/en/my`, while its pages redirect to `/my`. No page links to them and they reveal nothing. | Optional: leave out the default language. |
| N2 | note | `static/src/worker/app_sw.js:5-7,24` | The workers for `/my` and `/vi/my` share one store name. After an icon or version change, the first to update deletes the store the other still uses. Until that one updates, its pages show the browser's own error when offline. Read from the code, not reproduced. | Optional: put the scope in the store name. |
| N3 | note | `pb_settings/models/inplace_settings.py:94-95` | The name has no length limit: 5,000 letters were saved. The neighbouring company fields stop at 256. | Optional: the same cap. |
| N4 | note | `pb_settings/models/inplace_settings.py:103` | A new phone name or icon leaves no line in the change history. The company name and logo do. | Optional: log it like the logo. |
| N5 | note | `pb_settings/static/src/xml/settings_inplace.xml:56` | The heading "Employee phone app" shows at 15px. The shared label style is 11px. | Optional: match it. |

Round 1 notes N1 to N5 (QR library not declared, Host used when no domain is set, icons redrawn on each request,
language cookie on public answers, every close counts as a snooze) still apply. They were not in the fix brief.

## The nine fix items

| Item | Result | Evidence |
|---|---|---|
| 1 Test base class | Done | `tests/test_phone_app.py:34-35`: `BaseCase`, `post_install`, `-at_install`. The run completes and each test runs once. |
| 2 Privacy | Done | `pb_me_privacy/models/ir_http.py:74-78` asks `models/ir_http.py:15-23`: a fixed set of six paths, or an exact `my/app.webmanifest` / `my/app-sw.js` after a language code of this website. No prefix match and no regex. It uses the request path only, never the query. The test passes: assets 200, `/my/home`, `/my/account` and `/my/more` still go to the notice. |
| 3 Languages | Done (see S2, N1) | Id, scope, start address, shortcuts, head tag, QR code and worker scope agree for en, vi and id. Made-up prefixes give 404. Chrome refused every wider or sideways registration tried: `/vi/my` worker for `/`, `/my`, `/vi`; `/my` worker for `/`, `/vi/my`. Separate worker addresses are the safer choice. Each script holds only the build number and icon version. The "never change" comment is kept. |
| 4 Settings | Done (test: M1) | `pb_settings/models/inplace_settings.py:64-104`. See "Who can change it". |
| 5 Worker requests | Done (see S1) | `app_sw.js:35` is `fetch(event.request)`. The Node test checks it is the same object. In Chrome a 500 and a redirect to sign-in pass through, a dead page shows the offline page, and a page outside the scope is untouched. |
| 6 Website's company | Done | Reads and writes use the website's company and ignore the caller's company and website context. The line under the fields shows with several companies. |
| 7 Icon caching | Done | See the header table. |
| 8 Training pages | Done | `views/phone_app.xml:5-22`. The test passes with the training module installed. |
| 9 Test database, translations | Done | Built from `ts_s5_walk`. Every new string has vi_VN and id_ID text, and the pb_settings ones are in the `.pot`. No duplicates, no empty entries, `%s` counts match. |

**Who can change it** (real calls over HTTP on a throwaway copy)
- An employee, and an HR manager who also holds the company editor right, were refused on `save_phone_app` (name, icon,
  other field names, forged company context), on a direct write or read of the company field, and on the company page's
  own save. `_phone_app` cannot be called remotely.
- A Tenant administrator who is not a system administrator can save and re-open. `currency_id`, `pbme_app_name`, a list,
  a number and `None` as field or value were all refused. So were SVG, GIF, a broken PNG and a 9000 x 9000 picture.
- A name with HTML, `&` and `%s` shows as plain text.

**Settings screen in Chrome** (Tenant administrator, 1280px and 390px): the block sits under Logo in the same style, with
no overflow. Save, Undo, upload and "Use the company logo" work, with no console errors. The other changes to that
screen only add to it. Version is 19.0.1.22.6.

**Whole diff again:** only the three modules and the reports changed. No "Odoo" or customer name in new strings, and the
English is simple. On desktop only the scan card is new. No new 500.

## Tests

- **Databases.** `mob_p1` and `mob_base2` were both built from `ts_s5_walk`, privacy notice set to `replaced`, filestore
  copied. The baseline ran the same command on a clean worktree at 2e0964a91.

| Run | Tests | Failed | Errors |
|---|---|---|---|
| `mob_p1`, with the diff | 490 | 30 | 8 |
| `mob_base2`, HEAD | 474 | 30 | 7 |

- **New: 1**, M1 above. **Old: 37**, same tests and same errors on both: 21 in the first three modules (the known list),
  7 in `pb_me_privacy`, 9 in `pb_settings`.
- **P2 tests: 16.** 15 pass, 1 errors, none skipped. With the one-line change in a scratch copy: 16 of 16.
- **The builder's claim is true.** The `pb_settings` translation tests that fail also fail on HEAD, for the same missing
  older strings: `test_t5_translations_icons_and_no_emoji`, `test_t8_words_translations_icons`,
  `test_t10_words_icons_translations_and_refs`, `test_f4_every_screen_word_is_in_the_vietnamese_browser_catalogue`,
  `test_t1_every_entry_readable`. That is more than the two mentioned.
- **Node:** 6 of 6 pass.

## Requests without signing in (server on `mob_p1`, now stopped)

The website already has en (default), vi and id, so no language had to be switched on.

| Address | Result |
|---|---|
| `/my/app.webmanifest`, `/vi/...`, `/id/...` | 200, `application/manifest+json`; id and scope `/my`, `/vi/my`, `/id/my`; shortcuts translated |
| `/my/app-sw.js`, `/vi/...`, `/id/...` | 200, `text/javascript`, `no-cache`, `Service-Worker-Allowed` equal to its own scope |
| `/made-up/my/...`, `/fr/my/...`, `/vi_VN/my/...`, `/VI/my/...` (both files) | 404 |
| `/my/app-icon/180`, `192`, `512`, `maskable-512` `.png` | 200, `image/png` |
| `/my/app-icon/64`, `99999`, `maskable-192` `.png`; `/vi/my/app-icon/180.png` | 404 |
| `/my/home`, `/my/more`, `/vi/my/home`, `//my/home` | 303 to sign-in |
| `/my//home` | 308 to `/my/home` |
| `/my/app-icon/192.png/../home`, `/vi/my/app.webmanifest/../home` | 500 error page, no personal content. `/xx/../home` does the same, so it is not from this stage. |
| `/xx/my/app.webmanifest/anything`, `/vi/my/app.webmanifest/anything` | 404 |
| `/my/app.webmanifest/`, `/my/app-sw.js/` | 301 to the address without the slash |
| `/my/app.webmanifest?next=/my/home` | 200, the manifest only |
| `/my/home?x=/my/app.webmanifest` | 303 to sign-in |
| `/my/app-icon/192.png?company=542&website_id=2` | the same picture as without |
| Any of these files with a `vi_VN` or `en_US` language cookie | the cookie is not changed |

| Icon address | `Cache-Control` |
|---|---|
| right `v` | `public, max-age=31536000, immutable` |
| wrong `v`, no `v`, empty `v`, two `v` | `public, max-age=300` |

## Not checked

- No real iPhone or Android: installing, the address bar in S2, whether an installed app keeps the browser's cookies.
- The QR code was drawn and points to the right address, but was not scanned with a phone.
- The path tricks were sent without signing in. Signed in with a notice pending, only the paths in the test were tried.
- No colour contrast measurement and no pixel comparison of the desktop Home with the old one.
- The idle rule was not switched on; S1 comes from the measured headers and the code.
- The live server was not touched, so its website languages and domains are unknown.

`mob_p1` is left in place on the current code. `mob_base2`, its worktree and all pictures were removed.
