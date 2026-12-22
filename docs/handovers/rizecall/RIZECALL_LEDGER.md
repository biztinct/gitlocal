# RIZECALL ledger: rules, decisions, lessons, run log

Goal: build what the Rize hiring team asked for on the 11 December 2026 call. Owner approved the list and order on 16 December 2026. Route: Fable + Codex.

Done means: tested on a local copy and on a server clone, walked in a browser, live on the five databases, and an administrator can do it from the screen.

| Phase | What | State |
|---|---|---|
| P1 | Hiring currency, typed exchange rates, "about" amounts | built, first check done, fixes out |
| P2 | Worldwide and several-country roles | briefed, starts when P1 passes |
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
| RD7 | An application is the only person record. All of a person's applications show together; merging puts others away into one chosen application, also across roles; interviews of another role never move (client's own words: fields combine and move into a chosen job) | Fable |
| RD8 | Careers page: the client asked to change colours and layout themselves, so it is a set-up screen with draft, live and go back, shared by every client; no new design is imposed | Fable |

## Lessons

| Id | Phase | Lesson |
|---|---|---|
| RL1 | P1 | `or8_base` is behind main (missing `pb_leave_path_use.unit_key`). Use `rc_base`, upgraded to main at 5a7758e6c |
| RL2 | P1 | Sign-off facts are printed to approvers as they are. Never put a stand-in number in one; no single number is safe for both "above" and "below" limits |

## Run log

| Task | Who, effort | Start / finish (Sydney) | Checked | Sent back |
|---|---|---|---|---|
| Finders: currency and country; set-up screens | Haiku 5.5, low (two) | 16 Dec, about 14:55 | Orchestrator read the cited code | no |
| P1 build | Codex gpt-6.3-astra, high | 16 Dec, 15:00 / 15:28 | Orchestrator read the money, budget and access code | yes, below |
| P1 check | Opus 5.5, high, new agent | 16 Dec, 15:29 / 15:35 | 7 findings, no money leak | fixes 1 to 7 sent to the same Codex worker |
| P1 fixes 1 to 7 | Codex gpt-6.3-astra, high | 16 Dec, about 15:41 | Full suites, old code against new: 924 tests, 3 failures only in new | no, two small fixes by the orchestrator: rate column kept float noise (25000.000000000022), request card label overwritten by a loop variable. 45 affected tests then 0 failed |
| P1 re-check | Opus 5.5, high, new agent | 16 Dec, 17:20 / 17:26 | 4 real problems (board chip currency, cleared rate returning, over-budget email, rate hint to team heads) | round 2 to the same Codex worker |
| P1 screen walk 1 | Sonnet 5.5, medium | 16 Dec, 17:20 / 17:34 | Sums right; note language, number and date styles, card look | in round 2 |
| P1 round 2 | Codex gpt-6.3-astra, high | 16 Dec, about 17:35 / 17:44 | Full suites on a clean copy: 929 tests, the same 14 failures as the old code | |
| P1 check and walk 2 | Opus 5.5 high; Sonnet 5.5 medium, both new | 16 Dec, 18:20 / 19:32 | All nine points hold; small items left | fixed by the orchestrator: mixed saved note, rates typed ahead, symbol spacing |
| Check of the orchestrator's fixes | Codex gpt-6.3-astra, high, read only | 16 Dec, about 20:17 | Two gaps in the typed-ahead rates | fixed; affected tests 0 failed |
| P2 build | Codex gpt-6.3-astra, high | 16 Dec, 20:20 / 20:47 | Upgrade clean; suites of six modules: one real new failure (country change refused with an offer out) | yes, round 1, 11 points |
| P2 check and walk | Opus 5.5 high; Sonnet 5.5 medium, both new | 16 Dec, 20:50 / 21:10 | No blocker; one-country roles differed in three ways; screens A to H work | in round 1 |
| P2 round 1 | Codex gpt-6.3-astra, high | 16 Dec, 21:40 / 21:48 | 98 affected tests: only failures main already has, plus one wrong test, corrected by the orchestrator | re-check follows |
| P3 finder | Haiku 5.5, low | 16 Dec, 20:50 | Orchestrator read the gaps | no |
| P2 re-check and walk 2 | Opus 5.5 high; Sonnet 5.5 medium, both new | 16 Dec, 22:15 / 22:40 | All 11 fixes hold; one gap for people who joined | fixed by the orchestrator with a test; two display points went to P3 round 1 |
| P3 build | Codex gpt-6.3-astra, high | 16 Dec, 22:15 / 22:29 | 17 affected tests, 0 failed | yes, round 1, 10 points |
| P3 check | Opus 5.5 high, new | 16 Dec, 22:31 / 22:40 | Access holds; six problems (resend to a rejected person, lost text, over-hiding) | in round 1 |
| P3 round 1 | Codex gpt-6.3-astra, high | 16 Dec, 22:42 / 23:00 | full suites, re-check and walk follow | |
| P4 and P5 finders | Haiku 5.5, low (two) | 16 Dec, 22:35 and 22:50 | Orchestrator re-read the call notes: merge across roles, and careers look is self-service | no |

