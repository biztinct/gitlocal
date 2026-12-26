# MOBILEAPP P3: bell, alerts list, alerts on the phone, number on the icon

Start only when the orchestrator says P2 is committed on this branch. Read first, fully: `MOBILEAPP_PROGRAM.md`,
`MOBILEAPP_LEDGER.md` (R1-R12 bind you; traps), `MOBILEAPP_FACTS.md`, `MOBILEAPP_FACTS_HUDDLE.md` (the push pattern
to copy and its traps), the P1 and P2 handovers and reports, and the alerts screens in `docs/design/mobile-app-poc.html`.
Work folder: `/Users/adity/Documents/GitHub/gitlocal-worktrees/mobileapp`. Do not commit, push, deploy or start agents.

## Goal
Every employee page has a bell with a count. It opens a list of things that happened to that person (payslip ready,
leave answered, request answered, something waiting for their approval, shift published or changed, new notice).
A person can turn on alerts for their phone; then the same events reach the phone when the app is closed, and the
home-screen icon shows a number.

## Verified facts for this stage (read 2026-12-22; do not work these out again)
- No general bell or notification model exists for portal users. Huddle's queue, devices, retry and host allow-list
  are the pattern (`pb_huddle/models/push.py:29-70,130-165,235-270`). pb_huddle depends on pb_me_portal: never import it.
- Core sender: `odoo.addons.mail.tools.web_push.push_to_end_point(base_url, device, payload, vapid_private_key,
  vapid_public_key, session)`, `device={'id','endpoint','keys'}` (`~/odoo19/odoo/addons/mail/tools/web_push.py:143`).
  VAPID keys are `ir.config_parameter` `mail.web_push_vapid_private_key` / `..._public_key`. TRAP: core
  `get_web_push_vapid_public_key()` creates keys when the public one is missing AND deletes all `mail.push.device`
  rows. Read the parameters directly; call the core creator only when both are missing (see `pb_huddle/models/push.py:95,196`).
  Never log or return the private key.
- The `/my` worker from P2 is `/my/app-sw.js`, scope `/my` (`pb_me_portal_website/controllers/app.py`); it has no push handler yet.
- Payslip: `hr.payslip` (`om_hr_payroll/models/hr_payslip.py:30`), `employee_id.user_id`. `/my/payslips` shows own slips in
  `done` or `cancel`, never `pb_pay_hold=True` (`pb_me_portal/controllers/portal.py:49,605-612`,
  `pb_me_portal/models/hr_payslip_ess.py:23-35`). Alert only on `done` and not held. A held slip shows later
  (`pb_pay_delivery/models/pay_hold.py:50-72`, `pb_hold_released_on`). No "visible since" field. URL `/my/payslips/<id>`.
- Leave: stock `hr.leave` extended by pb_timeoff; `validate` = approved, `refuse` = refused; `confirm`, `validate1` waiting.
  No decided-at field (`write_date` is the fallback). No per-request page: URL `/my/work/leave`.
- My requests: `pb.me.home._my_requests_sources` / `_my_requests_rows` (`pb_me_portal/models/pb_me_home.py:843-968`,
  buckets `:76`). Modules extend the list: call it, do not copy it. `get_my_requests` answers only for the caller
  (`:1015`), so a job uses the two private methods. Draft counts as "done" in buckets: alert on the `ok` / `no` tones only.
- Waiting for my approval: best source `biz.approval.outbox` (`kind`, `user_id`, `request_id`, `create_date`,
  `dedupe_key`; `biz_approval_workflow/models/outbox.py:47-86`), kinds `your_turn`, `covering`, `reminder`
  (portal users get only these, `pb_me_team/models/approval_notification.py:32-70`). URL `/my/team/approvals/<request id>`.
  Mail rule there: no amounts, wages or bank details in subjects (`outbox.py:31`). The same holds for alert text.
- Shifts: `hr.shift.planning` (`pb_hr_workforce/models/shift_planning.py:17-55,103`): `employee_id`, `date`,
  `start_datetime`, `end_datetime`, `state` draft/published/completed/cancelled. No published-at; `write_date` also moves on
  acknowledgements. Detect by a stored signature of (start, end, state). URL `/my/work/schedule`.
- Notices: one `pb.hr.comm.delivery` row per person (`post_id`, `employee_id`, `sent_on`) for `pb.hr.comm.post` with
  `state='sent'` and `active` (`pb_me_portal_comm/models/notices.py:59-66`). Read tracking `pb.me.notice.read`. URL `/my/notices/<post id>`.
- Language: `employee.user_id.lang`, then `work_contact_id.lang`, then the company partner's, then `en_US`
  (`pb_timeoff/models/leave_messages.py:58`). Time zone: user, company, UTC (`pb_me_home.py:431`). "Time ago" helper
  `_ago` in `pb_me_portal_comm/models/notices.py` (~line 95).
