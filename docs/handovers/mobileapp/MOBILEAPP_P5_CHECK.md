# MOBILEAPP P5 independent check (hidden pay, titles, back arrow, lesson, 30-day sign-in)

Checked 23 Dec 2026 against the uncommitted diff in the `mobileapp` worktree (HEAD 2f405c79a).
Verdict: **send back, for one patch.** The four Codex parts work and the 30-day switch is safe: only administrators can change it.
Two things must be fixed. On a server with several databases the 30-day sign-in still ends after 7 days, and the new lesson
pushes PayAI's material for Payslips over its size limit. The patch at the end fixes M1, M2, S1 and S2, and was tested.

## Findings

| # | Level | Where | What is wrong, and the proof | Fix |
|---|---|---|---|---|
| M1 | must-fix | `pb_me_portal_website/models/res_company.py:35-44`; core `odoo/http.py:1069`, `base/models/ir_http.py:405` | **The 30 days do not hold when databases share a server.** All databases keep sign-ins in one folder. The daily clean-up of each database deletes every file older than its own limit, whoever owns it. Reproduced with two databases on one data folder: switch on, sign-in unused for 8 days. Own clean-up: kept. Clean-up of the other database (7 days): deleted, next page goes to sign-in. The live server runs several databases as one service, so there the switch would do nothing after day 7. | In `biz_access`, each database cleans only its own sign-ins. In the patch. It must be released to **every** database on the server; one without it still deletes the others' files. |
| M2 | must-fix | `pb_learn/static/content/learn_content.json:11072` | **The lesson makes PayAI lose its column help on Payslips.** The material for one screen may be 44,000 characters. Payslips had 43,996 before. The lesson makes it 45,191 (Vietnamese) and 44,680 (English), so the whole columns part is dropped. Two tests that pass on HEAD now fail: `TestExplainScreen.test_04b...` and `test_04d...`. | List the lesson under `employees` only. In the patch. A question about it is then answered on Employees, no longer on Payslips. The other way is to raise `_CORPUS_CAP` (`learn_intent.py:279`), which makes each PayAI question larger. Payslips has 4 characters left either way. |
| S1 | should-fix | `pay_amounts.js:14`, `portal_templates.xml:336` | **On a slow first opening the pay is readable for about 20 seconds.** Hiding starts only when the page scripts have loaded. Slow 4G, nothing stored: amounts shown from 8.9 s to 29.2 s. Fast connection: for about one frame. The brief asked for hiding "on start", so this follows its letter. When the button arrives it also pushes the page down by about 60px. | A small script in the page hides before the first paint. If the page scripts never start, the amounts return after 30 seconds. In the patch: never visible in both runs. |
| S2 | should-fix | `pay_amounts.js:4` | **The choice passes to the next person on a shared phone.** Person A taps Show amounts and signs out, person B signs in without closing the app: B's pay is shown at once. Reproduced with two people. | Remember the choice per person. In the patch. |
| S3 | should-fix, follow-up | 9 modules outside the brief | **15 employee page titles still say "(ESS)".** `pb_ask_hr` (4), `pb_onboarding` (3: My Journey, My Buddy, Organisation chart), `pb_hiring` (2), `pb_assets`, `pb_comp_ben`, `pb_goals`, `pb_offboarding`, `pb_pip`, `pb_rnr`. The brief named only `pb_me_*` and `pb_ess_workforce`, so the builder is not at fault. | Take "(ESS)" out of each `<template name=...>` and add a title line as here. Nine version bumps, so not in the patch. |
| N1 | note | `/my/pay` (`pb_pay`), `/my/compensation` (`pb_comp_ben`) | Not covered, as the brief names three pages. `/my/pay` shows salary figures openly on a phone, and the Home pay card links to it ("Explain my pay"). | Decision 1. |
| N2 | note | lesson | Learn is a back-office screen. A person with only an employee login cannot open the lesson. HR can. | Decision 2. |
| N3 | note | `alerts_setting.xml` | The words are true, but do not say that "Sign-out when idle" still wins when it is on. If an operator set another length by hand, the switch shows Off and pressing it replaces that value. | Optional. |
| N4 | note | three new `id_ID.po` | Correct header and language code, and they load. They hold only the page titles (3, 1 and 4 lines; Vietnamese has 42, 100 and 191). The title is Indonesian, most of the page is not. | Later. |
| N5 | note | `test_phone_polish_source.py` | Both tests read the template text only. They do not open a page, and the title test cannot see S3. | Fine with the Node tests. |
| N6 | note | `learn_content.json` | The file says it is generated. The lesson was added by hand, as the brief asked. Running the old generator would drop it. The ledger does not mention this. | Add a trap line. |
| N7 | note | old | `/my/security` is titled "portal_my_security"; Home and More are both "My Portal". Not from this stage. | Later. |

