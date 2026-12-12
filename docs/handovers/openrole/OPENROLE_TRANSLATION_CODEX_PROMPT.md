# Codex task — Hiring: finish Vietnamese and Indonesian

You are working in the Payobook repository (Odoo 19 custom addons), main branch
`19.1`. The owner asked for this translation work to be done by you (Codex),
end to end: code, tests, release, report. Paste-ready; everything you need is
referenced below. **Do not start before the OPENROLE follow-up phase "P8" is
released** — check `docs/handovers/openrole/OPENROLE_LEDGER.md` phase log for a
P8 row marked released; P8 renames two kind-of-role labels and you must build
on top of it, not collide with it.

## 0. Rules that bind you (read these files first)

- `CLAUDE.md` at the repo root — deploy contract (ONE addons directory,
  `tools/release.sh`, five databases `payobook`, `payobook_template`,
  `p0clone`, `rize`, `sudima`; **never `abm`**), main branch `19.1`, public
  repository (no customer data, no secrets, explicit `git add <paths>`).
- `docs/handovers/openrole/OPENROLE_LEDGER.md` — rules R1–R16 and gotchas.
  The ones this task lives on: **R1** (white label), **R5** (catalogue rules),
  **R9** (nothing by hand on `rize` / `sudima`), **R10–R12** (git, release,
  testing), **OR4** (how to switch the walk language), **OR5** (a msgid that
  already exists with only the python flag never reaches the browser — extend
  the block, do not append a duplicate), **OR15** (selection labels need their
  `#: model:ir.model.fields.selection,name:…` line), **OR43** (the main code
  fix below), **OR44** (stored notes are not a catalogue gap — out of scope).
- `docs/handovers/openrole/OPENROLE_P7_REPORT.md` §1.5 and §4.3 — the language
  pass already done: what was found, fixed and left, per language, with the
  list of the labels left in English. That list is your starting inventory.
- `docs/handovers/openrole/OPENROLE_CLOSEOUT.md` — what is live, and owner
  questions 3, 21 and 22, which this task answers.
- `docs/deploy/PENDING.md` and `/opt/deploy-notes.md` on the server before any
  release. Sydney release window: Mon–Fri 1:00 am–12:59 pm and all weekend;
  outside it, stop before releasing. First releaser in a window takes every
  ready row with no hold.

**White label:** the word "Odoo" must never appear in anything a user can see
or receive (labels, help, toasts, errors, emails, `.po` msgstr). Technical
identifiers, comments, commit messages and docs keep the real name.

**Catalogue mechanics (`<module>/i18n/vi_VN.po`, `id_ID.po`):** every entry
needs its three comment lines (`#. module: <module>`, `#. odoo-javascript` or
`#. odoo-python`, `#: code:addons/<module>/<path>:0`) or, for model strings,
the right `#: model:…` line. Append or extend as TEXT; never `polib.save()`
(it reorders and drops flags). Template literals inside attribute expressions
are not extracted — use `_t` getters. After any catalogue change, verify what
the browser really receives: `/web/webclient/translations?lang=vi_VN&mods=pb_hiring`
(and `id_ID`), not only the file.

## 1. Scope — three parts

### Part A — labels the code reads raw (owner question 22)

About 13 places in `pb_hiring` build a label with
`dict(field.selection).get(value)` (or `dict(self._fields[...].selection)`),
which always returns the English source and ignores every translation
(ledger OR43). Result: 11 labels show in English on Vietnamese screens and 16
on Indonesian screens — the board's role-status filter chips, the Details
tab's role type / interview kind / sharing default, the Offers tab's offer,
background-check and answer states, the publishing panel's states.

1. `grep -rn "dict(.*\.selection)" pb_hiring/models pb_hiring/controllers` and
   the same in the modules that depend on Hiring (`pb_hiring_internal`,
   `pb_new_hire`, `pb_plan_hiring`, `pb_hiring_ai`, `pb_org_structure` where it
   builds hiring labels). List every hit in your report with its fate.
