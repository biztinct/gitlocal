# SELFSERVE S2 — question sets, usual choices, who applies (brief for the builder)

Read first, in this order: `SELFSERVE_PROGRAM.md` (rulings SS-R1…R11), `SELFSERVE_S2_FACTS.md`
(verified facts with file:line — do not work them out again), `CLIENTSETUP_LEDGER.md` rows
SS-L1…SS-L13, and the mock-up `docs/design/client-setup-selfserve-poc.html` (tabs "Check your
answers", "Question sets", "Who turns answers into settings").

**This stage has four tasks. Do ONLY the task named in the message that started you, then stop and
write your section of `SELFSERVE_S2_REPORT.md`.** Later tasks are sent to the same session.

## Standing rules (they bind every line you write)

- Do not commit, push, deploy, or start other agents. Work only in the folder you were started in.
- Never the word "Odoo" in anything a user can see (labels, help, errors, file names,
  translations). Technical identifiers stay as they are.
- Every user-visible string is very easy English: short sentences, familiar words, no code words,
  no question codes (PE-04), no pack names.
- Every new user-visible string ships in English, `vi_VN` and `id_ID`.
- Shared screens carry no customer name and no rollout notes. Examples use invented names.
- Payobook look: reuse the Guided Studio classes already on these pages (`pbgs-*`, `cs-*`), Lucide
  icons, no emoji, no gradients. Contrast at least 4.5:1. Keyboard focus visible. No horizontal
  overflow at 390, 780 and 1280 px.
- After every action the screen shows the new state without a reload (counts, buttons, labels).
- Never put a password, key or customer data in code, tests, fixtures or the report.
- Only `pb_client_setup` may change; task 2 may also change `pb_tenants` as written there.
- Nothing in this stage writes on a site that is live (`_is_live()`), except where the existing
  code already allows it.
- Before you report, check your own work against FACTS section 6.
- Report: at most 300 words per task plus lists: what was built, files changed, tests written and
  which you could not run, deviations and why, anything open.

---

## Task 1 — Stage 1 leftovers (routine, small)

Close FACTS 5 items 1, 2 and 3, each with a test:

1.1 After an Undo, a still-pending file is re-read (`_refresh_pending_people`). If it now has
problems, its unchecked filled answers must not keep ids of records that no longer exist. Withdraw
or re-derive them.
1.2 If deleting holiday-linked timesheet lines fails during Undo, say so in plain words
("Timesheet lines for public holidays could not be removed. Nothing was changed.") instead of "A
record is still in use".
1.3 Add a test that reads an Undo log written in the format of the first released version
(19.0.19.2.0: keys `before`, `after`, `files`, `work`, `came_with` plus model names) so a later
change of the log format cannot break Undo of files confirmed before it.
1.4 When Undo restores the earlier file's answers and that earlier file now has problems, restore
the answers that are still valid and list the ones that were not restored, by question, on the
result line. A restored late-rules answer whose department no longer exists or has moved is
re-derived from the earlier file, not restored from the log.
1.5 On the column matching screen, own columns beyond the tenth show their heading text, never a
raw key.

---

## Task 2 — Question sets and the plan names (routine; the owner asked for "one button at the top")

**Goal.** The administrator picks a ready-made question set for the client's plan with one press
at the top of the Plan page, can change the mix, and can save the mix as a new set.

2.1 **Model `pb.cs.set`**: `name` (Char, translate, required), `code` (Char, unique when set;
`essential`, `professional`, `enterprise` for the built-ins, empty for custom sets), `builtin`
(Boolean), `note` (Char, translate: one short line shown under the name), `area_ids` (m2m
`pb.cs.area`: the optional topics that are ON; fixed topics are always on), `omitted_ids` (m2m
`pb.cs.question`: questions left out), `plan_names` (Char: lower-case commercial plan names this
set fits, comma-separated), `sequence`, `active`. Sets belong to the database, not to a company.
Access: read and write for `base.group_system` only, through the Plan page's RPC methods; no menu,
no stock list or form view for customers.

2.2 **Built-in sets** (module data, NOT `noupdate`, so a release can improve them):

| Set | Optional topics ON | `plan_names` |
|---|---|---|
| Essential | Payroll, Shifts and attendance, Time off, Claims and travel, Who approves what | `essential,starter` |
| Professional | the five above + Hiring, Reviews and goals, Learning | `professional,growth` |
| Enterprise | all optional topics | `enterprise` |

No question is left out inside a topic in the built-in sets. Built-in sets cannot be renamed,
changed or deleted on screen.

2.3 **On `pb.cs.plan`**: `set_id` (m2o `pb.cs.set`, the set last applied; `ondelete='set null'`).
`read_plan` returns: the sets (id, name, note, builtin, number of topics and of visible questions
this company would get), the applied set, whether the current selection still equals it
(otherwise the page says "Custom mix, started from Essential"), and the client's commercial plan
name when the parameter `pb_tenancy.plan_name` exists (read it with `sudo().get_param`; do not
import or depend on `pb_tenancy`). The set whose `plan_names` contains that name (case and spaces
ignored) is marked "Fits this client's plan".

2.4 **Actions** (all through `change_plan`, `base.group_system`, refused on a live site):
- `apply_set` (set id): switch every optional topic on or off as the set says and replace
  `omitted_ids` with the set's. Topics whose app is missing stay unavailable as today. **Answers
  are never deleted**: an answer to a question that is now left out stays stored and comes back
  if the question is included again (check that today's `include_question` already behaves so and
  say so in the report). When the press would hide questions that already have an answer, the
  page first asks: "12 answered questions will be hidden. Their answers are kept." with
  "Apply the set" / "Cancel". Otherwise no extra question.
- `save_set` (name): save the current mix (topics on, questions left out) as a new custom set and
  mark it as applied. Names must differ, ignoring case and spaces.
- `rename_set`, `delete_set`: custom sets only. Deleting a set changes no plan's selection.
- Changing a topic or a question by hand keeps working as today; the page then shows "Custom mix".

2.5 **Screen** (top of the Plan page, above the topic list): a bar titled "Question set" with one
button per set (name, note, "9 topics · 214 questions"), the fitting set marked, the applied one
shown as selected, then "Save this mix as a set" (asks for a name) and, on a custom set, "Rename"
and "Delete". One press on a set applies it (2.4). Viewers see the bar read-only. Phone width: the
buttons wrap; no sideways scroll.

2.6 **Plan names (`pb_tenants`)**: rename the commercial plans Starter → **Essential** and
Growth → **Professional**. Codes (`starter`, `growth`), XML ids, prices and limits stay.
- Change the names in `pb_tenants/data/pb_plan.xml` (new installs) and the placeholder in
  `tenants.xml:3109`.
- Existing records: a migration script for the new `pb_tenants` version renames
  `pb_tenants.plan_starter` and `pb_tenants.plan_growth` **only where the stored English name is
  still exactly the old one**, and fixes stored `vi_VN` / `id_ID` values only where they equal the
  old name. It writes nothing else and never talks to another database. Invoice snapshots stay.
- The tenants' stored plan name changes at the next normal push (`plan_save` /
  `tenant_set_plan`); say in the report which button on the Plans screen does that.
