# MOBILEAPP P2 fix round 1

Read `MOBILEAPP_P2_CHECK.md` fully (file:line evidence for every item), then `MOBILEAPP_P2_HANDOVER.md`, the ledger
rules R1-R12 and `MOBILEAPP_P2_REPORT.md` (the first builder's notes). The P2 work is uncommitted in this folder.
Fix the items below here. Do not commit, push or deploy.

1. M1 MUST. `TestAppAssets` must not abort the test run: use the platform's test base classes (see how
   `pb_me_portal_website/tests/test_phone_shell.py` is written) with the usual `@tagged('post_install', '-at_install')`.
2. M2 MUST. The three public asset paths (manifest, worker, icons) must also pass while a privacy notice is pending.
   The privacy check lives in `pb_me_privacy` and wins because it loads later. You may make the smallest change in
   `pb_me_privacy` needed (an exact-path exemption hook that pb_me_portal_website fills, or the exact paths
   themselves), bump its version, and keep `test_pending_notice_still_gates_home` and every personal page gated.
   Exact matches only, never a prefix.
3. M3 MUST (orchestrator decision). Languages. The scope cannot be `/my` alone because a second-language user is
   sent to `/<lang>/my/...`. Make the app per language prefix:
   - The manifest is served for the page's language prefix: the head tag on a page under `/<code>/my/...` links
     `/<code>/my/app.webmanifest`; that manifest has `id`, `scope` = `/<code>/my`, `start_url` =
     `/<code>/my/home?source=app`, shortcuts with the same prefix, `lang` = that language. Pages with no prefix
     (default language) keep `/my`. Only installed website languages are accepted; anything else 404.
   - The worker is registered with scope = the current prefix + `/my`; the worker route answers under the prefix too
     (or one route with `Service-Worker-Allowed: /` and the scope passed at registration — choose the safer one and
     say why; the worker must still act ONLY on navigations whose path, with an installed language prefix removed,
     starts with `/my`).
   - Icons stay at one un-prefixed address.
   - The desktop scan card and the install guide use the current prefix.
   - Tests: default language and a second installed language (activate one in the test like `test_phone_shell.py`
     does) each get a consistent id / scope / start URL / head tag; a made-up prefix is refused.
   - Keep the code comment that scope and start URL must never change after release.
4. S1 (orchestrator decision; owner decision OD3 says the company's own administrator uploads the icon). The
   customer's Tenant administrator role must be able to set "Name under the icon" and "Icon picture" from a screen
   they can already open. Find where that role edits company-level things today (look for the Tenant administrator
   group in pb_tenancy / pb_tenants / biz_access and the guided Settings page the check file mentions; the company
   logo is the nearest neighbour). Put the two fields there in the Payobook look, saved through a method that
   checks that role (or system administrator) and writes with `sudo()` to the WEBSITE's company only. Keep the
   existing Settings block too if it is harmless, or remove it if it would be a second, confusing place. Test: the
   Tenant administrator can save and re-open; a normal employee cannot.
5. S2. The worker must not change how a page request looks to the server: for navigations call `fetch(event.request)`
   unchanged (no rebuilt request, no custom cache mode) and only catch a network failure to answer with the offline
   page. Add a Node test that the request object is passed through.
6. S3. Always save and read the name and icon on the website's company; show a short line under the fields when the
   database has more than one company: "This is used for {company name}, the company of your employee website."
7. S4. Long immutable caching for icons only when `v` equals the current version; otherwise `max-age=300`.
8. S5. On `/my/training*` pages leave out our theme colour and touch icon as well as the manifest link.
9. Test database note: build from `ts_s5_walk` (ledger T5). Update vi_VN / id_ID for any new string.

Append a "Fix round 1" section (200 words or fewer) to `MOBILEAPP_P2_REPORT.md`: what changed, what ran, choices taken.
