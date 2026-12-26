# SETTINGSFLOW P3 — small settings answered on the page (inline steps)

Builder: one Opus subagent. Architect: Fable (in-session). Read first, all binding:
`SETTINGSFLOW_PROGRAM.md`, `SETTINGSFLOW_LEDGER.md` (SF-R1…R10, SF1…SF23), `SETTINGSFLOW_P2_REPORT.md` (the page you
are extending: `settings_studio.js`, `step_facts.py`, the shell's index mode), `docs/design/GUIDED_STUDIO_STANDARD.md`,
target look `docs/design/settings-guided-poc.html` (middle column with switches / tiles; "Where this shows" previews;
click Main › Pay run review, Attendance approvals, PayAI, Outgoing email; Workforce › Employee self-service;
People tab's Ask HR step, which now lives in Home › Settings).

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`; rebase on `origin/19.1` (P2 at `1343156e0`).

## 0. Rules (restate before any user-visible string)

- Never "Odoo" in anything a user sees (labels, tiles, toasts, confirm text, `.po` msgstr). Technical names stay.
- Screen words, few words: a tile = title + one line of about 8 words. Questions stay as P2 wrote them.
- Saving a real setting on a LIVE database is forbidden during verification: on live sites only open the steps,
  look, and leave. All saving is tested locally.
- Never a password in a file, a commit, a log line or the browser. The email password never leaves the server.
- Never deploy to `abm`; never `rsync --delete` into the addons root; never force-push `19.1`; check staged files
  for secrets/customer data (no `RIZE/`, no `outputs/`). Codex coordination per SF11.

## 1. Scope

| # | Step (where) | What the owner sees in the middle column | Right column, "Where this shows" |
|---|---|---|---|
| 1 | Pay run review (main › Payroll) | Choice tiles: **10%**, **20%**, **30%** (tagged "Usual choice" = the module's default), **50%**, **Off**. A value that is none of these shows as a 5th selected tile "Your own: N%" plus a small number field ("Other…") to type any whole number ≥ 0 (0 = off, said beside it). | "Payslips marked Need review" — ONLY if a real function can count, for the latest pay run the reader can see, how many payslips cross the chosen limit (find the function `pb_payslip_review` itself uses; never re-implement the sum). Otherwise the chips only. |
| 2 | Attendance approvals (main › Payroll) | Two switches for **this company** (company name shown as the card's small heading): "Pay reads approved weeks only" / "Stop a pay run while weeks wait". Turning the second ON asks first (shell `confirm`): title "Stop pay runs until weeks are approved?", line "A pay run cannot start while any week waits.", ok "Turn on", `safe: "cancel"`. | Chips + one sentence that follows the switches ("Unapproved weeks are left out of pay" / "Pay reads every recorded hour"). |
| 3 | Employee self-service (Workforce › Settings) | Two switches for this company: "Clock in and out" (From phone or computer) / "Record project time" (Hours against projects each week). | A mini "My Payobook" picture: two chips, greyed when off. |
| 4 | **Ask HR — premium** (Home › Settings) | Choice tiles: **The HR team queue** ("Anyone in HR can pick it up", Usual choice) / **One named person** ("They get every new question first"). Choosing the second shows a person picker: active internal users of this company only, with avatar + name, searchable (≥ 2 letters), max 8 results. Saving "One named person" with nobody picked is not allowed (inline message "Pick a person, or choose the HR team queue"). | A sample question bubble "When is my contract renewed?" and below it "Goes to <the HR team queue / Name>". Plus live facts already shown by P2 (open questions). |
| 5 | PayAI can act (main › System) | Three switches **Look**, **Prepare**, **Decide** (each with its one-line meaning from the existing form's help text, shortened) + the voice "go ahead" switch if the field exists. Turning **Decide** ON asks first: "Let PayAI decide for people?" / "It can finish tasks without a second check." / ok "Turn on" / `safe: "cancel"`. | A sample exchange: question "Book Friday off for me" and the answer that matches the highest tier switched on (Look: "Here is how many days you have left. Book it from Time."; Prepare: "I have prepared the request. Send it?"; Decide: "Booked and sent to your manager."; none: "PayAI will only answer questions."). These are fixed example sentences, labelled "Example". |
| 6 | Outgoing email (main › System) | NO password, NO server fields here: editing stays in its pop-up (Open). The card shows: "Sends with" = the company's own server name / "Payobook's mail"; "Emails come from" = the allowed sender; and a button **Send a test email to me** (outline). Result in place, plain: "Sent to <your address>. Check your inbox." / "Could not send: <short reason>. Open the server settings to fix it." | Chips + "From" / "Subject: Test email from <company>". |
| 7 | Email warning rule (P2 SF23 refinement) | When this database has **no outgoing server at all** (no active `ir.mail_server` row AND the server config's `smtp_server` is empty or `localhost`), the step is neutral, its fact says "Not set up here", and it is not counted on At a glance. Failures are a warning only when a server exists. (Owner ruling 2026-11-11: rize, sudima, p0clone are silent on purpose.) | — |
| 8 | Ways back (SF20) | Calendar providers' own "← Settings" returns to **Calendar › Settings** when opened from there. The Learning settings screen and Kinds of leave get the standard back chip naming the page they came from. | — |
| 9 | At a glance (SF21) | A menu tile is shown only when that menu's Settings page has at least one step for this reader (reuse the cheapest true check; one server call). | — |
| 10 | PayAI's own description of Settings | Mention At a glance and Find a setting, in the same few words as the Learn screen guide (P2 report §6). | — |

**Every inline change:**
- Saves the moment the tile or switch is pressed, through the existing seam `res.config.settings.pb_save_section`
  (`pb_settings/models/native_sections.py:26`).
- Shows a quiet "Saved" tick by the control.
- Shows the shell toast "<Setting> changed" with an **Undo** action that saves the previous value back.
- If the save is refused, the control returns to the old value and the server's plain message shows on the step.
- The step's rail status and the P2 facts refresh after a save.
- The step keeps its **Open** button as a quiet link "More options" (outline), for the full form.

### Binding non-goals
- Zoho single sign-on, Branding and Demo data stay **facts + Open** (architect ruling, see ledger SF-R11):
  - Zoho needs a secret.
  - Branding changes every screen, the logo upload included.
  - Demo data adds and removes records, and the owner's standing rule says demo data on payobook is kept.
- No "Ask a test question" for PayAI. A real question costs a model call; that is a later decision.
- No First time mode, no "Needed first", no Check and go live, no sign-up landing (P4). No Learn practice-copy redraw (P4).
- No change to which cards exist, their gates, or `settings_homes.js`.

## 2. Verified plumbing (do not re-derive)

| Fact | Where |
|---|---|
| Scoped save: `pb_save_section(section, changes)` — system-only (`AccessError` otherwise), rejects fields outside `SECTIONS[section]`, writes company fields for `attendance_approvals` (`company.write`), per-company params for ESS clock (`CLOCK_PARAM % company.id`), project time (`PARAM % company.id`), Ask HR owner (`OWNER_PARAM % company.id`, validates active internal user of this company), else `config_parameter` (review pct as string; `< 0` refused) | `pb_settings/models/native_sections.py:7-66` |
| Sections and their fields: `attendance_approvals` (`pb_timesheet_payroll`, `pb_timesheet_block_run`), `pay_run_review` (`pb_review_change_pct`), `employee_self_service` (`pb_ess_portal_clock`, `pb_me_project_time_enabled`), `ask_hr` (`pb_ask_hr_owner_id`) | same, `SECTIONS` |
| The native cards and their view xmlids / selectors | `pb_settings/static/src/js/native_settings.js:10-56` |
| Review pct field: Integer, `config_parameter=CHANGE_PARAM`, `default=DEFAULT_CHANGE_PCT` | `pb_payslip_review/models/review_flags.py:180` |
| Attendance company fields | `pb_timesheet_approval/models/res_company.py:22,28` (+ settings mirror :39,:41) |
| PayAI tiers: `payai_tier_look`, `payai_tier_prepare`, `payai_tier_decide`, `payai_voice_go_ahead` on `res.company` (`:23-40`) and mirrored on `res.config.settings` (`:50-56`); its card opens `pb_payai_actions.action_payai_can_act` (a res.config.settings form, view `payai_can_act_form`). Not yet a `SECTIONS` entry: **add** `payai_can_act` with these four fields, saved by `company.write` like `attendance_approvals` (check the settings fields are `related='company_id.…'`; if they are not, follow whatever their own `set_values` does — never two stores) | `pb_payai_actions/models/res_company.py`, `pb_payai_actions/views/res_config_settings_views.xml:68` |
| Outgoing email: model `pb.company.mail.settings` (wizard over the company's `ir.mail_server`, `res.company.pb_outgoing_mail_server_id`, system group), `action_test` exists (`:87`), `may_manage_email(env)` (`:9`); the password field is write-only and never displayed | `pb_settings/models/outgoing_email.py` |
| Owner rulings on email: rize / sudima / p0clone silent on purpose; payobook has real failures (`mail_from_missing`, no alias domain) — do NOT fix the queue, do NOT re-send, do NOT add an alias domain | memory (architect), SF23 |
| The page: `settings_studio.js` (`STEP_WORDS`, `SettingsStudio`), facts server `step_facts.py`, hub tiles | P2 report |
| Ways back to fix | SF20 (Calendar providers in `pb_calendar_admin`; Learning settings screen; Kinds of leave in `pb_leave_setup`) |

## 3. Architecture

- **Server (pb_settings):** add `res.config.settings.pb_read_section(section)` — same guard as `pb_save_section`,
  returns `{field: value}` for the current company. A many2one comes back as `{id, display_name}` and a
  boolean as a boolean. Read the values through the settings model's own `default_get` / `get_values` so the
  stored place is never second-guessed. Add `payai_can_act` to `SECTIONS` and its save branch. Add
  `pb.settings.email_test()`, which uses `may_manage_email`:
  - It sends a real test to the current user's email through the company's SAVED server, with an explicit
    `email_from` = the server's allowed sender.
  - It returns `{ok, to, reason}`, with `reason` in plain words, mapped from the SMTP exception class: connection
    refused, login refused, sender refused, no address on your user.
  - It never raises a raw error, and never logs or returns the password.
  - A user without an email address gets "Add an email address to your user first."
- **Server (people picker for Ask HR):** `pb.settings.askhr_people(term)` — system-only, active internal users of
  `self.env.company`, `ilike` on name, limit 8, returns `{id, name, avatar_url}`.
- **Client:** one small inline-editor layer in `settings_studio.js` (or `settings_inline.js` beside it): a map
  `INLINE = {<step ref>: {section, render: "tiles"|"switches"|"askhr"|"email", …}}`. Reuse the shell's
  `GsChoiceTiles` (`pbgs-choice`, "Usual choice") and add a shell **switch row** part only if the shell has
  none (additive, SF-R9). Do not hand-roll a second tile style. Use `studio.ask` for the saves (it drops late
  replies). The toast's Undo goes through `studio.toast(msg, {kind: "ok", action: {label: "Undo", run}})`.
- **Rail status after a save** reads the new value in words ("30%", "Approved weeks only", "HR team queue",
  "Look · Prepare").

## 4. Tests (baseline first on a fresh `sf_base` copy; same suites as P2 + `pb_payai_actions`,
`pb_timesheet_approval`, `pb_ask_hr`, `pb_payslip_review`, `pb_calendar_admin`/its module, `pb_leave_setup`)

- **T1** `pb_read_section` for each of the five sections returns the values `pb_save_section` just wrote (round
  trip), for the current company only; a second company's values are untouched.
- **T2** A non-system user gets `AccessError` from `pb_read_section`, `pb_save_section('payai_can_act', …)`,
  `askhr_people`, `email_test`.
- **T3** `payai_can_act` save rejects any field outside its four; writes only `self.env.company`.
- **T4** `askhr_people` returns only active internal users of the current company, ≤ 8; saving an owner from
  another company is refused (existing validation).
- **T5** `email_test` with no server, with a server that raises `SMTPConnectError` (patched), with a user
  without email → each returns `ok: False` and the plain reason; with a patched successful send → `ok: True`;
  the password string never appears in the result or in captured logs.
- **T6** Email rule: no `ir.mail_server` and `smtp_server` localhost → `step_facts` email ref has no `warn`
  and its value is "Not set up here"; with an active server + an exception mail → `warn`.
- **T7** Static: words (no "Odoo", `_t` literals, `.pot` complete — SF16), icons exist, no emoji; every INLINE
  ref is a real step ref and its section a real `SECTIONS` key.
- **T8** P1/P2 tests unchanged and passing.

## 5. Browser walk (local, console open; SF5, SF6, SF22)

- **W1** Pay run review: pick 20% → Saved, toast, rail shows "20%"; Undo → back to the old value; type 15 in
  Other… → "Your own: 15%"; reload → still 15; set it back to the original.
- **W2** Attendance approvals: switch 2 ON → confirm → Cancel leaves it off; ON → Turn on → saved; Undo.
- **W3** Employee self-service on Workforce › Settings: both switches, the preview chips follow; reload keeps them.
- **W4** Ask HR on Home › Settings: One named person → picker → choose → Saved, preview "Goes to <name>"; choose
  HR team queue → Saved; One named person with nobody → the inline message, nothing saved.
- **W5** PayAI can act: switches, Decide asks first, the example answer follows the highest tier.
- **W6** Outgoing email locally with no server → "Not set up here", Send a test → plain failure; no password in
  the network panel.
- **W7** Ways back: Calendar providers → "← Calendar settings" (or the chip) returns to Calendar › Settings;
  Learning settings and Kinds of leave have a back chip that returns to their Settings page.
- **W8** At a glance hides the tile of a menu with no step for this reader.
- **W9** Regression: Add employee, Leave policies, Workforce setup unchanged (same check as P2 W7).
- **W10** Narrow widths 1000 / 700px: tiles wrap, switches stay readable.

## 6. Lessons (SF-R6, SF8, SF11)
Lessons and tips that say "open Settings › Pay run review and change …" now say it is changed right on that step
(EN + VI); any lesson describing Ask HR's old settings form likewise. Regenerate, `--check`, bump `pb_learn`
above upstream.

## 7. Release
- Read `/opt/deploy-notes.md` first; bring onto `origin/19.1`; push `HEAD:19.1`.
- `WHO="Opus SETTINGSFLOW P3" tools/release.sh normal <only the modules you changed> upgrade`.
- If a later commit already carried yours live, verify instead (SF11).
- **Live check on payobook.com as the QA user, LOOK ONLY** (no switch pressed, no tile chosen, no test email
  sent):
  - Pay run review shows the current value selected.
  - Ask HR shows the current choice.
  - Outgoing email shows its sender, and its warning still matches SF23.
  - rize shows "Not set up here" with no amber.
  - 0 console errors.
- Versions ×5; module trees hash-identical.

## 8. Report — `SETTINGSFLOW_P3_REPORT.md`
1. Commits. 2. Tests before → after with failing names. 3. Each inline step: what it saves, where, the words
used (EN + VI). 4. Email rule result per database (which are now neutral, which amber, and the counts). 5. Ways-back
fixes. 6. Lessons changed (old → new). 7. Release line, versions ×5, hash, live look. 8. Deviations with
reasons. 9. Open questions for P4. 10. New gotchas → ledger SF24+.
