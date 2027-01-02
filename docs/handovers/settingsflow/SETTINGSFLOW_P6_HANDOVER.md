# SETTINGSFLOW P6 — "Everything in place", part 1: fields and the list editor (handover)

Architect: Fable, 2026-12-07. Builder: Opus. Read first: `SETTINGSFLOW_PROGRAM.md`, `SETTINGSFLOW_LEDGER.md`
(rulings SF-R1…R18, gotchas SF1–SF43), the P3 and P4 handovers + reports (inline steps, `pb_save_section`, Undo
toasts, First time), and **the approved prototype `docs/design/settings-inplace-poc.html`** (open it in a browser;
artifact https://claude.ai/artifact/LWBUkAQtvwQ5JA5rLJ1gA2). Also read `AGENTS.md` (release hours, PENDING log,
testing) — it is binding.

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow` (fetch + rebase on
`origin/19.1` first).

## 0. Owner decision (2026-12-07, SF-R18) and standing rules

- **Every setting is changed in the middle area. No "Open" button for normal changes.** Three patterns: fields
  (P6), lists edited as rows (P6 builds the block + 2 lists; P7 the rest), big builders shown inside the page with
  the settings list shrunk to icons (P8). SF-R11 ("Zoho, Branding, Demo data stay facts + Open") is withdrawn.
- A small, quiet text link "More options" is allowed ONLY where the full screen holds rarely used extras; the
  normal change must never need it.
- **White-label:** "Odoo" never appears in any user-visible string. Technical identifiers unchanged.
- Shell changes are additive (SF-R9); Add employee, Leave policies, Workforce setup must render byte-identical.
- Facts and saves run under the reader's own rights (SF-R8); a reader without write rights sees read-only values.
- Releases only in Sydney hours (Mon–Fri 01:00–12:59, Sat–Sun all day) — see §7. Never `abm`. Never force-push.
- **No live data change in this phase.** Never press Remove demo people, never switch or edit an email sender,
  never touch a mail queue on a live site.

## 1. Scope

### 1.1 Shared building blocks (`pb_guided_studio`, additive)
- **`GsFields`** (if P3 did not already give one — check P3's tiles/switches first and extend, don't duplicate):
  text, number, pick (tiles), select, switch, **write-only secret** ("Set · Replace" — the value never comes back
  to the browser; SF-R30 stays), image upload (logo) with preview.
- **`GsListEditor`** — the prototype's list: column types `text`, `number`, `select`, `switch`, `static`; rows
  edited in place (save on blur/change, one row at a time); "Add …" row at the bottom (Enter adds); remove a row
  only where the model allows (archive, never hard delete) and only after a confirm; Undo toast after every save
  (P3 pattern); read-only rendering for readers without write rights; empty state; validation message under the
  cell; horizontal scroll inside the card at phone width (never the page); keyboard: Tab through cells, Enter in
  the add row. Rows are paged at 50 with "Show more".

### 1.2 Fields in place — the six steps P1–P5 left as "Open" (prototype `f:`)
| Step (page) | In place | Notes |
|---|---|---|
| Your company (main) | Company name, tax number, country, logo | `res.company` of the current company, reader's rights. Country feeds the P4 done rule. |
| Outgoing email (main) | When a sender exists: "Sending is on" switch, server address, port, security, user name, password (write-only), "Emails come from". When none: the same form as "Add a sender". Keep "Send a test email to me". | `ir.mail_server`. Same permission pair as today (`may_manage_email`). Password never read back. The SF-R13 warning stays. |
| Branding (main) | Product name, main colour, website, loader logo | Add `branding` to `INLINE_SECTIONS` (read-back allowed; logo as a preview URL, not base64 in the read). |
| Zoho single sign-on (main) | On switch, client ID, accounts URL, allowed domains, auto-link by email, client secret (write-only) | `zoho_sso` section; `pb_read_section` must NEVER return `pb_zoho_sso_client_secret` (test it). |
| Demo data (main) | Count of demo people + "Add demo people" / "Remove demo people", each asking first | Reuse the existing demo-data actions; read what the card opens today. Remove = confirm dialog naming the count. |
| Overtime ceilings (Workforce › Settings) | The ceilings the model holds (daily … annual) per company, as fields or a small list | `pb.ot.ceiling` (`pb_hr_workforce/models/ot_ceiling.py:28`); show the legal cap beside each, refuse values above it if the model does. |

### 1.3 Two lists with `GsListEditor`
| Step | Columns (map to real fields; drop a column the model does not have, say so in the report) |
|---|---|
| Kinds of leave (Workforce › Settings) | Kind (name), days a year (whatever "allowance" the Kinds of leave screen shows today), paid, on (active). Add a kind. |
| Job structure (People › Settings) | Job (name), level (whatever the job structure screen calls level/grade), people (count, static), hiring now (the field Hiring uses to show a role). Add a job. |

Each of these steps keeps its live facts in the rail line; the middle shows the editor, not the facts card.

## 2. Non-goals
- The other ~23 list/choice steps (P7) and the 10 big builders (P8). Leave them as today.
- No change to Learn content (a later catch-up), except: if a lesson's Show-me anchor points at an Open button you
  removed, keep the anchor working or re-point it, and list it in the report.

## 3. Facts (verified by the architect)
- `SECTIONS` / `INLINE_SECTIONS`: `pb_settings/models/native_sections.py:7–31`; `pb_read_section` + `pb_save_section` there.
- Step words: `pb_settings/static/src/js/settings_studio.js` (`company` L71, `zoho_sso` L96, `email` L98, `branding`
  L104, `demo_data` L110); the email lead logic L377–384 (SF-R13).
- Overtime ceilings model `pb.ot.ceiling` `pb_hr_workforce/models/ot_ceiling.py:28`; action
  `pb_hr_workforce.action_pb_ot_ceiling` (Workforce › Settings, `workspace_settings.js:33,69`).
- Everything else: read the code; record anything surprising as a new gotcha SF44+.

## 4. Tests (numbered; add to `pb_settings` / `pb_guided_studio`)
T1 every new inline section saves only its own fields (SECTIONS guard) and refuses a reader without rights.
T2 `pb_read_section('zoho_sso')` never contains the client secret; the email read never contains the password.
T3 Branding read/save round-trip; logo returned as a URL.
T4 Company save changes `res.company` of the current company only (two-company test).
T5 Demo remove refuses without the confirm flag; add/remove reuse the existing actions.
T6 Overtime ceiling above the legal cap refused (if the model has the rule).
T7 `GsListEditor` contract: add, edit, archive, read-only mode, 50-row paging (JS/QUnit or Python static contract —
   follow what `pb_guided_studio` already uses).
T8 Kinds of leave + Job structure save through the ORM under reader rights; a reader without write rights gets
   read-only rows.
T9 The shell output for Add employee / Leave policies / Workforce setup is byte-identical before/after.
T10 No "Odoo" in any new user-visible string; `.pot` + `vi_VN.po` updated for every new string (SF16).
Run the touched suites before/after; report the failing-name diff (no new failing name).

## 5. Walks (local first; SF9, SF36, SF37)
W1 Main › Your company, Branding, Zoho, Outgoing email, Demo data: change, see Saved, Undo. Screenshots.
W2 Workforce › Overtime ceilings and Kinds of leave: edit a row, add a kind, archive with confirm, Undo.
W3 People › Job structure: rename, change level, add a job.
W4 First time mode still works (needed-first steps that are now in place: Your company, Job structure, Kinds of leave).
W5 Widths 1440, 1280, 700 px: no page-level sideways scroll; contrast ≥ 4.5:1 on labels; focus visible.
W6 Vietnamese.
W7 Console clean.
Delete every screenshot you made when done (AGENTS.md).

## 6. Server test copy (required — this phase changes styling; AGENTS.md + owner decision 2026-12-07)
After the local walks pass, run W1–W3 once more on **Claude's own server test copy**. None exists yet: create a
small reusable script `ops/claude_clone.sh` (commit it) that, on `Payobook19v2`:
- copies the database `p0clone` (a non-production clone; never `rize`, `sudima`, `payobook`) with
  `pg_dump | psql` into `claude_clone` (no `createdb -T` on a database in use);
- stages THIS commit's custom modules + the server's own standard addons into `/tmp/claude-clone/addons` and uses
  its own `data_dir` under `/tmp/claude-clone/data`;
- runs it with `systemd-run --unit=claude-clone --collect -p MemoryMax=1500M -p CPUQuota=100%` on
  `127.0.0.1:8099`, `--max-cron-threads=0`, `-d claude_clone --db-filter=^claude_clone$`, neutralised first
  (`odoo-bin neutralize -d claude_clone`) so mail and integrations are off;
- `-u` the changed modules there, then you browse it through an SSH tunnel;
- `stop` / `drop` sub-commands that stop only `claude-clone`, drop only `claude_clone` and remove only
  `/tmp/claude-clone`. Never start/stop/restart `odoo-server`, nginx or PostgreSQL.
Log START/DONE lines for the clone in `/opt/deploy-notes.md`. Drop the clone at the end.

## 7. Release (AGENTS.md)
1. Add a row to `docs/deploy/PENDING.md` on `19.1` as soon as you start ("In preparation"); mark it ready after §5–§6.
2. Fetch, rebase, push `HEAD:19.1`. Read `/opt/deploy-notes.md`.
3. **Release only inside Sydney release hours.** If the window is closed when you are ready, leave the row
   "Ready — waiting for release hours", push, write the report, and stop; the architect releases. Never use
   `OWNER_APPROVED_RELEASE` yourself.
4. In hours: `WHO="Opus SETTINGSFLOW P6" tools/release.sh normal "<modules>" "<modules>"` (the third argument is the
   upgrade list), verify all five DBs (versions, byte-identical trees, log clean), look-only check on payobook.com
   as the QA user (never write its password anywhere), move the PENDING row to Released.

## 8. Report — `SETTINGSFLOW_P6_REPORT.md`
Commits; tests before/after (failing-name diff); T1–T10, W1–W7 and §6 results; columns dropped/mapped in §1.3;
anything kept behind "More options" and why; release time + versions or "waiting for hours"; deviations; new
gotchas SF44+ in the ledger; inputs P7 needs (how `GsListEditor` is configured, so P7 can add ~23 lists quickly).
