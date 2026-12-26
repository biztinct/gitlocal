# Help videos P2 Batch B practice data

Use the Vietnam calendar date on the seed day, with weeks starting Monday. Restore the same seeded snapshot before each case and language. The seed worker owns these changes.

| Cases | Seed requirement | Source |
|---|---|---|
| See days left | Keep Lan's annual allocation of 12 days, her approved three days eight Mondays ago, and her sick allocation of 30 days. Do not approve the waiting fixture below. | `tools/help-video/seed/seed.py:331–371`; `pb_ess_workforce/models/ess_workforce.py:539–551,574–590` |
| Ask for half a day | Set the existing Sunrise `hr.leave.type` with `pb_policy_code='HV-sick'` to `request_unit='half_day', support_document=False`. Keep its 30-day allocation, manager approval, language labels and company. Keep the Tuesday two weeks after the current week's Monday free of holidays and Lan's leave. | `pb_ess_workforce/views/portal_templates.xml:523–548`; `pb_timeoff/models/timeoff_request.py:98–125` |
| Add a document, see where your request is, withdraw a request | From Lan's portal session, use `pb.ess.workforce.apply_leave` to create one `hr.leave` with `employee_id=Lan`, `holiday_status_id=Sunrise HV-sick`, and `request_date_from=request_date_to` equal to Thursday two weeks after the current week's Monday. Use a whole day (`period_from='full'`) and seed note `HV waiting sick leave`. Expect one day, state `confirm`, an open manager approval for Minh, and no attachments. Keep the existing approved annual request for the status case. Make the fixture idempotent by finding the existing seeded request before creating it. | `pb_ess_workforce/models/ess_workforce.py:843–889,946–997`; `pb_ess_workforce/views/portal_templates.xml:415–424,456–485` |
| Holidays and who is away | Keep Mai Le's existing approved annual leave on Monday and Tuesday three weeks after the current week's Monday. Keep Lan and Mai active in Sunrise with `payroll_country='VN'`. Create one `resource.calendar.leaves` row named `Sample company holiday` on Wednesday of that same week, with `company_id=Sunrise`, `calendar_id=Lan.resource_calendar_id`, `resource_id=False`, `time_type='leave'`, and `date_from`/`date_to` covering the local day as UTC. Use the holiday helper `pb.holidays._create_one_row` to handle time-zone conversion. Give the holiday the same sample name in all languages. | `tools/help-video/seed/seed.py:217–237,334–371`; `pb_timeoff/models/pb_holidays.py:89–94,298–332,452–488`; `pb_timeoff/models/leave_calendar_mine.py:121–141,184–203` |

The current seed verification at `tools/help-video/seed/seed.py:491–503` expects no waiting request. Update it to check the new sick request, one sick day waiting, and the existing approved annual request. The displayed balances remain 9 annual and 30 sick. The upload case supplies its own practice PDF in memory.

## Caption label sources

Each listed msgid was checked in both `i18n/vi_VN.po` and `i18n/id_ID.po` of the named module.

| Module | Msgids used as labels in captions |
|---|---|
| `pb_me_portal` | `Leave`, `More` |
| `pb_ess_workforce` | `My requests`, `Request time off`, `Afternoon`, `Send for approval`, `<span>Add a document</span>`, `<span>Choose a file</span>`, `Add it`, `<span>Withdraw</span>` |
| `pb_timeoff` | `Public holidays`, `Leave calendar` |
