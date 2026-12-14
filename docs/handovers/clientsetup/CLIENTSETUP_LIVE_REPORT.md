# P10–P15 · Questions after launch

## Plan

P10 keeps both pages available. P11 shows verifiable company values separately from earlier answers. P12 lets assigned people answer open questions. P13 keeps an attributed history, with separate requests, dates and reasons and links to actual settings. P14 uses the existing topic and assignment controls for additions. P15 provides review dates, reminders and comparison against the last checked value.

Owner approval on 15 December 2026 extends the former live read-only rule for question management. Configuration writes, original answers, workbook import, PayAI and bulk application remain locked after launch. Check privileged and restricted sessions, the empty plan, repeated reviews, old and new answers, assignments, sign-off and language changes before release.

## Administrator workflow

Open **Client set-up → Administrator's plan** as a platform administrator in the chosen company. The first visit can create the company plan even when the database is live. It does not turn off the live marker. **Client's welcome page** shows a preview even before assigning anyone.

Choose **Add modules** to include more topics. This selects questions. It does not purchase, install or activate software. Assign a main contact and topic owners in **People and topics**, or select **Our analyst** and assign a work login. **Send** invites new people. **Send reminder** queues mail for existing contacts with outstanding questions or the designated analyst. No mail was sent to customers during testing.

Use the filters to find unanswered, previously answered, new, skipped, changed, due or completed questions. **Review answer** opens the record in a separate tab. **Open setting** uses the existing destination and its access checks. Use the setting's normal save or approval path. **Administrator review → Mark as reviewed** records the check and an optional next review date. Return to the plan and refresh to see changes from another tab. **Request a review of this topic** opens another review round. In one of the six supported Check areas this also enables fresh examples and comparisons. It never reopens launch.

## Client and analyst workflow

The restricted client sees the welcome page with outstanding questions and previous answers. The selected analyst uses **Open my questions**. On a live plan, send a new answer in words or use **Request a change** with a reason and an optional start date. Original answers, earlier requests and dates remain visible in the permitted scope. Confirm a current value or reopen a skipped question. The main contact can sign off reviewed answers. A change request or another review round supersedes the current decision without erasing the history. No automatic setting update follows any of these actions.

## Design decisions and limits

Live follow-ups use a separate history of written responses beside the original answer. Original onboarding controls, workbook import, document editing and bulk application remain protected. The questionnaire does not resave typed onboarding data or accept new attachments after launch. Changes are applied only in the existing configuration UI. A review note is a person's record of their decision, not proof of a settings transaction.

Current-value comparisons use legal identity, company address, company contact details, shift names and hours, leave types, the pay change alert threshold and the two expense rules when available. Other questions keep their recorded response or remain open. A current value can come from a default. A changed setting is flagged after there is a baseline to compare. New questions are identified by their creation after the plan. Existing topics are enabled separately. Some destinations open a parent settings page. Recurring review uses a due date evaluated on opening and an explicit reminder, with no new background job.

## Tests

```sh
ssh Payobook19v2 'if systemctl is-active --quiet cs-zr-ui; then sudo systemctl stop cs-zr-ui; fi' && COPYFILE_DISABLE=1 tar --no-xattrs --exclude '.DS_Store' --exclude __pycache__ -czf - pb_client_setup pb_settings | ssh Payobook19v2 'sudo -u odoo tar xzf - -C /tmp/cs-zr-onboard/addons' && ssh Payobook19v2 'sudo systemd-run --quiet --collect --wait --unit=cs-zr-live-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1350M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr "--db-filter=^cs_onboard_zr$" --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/lifeall.log'
```

The initial targeted run used life1.log and /pb_client_setup:TestSetupAnswers.test_live_history,/pb_client_setup:TestSetupPlan.test_live_plan_can_be_organised. The live plan passed. The history test tried to assign a staff user outside the newly created company. The existing company check correctly rejected it. The test now provisions an analyst within the company.
