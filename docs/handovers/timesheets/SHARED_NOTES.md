# TIMESHEETS redesign — shared notes for every worker

Goal: rebuild the Workforce › Timesheets screens to the approved mock-up `docs/design/timesheets-redesign-poc.html`
(open it in a browser first; it is the visual and wording reference). Plan and verified code facts: `PLAN.md`, `RUNLOG.md` in this folder.

## Hard rules
- Work ONLY in the worktree named in your brief. Do not commit, push, deploy, ssh, touch any server, or start other agents.
- NEVER write "Odoo" in any text a user can see (labels, help, errors, toasts, manifest name/summary, PO msgstr). Product name: Payobook. Technical identifiers stay as they are.
- Never hard-code a customer's name, people or project notes in code, tests, help or examples. Demo/test records: prefix `DEMO`. The repository is public: no customer data, no passwords.
- Very easy English, short sentences, few words per screen. The owner's rule for these screens: "less chaos, less to read". No helper sentence that is not needed. No technical field names, record numbers (ATC/…) or state codes in a headline.
- EVERY clock time a user sees is `hh:mm AM/PM` with a two-digit hour (07:30 AM, 04:30 PM). Dates read `Mon 9 Nov` (add the year only where the period is not obvious). Never show a raw timestamp, seconds or a UTC offset.
- An empty clock box is BLANK: no placeholder time, no suggested value. A time appears only when the user picks it or presses "Use shift times".
- Time entry is through the time picker (hour, minute, AM/PM, Done, Clear); free typing into the box is not offered.
- Names of the kinds of hours (owner decision): Normal hours, Overtime worked, Overtime approved, Over the limit (estimate), Bonus hours approved, Night hours.
- Design bar (owner, verbatim): "extreme WOW, intuitive, out-of-this-world experience, best in class": a hero moment, zero dead-ends (empty, loading, error, partial, huge states all designed, each failure names its reason and next step), plain language, motion with purpose, keyboard and multi-row ergonomics. Score yourself against it in the report.
- Reuse the Payobook look already on these screens: Inter, primary `#5A4BB0`, existing tokens, buttons, drawers, the shared filter pattern. Lucide icons through the module's existing icon helper; never emoji or Font Awesome. ONE solid primary button per row or bar; the rest outline or quiet links. No decorative gradients.
- Contrast 4.5:1 normal text, 3:1 large text and focus rings. Visible keyboard focus. Icon-only buttons need an accessible name. Desktop only for this programme (no phone layout work), but nothing may overflow the page at 1280 px.
- Shared screens work for every tenant and company: respect the existing company and access filters; no per-row database queries in a list (batch them).
- Translate every new user-visible string to Vietnamese in the module's existing `i18n/vi_VN.po` (follow the entries already there; code strings need their `#. odoo-python` / `#. odoo-javascript` reference). Update the lesson text in `pb_time_hub/learn_manifest.py` (en and vi) when the screen it teaches changes.
- Bump the manifest version of every module you change.

## Local test copy
Odoo source and venv: `~/odoo19`. PostgreSQL is local. Recipe: docs/handovers/leavepolicy/LEAVEPOLICY_REPORT.md:220-228 and
docs/handovers/openrole/OPENROLE_P8_REPORT.md. Base database to copy: `or8_walk` (DEMO data): `createdb -T or8_walk ts_<yours>`; it predates the
current code, so upgrade it to your worktree once, then copy that for test runs. If it has no shifts, punches or exceptions, make DEMO ones in the
test database (not in data files). Use a free `--http-port`, never `--no-http` with tests, `--max-cron-threads=0`, no email. Test command shape:
`-u <module> --test-enable --test-tags /<module> --stop-after-init`; check the log says "of N tests" with N > 0. Drop every database you made
when finished, except one walk database whose name you report.
Browser: headless system Google Chrome through `playwright-core` (OPENROLE_LEDGER OR7). Delete your screenshots after looking at them yourself.

## Report (300 words or fewer, longer detail in a file next to your brief)
What changed (files), what was run and the result, what you saw in the browser at 1440 px, contrast figures, your score against the design bar,
anything open. State failures plainly. Compare any failing test against the base before calling it pre-existing.
