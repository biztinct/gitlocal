# HUDDLE — verified code facts (do not re-derive)

Verified 2026-12-03 against `origin/19.1` at `6a6196ab3` and core source at `/Users/adity/odoo19/odoo`
(`c50a4e05`, 2026-09-12). Paths are relative to the repo root unless they start with `/`. If a line
number has drifted, search for the quoted name; if a *fact* is wrong, say so in the report.

**Standing warning:** the repo's copies of standard addons are older than the server's. For any core
API read `/Users/adity/odoo19/odoo/...` (ledger G1).

---

## 1. AI layer — reuse `pb_payroll_ai_insights`

There is no module named pb_coach, onechat or pb_payai. The one shared AI layer is
`pb_payroll_ai_insights`; every newer AI feature goes through it.

### 1.1 Providers (`pb_payroll_ai_insights/ai_providers/`)
- Registry `provider_factory.py:12-17` (`openai`, `anthropic`, `ollama`, `tesseract`); factory
  `get_provider(provider_type, config)` `:20` — logs a warning if not ready and still returns it (`:44-48`).
- `BaseAIProvider` (`base_provider.py`):
  - `generate_text(prompt, max_tokens=2000, temperature=0.7, **kw)` `:21`
  - `generate_chat(messages, max_tokens=2000, temperature=0.7, **kw)` `:35` — `messages=[{'role','content'}]`
  - `generate_structured(prompt, schema_hint=None, max_tokens=2000, temperature=0.3) -> dict` `:54` —
    prompt-level JSON, **not** native JSON mode; tolerant parser `_parse_json_response` `:145-183`
  - `generate_tools(messages, tools, max_tokens=300, temperature=0.0) -> {'tool_name','arguments'} | None` `:79`
  - `is_available()` `:74`, `test_connection()` `:120`
- OpenAI (`openai_provider.py`): official SDK, lazy import, cached client `:27-43`; calls
  `client.chat.completions.create` at `:49`, `:76`, `:100` (tools, `tool_choice='auto'`, **first call only**
  `:91-119`), `:145` (vision). Default model `gpt-4o-mini` `:19`, timeout 120 s `:20`. `is_available()` = key present `:87-89`.
- `OpenAIProvider.transcribe_audio(audio_bytes, language=None, filename='voice_recording.webm', prompt=None)`
  `:155-197` — model `whisper-1`; `language=None` = detect; logs lengths only. **OpenAI provider only.**
- Anthropic (`anthropic_provider.py`): `client.messages.create` `:96,:119,:146`; system messages joined
  `:81-87`; `generate_chat` ignores `temperature`; no audio.

### 1.2 Account (`pb_payroll_ai_insights/models/payroll_ai_config.py`)
- Model `payroll.ai.config` (fields, not system parameters): `provider_type` `:18`, `purpose` `:28`
  (`insights`/`doc_ocr`; `pb_me_payai` adds `policy_answers`), `api_key` `:33`, `model_name` `:38`,
  `base_url` `:44`, `timeout` `:49`, `max_tokens` `:55`, `temperature` `:61`, `is_active` `:67`, `company_id` `:79`.
- `get_active_config()` `:99-123` (this company's insights row, then any company's; never tesseract);
  `get_config_for_purpose(purpose)` `:126-144`; `get_provider_config_dict()` `:146-161`; `get_provider()` `:163-167`.
- Adding a purpose value by inheritance: precedent `pb_me_payai/models/payroll_ai_config.py:14-19`.
- A shorter timeout per call: `get_provider(config.provider_type, dict(config.get_provider_config_dict(), timeout=N))`
  (precedent `pb_hiring_ai/models/debrief.py:505-512`).
