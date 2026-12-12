# LEAVEPOLICY — ledger (rules, rulings, gotchas)

Every LEAVEPOLICY document references this file. Append; never rewrite history. IDs are stable.

## 1. Standing rules (bind every line of code and every word)

| ID | Rule |
|---|---|
| R1 | **White-label:** "Odoo" never appears in anything a user can see or receive (labels, tooltips, toasts, errors, menu and action names, manifest name/summary, `.po` msgstr). Technical identifiers are untouched. |
| R2 | **Guided Studio standard** (`docs/design/GUIDED_STUDIO_STANDARD.md`, owner 2026-12-01) is binding: three columns, hand-holding rail with live status lines, one decision per step, side card + playable example. Its section-10 checklist is scored in the report. |
| R3 | **Concise and intuitive (owner, 2026-11-29):** a tile or card is a short title plus ONE line; no paragraph on a working step; important facts in their shortest true form; the rest behind an info icon or a fold. |
| R4 | **Plain words on screen:** the vocabulary table in DESIGN section 2 is the only vocabulary. No "edition", "absence", "proration", "funding", "treatment", "divisor", "posting", "allocation", "native" on any screen or in any message the studio shows. |
| R5 | **Design bar (owner):** "extreme WOW, intuitive, out-of-this-world experience, best in class." Hero moment: the Try it card. Zero dead-ends (DESIGN section 13), motion with purpose, keyboard works. Lucide icons only, no emoji, no gradients, ONE solid primary per bar, indigo `#5A4BB0`. |
| R6 | **One addons directory** `/odoo/odoo-server/addons`; five databases payobook, payobook_template, p0clone, rize, sudima; **never abm**. Release only through `tools/release.sh`. Read `/opt/deploy-notes.md` first. |
| R7 | English, Vietnamese (vi_VN) and Indonesian (id_ID) for every new string, from the start. |
| R8 | A screen is not done until it has been used in a real browser with the console open: every state in DESIGN section 13, the widths in the handover, three languages, keyboard only, reduced motion. |
| R9 | One feature = one commit, explicit file staging, pushed. No credentials, client names or real personal data in the repo. Demo records are prefixed `DEMO`. |
| R10 | Demo data on payobook is never deleted. **Nothing is created, published or changed on rize or sudima** (rize has live leave policies since 1 Dec 2026). |
| R11 | Build in a git worktree from `origin/19.1`, never in the main checkout (about 256 commits behind, unrelated uncommitted files). |
| R12 | **What a policy does must not change.** Same fields, same checks, same frozen-once-live rule, same numbers from every posting. The only server changes allowed are in handover section 3. |

## 2. Owner's request (2026-12-01) — the brief

1. "Leave policies" opens an "archaic old legacy kind of design"; the form behind it "is even more archaic".
2. The Add employee layout (steps on the left, premium forms in the middle, progress and simulation on the right,
   its colours and fonts) becomes the standard for every similar configuration screen.
3. Apply that standard to Leave policies.
4. Codex builds it from this pack.

The owner had not yet reviewed the prototype or the proposed additions S1–S7 of the standard when this pack was
written. If the owner asks for changes, the architect updates the prototype, DESIGN and the standard together and
adds a line here.

## 3. Architect rulings (tell the owner at closeout, in plain words)