- Job pattern to copy: `pb_attendance_policy/data/cron.xml` + `models/work_recalculation.py:61-95` (SKIP LOCKED, savepoint
  per item, commit progress, never raise). Guard sources with `'model' in env`.
- Privacy module has no notification setting.

## 0. Two P2 follow-ups to do first (from `MOBILEAPP_P2_CHECK2.md`, "Your decision" items)
- F-1 Start address that pins the language (orchestrator decision; must be right BEFORE the first release because the
  start address can never change). Today the default-language app starts at `/my/home?source=app`; with a Vietnamese
  language cookie, or no cookie on a Vietnamese phone (an iPhone home-screen app has its own empty storage), the
  site redirects to `/vi/my/home`, outside the app's scope. Add a public route `GET /my/app-start` and
  `GET /<code>/my/app-start` (exact paths, added to the same redirect exemptions as the manifest): it sets the
  website language cookie to THAT manifest's language (only an installed website language; anything else 404) and
  redirects (303) to that prefix's `/my/home?source=app`. Every manifest's `start_url` becomes its own
  `.../my/app-start`. It sets nothing else, reveals nothing, and never redirects off-site. Shortcuts keep their
  direct URLs. Tests: Vietnamese cookie + default-language app start ends on `/my/home` (not `/vi/...`); the `/vi`
  app start ends on `/vi/my/home`; made-up prefix 404; an unsigned visitor ends on the sign-in page with the
  right return address.
- F-2 Activity for the idle sign-out rule. Page loads that go through the worker arrive with `Sec-Fetch-Dest: empty`
  and `biz_access/models/idle_rule.py:75` does not count them. Do NOT loosen that rule. Instead, on every `/my`
  page load post `/web/session/alive` once (the rule already counts it; Huddle does the same at most once a minute,
  `pb_huddle/static/src/app/huddle_root.js:152-155`). Throttle to once a minute per tab. Node test.

## Design

### A. Models (in `pb_me_portal`; no new module dependency; every source optional)
- `pb.me.alert`: `user_id` (required, index, cascade), `kind` (selection: `payslip`, `leave_ok`, `leave_no`,
  `request_ok`, `request_no`, `approval`, `shift`, `notice`), `res_model`, `res_id`, `url` (must start with `/my`),
  `key` (Char, unique with user: the de-duplication key, e.g. `payslip:<id>`, `leave:<id>:validate`,
  `shift:<id>:<signature>`, `outbox:<id>`, `notice:<delivery id>`), `happened_at`, `read_at`, `label` (short neutral
  detail kept for display, e.g. the month name, the leave dates, the notice title; NEVER an amount, wage, bank detail
  or health reason), `push_state` (`none`, `queued`, `sent`, `failed`), `attempts`.
  Access: no ACL for portal or internal users on the model; all reads go through methods that filter on
  `user_id = env.uid` and run `sudo()` inside. Record rule not needed when there is no ACL; add a test that a
  portal user cannot read another user's alerts through any route.
- `pb.me.push.device`: `user_id`, `endpoint` (unique), `p256dh`, `auth`, `agent`, `last_ok_at`. Same validation as
  Huddle's `_op_push_subscribe` (https only, allow-list of push hosts, key lengths, refuse an endpoint that belongs
  to another user).