- Live state (owner's notes, not re-checked today): on `payobook` an active OpenAI row exists on company 1
  while people work in company 5; `get_active_config()`'s fallback is what makes it work.

### 1.3 The shape to copy — `pb_me_payai/models/policy_answer.py`
- One place where data leaves: `_send()` `:279-284`.
- Hand-validated JSON reply `{"answer","used":[...]}` or `NO_ANSWER` `:286-310` — the pattern for Ask.
- Daily quota: counter model `pb.policy.quota` `:170-214`; usage counts `_usage()` `:421-434`;
  limits on the company `pb_me_payai/models/res_company.py:21-25`.
- Whitelist-checking a structured reply: `pb_explorer/models/pb_explorer.py:3180-3193`.
- Prompt-injection rule wording: `pb_hiring_ai/models/debrief.py:33-35`.

### 1.4 Does NOT exist (you build it)
- Any usage/token log, rate limit or cost cap in the shared layer.
- Any translation call.
- Any stored audio — PayAI decodes in memory, transcribes, discards (`models/payroll_ai_conversation.py:577-645`).
- Any answer-over-chat-history feature.

### 1.5 Do not use
- `_llm_chat` and the `pb_formula_studio.llm_*` parameters (`pb_formula_studio/models/pb_formula_studio.py:14952-14984`).
- `hr_development_ai`'s separate registry. `pb_voice` (an anonymous survey module, unrelated to sound).
- `payroll.ai.consent`, `payai.voice_enabled`, `rpc_transcribe_voice` (PayAI-only gates; ledger A5).
- `ai_redaction.py` on message text (ledger A4).

### 1.6 Recording in the browser — copy from `pb_payroll_ai_insights/static/src/components/ai_insight_chat/ai_insight_chat.js`
- `pickRecordingType()` `:40-60` (WebM/Opus, else MP4 for Safari/iPhone).
- `getUserMedia` + `new MediaRecorder` `:1344-1360`; too-short/silent guard `:30-31`, `:1394-1399`.
- Blob → base64 → RPC `:1579-1647` (Huddle uploads to its own route instead; section 4).

---

## 2. Phone app shell (home-screen install)

### 2.1 Precedent to clone: `pb_driver_checkin` + `biz_geo_tracking`
- `biz_geo_tracking/controllers/pwa_shell.py`: `GeoPwaShell._make_manifest` `:14-32` (standalone,
  portrait), `_make_service_worker` `:34-43` (serves a static file with `Service-Worker-Allowed: <scope>`).
- `pb_driver_checkin/controllers/driver_app.py`: class `:25`; `_SCOPE='/driver'` + theme colour `:19-20`;
  page `/driver` `auth='user', website=False` with friendly no-access pages `:103-112`; manifest
  `auth='public'` `:114-127`; worker `auth='public'` `:129-132`; data routes `type='jsonrpc', auth='user'` `:135-204`.
- Page head: `pb_driver_checkin/views/driver_pwa_templates.xml:10-40` — theme-color, the
  mobile/apple web-app metas `:16-19`, manifest link + apple-touch-icon `:21-22`, inline
  `navigator.serviceWorker.register('/driver/service-worker.js', {scope:'/driver'})` `:31-36`.
- Worker: `biz_geo_tracking/static/src/js/geo_sw.js` — caches the shell only; skips POSTs and
  data paths `:27-36`; **no push handler** (Huddle writes its own worker; do not reuse this file).
- Do **not** import `GeoPwaShell` (that would make Huddle depend on a GPS module). Copy the two small
  functions into `pb_huddle`.

### 2.2 Core and overrides (leave alone)
- Core manifest/worker: `web/controllers/webmanifest.py:43-89` (scope `/odoo`).
- `biz_debrand/controllers/webmanifest.py:27-51` re-brands the core manifest to `/bizapp`.
- `biz_deroute/static/src/js/deroute_sw.js:12-31` stops the web client registering a worker and
  unregisters any scoped under `/odoo`; other scopes are untouched (`:22-25`).
- `pb_theme/views/webclient_templates.xml:5-9` only sets the backend theme-color.

### 2.3 Mounting a stand-alone OWL app on its own page
- **No custom module does this today.** The driver app is plain script on purpose
  (`pb_driver_checkin/__manifest__.py:42-45`); Huddle needs OWL so the same components serve both surfaces (R8).
- Core precedent A — attendance kiosk: bundle `hr_attendance.assets_public_attendance`
  (`hr_attendance/__manifest__.py:51-80`, includes `web._assets_core`); template
  `hr_attendance/views/hr_attendance_kiosk_templates.xml:3-30` (`t-call="web.layout"`, `t-call-assets`,
  inline boot); boot `hr_attendance/static/src/public_kiosk/public_kiosk_app.js:218-240`
  (`whenReady` → `makeEnv` → `startServices` → `new App(...).mount(document.body)`).
- Core precedent B — Discuss public page, same pattern **with the bus wired in**: bundle `mail.assets_public`
  (`/Users/adity/odoo19/odoo/addons/mail/__manifest__.py:218+`, includes `web._assets_core` and
  `bus/static/src/services/**`); template `mail/views/discuss_public_templates.xml:19`; boot
  `mail/static/src/discuss/core/public/boot.js:12-21`.
- Bus JS ships in `web.assets_frontend` / `web.assets_backend` (`bus/__manifest__.py:13-26`) — **not**
  in a custom bundle unless you list it.

### 2.4 Desktop entry inside the web app
- Client action record + registry: `pb_driver_checkin/views/actions.xml:7-10`,
  `pb_driver_checkin/static/src/js/driver_map.js:212`.
- Side-rail entry: `pb_driver_checkin/data/pb_sidebar.xml:14-24` (model `pb.sidebar.item`). See section 5.

---

## 3. Sign-in, landing, URL prefix

- Session: sliding 7 days of inactivity (`/Users/adity/odoo19/odoo/odoo/http.py:308`, parameter
  `sessions.max_inactivity_seconds` `:452-462`). No custom module changes it (ledger A11).
- An `auth='user'` page without a session goes to `/web/login?redirect=<full path>` (`http.py:2516-2520`),
  honoured by `_get_login_redirect_url` (`odoo/addons/web/controllers/utils.py:231-236`). Deep links survive sign-in.
- Landing: `pb_me_portal/controllers/ess_landing.py:66-75` sends employee-only people to `/my`, **only**
  when the redirect is a bare app root (`_APP_ROOTS = {'', '/', '/odoo', '/bizapp', '/web'}` `:23`).
  Portal-only people are bounced from the web client to `/my` (`:52-64`; rules in
  `pb_me_portal/models/ess_landing.py:105-142`). `session_info` home action `:189-209`.
- `biz_deroute/controllers/home.py`: `BRAND_PREFIX='/bizapp'` `:9`; `/odoo…` → 301 `:42-51`;
  `_login_redirect` re-branded `:53-54`; logout default `:57-61`. Building a link into the web app from
  Python: precedent `pb_conduct/models/pb_me_home.py:59-65`.
- `biz_access`: idle rule parameter `biz_access.idle_minutes` (`models/idle_rule.py:35-38,51-54`), activity =
  page load or `POST /web/session/alive` (`controllers/alive.py:18-22`); sign-in set-up redirects
  `models/ir_http.py:94-149`, open list `:33-51`.
- `auth_signup` is installed on `payobook` (dependency of `pb_demo_portal/__manifest__.py:19`); debranded
  set-password mail precedent: `pb_demo_portal/views/reset_password_email.xml`. Outgoing mail is
  debranded globally by `biz_mail_debrand`.

---

## 4. Live updates, alerts, uploads

### 4.1 Bus (live updates)
- Python send to a person: `biz_access/models/role_assignments.py:177-179`
  (`self.env['bus.bus']._sendone(user.partner_id, 'pb_access_changed', {...})`);
  guarded variant `pb_form_studio/models/form_studio.py:1563-1572`.
- JS receive: `biz_access/static/src/js/access_refresh.js:7-30`; service form
  `pb_form_studio/static/src/js/form_studio_service.js:12-21`; in a component with clean-up
  `pb_form_studio/static/src/js/use_form_studio.js:29,47-48`.
- No custom module uses `addChannel` or custom channels; every send targets `partner_id`, which every
  signed-in session of that person hears. Core: `bus/models/bus.py:111`, `bus/static/src/services/bus_service.js:182,215`.

### 4.2 Web push (phone alerts) — no custom precedent
- Core helper: `/Users/adity/odoo19/odoo/addons/mail/tools/web_push.py` —
  `push_to_end_point(base_url, device, payload, vapid_private_key, vapid_public_key, session)` `:143`,
  `DeviceUnreachableError` `:51`, `MAX_PAYLOAD_SIZE = 4096` `:20`. Caller example `mail/models/mail_push.py:9,44`.
  `device` is a dict with `endpoint` and `keys` (`p256dh`, `auth`) — read the caller to confirm the exact shape.
- Keys: `mail.push.device.get_web_push_vapid_public_key()` (`mail/models/mail_push_device.py:34-46`) creates
  on first use and stores `mail.web_push_vapid_private_key` / `mail.web_push_vapid_public_key` system parameters.
- Core's worker push handler for reference only: `mail/static/src/service_worker.js:183` (click), `:217` (push).
- Discuss browser push is off on this build (`biz_deroute/README.md:24-26`). Do not try to revive it;
  Huddle has its own worker and its own device table.

### 4.3 Uploads
- JSON + base64 into an attachment, signed-in: `pb_driver_checkin/controllers/driver_app.py:176-204`
  (mime allow-list, size cap, `ir.attachment.sudo().create({...})`).
- Multipart with progress (XHR + FormData + `csrf_token`): controller `pb_joining/controllers/joining.py:324-345`,
  model checks with `guess_mimetype` `pb_joining/models/items.py:139-158`, JS `pb_joining/static/src/js/joining_page.js:97-113`.
  (That route is public/token; copy the mechanics, not the auth.)
- Signed-in multi-file checks: `pb_ask_hr/controllers/portal.py:59-91`.

---
## 5. Platform seams

### 5.1 Screen pattern — what Huddle does and does not take
- Huddle does **not** use the shared hub shell (`pb_hub/static/src/js/hub_shell.js:66-111`, 72 px icon rail +
  optional 268 px dock) nor `pb_guided_studio` (a save-and-continue wizard). Reason: the same components must
  also run on the stand-alone phone page, where neither shell is loaded (ledger R8).
- Still worth reading as house style:
  - `pb_today` — a full-screen client action with a polling server model: action `pb_today/views/today_action.xml:4-7`,
    registry `pb_today/static/src/js/pb_today.js:459`, **silent background refresh via `orm.silent`** `:165-167`
    with a 30 s poll `:39,:111` (a failed refresh shows no error toast — copy that behaviour for `sync`),
    root SCSS `pb_today/static/src/scss/pb_today.scss:11-27` (`position: relative; height: 100%; overflow: hidden`).
  - `pb_expenses_hub` — manifest asset order scss → js → xml `pb_expenses_hub/__manifest__.py:38-46`; server
    AbstractModel façade with one gate method `pb_expenses_hub/models/pb_expense_claims.py:38-52,176`.
  - Three-column grid proportions and breakpoints: `pb_guided_studio/static/src/scss/guided_studio.scss:88,322-339`.
- House tokens are `--pbim-*` (`pb_import_kit/static/src/scss/import_tokens.scss:59-94`), applied by a `.pbim`
  root class. Huddle defines its own `--hud-*` with the same values so the phone bundle needs no other module's SCSS.
- House icons in OWL: `ic(name, size)` from `@pb_import_kit/js/import_icons` (`import_icons.js:382`, dictionary
  `:6`; unknown key silently draws a tick). Huddle ships its own small sprite/dictionary in `app/` for the
  same bundle-independence reason; copy path data from Lucide. `vu_icons` is a CSS-mask set for native
  forms, not for OWL.

### 5.2 Side rail (`pb_sidebar` — this is the "side-rail module")
- Models `pb_sidebar/models/pb_sidebar.py:5-57` (`pb.sidebar.section`, `pb.sidebar.item`; `groups_id` `:45`,
  `restricted` `:51`, `match_*` `:48-50`). Sections `pb_sidebar/data/pb_sidebar_data.xml:55-78`
  (overview 10, Operate 20, Understand 30, System 50; Grow 40 lives in `pb_learn`).
- Each module ships its own entry with `noupdate="0"` — clone `pb_expenses_hub/data/pb_sidebar.xml:13-25`
  or `pb_driver_checkin/data/pb_sidebar.xml:14-24`. Put Huddle in the **overview** section.
- Visibility is decided in one place: `_state_for` `pb_sidebar/models/pb_sidebar.py:93-107`.
  **An administrator (`base.group_system`) sees every entry (`:103`)** — so `groups_id` alone will show
  "Huddle" to admins who are not members. Override `_state_for` by inheritance for the Huddle item so it is
  shown **only** to active members (precedents: `pb_hiring/models/sidebar_door.py:48`,
  `biz_access/models/pb_sidebar_item_ext.py:146-169`, `pb_tenancy/models/pb_sidebar.py:119-140`).
- When the rail is drawn: `pb_sidebar/static/src/js/pb_sidebar.js:188-247` — true when the action's tag,
  xmlid or model starts with `pb_`/`pb.` (`:195-207`), or an entry claims it (`:282-286`), or
  `_openedFromOurs()` (`:260-274`). A tag `pb_huddle.app` qualifies.
- **Rail icons are a fixed set** (`pb_sidebar.js:17-60+`); an unknown name renders a plain circle and
  `pb_sidebar/tests/test_ia_c5.py:405` fails. There is **no chat/message icon** in the set — adding one is an
  allowed edit to `pb_sidebar` (the JS set, and wherever that test enumerates names).
- `pb_sidebar/tests/test_ia_c5.py:233` asserts the live rail equals a fixed list `TARGET_RAIL` (`:31`). The
  Huddle entry exists only where `pb_huddle` is installed; make the assertion tolerate it (allowed edit).
  (The Hiring Calendar entry already looks missing from that list — probably an existing failure; check your baseline.)
- Cockpits declare **no `ir.ui.menu`** — the rail is action-based and native menus are hidden
  (`docs/handovers/ACCESS_PROGRAM.md:72`).
- `pb_learn/tests/test_reachability.py:54` expects rail entries to be reachable for Learn — run it in your
  baseline and after adding the entry.

### 5.3 Groups and the Access home
- Odoo 19 group shape: `ir.module.category` + `res.groups.privilege` + `privilege_id` on the group (not
  `category_id`) — `pb_decision_room/security/pb_decision_room_security.xml:19-44`. **Do not copy its
  `:52-54`**, which makes `base.group_system` imply the manager group.
- Users' groups field is `group_ids` on this version.
- Closest "listed people only" record rule: `pb_hiring/security/recruit_p4_security.xml:26-31`
  (`('shared_user_ids','in',user.id)`), many2many at `pb_hiring/models/privacy_p4.py:214`.
- Access home: a group appears there only if an ability wraps it and a role carries it, seeded through
  `biz_access.hooks.register_catalogue` (`biz_access/hooks.py:216`). **Huddle does not register**: membership
  is managed only in Huddle's own Room screen. Never imply `base.group_system`/`base.group_erp_manager`
  (`biz_access/models/access_common.py:168-171`).
- `pb_hr_payroll_base.group_payroll_super_admin`: `pb_hr_payroll_base/security/payroll_base_security_enhanced.xml:91-96`.
- Fonts: not established where the theme's Manrope/Inter files live — find them (`pb_theme`/`biz_theme`
  static) before deciding; handover section 2 says what to do if they are loaded from an outside address.

