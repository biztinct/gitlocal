# Batch A practice data and recording setup

Use the reset practice database and the existing Lan employee login for each recording.

| Case | Practice data |
|---|---|
| `start.sign-in-and-home` | Existing seed. Keep the five unconfirmed shifts in the week after the recording date and the 39 days across Lan's two leave balances. Home reads both types in `pb_me_portal/models/pb_me_home.py:635–657` and counts the unconfirmed shifts at lines 777–780. |
| `start.put-on-your-phone` | Existing website and branding. The name in the guide comes from the website company's `pbme_app_name`, with a fallback to its name in `pb_me_portal_website/models/website.py:68–77`. The case compares the guide to the app title published by the same page. |
| `start.turn-on-alerts` | Keep `res.company.pbme_alerts_on=True` for Lan's company. It defaults to true. The employee's company controls the bell and subscription in `pb_me_portal/models/alerts.py:21–23, 73–81, 94–108`. Use a fresh recording context with no existing subscription. The app obtains the public Web Push key itself. |
| `answers.see-your-requests` | Existing annual leave, `hr.leave` for Lan in `state='validate'` with `holiday_status_id` pointing to the seed's annual leave type. Keep it as Lan's only finished request. The timeline uses the leave type as the title and gives approved leave the finished status in `pb_me_portal/models/pb_me_home.py:881–885, 899–914`. The answered HR ticket below belongs to a different filter. |

## Earlier reply from HR

Enable the `pb_ask_hr` feature on the practice copy. Seed one open, answered `pb.ask.hr.ticket` for Lan. Use `employee_id=Lan.id`, `company_id=Lan.company_id.id`, `user_id=Hoa.user_id.id`, `category='pay'`, `name='Where can I see my payslips?'` and `description='<p>I would like to check my latest pay.</p>'`. Post one public comment as Hoa with `message_type='comment'`, `subtype_xmlid='mail.mt_comment'` and body `Tap the pay icon at the bottom of the screen.` Use the neutralized practice mail setup.

Posting as HR sets `state='answered'` and fills `answered_on` in `pb_ask_hr/models/ticket.py:229–255`. The thread reads the saved messages in `pb_ask_hr/controllers/portal.py:241–254` and shows HR's public reply in `pb_ask_hr/views/portal_templates.xml:260–270, 293–299`. Seed this record and reply once. The recorder submits a separate new question as Lan and then shows the earlier reply.

## Published handbook

Install `pb_me_payai` on the practice copy. The baseline described in HELPVIDEOS_FACTS lacks this module. Create one `pb.policy.document` with `company_id=Lan.company_id.id`, `name='Staff handbook'`, `filename='staff-handbook.pdf'`, `file` set to the base64 content of a valid one-page PDF, `language='en_US'`, `published=True`, `active=True` and empty `department_ids`. Use selectable text beginning with `Tell your manager before you swap a shift.` Confirm it appears in the first extracted section. The demo PDF and HR thread are English in all runs, and the surrounding app and captions follow the screen language.

The policy file fields are in `pb_me_payai/models/policy_document.py:180–203`. Publication and employee access come from `pb_me_payai/models/policy_answer.py:113–121`. The preview and Read button require a stored file and the PDF type in `pb_me_payai/controllers/policies.py:49–88`. No AI account or setting is needed.

## Recorder dependencies

- Sign-in uses `meta.recordSignIn` to start filming at the form. The case first calls `step()` after login. Start the first caption at the start of the sign-in footage. Keep the password entry masked and sign in at the plain login route.
- The install case needs iPhone user agent emulation, a fresh browser context and ordinary browser display mode. The page automatically opens the guide on Home. The footage ends at the in-page instructions.
- The alerts case needs an Android user agent, notifications granted in the dedicated practice context and working service-worker PushManager registration. If the Home install guide appears, dismiss it before starting the alerts case, or run this case in an installed app context. The app may attempt a test push after registration. The two checks cover registration shown in Payobook. Confirm delivery separately on a phone if required.
- The handbook opens in a new tab through the actual Read link. The case checks the popup and inline PDF response. The recorder needs popup capture to show the PDF itself.