- Update tests that assert the old names. Bump the `pb_tenants` version.

2.7 Tests: the three built-in sets give the expected topics; apply keeps answers and restores
them on re-include; apply refused when live and for a non-administrator; save / rename / delete
rules; the fitting set for "Growth", "growth ", "Professional", and no parameter; "Custom mix"
after a manual change; the migration renames only untouched names. A check script
`docs/handovers/clientsetup/check_question_sets.py` proves every topic in a built-in set exists
and is optional.

---

## Task 3 — Usual choices (hard: 149 questions, many packs)

**Goal.** A question in the band "Usual choice ready" shows what most companies do and the client
keeps it with one press. Today these questions sit under "Your answers" (FACTS 5, item 8 of the
programme list).

3.1 **What a usual choice is.** A complete answer to the question, in the question's own value
shape, produced for this company when the page is shown. Three sources, decided per question:

- **(a) What the site does today** — for a pack that can read the current setting as a complete,
  valid set of its own fields (the reader the review screen uses to show "now", or `prefill`).
  Allowed only when the pack declares it (`usual = 'current'`), the read gives every required
  field, and the pack is not `private_current` for the reader. This is the right source for most
  packs: a new site's settings are the product's standard.
- **(b) Declared values** — `usual_values(company)` on the pack, for settings with no stored
  value to read, or where the stored value is empty on a new site. For the 58 approval paths:
  find out what a new site has for each process (`approval_route.prefill`); where a valid route
  exists use (a); where none exists declare one step, "The person's manager". Report the table.