## Acceptance

| Item | Result | Proof |
|---|---|---|
| 1 Upgrade | Done | All 12 modules together, exit 0, no error or traceback, all views load. Each version is higher (list below). |
| 2 Tests | Problem (M2) | See Tests. |
| 3 Titles | Partly (S3) | About 55 `/my` pages fetched for each of two people. Every page of the 10 modules in the brief is clean, and 28 pages read correctly in Vietnamese and Indonesian. No xpath points at an old title. The old titles were never translatable, so no translation is left over. No menu or action changed. |
| 4 Hidden pay | Done (S1, S2, N1) | See Phone. |
| 5 Back arrow | Done | See Phone. Node tests cover both branches. |
| 6 Lesson | Partly (M2, N2) | Valid file, same shape as its neighbours, English and Vietnamese, unique key, correct version stamp. Every label matches the screen in both languages (More, Put on home screen, Clock in, Show amounts, Turn on). Nothing untrue: it says to open the app with signal within 24 hours. The iPhone and Android steps are in the app's own guide, and the lesson points there. |
| 7 30-day switch | Partly (M1) | See Security. |
| 8 Words | Done | No "Odoo" in any new text or translation. All 24 `.po` files parse, with no empty, doubtful or double entries. |
| 9 Regression | Done | Clock in and out over HTTP, one closed row. `/my/home`, `/my/more`, `/my/alerts`, `/my/payslips`, `/my/work/leave`, manifest, worker and icon answer 200. Signed-out `/my` goes to sign-in. |
| 10 Extras, leftovers | Done | No debug code, nothing unrequested. |

**Modules touched, all within the brief:** pb_ess_workforce 19.0.1.9.1, pb_learn 19.0.20.13.55, pb_me_details 19.0.1.0.4,
pb_me_expense 19.0.1.2.3, pb_me_letters 19.0.1.0.1, pb_me_portal 19.0.3.12.2, pb_me_portal_comm 19.0.1.2.2,
pb_me_portal_website 19.0.1.5.2, pb_me_privacy 19.0.1.0.2, pb_me_project_time 19.0.1.0.1, pb_me_team 19.0.1.2.8, pb_me_trip 19.0.1.1.2.
Nine of them have only titles, translations and a version. The patch adds `biz_access` 19.0.1.14.6.

## Phone (real pages in Chromium, 390px)

- Home, payslip list and payslip page start with dots and one "Show amounts" button. No amount is on the screen; the small pay bars on
  Home are hidden too. The real amounts are still in the page source, which is fine.
- Tap shows, a second tap hides. The choice follows to the next page. A newly opened app starts hidden.
- It goes by screen width: 767px hides, 768px shows. An installed app on a wide tablet therefore shows amounts, as the brief says.
- Desktop at 1280px: amounts and bars visible, no button. Without JavaScript: amounts visible, no button.
- Keyboard reaches the button, the 2px focus ring shows, Enter works, focus stays. A screen reader hears "Amount hidden". Height 44px.
- Card heights are equal when hidden and shown. No sideways scroll at 320, 360 and 390px. No script errors, also with no payslips.
- Back arrow: list to payslip and back; Home to Profile and back; two steps back; after a reload: all correct. Typed address, link from
  another site, new tab: goes to More. It is the app's own arrow, so it does not need a browser back button.

## Security of the 30-day switch (`POST /web/dataset/call_kw/pb.settings/save_phone_app`, real sessions)

| Who and what | Answer |
|---|---|
| Employee, HR manager, company editor: `["long_signin", true]` and `false` | `AccessError` "Only an administrator can change this."; nothing written |
| The same three: `ir.config_parameter.set_param` | `AccessError` |
| The same three: `_pbme_signin_seconds` | `AccessError`, private |
| Company editor reads the company page | `phone_app` is `false` |
| Signed out | session expired (code 100) |
| Tenant administrator, system administrator: `true` | saved, value 2592000 |
| Both: `false` | value removed |
| Both: `1`, `0`, `"true"`, `"1"`, `null`, `[]`, `{}`, `2592000`, `999999999`, `-1` | `UserError`, value unchanged |
| Both: field `sessions.max_inactivity_seconds`, `biz_access.idle_minutes`, `web.base.url`, `"long_signin "`, `null`, a list | `UserError`; every other system value unchanged |