- Text is rendered at read time from `kind` + `label`, in the reader's language, with these exact English sentences
  (translate in the `.po` files):
  payslip "Your payslip for {label} is ready" · leave_ok "Your leave was approved ({label})" ·
  leave_no "Your leave was not approved ({label})" · request_ok "Your request was approved: {label}" ·
  request_no "Your request was not approved: {label}" · approval "{label} is waiting for your OK" (label = the
  requester's name and the request type, e.g. "An Pham, annual leave") · shift "Your shift on {label} changed" /
  for a newly published shift "You have a new shift on {label}" (two kinds or a flag, your choice) ·
  notice "Notice: {label}".

### B. The scanning job
- `ir.cron` every 5 minutes -> `pb.me.alert._cron_scan()`; a second job every minute -> `_cron_send_push()`
  (or one job doing both; your choice). Both never raise, work in batches with a savepoint per source, and skip a
  source whose model is absent.
- Start line: the parameter `pb_me_portal.alerts_since` is set to "now" when the module is upgraded to this version
  and the parameter is absent. Nothing that happened before it ever creates an alert (no flood on release).
- Each source finds candidate records changed since its own cursor (a parameter per source holding the last
  processed `write_date` / id), builds keys, and inserts only keys that do not exist (unique constraint +
  `ON CONFLICT DO NOTHING` style handling). Only for employees whose user is active. One person's failure does not stop the rest.
- Company switch: `res.company.pbme_alerts_on` (default on), exposed in the "Employee phone app" settings block from
  P2 with the label "Alerts for employees" and help "Show a bell on the employee pages and let employees get alerts on
  their phone." Off: no bell, no scanning for that company, no push.
- Keep 90 days of alerts; a daily clean-up inside the scan job removes older ones and devices not reached for 60 days.

### C. Pages and routes (controller in `pb_me_portal`, auth='user')
- `GET /my/alerts`: the list (rows: icon bubble by kind, the sentence, a "time ago" line, a dot when unread), grouped
  "New" and "Earlier". Opening the page marks all as read. A row links to its `url`. Empty state:
  "Nothing new. We will tell you here when something happens." Phone and desktop.
- `POST /my/alerts/state` (jsonrpc): `{unread: n}` for the caller.
- `POST /my/alerts/push` (jsonrpc) with `op` = `key` | `subscribe` | `unsubscribe` | `test`: `key` returns the public
  VAPID key; `subscribe` stores the device for the caller; `unsubscribe` removes the caller's device by endpoint;
  `test` queues one alert push to the caller's own devices ("Alerts are on. This is how they will look.").
  Rate-limit `subscribe` and `test` per user (simple: at most 5 a minute).
- Tab bar: when the fourth tab is Approvals its count stays as is. The bell lives in the top bar
  (`pb_me_portal_website`, next to the language switch), at every width, with the unread count; it links to `/my/alerts`.
  Add `/my/alerts` to the P1 "root" pages rule so it has a back arrow to where the person came from (`/my/more` default).
- More page, "This app": row "Alerts on this phone" showing "On" or "Off", linking to `/my/alerts`.

### D. Turning alerts on (Interaction, `pb_me_portal_website`)
- On `/my/alerts`, a card above the list, shown only when the browser supports push and the person has not turned
  alerts on for this device:
  title "Get alerts on this phone", line "Know straight away when your payslip is ready or your leave is answered,
  even when the app is closed.", buttons "Not now" (hides the card for 7 days) and "Turn on".
  "Turn on" is the ONLY place `Notification.requestPermission()` is called (never on page load). On grant: subscribe
  with the public key, post `subscribe`, show "Alerts are on for this phone" with a "Turn off" link, then call `test`.
  On deny: "Alerts are blocked for this app in your phone's settings. You can change that there."
- iPhone / iPad not running from the home screen: instead of "Turn on", line "On iPhone, alerts work once this app is
  on your home screen." and a button "Show me how" that opens the P2 install guide.
- Desktop browsers may also turn alerts on (same card, title "Get alerts on this computer").

### E. Worker (extend `/my/app-sw.js` from P2; bump its build stamp)
- `push`: parse JSON `{title, body, url, tag, unread}`; accept `url` only if it matches `^/my(/|$|\?)`; else use
  `/my/alerts`. Show the notification with the company app icon (192). When `unread` is a number and
  `navigator.setAppBadge` exists, set the badge.
- `notificationclick`: close it, focus an open `/my` window and navigate it, or open a new one at the URL.
- `pushsubscriptionchange`: re-subscribe and post `subscribe`.
- Page side: on every `/my` page load, if running from the home screen, set or clear the app badge from the unread count.
- Push payload text is built server-side in the person's language from the same sentences; title = the company's app
  name (P2), body = the sentence. No amounts ever.
- Sending: copy Huddle's delivery handling: 404/410 deletes the device, other non-201 retries up to 3 times, then `failed`.

## Out of scope
Offline queue (P4), hiding pay amounts (P5), email, SMS, alerts for HR office users, any hook edits inside the
source modules (the job only reads them).

## Files in scope
`pb_me_portal/**`, `pb_me_portal_website/**`, their tests and `.po` files. Version bumps for both. Nothing else.

## Tests
1. Each source creates exactly one alert for the right user for one event, and none on a second scan (de-duplication).
2. Nothing dated before `alerts_since` creates an alert.
3. A held payslip creates no alert; released, it does. A `cancel` payslip never does.
4. Draft requests never alert; `ok` and `no` tones do.
5. Company switch off: no alerts, no bell in the page, the routes answer "off" without error.
6. A portal user cannot read or mark another user's alerts or devices (every route and method).
7. `subscribe` validation: http endpoint, unknown host, wrong key lengths and an endpoint owned by someone else are refused.
8. Push sending with the core sender patched: payload has no amount, the URL starts with `/my`, 410 deletes the
   device, 500 retries three times then `failed`.
9. `/my/alerts` renders, marks read, shows the empty state; bell count matches; page never 500s when a source model is missing.
10. Worker source test: push URL guard regex present; no caching of personal pages added.
11. Text: every sentence has vi_VN and id_ID entries; no product or customer name; no amount placeholders.
Run what you can; say exactly what you could not run.

## Report
`docs/handovers/mobileapp/MOBILEAPP_P3_REPORT.md`, 300 words or fewer.