- **(c) Written answer** — for plain questions (no pack): a new translated field on the question
  holding the usual answer as text the editor can turn into the value shape (choice: the choice
  key; words: the sentence; list / rules: one row per line, cells in the order of `answer_hint`).
  Fill it in the question data for every visible plain `usual` question where an honest usual
  answer exists; start from `example` where that already reads as an answer. Validate it with a
  check script (choice key exists; every row has the right number of cells).

A question with no honest usual choice moves to band `own` (update the XML, the bands JSON and
`check_question_bands.py` stays green). `file`-shaped questions cannot have a usual choice.
Producing a usual choice must never break the page: on any error the question simply has none
(logged once).

3.2 **Left list.** Inside each topic the order becomes: "From your files" → **"Usual choice
ready"** → "Your answers" → "Can wait" (folded). A `usual` question without a usual choice for
this company shows under "Your answers". A `usual` question still counts in "left to answer"
until it is answered.

3.3 **Question page.** A card "Usual choice" with the value in plain words (the same wording the
answer summary uses), then **Keep the usual choice** and **Choose something else**.
- Keep: stores the answer with those values, state answered, checked by the client (it is NOT
  "waiting for the client to check"), marked as "usual choice kept". The mark clears when someone
  edits the answer later.
- Choose something else: the normal editor opens, filled with the usual values for a pack
  question.
- The stored answer is a snapshot. A later change of the site's setting does not change it.
- Once answered, the page shows the answer as today, with a small line "You kept the usual
  choice" while the mark is set.
- The same buttons work for our analyst when the plan is in analyst mode.

3.4 **Keep all in a topic.** At the top of the band in each topic: "Keep all usual choices (N)".
It opens a list (question, usual choice in words) with "Keep all N" / "Cancel". It stores only
questions that are still open. One failing question does not stop the others; the result line
says how many were kept and names the ones that were not.

3.5 **Administrator's review.** A kept answer behaves like any answer. Its row carries the note
"The client kept the usual choice". Where the stored values equal the site's setting, use the
existing "already set" result; do not add a new state.

3.6 **Report table** (in a file, not in the report text): every visible `usual` question with its
source (a / b / c / moved to `own`) and the usual choice in words on a new site. A check script
`check_usual_choices.py` fails when a visible `usual` question has neither a source nor a move.

3.7 Tests: one pack per source kind kept and then applied by the administrator; keep, edit, mark
cleared; keep-all with one failing question; a `private_current` pack never shows the current
value to a contact; a usual choice that raises gives "Your answers"; counts in the left list;
plain choice / words / list / rules written answers turn into valid values; translations load.

---

## Task 4 — Who turns answers into settings (hard: a client contact changes real settings)

**Goal.** Ruling SS-R2: a setting per client with three choices. Today only our administrator
applies answers. In the two new choices the client's main contact applies the answers they are
allowed to, through the SAME apply path, with the same ticks and refusals.