| P1 to P3 full tests | orchestrator | 16 Dec, 22:50 / 17 Dec 00:39 | 1,171 tests, 30 failures, all on the list of the code before | no |
| P3 re-check, walk | Opus 5.5 high; Sonnet 5.5 medium | 16 Dec, 23:40 | Try again could resend an old video link; joining link to another address | round 2, 10 points |
| P4 build, rounds 1 and 2 | Codex gpt-6.3-astra, high | 17 Dec, 00:00 / 01:20 | Every merge failed where the survey add-on is missing (orchestrator fix); shared addresses, pools, pay answer, followers | two rounds |
| P4 checks and walk | Opus 5.5 high (two); Sonnet 5.5 medium | 17 Dec, 00:20 / 01:00 | All points hold after round 2; 50 tests pass | |
| P5 build, round 1 | Codex gpt-6.3-astra, high | 17 Dec, 01:12 / 02:17 | WebP saving fails in this system; t-field on dd crashes a page; unreadable text with the dark set; a query per role | round 1, 19 points |
| P5 check and walk | Opus 5.5 high; Sonnet 5.5 medium | 17 Dec, 01:17 / 01:45 | see above | |

Left for P3: on a phone in dark mode the candidate drawer's "CV profile" and "CV review and reminders" headings are almost invisible (about 1.1:1); "0 VNDa month" lacks a space on the offer; the budget sentence shows twice on the role page.

Lesson RL3: run long local jobs under `caffeinate -i`; the computer slept for 30 minutes in the middle of one.
- RL4: the image tool in this system registers only a few formats; import the WebP plugin explicitly, and test through a fresh server process.
- RL5: QWeb refuses `t-field` on `dd`, `li`, `tr`, `td`. Render every changed page in a test.
- RL6: check that a field exists on a model before searching it; optional add-ons are not installed on the live databases.

### 17 December 2026, server check (orchestrator)
- P5 round 2 checked by a screen walk: offer page unreadable in dark mode (ours, put back to the live look), "More" icon over its word, help label and tab labels too faint. Fixed by the orchestrator, reviewed by gpt-6.3-astra.
- RL7: the server's PostgreSQL has JIT, the local Homebrew one does not. `_person_groups` took 10 s without table statistics (plan order) and 5 s with them (JIT compile of a 10 ms query). Edges first with OFFSET 0, `SET LOCAL jit = off`. Any recursive or large CTE must be timed on the server clone.
- RL8: the local machine has no PDF tool. Make the offer letter on the clone.
- P2–P5 LIVE ×5 17 Dec 2026 06:52 Sydney (pbrel-20261216-194250-71789, fa7e3216c). Open: rates and currency from Rize, offer emails off on Rize, nightly backup schedule line.
- RL9: `%` in a cron line ends the command. The release script accepts a backup up to 30 h old, so a missed night passes silently: look at the backup time, not the rule.

### P6 — careers page editor (21–22 Dec 2026)

- Owner request 21 Dec: no way to edit the careers page after a role exists, too few widgets. Mock-up approved ("ok start building it"): four entry points, 14 sections, per-section style on top of the page-wide Style tab, drag and arrows. Mock-up kept as `P6_MOCKUP.html`.
- Route Fable + Codex. P6A (schema v2, sections, talent pool, public rendering) and P6B (editor, entry points, help) by gpt-6.3-astra high; fix rounds 1–5 from briefs in this folder; P6C visitor look. Reviews by new Opus 5.5 high agents (three), screen walks by Sonnet 5.5 medium (three). Orchestrator edits (Sass `max()`, Stay button, Rize closing band, .po markers) checked read-only by gpt-6.3-astra.
- Tests: 1,431 Hiring and lesson tests on a plain local copy, no new failure (31 old, also on main); 54 with rize_website, 0 failed, locally and on the server clone.
- Released 22 Dec 2026 11:22 Sydney with the colour keys row and Helpdesk (owner lifted its pause): pbrel-20261222-001257-56749 at ec06af243, OK ×6, 550s down. pb_hiring 19.0.2.50.0, pb_learn 19.0.20.13.53, rize_website 19.0.1.7.0 (rize).
- Lessons: launch `codex exec` with `< /dev/null`; a bare Sass `max()` with mixed units silently drops the whole stylesheet; wrap long server runs in `caffeinate -i` (the Mac slept four times); `tools/release.sh` treats any pending row containing the word HOLD next to a module name as held, so a lifted hold must be reworded; `clone_cleanup.py` refused `claude_clone` twice (stale registry record → "already registered" / "review this environment first"), removed by hand, tool needs a fix.
- Left open: round 5 editor fixes and the plain visitor page at phone width not re-walked in Chrome; standard confirm dialogs not dark-themed; on Rize's page the "What you'll help build" band and the Rize footer cannot be hidden from the editor; preview for a company on another host unverified; no signed-in live walk.
