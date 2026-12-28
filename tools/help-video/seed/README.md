# Help videos practice seed · first 21 cases

Use only the local, neutralised `hv_demo` copy with outgoing mail and scheduled jobs disabled. Enable `pb_ask_hr` and `pb_me_payai` there before seeding. The original P1 copy lacks `pb_me_payai`. No AI account is needed.
Export `HV_PASSWORD` privately for the three practice logins. Keep it out of files and shell history.

The shared Postgres copy of `hv_seeded` is stale and unused. Run these commands from the repository root
with the practice app stopped. Use the private engine on 127.0.0.1 port 5544 for every step.

```sh
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER
PGHOST=127.0.0.1 PGPORT=5544 ~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin shell -c ~/odoo19/odoo-local.conf \
  --db_host=127.0.0.1 --db_port=5544 --db_user="$USER" \
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
  -d hv_demo --db-filter='^hv_demo$' --max-cron-threads=0 --no-http < tools/help-video/seed/seed.py
```

Run twice before recording and compare the final `HV SEED OK` JSON lines. The script checks the employee pages’ data before committing. Errors roll back the transaction. Keep the same Vietnam date for seeding and filming. On Mondays start at 07:00 Vietnam time or later because the time hub compares dates in UTC.

Save the verified copy as `hv_seeded`. Restore it before each case and language. A rerun updates dates and resets the login language and time zone. It does not undo actions taken during filming. Start alerts in a fresh browser context.

Refresh the snapshot with the practice app still stopped.

```sh
PGHOST=127.0.0.1 PGPORT=5544 dropdb hv_seeded &&
  PGHOST=127.0.0.1 PGPORT=5544 createdb -T hv_demo hv_seeded
```

For office or full batches, prepare the [back office snapshot](#back-office-snapshot) before starting the practice app. For phone-only batches, start it after saving the phone snapshot.

```sh
PGHOST=127.0.0.1 PGPORT=5544 ~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin -c ~/odoo19/odoo-local.conf \
  --db_host=127.0.0.1 --db_port=5544 --db_user="$USER" \
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
  -d hv_demo --db-filter='^hv_demo$' --max-cron-threads=0 \
  --http-interface=127.0.0.1 --http-port=8169 --gevent-port=8170
```

## Back office snapshot

Keep the app stopped. Start with today's untouched phone seed in `hv_demo` immediately after saving `hv_seeded`. The phone stories need a missing punch and a request waiting for Minh. The office stories need a complete week and a request waiting for Hoa.

The office seed checks that only the day locks are outstanding. If Lan's exact Friday clock request from the phone example is present, it returns that request to draft and checks that its approval closed. Any other pending correction stops the seed. Rebuild from a clean practice copy if that happens.

Repeat the seed command above twice, adding `HV_OFFICE=1` before `PGHOST=127.0.0.1` on the command line each time. Compare both `HV SEED OK` lines, including the run, slips, leave, approval, shifts, punches and reviewers. If either fails, stop here. Save the office copy separately on the same private engine.

```sh
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER
PGHOST=127.0.0.1 PGPORT=5544 dropdb --if-exists hv_office_seeded &&
  PGHOST=127.0.0.1 PGPORT=5544 createdb -T hv_demo hv_office_seeded
```

Keep `hv_seeded` unchanged. Start the pinned practice app with the command above. Check that the ignored accounts map includes `hoa@sunrise.example`. The runner chooses the snapshot for each case and language. For a later phone seed, restore the phone copy first. Never use a copy changed by filming as a baseline.

## What the cases share

- DEMO Sunrise Trading has four Sales employees and three logins. The website keeps its own company and app name, reported as `app_name`. P1 website languages, logo and shared leave picker restrictions remain.
- Lan has 9 annual and 30 sick days left. Her approved annual leave is the only finished request. Sick leave accepts half days. A whole Thursday two weeks ahead awaits Minh with no file. The upload case supplies its PDF. On a new week the seed closes the old approval, removes its sample and applies again as Lan.
- Mai is away Monday and Tuesday three weeks ahead. Wednesday is a company holiday. Hoa has replied to Lan’s pay question. The published staff handbook is a generated one-page PDF with selectable text.
- Three finished payslips each show 16,718,500 VND net and −421,500 VND personal income tax. The shared tax column setting must include `PIT`. The seed checks it without changing it. Pay lines, rules, categories, department and leave names have Vietnamese and Indonesian translations. Holiday, handbook and conversation fields are single-language.
- Five shifts await confirmation next week. Last week has 40 planned hours and 45 clock hours, or 36 on Monday. The last working day before today has no punches. Today has none either. Tuesday to Friday have 14 shifts across the three weeks because today is off the roster. Other days have 15. Monday’s shift gives Home its one gap while the fix uses Friday. Overtime starts empty with a manager route.

P1 imports approved leave without new approvals or backdating checks. The contract starts open. Fixed payslip lines and direct `done` status avoid payroll processing. Earlier shifts use the acknowledgment method with a simulated time before work.