2. Replace each with the translated read:
   `dict(self.env['<model>']._fields['<field>']._description_selection(self.env))`
   (it follows `self.env.lang`). Where the constant list itself is used
   (`dict(SOME_CONSTANT)` from `models/hiring_common.py`), read through the
   field that uses the constant instead. Keep behaviour identical in English.
   Public pages and emails must use the RECIPIENT's / page's language, not the
   sender's — check each caller's `env.lang` (use `with_context(lang=…)` where
   the code already knows the reader's language; do not invent a new rule).
3. Make sure each such selection label has vi_VN and id_ID entries with its
   `#: model:ir.model.fields.selection,name:pb_hiring.selection__<model>__<field>__<value>`
   line (OR15). Many exist already — extend, do not duplicate (OR5).
4. Tests: one test per fixed place (or a table-driven one) that calls the
   payload builder with `lang='vi_VN'` and `lang='id_ID'` and asserts the
   translated label; plus a static test that no `dict(<field>.selection)`
   pattern remains in the user-facing payload builders you fixed.

### Part B — ready-made names that ship with the product (owner question 3)

Translate the names of rows the product itself seeds, **only where the row
still carries the seeded English text** (a name a company typed or changed is
company data and is never touched):

| What | Where it is seeded |
|---|---|
| Scorecards (five per company) and their parts' prompts / help | `pb_hiring/models/scorecards_p5.py` — `SEEDS`, `_ensure_seeds` |
| Background-check lines | `pb_hiring/models/bgv.py` — `pb.hiring.bgv.template` seed |
| Documents asked for | `pb_hiring/models/docreq.py` — `pb.hiring.doc.template` seed |
| Before-the-first-day list | `pb_hiring/models/joining_p6.py` — `DEFAULT_PREJOIN`, `_ensure_defaults` |
| Advert templates, application-form templates, stage "Standard" + the three starter stage templates | already carry vi/id — verify only; fix gaps |

For each: check the field is `translate=True` (if a seeded name field is not
translatable, make it so — that is a stored-field change: release tier
`risky`, and check the upgrade on your own server clone first). Write the
translations the way the existing seeds do (`update_field_translations` — see
`_ensure_standard` in `pb_hiring/models/board_p1.py` and the advert seed in
`pb_hiring/models/requests_p3.py` `seed_p3`), in the seeder AND in a
post-migration that fills existing rows on the five databases **only when the
row's English value equals the seed's English value** (compare by `seed_key`
where the model has one, else by exact source text). Never rename, re-create
or re-activate a row a company removed or archived. Report the number of rows
filled per database (read-only SQL after release).

Leave alone: country names, brand names ("LinkedIn", "CV"), the advert's own
headings, anything a company typed.

### Part C — the rest of Hiring in Indonesian (owner question 21)

The P7 pass covered the role set-up screens, the role page, Details, Offers
and the board. Still largely English for Indonesian users (and to be checked
for Vietnamese): CV extraction, consent and retention (privacy) screens, the
remaining Hiring set-up cards, the Forms builder, Job boards, the numbers
screen, public candidate pages (apply, booking, feedback, joining portal,
request page) and Hiring emails.

1. Inventory first: for `pb_hiring` and each module that depends on it, list
   every user-visible msgid with no (or an empty, or an identical-to-English)
   `id_ID` msgstr, and the same for `vi_VN`. Put the counts per module and
   language in the report before fixing.
2. Translate. Use the words already used on the released screens so the
   product reads as one: build a short glossary from the existing catalogues
   first (role, hiring request, sign-off, hiring manager, recruiter, talent
   lead, stage, template, advert, application form, offer, interview,
   scorecard, careers page, referral) and keep to it; put the glossary in the
   report. Plain, short, natural wording — not word-for-word. Keep
   placeholders (`%s`, `%(name)s`, `{brand}`, `{months}`) exactly.
3. Emails and public pages: translate the templates' strings the way the
   module already does for vi_VN; check one rendered email and each public
   page in both languages.

## 2. Out of scope

- The kind-of-role names (P8 renamed "Non-tech" → "Business roles" and
  "Go-to-market" → "Sales and marketing" with their vi/id words — verify they
  show translated; do not rename anything else).
- Stored notes and stored budget notes (OR44).
- Company-typed data. Lessons in Learn (`pb_learn`) — not this task.
- Any behaviour change. No screen layout change.

## 3. Verify

- Tests: run your new tests, the tags `openrole_p1` … `openrole_p8`,
  `recruit_p1` … `recruit_p9` that exist, `rfit_f1`–`f4`, and the whole
  `/pb_hiring` suite old-vs-new on the SAME database copy (bare tag syntax,
  `--http-port=<free>`; a known set of failures pre-exists — it is named in
  `OPENROLE_CLOSEOUT.md`; your run must show the identical list).
- Browser walk in vi_VN and id_ID (switch language the product's way, OR4):
  board, role page (Board, Interviews, Offers, Details, Activity), the guided
  set-up in its three modes, Hiring set-up, Forms, Job boards, numbers, each
  public page; console clean. Screenshot nothing you keep.
- Self-review against this file.

## 4. Release and report

Work on a side branch or worktree; rebase onto `origin/19.1`; push to
`origin/19.1` (never force); add the row to `docs/deploy/PENDING.md`; release
with `tools/release.sh <normal|risky> "<modules>" "<modules>"` inside the
Sydney window; after release check versions on the five databases and, for
Part B, the per-database fill counts; mark the row Released; push.

Write `docs/handovers/openrole/OPENROLE_TRANSLATION_REPORT.md`: inventory
counts before/after per module and language; the Part A table (place → fix);
the Part B fill counts; the glossary; tests "N of M" per tag and the
old-vs-new baseline; the walk; release run id and versions ×5; anything left
in English and why; questions for the owner in plain words. Add any new gotcha
to `OPENROLE_LEDGER.md`.
