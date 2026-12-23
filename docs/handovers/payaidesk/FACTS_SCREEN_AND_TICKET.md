# PAYAI DESK facts for P3 and P4 (verified 22 Dec 2026 on base 9a9696f3f — do not work these out again)
"HD" = `pb_helpdesk`, "AC" = `pb_approval_config`.

- F19 There is NO PayAI button in the top bar. The top bar is the standard navbar (inherited in
  `biz_theme/.../apps_menu.xml`); our items are systray entries: Helpdesk (`HD/static/src/launcher.js:36-81`,
  sequence 64) and the language switcher (`pb_theme/.../language_switcher.js:73`). PayAI's launcher is the floating
  `.lrn-fab` (`pb_learn/.../coach.xml`).
- F20 Opening the drawer: `CoachHost.openHelper({text, send, card, explain})` (`pb_learn/static/src/coach/coach.js:
  935-972`). From outside: `registry.category("pb_payai").get("open")(text)`
  (`pb_payai_actions/static/src/js/coach_patch.js`) or `helperDoor.ask(text)` (`pb_learn/.../coach/guide_door.js`).
  None accepts images or a record. User preferences: localStorage `pbLearnPrefs` (`coach.js:93, 3911`).
- F21 Current record of an open form: `const c = action.currentController`; model `c.props.resModel ||
  c.action.res_model`, id `c.currentState.resId` (`action_service.js:616-630, 1814`; `form_controller.js:218`).
  `currentAction` is a Promise. Screen resolve: `coach.js:573-615`.
- F22 Approvals inbox: `PbInbox` (`AC/static/src/js/inbox.js`), `RequestDrawer` (`request_drawer.js`). Row
  `div.pbam-req` `AC/static/src/xml/inbox.xml:148-222`; a button fits in `.pbam-reqright` (~208) with
  `t-on-click.stop`. Card data (`AC/models/inbox_facade.py:634-750`): `id` (the request id), `process`,
  `process_key`, `title`, `sub`, `state`, `state_label`, `waiting_for` (names as one string) — no model/res_id.
  `pb_lifecycle` patches this inbox and adds task cards (`workflow_inbox*.js`) — those are not requests.
  Buttons: "Try again now it is set up" (xml 672 → `repair()` → `inbox_facade.py:1739`; set-up group when blocked);
  "Use published v…" (xml 669 → `move_to_published`; approval admin, `engine.py:2010-2030`); "Move it to somebody
  else" (xml 709/736 → `move_it` `inbox_facade.py:1430` → engine `reassign` :1847; `group_approval_admin`, system
  admin or the workflow owner). "Open the employee record" is only an engine fix LABEL (`engine.py:516`, act
  `open_subject`): `builder.js:785-813` has no handler and falls through to the People tab — it does not work today.
- F23 No shared row component and no `data-res-model` convention. Standard lists: patch `ListRenderer` /
  `web.ListRenderer.RecordRow` (`list_renderer.xml:270`), use `record.resId` and `props.list.resModel` (`data-id` is
  not the database id). Main custom rows: `AC/.../inbox.xml:148`, `pb_people/static/src/xml/people.xml:72`,
  `pb_payruns/static/src/xml/payrun_screen.xml:313`, `pb_payrun_results/static/src/xml/payrun_results.xml:71`,
  `pb_time_hub/static/src/xml/time_review.xml:83`.
- F24 Employee record: People cards open the vault drawer (`pb_people/.../people.js:318`), "Full details" opens the
  `hr.employee` form (`employee_360.js:139`). Labels: "Manager" (`parent_id`), "Time Off Approver"
  (`leave_manager_id`), "User" (`user_id`, Settings tab). Login: the form button **Create User**
  (`action_create_user`, `base.group_erp_manager`); Access board "Add a person" (`pb.access.create_user`,
  `biz_access.group_access_manager`). PayAI never opens a door into Settings › Access.
- F25 Helpdesk flow: `HD/static/src/report.js:2-37 openDesk(url, path)` builds `iframe.pbd-frame` to
  `/my/helpdesk?view=report&cid=` (does nothing if a frame exists). Context passes only as
  `frame.dataset.module/screen/navigation`, read through `window.frameElement` (`desk.js:125, 282-286`); the only
  postMessage is `pb-desk-close`. A property set on the frame element and read in `start()` (`desk.js:1572-1588`)
  is the easy pre-fill hook. CSP `routes.py:45-47` is `default-src 'self'`: `fetch(data:)` inside the iframe would
  fail — pass Blobs.
- F26 Screenshot: `desk.js visiblePage` 346-370 renders `parent.document.body` with html2canvas-pro
  (`HD/static/lib/html2canvas-pro.min.js`, in NO bundle, injected at `desk.js:350-357`; the backend can `loadJS` the
  same URL; `hr_org_chart_overview` puts the OLD `html2canvas` on `window` in the backend bundle — do not clash).
  It ignores `dialog, iframe, video, password, #live, [data-private]` but NOT the PayAI drawer. Fallback
  `getDisplayMedia` 372-405. Editor 442-539: "Hide details" is ALREADY a drag-a-black-box tool (`mask`), plus Crop
  and Undo; edits are flattened on Save; it reads `#shotPreview img` (444). One screenshot is enforced only on the
  client (single `shot` variable, 541-573).
- F27 Ticket submit: `reportProblem` `desk.js:579`, `sendReport` 599, `submitTickets` 165-182 → POST
  `/my/helpdesk/command` (`routes.py:49-66`) → `pb.desk._perform` op `create` with `{source, company, user, receipt,
  rows:[{title, body, ch, p, topic, context:{module,screen,navigation}, files:[{name,url}]}], uid}`. Limits:
  payload 4,500,000 characters (`routes.py:52`); at most 2 files per message (`desk.py File._attach`); images 2 MB
  and 16 MP. Storage `pb.desk.file.content`. `_message` whitelists context keys. Support view: `detail()`
  `desk.js:1046-1070` shows `contextCard(t.context)` then `timeline()` 1037-1044. Tests `HD/tests/test_desk.py`.