### 5.4 Keeping it off tenant databases
- `pb_tenants/models/sync_rules.py`: owner's rule quoted `:23-48`; **`TENANT_SYNC_NEVER` `:49-66`** (currently
  `pb_tenants`, `pb_demo`, `pb_demo_portal`, `pb_website`, each with an on-screen reason);
  `TENANT_SYNC_NEVER_PREFIXES = ('pb_platform',)` `:71`; `is_never` `:78`; `sync_diff` `:127`.
  Without an entry here every tenant shows `pb_huddle` as "to install".
- New tenants are cloned from `payobook_template` (`pb_tenants/models/service.py:286`) — it must never have the module.

### 5.5 Release
- `tools/release.sh <looks|normal|risky> <sync,csv> [upgrade,csv]` (`:3`); `+name` = install; `looks` does no
  upgrade (`:8`); upgrade names must also be in the copy list (`:11-14`); commit must be on `origin/19.1`
  (`:16-18`); standard addons refused (`:22-25`); work must be committed (`:29`). Env: `HOST`, `WHO`,
  `BACKUP` (`nightly|fresh|none`), `FRESH_DBS`, **`DBS`** (passed through only if set, `:40-41`).
- `ops/pb_release.sh`: `DBS` defaults to **all five** (`payobook payobook_template p0clone rize sudima`, `:29`);
  `abm` refused (`:34`); runs the upgrade/install on **every** database in `$DBS` (`:165-176`).
  **`+pb_huddle` without `DBS=payobook` installs it on all five.** There is no `ONLY_DBS`.
  Asset refresh runs only on `$DBS` (`:81-87`); the version check skips databases where a module was not
  installed and is not in `+` (`:97-98`).
