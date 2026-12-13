# P3 · Answers

## Plan

Load the owner-approved questions for Workspace, Company, Workforce, Time off, Pay day and Approvals. Each question carries its own sample answer and plain explanation in English, Vietnamese and Indonesian. Reuse the plan’s topic assignments and omitted questions to determine what each person can answer. Save answers separately from their settings so removing a question preserves the original answer.

Build the six answer shapes in the guided studio. Keep Examples and Details independent above the list and below each question. Support an analyst filling in the same plan, a question passed to one colleague, a question to talk through, and marking a question as not relevant. Reuse the product’s existing calculation and file-handling parts where the approved design calls for them. Use manual confirmation for a person’s own words until the PayAI phase.

Test saved and restored answers, all four help choices, other people’s questions, free-text pay day, overnight shifts, approval steps and the three interface languages. Walk the complete answers screen and signing in through the welcome page on the private server copy. Compare desktop and phone layouts with the approved prototype before marking the phase ready.

## Private copy progress, 14 December

The private copy has 188 approved questions for this phase. The example plan exposed 176 questions to the main contact after applying its topic choices and installed approval processes. Each question has separate example and explanation controls. The first Chrome walk covered all four combinations, one local override, the mixed global checkbox, a manually edited answer with its original quote, saving across reload, skipping and putting the question back. The page and viewport were both 1440 pixels wide on desktop and 390 pixels wide on the phone check. These were isolated headless Chrome MCP sessions. No owner sign-in or visible window was needed.

Chrome also switched the first workspace question from English to Vietnamese and then Indonesian using the language selector. Both translated headings appeared and the page declared the selected language.

The first full-stack browser save found that an unanswered question omitted its zero revision from the rendered page. The fix renders the revision as text, and an HTTP regression test signs in through the actual password form and saves a first answer. The original words, edited summary and skipped answer all survived reloads on the rerun. An initial test helper attempted noninteractive sign-in, which the client account correctly refused. The test now signs in through the form.

The isolated module suite ran with 20 tests, 0 failures and 0 errors on 14 December at 01:37 Sydney. The private copy needed its installed dependencies brought up to the released versions before the suite could run. The command for this run, on the test server, was:

```sh
sudo systemd-run --quiet --collect --wait --unit=cs-zr-p2-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1250M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr '--db-filter=^cs_onboard_zr$' --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p3draft4.log
```

The referral tests cover creating a restricted colleague sign-in, queuing a single-question invitation, welcoming the colleague with one question, and preventing the colleague from opening an unrelated question. Existing files and previous answers stay private in this draft. The owner decision about what a colleague can inherit is pending. The private test service blocks outgoing email.

## Remaining before release

Complete the language pass across the full phase catalogue and compare all six editors, empty and populated states, focus, colours and mobile rendering against the prototype. Confirm the referral experience for a question that already has an answer or attachment. The P3 production release and its five-database verification are pending.