- Cookie on a fresh sign-in: `Max-Age=604800` when off, `Max-Age=2592000` when on, `604800` again after off.
- Server side, one database: on, 8 days unused is kept and 31 days is removed. Off, 8 days is removed.
- Idle rule at 15 minutes with the 30 days on: 10 minutes away stays signed in, 18 minutes away goes to sign-in. The idle rule wins.
- On screen (system administrator, 1280px): the switch shows, saves, says "Saved", and the value is written.

## Tests

| Run | Tests | Failed | Errors |
|---|---|---|---|
| The 12 changed modules, this diff | 950 | 59 | 10 |
| The same on a clean HEAD copy | 947 | 58 | 10 |
| With the patch: pb_me_portal, pb_me_portal_website, sign-in rules of biz_access | 182 | 10 | 4 |
| With the patch: pb_learn | 465 | 15 | 5 |

- **New: 2, both M2.** `TestExplainScreen.test_04b_the_sections_are_ordered_by_answer_value`, `test_04d_the_widest_screen_fits_the_shipped_cap`.
- **Old: 67**, each fails by the same name on HEAD. By class: `TestAnchorRegistry` 3, `TestAssets`, `TestBundle`, `TestCoach` 3, `TestComposer`,
  `TestFeatureGate` 4, `TestLearnrevP2`, `TestLearnrevP4`, `TestLearnrevP5b`, `TestPlainwordsP1`, `TestE3ProjectTime` 6, `TestE3ProjectTimePages` 3,
  `TestEmployeeLoginPages` 4, `TestExpensePages` 2, `TestMeHome`, `TestMeHomeCards`, `TestMeHomeCardsPage`, `TestMeHomePage` 2, `TestMeHomeSource`,
  `TestMeTripPages` 3, `TestMyRequestsPage`, `TestMyTeamPages`, `TestPbMePortal`, `TestPbmeTopbarPage`, `TestPoGate`, `TestPortalOnlyDoors`,
  `TestS6MergeHomeInboxPayai`, `TestS6aDetailsPortal`, `TestS6aPrivacy` 4, `TestS6aPrivacyDoor` 3, `TestT3bClockPages` 3, `TestT3bPoGate`,
  `TestTripPoGate` 2, `TestWdgapQf3` 3, `TestWdgapQf3Team`, `TestWf2p6cAskAgainHttp`.
- `TestMyTeamFacts.test_mt10_hours_from_clock_ins` failed on HEAD and passed here. Cause not looked at.
- With the patch: no name outside the old list, and both M2 tests pass. Four pb_learn tests first failed only because my scratch folder
  lacked neighbour modules. Run again with them present, the classes passed: 84 of 84.
- The new tests all ran and passed; none was skipped. Node: 41 of 41, and 5 of 5 for the patched amounts test.

## Decisions for the owner

1. "Your pay, explained" and "My Pay Package" also show salary. Should they hide amounts on a phone too?
2. Employees with only an employee login cannot open Learn. Should this lesson also be linked from their More page?
3. Fifteen more employee pages say "(ESS)" in the browser tab. Clean them before the release, or later?

## Not checked

- A real phone, an iPhone, the installed app, and the phone browser's own Back when it brings back a kept page.
- The switch on screen as a Tenant administrator. My test login had only that role and did not see "Your company"; its saves were tested over HTTP.
- The live server. That its databases share one folder comes from the repository notes and the single service, not from looking.
- Vietnamese and Indonesian wording by a native reader.

## Tested patch

Passes `git apply --check` on this worktree.

