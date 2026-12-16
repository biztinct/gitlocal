# RIZECALL ledger: rules, decisions, lessons, run log

Goal: build what the Rize hiring team asked for on the 11 December 2026 call. Owner approved the list and order on 16 December 2026. Route: Fable + Codex.

Done means: tested on a local copy and on a server clone, walked in a browser, live on the five databases, and an administrator can do it from the screen.

| Phase | What | State |
|---|---|---|
| P1 | Hiring currency, typed exchange rates, "about" amounts | briefed |
| P2 | Worldwide and several-country roles | to brief |
| P3 | Full job description on the role page; log of sent candidate emails with real sent/failed state | to brief |
| P4 | Merge duplicate candidates; all their applications | to brief |
| P5 | Hover help on Hiring fields; careers page colours and layout | to brief |

## Binding rules for every worker

1. The word "Odoo" never appears in anything a user can see or receive (labels, help, errors, emails, `.po` msgstr). Say "Payobook" or "the system". Technical names and comments keep the real name.
2. Very easy English. Short sentences, everyday words, one decision at a time. No "requisition", "record", "sync", "config". Words in use: role, hiring request, sign-off, hiring manager, recruiter, talent lead, stage, advert, offer.
3. Shared screens serve every client. Never hard-code a client's name, country or currency.
4. Follow the existing look: shared tokens and components, Lucide icons through `ic()`/`gsIcon()` using names that exist in `pb_import_kit/static/src/js/import_icons.js`. Never restyle a `pbgs-` class. Light and dark.
5. Every new string gets Vietnamese and Indonesian entries in `pb_hiring/i18n/vi_VN.po` and `id_ID.po`. Append as text. Look the msgid up first: if it exists, add the missing `#.` and `#:` lines to that block. Each block needs `#. module: pb_hiring`, `#. odoo-python` or `#. odoo-javascript`, and a `#: code:addons/...:0` line (`#: model:...` for field and selection labels).
6. Gates are on the server. Every public verb starts with its permission check. `sudo()` only for named, commented reads or writes. Never use a context key as a permission.
7. No customer data, spreadsheets or secrets in any file. Test records start with `DEMO`.
8. Workers do not commit, push, deploy, connect to any server, or start other agents.
9. Read before coding: `docs/handovers/openrole/OPENROLE_LEDGER.md` rows LP12, LP13, LP16, RF27, RC13, OR5, OR15, OR19, OR31, OR35.

## Decisions

| Id | Decision | By |
|---|---|---|
| RD1 | Rates are typed by an administrator and shown with their date | Owner, 16 Dec 2026 |
| RD2 | Email log covers sent emails first; replies later | Owner, 16 Dec 2026 |
| RD3 | Hiring keeps its own rates. The shared rate table re-prices company reports and has finance sign-off, so Hiring never writes to it | Fable |
| RD4 | Stored money is never converted. Converted amounts are worked out when read and always say "about" with the rate's date | Fable |
| RD5 | Every role keeps `country_id` as the country that handles it, also when the role is worldwide (about 100 readers depend on it) | Fable |
| RD6 | Offers stay in the local currency of the country; the hiring currency is shown beside them | Fable |

## Lessons

| Id | Phase | Lesson |
|---|---|---|

## Run log

| Task | Who, effort | Start / finish (Sydney) | Checked | Sent back |
|---|---|---|---|---|
| Finders: currency and country; set-up screens | Haiku 5.5, low (two) | 16 Dec, about 14:55 | Orchestrator read the cited code | no |
