# P6 review 3 — recorder kit fixes (round 3)

Audience: the builder of the recorder kit (`tools/help-video`), after `P6_REVIEW2_KIT_FIX_BRIEF.md`.

The full re-recording passed 65 of 68; `answers.read-policies` failed in en, vi and id at the check "Read opens the inline handbook PDF with the same rule" with "Read did not open a guide". A reviewer found the cause and a second fault. Fix both. Scope: `tools/help-video/**` only. Report file: append a `## Round 3` section to `tools/help-video/P6_REVIEW2_KIT_FIX_REPORT.md`. Also: the pay-run Vietnamese word stays "đợt lương" in captions (product decision this round) — check `cases/office.run-a-pay-run.js` already says so and change nothing if it does.

## Rules (unchanged, they bind this round too)

- Work only in this worktree. Do not commit, push, deploy, or touch any database or running service. The orchestrator runs upgrades, tests and recordings and sends failures back.
- White-label rule: the word "Odoo" must never appear in anything an end user can see or hear (labels, help, messages, translation msgstr, video captions, voice lines). Technical identifiers stay as they are.
- Upgrades must not overwrite stored translations wholesale. Use targeted post-migrations only, guarded on the old shipped text. Never `_update_translations`, `_load_module_terms` or `overwrite=True`.
- No absolute paths under a home directory, no passwords, no customer data in any file.
- Customer-facing text: very easy English; natural Vietnamese and Indonesian.
- Nothing customer-specific hard-coded; every change must work for every tenant.
- When a module's stored (view/data) translation changes, bump its manifest version and add or extend the targeted migration. When only code/.po terms change, a version bump is enough.
- Add or extend an offline test for each behaviour change where one is practical.
- End with a short report appended to the report file named below: per item, what changed (files), what you tested, what you could not test.

## Items

### K3-1

**Where:** `tools/help-video/kit.js`:512

**Fault:** openGuide can never see the Read request, because the employee pages' service worker answers it. The worker (pb_me_portal_website/static/src/worker/app_sw.js:31-45, scope /my or /vi/my or /id/my) calls event.respondWith(fetch(event.request)) for every in-scope GET navigation, and the new tab's /my/policies/<id>/file is one. The network fetch is then made by the worker, not the page. Playwright 1.49.1 only routes worker requests when PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS is set (node_modules/playwright-core/lib/server/chromium/crServiceWorker.js; crNetworkManager.js:450 says such page requests 'never get a requestPaused event'). The context at kit.js:93 is created with service workers allowed. Other causes ruled out from the code: the href has no query string and is already language-prefixed by the website, and the path check is unanchored; a redirect or a non-PDF reply would reject with 'Read did not return an inline PDF'; a failed tap would reject Promise.all with its own error; the route is registered before the tap; a PDF that becomes a download still makes the request. The builder only tested this with a simulated response, never against the real app. Smallest fix (not run here): (1) kit.js newContext, add `serviceWorkers: this.meta.browser?.serviceWorkers || 'allow'`; (2) answers.read-policies.js meta, add `browser: { serviceWorkers: 'block' }`. Playwright then turns register() into a no-op, which phone_app.js already tolerates, and the new tab's navigation reaches context.route. This case never needs the worker, and the alerts card is unchanged because headless already reports notifications as blocked. Do not use the experimental env flag instead: the routed request would be the worker's fetch, so isNavigationRequest() is false and the handler rejects. If the worker must stay on, drop the route: wait for the context 'page' event after the tap and read the bytes with page.request.get(url) as the old code did.

**How it shows:** Run `node run.js answers.read-policies --lang en` (or vi, id). By the time Read is tapped the worker is active and controls /my. The new tab's request goes through the worker's fetch, the context.route handler is never called, the 20-second timer rejects with 'Read did not open a guide', and the case is written as FAILED in all three languages. This is the failure seen in the current run.

**Checker's proposed fix:** In kit.js newContext add `serviceWorkers: this.meta.browser?.serviceWorkers || 'allow'`, and in cases/answers.read-policies.js meta add `browser: { serviceWorkers: 'block' }`. I checked the side effects: Playwright's block mode replaces register() with an async no-op, which phone_app.js:49 tolerates (optional call plus .catch); alerts.js check() returns at 'Notification.permission === denied' in the default headless shell before it awaits navigator.serviceWorker.ready, so nothing hangs or changes on screen; no other case sets these options. Alternative if the worker must stay on: drop the route, wait for the context 'page' event after the tap, confirm its URL equals the href, and read the bytes with page.request.get(url) as the old check did. Re-record all three languages afterwards.

**Orchestrator decision:** Fix as proposed (block the service worker for this one case through a per-case browser option). The recording must still SHOW the guide open on screen, as the round-2 kit brief asked.

### K3-2

**Where:** `tools/help-video/cases/office.add-an-employee.js`:77

**Fault:** The video now jumps from 'Contract and pay' (step 3) to 'Welcome and first day' (step 6) with no instruction. The old caption 'Open {ui:Welcome and first day}. Leave sign-in set to {ui:Not yet}.' was cut to 'Leave sign-in set to {ui:Not yet}.', and the step is opened between captions by welcomeStep.press('Enter') with no pointer movement or outline on the rail. The label returned by office.labels(welcomeStep ...) is now discarded.

**How it shows:** A viewer following along has just typed the wage on 'Contract and pay'. The picture silently changes to another step and the next caption says to leave sign-in on 'Not yet', a choice that is not on their screen. No caption or pointer shows that they must click 'Welcome and first day' in the left rail. Applies to the en and vi pictures and all three voices.

**Checker's proposed fix:** Keep the K1 timing fix but put the instruction and the visible click back: keep `const title = await office.labels(...)`, say `Open {ui:${title.en}}. Leave sign-in set to {ui:Not yet}.` (vi: `Mở {ui:${title.vi}}. Giữ lựa chọn {ui:Chưa} cho tài khoản đăng nhập.`, id: `Buka {ui:${title.id}}. Biarkan pilihan akun masuk tetap di {ui:Belum}.`), then at the start of that caption use the real pointer click `await kit.tap(welcomeStep)` instead of press('Enter'), settle and assert 'Not yet', and outline it for the rest of the caption with `kit.highlight(later, { preoutline: true })`. If the two actions do not fit one caption slot under the 'target visible from the first third' rule, add the sentence 'Then open {ui:Welcome and first day}.' with kit.tap(welcomeStep) to the end of the wage caption instead. Update the caption count/expectations in test/office.js and test/captions.js if they change.

**Orchestrator decision:** Fix as proposed; keep the round-2 rule that a caption's target is on screen from the first third of the caption.
