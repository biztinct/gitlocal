# Help videos practice seed

Use only the local, neutralised `hv_demo` copy with outgoing mail and scheduled jobs disabled. Enable `pb_ask_hr` and `pb_me_payai` there before seeding. The original P1 copy lacks `pb_me_payai`. No AI account is needed.
Export `HV_PASSWORD` privately for the three practice logins. Keep it out of files and shell history.

## Screen languages

The first 24 guides use five copies for 68 recordings. The six N4 guides add four copies for 12 more recordings. The ten Pay guides add four copies for 20 more recordings. The Time and People batches each add two copies for 20 recordings per batch. Hiring adds three copies for 30 more recordings. Leave adds two copies for 22 more recordings. Set-up and Across areas each add two copies for 20 recordings per batch. A question, reply, holiday, uploaded handbook, shift name and formula label each have one stored value. The screen language selects the data. All three voices share the same picture.

| Screen | Phone copy | Office copy |
| --- | --- | --- |
| English | `hv_seeded` | `hv_office_seeded` |
| Vietnamese | `hv_seeded_vi` | `hv_office_seeded_vi` |
| Indonesian | `hv_seeded_id` | `hv_office_seeded_id` for Hiring. Other office guides use the English picture for Indonesian. |

1. Start with an untouched phone baseline. Run the seed command below twice with `HV_SCREEN=en HV_OFFICE=0`. Compare the two final summaries and save the English phone copy.
2. Run the [office seed](#back-office-snapshot) twice with `HV_SCREEN=en HV_OFFICE=1` and save the English office copy.
3. Restore the verified English phone copy using the commands below. Run the phone seed twice with `HV_SCREEN=vi HV_OFFICE=0`. Save the Vietnamese phone copy. On this same untouched Vietnamese phone data, run twice with `HV_SCREEN=vi HV_OFFICE=1` and save the Vietnamese office copy.
4. Restore the English phone copy again. Run twice with `HV_SCREEN=id HV_OFFICE=0` and save the Indonesian phone copy. For the original guides, start the practice app after all five copies are saved.
5. For all 30 guides, keep the app stopped and run the [N4 seed and snapshot commands](../../../docs/handovers/helpvideos/N4_SIX_OFFICE_VIDEOS_REPORT.md) from the repository root. Each language uses a fresh copy of its office snapshot for the five shared cases and a separate one for An’s resignation.
6. For all 50 guides, keep the app stopped until you also finish [the Pay snapshots](../../../docs/handovers/helpvideos/B1_PAY_VIDEOS_REPORT.md). For Pay alone, start from today’s two office copies. The bank file needs an approved run. All nine other Pay cases use the calculated draft.
7. For [the Time snapshots](../../../docs/handovers/helpvideos/B2_TIME_VIDEOS_REPORT.md), run `sh tools/help-video/seed/b2.sh en` then `sh tools/help-video/seed/b2.sh vi` from the worktree root with the app stopped. Each restores today’s office copy, refreshes the four changed modules on that copy, compares two seed passes and saves one shared starting point for all ten tasks. Run `sh tools/help-video/seed/b2.sh serve` once the copies are ready.
8. For [the People snapshots](../../../docs/handovers/helpvideos/B3_PEOPLE_VIDEOS_REPORT.md), stop the practice app. Run `sh tools/help-video/seed/b3.sh en` then `sh tools/help-video/seed/b3.sh vi`. Each refreshes Joining, Help videos, Employee vault and the shared menu on a fresh office copy, disables mail and checks two seed passes before saving `hv_b3_main` or `hv_b3_main_vi`. Run `sh tools/help-video/seed/b3.sh serve` to start recording. The invitations use dummy mobile numbers only. Never copy a private link or reveal a code.

9. For [Hiring](../../../docs/handovers/helpvideos/B4_HIRING_VIDEOS_REPORT.md), stop the practice app and run `sh tools/help-video/seed/b4.sh en`, then repeat with `vi` and `id`. English and Vietnamese use today’s office copies. Indonesian first builds and checks its own office copy from today’s Indonesian phone copy. The script compares two passes before saving each Hiring copy. Start with `sh tools/help-video/seed/b4.sh serve` and use `sh tools/help-video/record-b4.sh` from the root in a second terminal.

10. For [Leave](../../../docs/handovers/helpvideos/B5_LEAVE_VIDEOS_REPORT.md), use today’s English and Vietnamese office copies. With the practice app stopped, run `sh tools/help-video/seed/b5.sh en` then `sh tools/help-video/seed/b5.sh vi`. Each checks two passes before saving. Run `sh tools/help-video/seed/b5.sh serve`, then `sh tools/help-video/record-b5.sh` in a second terminal.

11. For [Set-up](../../../docs/handovers/helpvideos/B6_SETUP_VIDEOS_REPORT.md), stop the practice app. From the repository root run `sh tools/help-video/seed/b6.sh en` and then `sh tools/help-video/seed/b6.sh vi`. Each starts with the matching office copy and checks two passes before saving `hv_b6_main` or `hv_b6_main_vi`. Start `sh tools/help-video/seed/b6.sh serve` and run `sh tools/help-video/record-b6.sh` in another terminal. The password-link button is shown only. Keep mail, scheduled jobs and external connections off.

12. For [Across areas](#across-areas-practice-copies), prepare both office copies for the same day and keep all outside connections off.

Set the two variables before the seed command each time. Substitute the exact destination name from the table in both snapshot commands. Use `dropdb --if-exists` for a new name. Never overwrite the English phone copy with office data. Keep the same practice file store for `hv_demo` across restores, including each uploaded handbook.

To restore the English phone data between languages, keep the app stopped. Check the source exists before replacing the disposable practice database.

```sh
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER
export PGHOST=127.0.0.1 PGPORT=5544
psql postgres -Atc "select 1 from pg_database where datname='hv_seeded'" | grep -q 1 &&
  dropdb --if-exists hv_demo &&
  createdb -T hv_seeded hv_demo
```

## Phone seed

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

Save the verified copy under its name in the table. The recorder selects the matching copy before each case and language. A rerun updates dates and sets the login language and time zone. It does not undo actions taken during filming. Start alerts in a fresh browser context.

Refresh the snapshot with the practice app still stopped.

```sh
PGHOST=127.0.0.1 PGPORT=5544 dropdb --if-exists hv_seeded &&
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

Keep the app stopped. Start with today's untouched phone seed in `hv_demo` immediately after saving `hv_seeded`. The phone stories need a missing day and a request waiting for Minh. The office stories need a complete week and a request waiting for Hoa.

The office seed checks that only the day locks are outstanding. If Lan's exact Friday clock request from the phone example is present, it returns that request to draft and checks that its approval closed. Any other pending correction stops the seed. Rebuild from a clean practice copy if that happens.

Repeat the seed command above twice with the same `HV_SCREEN` and set `HV_OFFICE=1` before `PGHOST=127.0.0.1` each time. Compare both `HV SEED OK` lines, including the run, slips, leave, approval, shifts, punches and reviewers. If either fails, stop here. Save the office copy separately on the same private engine.

```sh
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER
PGHOST=127.0.0.1 PGPORT=5544 dropdb --if-exists hv_office_seeded &&
  PGHOST=127.0.0.1 PGPORT=5544 createdb -T hv_demo hv_office_seeded
```

Keep the phone copies unchanged. Finish the remaining languages before starting the pinned practice app with the command above. Check that the ignored accounts map includes `hoa@sunrise.example`. The runner chooses the snapshot for each case and language. For a later phone seed, restore the phone copy first. Never use a copy changed by filming as a baseline.

## What the cases share

- DEMO Sunrise Trading has four Sales employees and three logins. The website keeps its own company and app name, reported as `app_name`. P1 website languages, logo and shared leave picker restrictions remain.
- Lan has 9 annual and 30 sick days left. Her approved annual leave is the only finished request. Sick leave accepts half days. A whole Thursday two weeks ahead awaits Minh with no file. The upload case supplies its PDF. On a new week the seed closes the old approval, removes its sample and applies again as Lan.
- Mai is away Monday and Tuesday three weeks ahead. Wednesday is a company holiday. Hoa has replied to Lan’s pay question. The published staff handbook is a generated one-page PDF with selectable text.
- Three finished payslips each show 16,718,500 VND net and −421,500 VND personal income tax. The shared tax column setting must include `PIT`. The seed checks it without changing it. Pay lines, rules, categories, department and leave names have Vietnamese and Indonesian translations. Holiday, handbook and conversation fields are single-language.
- Five shifts await confirmation next week. Last week has 40 planned hours and 40 clock hours, or 32 on Monday. Each normal day has punches from 08:00 to 12:00 and 13:00 to 17:00. The last working day before today has no punches. Today has none either. Tuesday to Friday have 14 shifts across the three weeks because today is off the roster. Other days have 15. Monday’s shift gives Home its one gap while the fix uses Friday. Overtime starts empty with a manager route.

P1 imports approved leave without new approvals or backdating checks. The contract starts open. Fixed payslip lines and direct `done` status avoid payroll processing. Earlier shifts use the acknowledgment method with a simulated time before work.

## Across areas practice copies

Start with today's two untouched office copies. Stop the practice app. From the repository root, run
`sh tools/help-video/seed/b7.sh en` and `sh tools/help-video/seed/b7.sh vi`. Each command checks two seed
passes before saving `hv_b7_main` or `hv_b7_main_vi`. Only then run `sh tools/help-video/seed/b7.sh serve`.
Use [the B7 instructions](../../../docs/handovers/helpvideos/B7_ACROSS_AREAS_VIDEOS_REPORT.md) for the private
login, recording and checks. Keep the reset on. These copies contain practice submissions, a staff question
and a position change. They have no active AI connection and cannot deliver email.