```diff
--- a/biz_access/__manifest__.py
+++ b/biz_access/__manifest__.py
@@ -92,7 +92,7 @@
 pbim tokens only, `.pbva-*` class names, Lucide icons through the shared `ic()`
 registry, flat fills, one accent. No emoji.
 """,
-    'version': '19.0.1.14.5',
+    'version': '19.0.1.14.6',
     'category': 'Administration',
     'license': 'LGPL-3',
     'author': 'Biztinct',
--- a/biz_access/models/ir_http.py
+++ b/biz_access/models/ir_http.py
@@ -16,13 +16,17 @@
 Every door FAILS OPEN and says so in the log: a door that cannot decide never
 blocks the page, and never takes a database down.
 """
+import contextlib
+import glob
 import logging
+import os
+import time
 
 import werkzeug
 from werkzeug.urls import url_encode
 
 from odoo import api, models
-from odoo.http import request, root
+from odoo.http import get_session_max_inactivity, request, root
 
 from . import idle_rule, two_step_rule
 
@@ -30,6 +34,8 @@
 
 DOOR = '/biz_access/first-password'
 TWO_STEP_DOOR = '/web/two-step'
+#: No database keeps a session file longer than this (the 30-day sign-in choice).
+OLDEST_SESSION = 30 * 24 * 60 * 60
 OPEN_PREFIXES = (
     DOOR,
     TWO_STEP_DOOR,
@@ -54,6 +60,29 @@
 class IrHttp(models.AbstractModel):
     _inherit = 'ir.http'
 
+    # ------------------------------------------------------- old session files
+    @api.autovacuum
+    def _gc_sessions(self):
+        """Clean up this database's own old sessions, not its neighbours'.
+
+        All databases of one server keep their sessions in one folder, and the
+        standard clean-up removes every file older than THIS database's limit.
+        A database with 7 days would then end the 30-day sign-ins of another."""
+        if os.getenv('ODOO_SKIP_GC_SESSIONS'):
+            return
+        store, now = root.session_store, time.time()
+        limit = get_session_max_inactivity(self.env)
+        for path in glob.iglob(os.path.join(store.path, '*', '*')):
+            with contextlib.suppress(OSError, ValueError):
+                age = now - os.path.getmtime(path)
+                if age <= min(limit, OLDEST_SESSION):
+                    continue
+                if age <= max(limit, OLDEST_SESSION):
+                    owner = store.get(os.path.basename(path)).get('db')
+                    if owner and (owner != self.env.cr.dbname or age <= limit):
+                        continue
+                os.unlink(path)
+
     # ------------------------------------------------------------ idle check
     @classmethod
     def _authenticate(cls, endpoint):
--- a/biz_access/tests/test_wdgap_qf5_idle.py
+++ b/biz_access/tests/test_wdgap_qf5_idle.py
@@ -1,5 +1,6 @@
 # -*- coding: utf-8 -*-
 """WDGAP QF5 B — sign people out after N minutes without activity (cases 1, 12-14)."""
+import os
 import time
 from unittest.mock import patch
 
@@ -7,7 +8,7 @@
 from odoo.tests import tagged
 from odoo.tests.common import JsonRpcException
 
-from odoo.addons.biz_access.models import idle_rule
+from odoo.addons.biz_access.models import idle_rule, ir_http
 
 from .test_wdgap_qf5_two_step import Qf5Case
 
@@ -46,6 +47,22 @@
         self.assertIn('/web/login', response.headers.get('Location', ''))
         self.assertFalse(self.stored().get('uid'))
 
+    # ------------------------------------------- old session files, one folder
+    def test_00_cleanup_leaves_other_databases_alone(self):
+        day, store = 24 * 60 * MIN, odoo.http.root.session_store
+        for db, days, kept in ((self.env.cr.dbname, 8, False), ('another_db', 8, True),
+                               ('another_db', 31, False), (self.env.cr.dbname, 6, True)):
+            session = store.new()
+            session.db = db
+            store.save(session)
+            path = store.get_session_filename(session.sid)
+            self.addCleanup(lambda path=path: os.path.exists(path) and os.unlink(path))
+            old = time.time() - days * day
+            os.utime(path, (old, old))
+            with patch.object(ir_http.glob, 'iglob', return_value=[path]):
+                self.env['ir.http']._gc_sessions()
+            self.assertEqual(os.path.exists(path), kept, (db, days))
+
     # ------------------------------------------------------------------ 1
     def test_01_off_by_default(self):
         self.sign_in(self.plain, pb_last_active=int(time.time()) - 600 * MIN)
--- a/pb_me_portal/static/src/interactions/pay_amounts.js
+++ b/pb_me_portal/static/src/interactions/pay_amounts.js
@@ -1,7 +1,8 @@
 import { Interaction } from "@web/public/interaction";
 import { registry } from "@web/core/registry";
 
-const STORAGE_KEY = "pbme.showAmounts";
+// One choice per person: two people can use one phone in the same session.
+const STORAGE_KEY = "pbme.showAmounts." + (document.querySelector("#wrapwrap")?.dataset.pbmeUser || "");
 
 export class PbMePayAmounts extends Interaction {
     static selector = "[data-pbme-pay-page]";
@@ -30,6 +31,7 @@
             this.button.hidden = true;
         });
         refresh();
+        document.documentElement.classList.remove("pbme-pay-wait");
     }
 
     toggle() {
--- a/pb_me_portal/static/src/scss/phone_home.scss
+++ b/pb_me_portal/static/src/scss/phone_home.scss
@@ -186,3 +186,11 @@
         .pbme-bars, .pbme-bars-x { visibility: hidden; }
     }
 }
+
+// Before the interaction starts on a phone (set by a small script in the page).
+.pbme-pay-wait [data-pbme-pay-page] {
+    [data-pbme-amount] > .pbme-amount-real { display: none; }
+    [data-pbme-amount] > .pbme-amount-mask[hidden] { display: inline !important; }
+    .pbme-bars, .pbme-bars-x { visibility: hidden; }
+    &:has([data-pbme-amount]) .pbme-amount-toggle[hidden] { display: inline-flex !important; }
+}
--- a/pb_me_portal/tests/pay_amounts.test.cjs
+++ b/pb_me_portal/tests/pay_amounts.test.cjs
@@ -11,7 +11,7 @@
     };
 }
 
-function page({ phone = true, storage = new Map(), blocked = false, empty = false } = {}) {
+function page({ phone = true, storage = new Map(), blocked = false, empty = false, user = "7" } = {}) {
     const real = element(), mask = element(), show = element(), hide = element();
     const button = Object.assign(element(), { hidden: true, querySelector: sel => ({
         ".pbme-amount-show": show, ".pbme-amount-hide": hide,
@@ -29,6 +29,10 @@
         Interaction: class { registerCleanup(cb) { cleanup = cb; } },
         registry: { category: () => ({ add() {} }) },
         window: { matchMedia: () => media },
+        document: {
+            querySelector: () => ({ dataset: { pbmeUser: user } }),
+            documentElement: { classList: { remove() {} } },
+        },
         sessionStorage: {
             getItem(key) { if (blocked) throw Error(); return storage.get(key); },
             setItem(key, value) { if (blocked) throw Error(); storage.set(key, value); },
@@ -81,6 +85,13 @@
     assert.equal(page().real.hidden, true);
 });
 
+test("another person on the same phone starts hidden", () => {
+    const p = page();
+    p.app.toggle();
+    assert.equal(page({ storage: p.storage }).real.hidden, false);
+    assert.equal(page({ storage: p.storage, user: "8" }).real.hidden, true);
+});
+
 test("desktop and resizing keep values visible at 768px and restore phone choice", () => {
     const p = page({ phone: false });
     assert.equal(p.real.hidden, false);
--- a/pb_me_portal/views/portal_templates.xml
+++ b/pb_me_portal/views/portal_templates.xml
@@ -338,6 +338,17 @@
       <span class="pbme-amount-show"><t t-call="pb_me_portal.ess_icon"><t t-set="icon" t-value="'eye'"/></t> Show amounts</span>
       <span class="pbme-amount-hide" hidden="hidden"><t t-call="pb_me_portal.ess_icon"><t t-set="icon" t-value="'eye-off'"/></t> Hide amounts</span>
     </button>
+    <!-- Hide the amounts before the first paint. The interaction takes over when
+         it starts; if it never does, the amounts come back after 30 seconds. -->
+    <script>
+      (function (root) {
+        var user = document.getElementById("wrapwrap"), shown;
+        try { shown = sessionStorage.getItem("pbme.showAmounts." + (user &amp;&amp; user.dataset.pbmeUser || "")); } catch (e) {}
+        if (shown === "1" || !matchMedia("(max-width: 767.98px)").matches) return;
+        root.classList.add("pbme-pay-wait");
+        setTimeout(function () { root.classList.remove("pbme-pay-wait"); }, 30000);
+      })(document.documentElement);
+    </script>
   </template>
 
   <template id="pbme_amount_mask" name="Hidden pay amount">
--- a/pb_learn/static/content/learn_content.json
+++ b/pb_learn/static/content/learn_content.json
@@ -11069,7 +11069,7 @@
         "Dùng các trang nhân viên trên điện thoại"
       ],
       "practice_key": "",
-      "screens": "payslips,employees",
+      "screens": "employees",
       "show_me": [],
       "simpler": "",
       "try": "",
@@ -47153,5 +47153,5 @@
       }
     }
   ],
-  "version": "234ff784801a"
+  "version": "130c98054148"
 }
```