| ID | Ruling | Why |
|---|---|---|
| A1 | **A shared shell module `pb_guided_studio`** (prefix `pbgs-`) is created and Leave policies is its first user. The three older studios are not touched. | Facts F33: the shell has been copied three times under three prefixes. A standard needs one source. Not migrating the old ones keeps this build safe. |
| A2 | The policy screens live in **`pb_leave_setup`** (prefix `pblp-`), beside Kinds of leave, behind an `AbstractModel` `pb.leave.policy.studio`. | It owns the button, already depends on `pb_timeoff`, and no new tenant module has to be explained. |
| A3 | A brand-new policy gets a generated family code (`LEAVE-` + 8 hex characters); a new version inherits its family's code. The code is never shown. | The code only groups versions (F64). A constant would stop a company having two policies in one country. |
| A4 | "Covers N people" = people whose record points at any version of this policy family (domain in F66), counted with elevated rights, shown as a number only. | The only link that exists. No names are shown. |
| A5 | **Publishing a new version ends today's version the day before, in the same transaction** (`studio.publish`). | Today the person must first edit the live policy's end date by hand or publishing fails with "must not overlap" (F92). |
| A6 | The **Annual leave** line shows no amount of its own; saving keeps its hidden `quantity` equal to the yearly days. It cannot be removed and is created with a brand-new policy. | Two "annual" numbers exist and only one is used (F95). Showing both invites a wrong edit. |
| A7 | **Change from a date** reuses an existing draft of the same policy instead of making a second one. | Pressing the old button twice in a day fails on the unique rule (F92). |
| A8 | The example runs on the draft's unsaved values through **two small pure helpers extracted from the posting code** (`_joiner_days`, `_exit_months`) plus the existing `_carry_limit` / `_half_months`; the postings call the same helpers. | "Same sums" rule of the standard. F87–F90: no pure maths exists for joiners or leavers today. This is the only edit to posting code. |
| A9 | Behaviour fixed in code that ignores the settings (F96) is **not changed**: it is told honestly on screen where it would mislead (Maternity in IN/VN/ID), and listed for the owner at closeout. | Out of scope and risky; but the screen must not promise what the engine does not do. |
| A10 | Headings keep the product's stack (renders Inter 800). No font is added. | F93: the look the owner approved is Inter; loading Manrope would change every heading weight and width. |
| A11 | Visited-step state is kept for the session only. A reopened draft lands on the first step that still needs something, else on step 8. | No new stored field on the policy (R12). |
| A12 | The stock list/kanban/form views stay in the code, off-menu, as a fallback; the act_window and four sibling screens only get plain-word names. | Design mandate: native views may remain only off-menu as fallbacks. |
| A13 | Who may edit = the Time Off administrator group, exactly as today (F42, F75–F77). Everyone else who can open the list sees live policies locked. | No access change in this build. An HR manager who is not a Time Off administrator still does not see the button: tell the owner. |
| A14 | Release tier **risky** (last night's backup, no fresh dump). | `pb_timeoff` posting code is refactored (A8); numbers must be provably identical. |
| A15 | **LEAVEFIX (owner, 2026-12-01; supersedes A13): an HR manager (`hr.group_hr_manager`) may do everything in the Leave policies studio a Time Off administrator may do — create, edit a draft, publish, Change from a date, Ends on, delete a draft — and nothing else.** Gate `_policy_editor` on edition write/create/unlink/action_new_edition/action_publish and rule create/write/unlink only; ACL + the two "manager" record rules + the menu carry the group. Postings, exit assessment, operations, exceptions, seeding and `groups=MANAGER` fields stay Time-Off-only; the list's "Also here" links follow `can_operate`. | Owner: "HR managers should also be able to change leave policies." |

## 4. Gotchas (add new ones below with the next id)

| ID | Gotcha | Source |
|---|---|---|
| LP1 | The main checkout is ~256 commits behind `origin/19.1`: read and build only from a worktree of origin. | R11 |
| LP2 | **Another Codex session changed these same files on 1 Dec** (`832271697`, `acf1750d0`, `4eb26dfac`; branch `codex/india-leave-rules-20261201`). `git fetch` and rebase before every phase commit; re-check the line numbers in FACTS if `rize_policy.py` or `rize_policy_views.xml` moved. | F84 |
| LP3 | A live policy accepts exactly one write: `{'effective_to': <today or later>}`, alone, even as superuser. Its lines accept none. Never try to "fix" a live policy from the studio; make a version. | F91 |
| LP4 | The unique rule `(code, company, country, effective_from)` counts drafts. `copy()` sets start = max(today, start) + 1 day. | F92 |
| LP5 | The model's "today" is `fields.Date.today()` (server date, probably UTC); the person's today can be a day ahead. Default dates from `context_today`, but treat the model's refusal as the truth and show it in plain words. | F91 |
| LP6 | `assess_exit` and `post_annual_credit` need a live policy, a real person and real grants, and take locks. Never call them for the example. | F87, F89 |
| LP7 | `_carry_limit` / `_half_months` on a `new()` record: expected to work, NOT VERIFIED. Prove it in test T-11 before building on it. | F88 |
| LP8 | `joiner_proration = monthly` with a start that is not the 1st, and both "review" options, produce no number. The example says "HR decides". | F87, F89 |
| LP9 | Two different tests decide "set by your leave policy" on Kinds of leave (chip vs lock). Do not "fix" it here; do not reuse either as the studio's "used by" line (use the F66 kinds domain, and verify it by a run). | F94, F66 |
| LP10 | Non-administrators can read only live policies of their companies; drafts are invisible to them. Employee policy fields need the HR user group to read. | F76, F101 |
| LP11 | The "View workflow / Set up workflow" links and the breadcrumb "Back to …" come from generic form patches; a client action has neither. Use the hub's back helpers. | F73, F74, F32 |
| LP12 | OWL: never build a new `markup()` per render (flicker, lost focus): cache icons. Do not name loop variables `lt`, `gt`, `and`, `or`. No JS globals in templates. | UPDFLOW ledger UF3–UF5 |
| LP13 | Sass `min()` / `max()` break the bundle: use `calc()` or `unquote`. | UF6 |
| LP14 | A new asset file is not picked up by itself: add it to the manifest bundle and bump the version. After JS/SCSS changes the asset attachments are cleared per database (the release script does it). | UF7, UF23 |
| LP15 | A `.po` entry needs `#. module:`, `#. odoo-javascript` (or `-python`) and `#: code:addons/…:0`, appended as text. Never `polib.save()`. | F36 |
| LP16 | A wrong service name in a component, or a JS global in a template, blanks the whole web client with no server error. Browser + console before calling anything done. | UF22 |
| LP17 | Never run tests while the live service is stopped; `--test-enable` hangs after "post-tests" (stop it); post_install tests run only for modules passed to `-u`. | F39 |
| LP18 | Prefixes `pbsk-` (training) and `pbnh-`, `pbws-`, `pbu-fl-` are taken. `pbgs-` and `pblp-` were free at `4eb26dfac`: grep again before the first commit. | architect check |
| LP19 | `annual_days = 0` makes every yearly grant fail; `opening_cap = 0` means no limit; `source_reference` is required though nothing reads it. | F100 |
| LP20 | Overtime: monthly limit must be > 0 and ≤ 40; yearly limit exactly 200 or 300; 300 needs the "who allowed" text. Enforced only when the switch is on. | pol.py:146-154 |
| LP21 | The first day of the requested leave selects the rules. The owner approved this wording on 1 December 2026 for the list, studio and publish confirmation. | F68, pol.py:1006–1009 |
| LP22 | Use “Balance history” for the link, action and menu. The owner selected this label on 1 December 2026 to meet R4. | Owner clarification of DESIGN 3 and handover 3.7 |
| LP23 | When introducing a translation template, include the existing catalog entries. The framework merges each language with the template and drops omitted entries from the runtime dictionary. Four existing time-off translation tests exposed this during P1. | Framework PoFileReader, P1 regression run |
| LP24 | The annual credit multiplies the yearly days by an already-divided share. Keep those parentheses in the helper. Dividing last can change the last binary digit of a recorded balance. | T-12 and the original annual credit calculation |
| LP25 | A template callback can run with a different render context. Keep the open policy id in shared reactive state. W8 opened the right draft but its first edit still addressed the live version until the id was moved there. The live lock refused the edit. | W8–W9 |
| LP26 | The family lock serialises changes, but a transaction waiting for it may already hold an older database snapshot. Before copying, check for a newly committed draft under the same user's record rules. | A7, start_change |
| LP27 | The existing policy field inside “Grant or check one person” has its own internal link. In Chrome, selecting a policy and opening that link reached the stock form without submitting anything. Retargeting the menu alone cannot satisfy W15. | W15 and A12 |
| LP28 | The owner approved routing existing policy links to the studio. The grant dialog opens the policy in a separate tab so its unfinished entries stay in place. The employee assignment and related leave screens use the same policy link. | Owner decision on W15 and A12 |
| LP29 | A new stored field with a default is filled on every existing row by the ORM's `_init_column` (raw SQL `UPDATE … WHERE col IS NULL`), so frozen live policies get it without a `write()` and keep their write date. Proven on a 30-policy local copy and on rize (`notice_from_days`). | LEAVEFIX B2 |
| LP30 | The guided shell's sticky side column was `100vh - 88px` high but sits under the 46px app bar: its last 30px were always below the screen, and the floating "Ask PayAI" button covered the Try it card. Height now leaves out the bar (`--pbgs-chrome-top`, default 46px) plus 76px bottom room. | LEAVEFIX C1 |
| LP31 | Local browser walks in the owner's Chrome: cookies are per host, not per port, so 127.0.0.1 collides with other local servers. Use a fresh `name.localhost` host, open a static file there first, set the session cookie from that page, then open the app (an app page sets an httponly cookie that script cannot replace). Chrome may auto-translate vi_VN pages into English; read `/web/webclient/translations?lang=…` to check catalogue text. | LEAVEFIX walk |
| LP32 | `hr.group_hr_manager` does not imply the Time Off administrator group. Anything the studio shows that leads to postings or operations (year opening, grants, balance history, pay-outs) must use the Time-Off-only flag (`can_operate`), not `can_manage`. | LEAVEFIX A |