- Precedent for a payobook-only module: `pb_tenants` (`docs/handovers/FLEET_P1_DRIFT.md:182`).
- Repo rule for agents: `AGENTS.md:30` ("upgrade custom modules only where already installed").

### 5.6 Tests and translations
- Tests live in `<module>/tests/`, `@tagged('post_install', '-at_install', '<tag>')`; examples
  `pb_expenses_hub/tests/test_expenses_hub.py:30`, `pb_hiring/tests/test_shared_calendar.py:12`; static-scan
  template (brand words, icons, emoji, `_t` use) `pb_new_hire/tests/test_static.py`, `pb_guided_studio/tests/test_static.py:13`.
- Local runner: `/Users/adity/odoo19/runtests.sh <module> [db]` (clones the `am_tpl` database; `EXTRA=` co-installs).
  Raw form: `odoo-bin -c <conf> -d <db> -u <modules> --test-enable --test-tags /<module> --stop-after-init`.
  `--test-tags /mod` runs nothing unless `mod` is in `-u`. Take baselines on a clone.
- House rule is EN + `vi_VN` + `id_ID` for new strings; **for Huddle the owner chose English only for now**
  (ledger R10/O7). Generate `i18n/pb_huddle.pot` so the later translation is mechanical; ship no `.po`.
  When translations are added later, every PO entry needs `#. module:`, `#. odoo-python|odoo-javascript`
  and `#: code:addons/<module>/<path>:0`.

## 6. Not established (find out; report what you found)
- Whether `openai` on the live server is recent enough for every call used (it answers PayAI today).
- Whether outgoing mail from `payobook` reliably delivers the invite (hence "Copy invite link").
- The exact `device` dict `push_to_end_point` expects, and whether the bus service starts cleanly for a
  portal-type login on a custom bundle — both readable in core (FACTS 2.3, 4.2).
- Where the theme's font files live (5.3).