4.1 **Setting** on `pb.cs.plan`: `apply_mode` = `team` (default) / `everyday` / `all`. Labels:
"Our team checks everything" · "Client applies everyday settings" (help: "Our team still checks
pay, who approves what and who can see what.") · "Client applies everything". Changed on the Plan
page by `base.group_system` only, not on a live site. Every change is recorded (who, when, from,
to) with the audit means the module already has; say which.

4.2 **Every pack declares what it touches**: `sensitivity` = `everyday` / `pay` / `approvals` /
`access` / `team`. The base class default is `team` (fails closed). Start from FACTS 2.10; read
each pack and correct the table in your report. Always `team`, whatever the pack says: a pack with
`own_rights`; a `shared` pack (it changes every company) when the database has more than one
active company; anything you are unsure about. A check script `check_pack_sensitivity.py` fails
when a pack behind a visible question has no explicit value.

| `apply_mode` | The main contact may apply |
|---|---|
| `team` | nothing |
| `everyday` | packs with `everyday` |
| `all` | `everyday`, `pay`, `approvals`, `access` — never `team` |

Questions without a pack, staff roles (WS-19) and the site look (CO-05) stay with our team in
every mode.

4.3 **Who.** Only the plan's **main contact** (`main_contact_id`), only when the plan's `mode` is
`client`, only on a site that is not live.

4.4 **Client screen.** On an answered question:
- allowed: a line "You can turn this on yourself." and the button **Apply to my site**. It opens
  a panel with what will change in plain words (the same now → new summary the administrator
  sees; for a `private_current` pack only the new value), every tick of the pack as a checkbox
  with the pack's own text, and **Apply now** (enabled when every box is ticked). Result: "Done.
  This is now on your site." and the status "On your site · <date> · <name>".
- refused by the pack (`blocked()`): no button; "The Payobook team needs to help with this one."
  plus the pack's reason.
- not allowed by the setting, or no pack: "The Payobook team will check this and turn it on."
- after a later edit of an applied answer: "Changed since it was applied." and the button again.
- when our administrator takes it back (Undo): "The Payobook team took this back." plus the note.
There is no "apply all" and no Undo for the client.

4.5 **The door** — one new method and one new POST route, added to the contact allowlist
(`access.py:46-61`), CSRF-protected. Checks, in this order, each with its own test and its own
plain message:
1. the caller is a client contact (`_answer_actor`) and is the plan's main contact;
2. the answer belongs to that contact's plan and is in `_plan_questions`;
3. the site is not live; the plan's `mode` is `client`;
4. the question has a pack and `apply_mode` allows its `sensitivity` (worked out on the server);
5. the answer is answered and not waiting for the client to check (`_confirmation_block`);
6. the answer's revision equals the revision sent by the page ("This answer changed. Read it
   again.");
7. the pack is not blocked;
8. the ticks sent equal the ticks offered, exactly.
Then it calls the existing `_apply_answer` → `_apply_pack` → `Pack.apply` chain under `sudo`,
inside one savepoint, and records the contact's user as the one who applied.

4.6 **How the existing guards let this through — and nothing else.** The checks at
`review.py:126-137,1384-1385`, `packs.py:448-451`, `setup_packs.py:110-112` and every per-pack
`save_access` / `review_access` stay exactly as they are for every other caller. The client door
reaches them through a **private Python argument** passed down private (underscore) methods that
cannot be called over RPC. **Never a context key** (any caller can send one), never a parameter
of a public method, never a group added to the contact. Write down in the report the rule you
used for per-pack `save_access` / `review_access` under the client door; when a pack's rule needs
the acting person's own rights, that pack is `team`.

4.7 **Administrator's review.** Rows applied by the client show "Applied by the client: <name>,
<date>" and can be filtered ("Applied by the client"). Undo works as today. The administrator's
own apply path is unchanged in every mode.

4.8 Tests: a matrix of every pack behind a visible question × the three modes (allowed or refused
as the table says); each check of 4.5 refused with its message; a contact who is not the main
contact; an internal user who is not an administrator; a forged context key or extra argument
over RPC changes nothing; live site; `shared` pack with two companies; apply, edit, apply again;
the administrator's Undo of a client-applied row; nothing is written when `Pack.apply` raises;
the contact still cannot open any administrator route.

---

## Versions

`pb_client_setup` → `19.0.20.0.0` at task 2, patch bumps after. `pb_tenants`: next patch version.
