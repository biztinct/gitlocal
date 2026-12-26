# OPENROLE P4 — Advert and Application form (steps 6 and 7)

Read first, fully: `OPENROLE_PROGRAM.md`, `OPENROLE_LEDGER.md` (R1–R16 binding,
gotchas OR1–OR19), §1–2 of `OPENROLE_P1_REPORT.md`, `OPENROLE_P2_REPORT.md`,
`OPENROLE_P3_REPORT.md` (as-built names: facade `pb.hiring.role.studio`,
`_gate`, `_shape_gate(role_id, step=)`, `_checks`, the queued save pattern
`stageCall` / `interviewCall`, `StepStages`, `StepInterviews`, the words file,
the static test), then `OPENROLE_FACTS.md` "5–8 preface", §5 (all), §6 (all),
§11, §13, §15, §16. FACTS line numbers were read on `a52631b55` — open the code
before changing it. Do not re-derive.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`; start with `git fetch && git rebase origin/19.1`). Mock-up
(read-only, never copy into the repo):
`/Users/adity/Documents/GitHub/gitlocal/docs/design/open-role-studio-poc.html`,
steps 6 and 7.

Module `pb_hiring` 19.0.2.34.0 → **19.0.2.35.0**. Test tag `openrole_p4`.
Tier: `normal` when you add no stored field; `risky` if you add one.

**White label (R1):** the word "Odoo" never appears in anything a user can see
or receive (labels, help, toasts, errors, field `string=`/`help=`, selection
labels, view titles, mails, `.po` msgstr). Technical identifiers and comments
keep it.

## 1. Scope

1. **Step 6 "Advert"** (group "From the kind of role", after `interviews`):
   start from an advert template, read it as it will look, edit the text,
   send it to the hiring manager for comments.
2. **Step 7 "Application form"**: pick a form template for this role, take a
   question out, put it back, make one required or not, see it as a candidate.
3. At Open: a written draft advert becomes the advert in use.
4. Check rows, side cards, rail status, en + vi_VN + id_ID, tests, walk, release.

## 2. Binding non-goals

- **No rich-text editor inside the studio.** There is no precedent of the html
  editor inside any of our own client screens (grep-verified), and a wrong
  editor service blanks the web client (LP16). The text is edited in a small
  dialog built on the advert's own form (§5.1).
- No change to the advert model's lifecycle (`_become_current`, versions,
  `_ensure_advert` at Publish, the share page, comments), to the form builder
  screen, to the public application page, to the form field kinds, to
  `form_copy_to_role` and the other talent-lead form verbs (they keep
  `_require_write`).
- No new question types and no writing of new questions in the studio (the
  form builder does that — a link for the talent lead).
- No publishing (P5). No dark studio (OR1). No lessons (DR8).
- The studio still edits only roles in `state='setup'`.

## 3. Server — advert (`models/role_studio.py`)

### 3.1 Block (in `load()`; `blank()` carries templates + the suggested one only)

```
advert: {
  templates: [{id, name, family, usual: bool}],   # company's active templates; usual = jd.template._for_role(role)
  draft: {jd_id, version, title, summary, body (sanitised html string), words (int),
          template_id, template_name, state} | False,   # the role's NEWEST advert version
  shared: {name, on} | False, comments: [{who, when, text}] (newest 5), comments_n,
  share_to: {id, name} | False,                    # jd._jd_manager()
  can_edit: bool
}
```

### 3.2 Verbs (gate: `_gate()` + role access + company + `_require_recruit(req)` + role in `setup` — the same rule the advert has today, any recruiter who may act on the role; NOT `_shape_gate`)

| Method | Detail |
|---|---|
| `advert_start(role_id, template_id)` | Writes the advert from that template — reuse the body-building of `jd_from_template` (`facade_p3.py`) / `_ensure_advert` (`requests_p3.py`); do not copy it: factor one helper on the role that returns `{title, body, summary, template}` for a template and have both callers use it. **No version pile-up on a role being set up:** when the role's newest version is a `draft`, overwrite its title/body/summary/template; create a new version only when there is none or the newest is `final`. Also writes the role's `jd_template_id`. Returns the block. |
| `advert_save(role_id, vals)` | whitelist `title`, `summary`; plain text; same draft rule (creates v1 with an empty body when none). Returns the block. |
| `advert_edit_action(role_id)` | ensures a draft exists (as above, from the usual template when none) and returns an act_window on it: the NEW slim form view (§5.1), `target: 'new'`, `'views': [[view_id, 'form']]` (RC13), context that hides nothing sensitive. |
| `advert_share(role_id, employee_id=False)` | `jd.action_share(employee)` on the draft; refuses an empty body in plain words ("Write the advert first"); returns the block + `{mailed, who}`. This DOES email the hiring manager — it is an explicit press and the confirm names the person (DR2 covers automatic notices only). |

### 3.3 At Open

In `open()`, after the sign-off work and before/with `_open_for_candidates()`
(read P1's order; keep it idempotent — test 17 of P1): when the role's newest
advert version is a `draft` with a non-empty body, call `action_make_final()`
on it. No advert, or an empty one: do nothing (Publish still writes one from
the template, as today). Read `_become_current` and `_open_referrals`
(`jd.py`): if making it final opens referrals or tells anyone, add the true
line to P1's "When you open it" numbered list on the Check step — say what
really happens, nothing more.

`_checks`: `ok` row "Advert: <template name> · 320 words" / "Advert: not written
yet — the usual template is used when you publish" (step `advert`); never `bad`.

## 4. Server — application form

### 4.1 Block

```
form: {
  templates: [{id, name, n_fields, usual: bool (is_default), current: bool (the role's copy came from it)}],
  mine: {id, name, origin_id, origin_name, preview_url, languages: [...],
         fields: [{id, key, label, kind_label, required, locked, builtin}],     # the role's copy, in order
         removed: [{origin_field_id, key, label, kind_label}],                 # in the origin template, not in the copy (match by key)
         changed: bool},                                                       # copy's keys/required ≠ origin's
  can_shape: bool, can_build: bool (= _can_write())
}
```

A role always has its own copy (made on create, FACTS §6.3); `blank()` carries
the templates and the default one's questions for reading.

### 4.2 Verbs (gate = P2's `_shape_gate(role_id, step='form')`: talent lead, the role's recruiter or their stand-in; role in `setup`; plus: refuse when the role already has applicants)

| Method | Detail |
|---|---|
| `form_pick(role_id, template_id)` | the same work as `form_copy_to_role` (archive the old copy, `_pb_clone` the template with `requisition_id`, write `pb_form_id`) — factor the body out of `_act_form_copy_to_role` into a helper both use; the board verb keeps `_require_write`. |
| `form_field_off(role_id, field_id)` | removes that question from the role's copy; refuses a locked one ("Always asked"). Reuse the existing remove seam (`form_field_remove`'s body). |
| `form_field_on(role_id, origin_field_id)` | copies that question from the origin template into the role's copy at its original place, keeping every language (`_copy_raw`, as `_pb_clone` does for rows). Refuses a duplicate key. |
| `form_field_required(role_id, field_id, required)` | not for locked ones. |
| `form_reset(role_id)` | = `form_pick` with the origin template. |

All return the `form` block; refusal step `form`.

`_checks`: `ok` row "Application form: <name> · 9 questions" (step `form`).

## 5. Client

### 5.1 Step `advert` (`StepAdvert`)

- Heading "What will candidates read?" · lead "Start from a template. Change
  the words to fit this role."
- Card 1 **template tiles** (`GsChoiceTiles`): name, one line (its family word
  when set), "Usual choice" tag. Picking one when a draft with text exists asks
  first ("Replace the advert's text with <template>?", safe default keeps it).
- Card 2 **the advert**: title (inline text field, saved by `advert_save`),
  summary (one short line), then the body **rendered read-only** in a framed
  "page" look (scrolls inside its frame, max height). Render the html once per
  change — keep ONE `markup()` value in state, replaced only when the server
  sends a new body (LP12 / owl-markup flicker). Primary-outline button "Edit
  the text" → `advert_edit_action` → `doAction(action, {onClose})`; on close
  reload the block. Empty state: "No advert yet — pick a template above."
- **The dialog form** (`views/role_studio_advert_views.xml`, new, model
  `pb.hiring.jd`): a slim form — body only (the html field with the same widget
  options as the existing advert form, `hiring_views.xml`), dialog title "Edit
  the advert", footer Save (primary) / Discard. No chatter, no status bar, no
  other field. Add the file to the manifest and the source gates (R16).
- Card 3 **comments**: "Send it to <hiring manager> for comments" (ghost;
  in-page confirm naming the person and saying an email is sent). After
  sending: "Sent to <name> on <date>" and the newest comments. Nothing here is
  required.
- Rail status: "<template> · 320 words" / "Not written yet". Seen-pattern as
  `stages`.
- Side card 2 — "THE ADVERT" (`GsExample` look): words, about N minutes to read
  (words ÷ 200, rounded up — a real sum, say "about"), template, "Seen by
  <name>" when shared, comment count; under it the true sentence "It becomes
  the advert in use when you open the role."
- Side card 1: fact "Advert".

### 5.2 Step `form` (`StepForm`)

- Heading "What do candidates fill in?" · lead "Pick a form, then take out
  what this role does not need."
- Card 1 **form tiles**: name, "9 questions", "Usual choice" tag; picking
  another when `changed` asks first.
- Card 2 **the questions** in order: label, kind in quiet text, lock icon +
  "Always asked" on the six locked; others have a "Required" switch
  (`GsSwitchRow` or the shell's switch part) and a remove button (`aria-label`
  "Take out <label>"), Undo in the toast. Under the list "Put a question back"
  → the `removed` rows, one press each. Quiet line "From the form <name>" /
  "… · changed for this role" + "Reset". Same P2 stage-list pattern and
  classes where they fit — do not build a second list look.
- Card 3 links: "See it as a candidate" (opens `preview_url` in a new tab,
  real `<a href target="_blank" rel="noopener">`); for `can_build` only: "Open
  the form builder" (the existing Forms screen action — find it in FACTS §6.4 /
  §14; opens in the same tab after the studio's pending save).
- Read-only for a recruiter who is not this role's recruiter (same line as
  steps 4–5).
- Rail status "<form> · 9 questions" / "… · changed for this role".
- Side card 2 — "WHAT A CANDIDATE FILLS IN": N questions · M required · the
  languages it is offered in (from `language_codes`, language names). No
  invented minutes.
- Side card 1: fact "Application form".

Both steps: locked until step 1 is saved; saves queue behind any pending save
(P2/P3 pattern); refusal keeps the person on the step.

## 6. Numbered tests (`tests/test_role_studio_p4.py`, tag `openrole_p4`)

1. `load().advert`: templates of the role's company only; exactly one `usual`
   = `_for_role`; `draft` False on a fresh studio role.
2. `advert_start` makes version 1 (draft) from the template, sets
   `jd_template_id`; a second `advert_start` with another template overwrites
   the SAME version (still one `pb.hiring.jd` row).
3. After a version is final, `advert_start` makes a new version.
4. `advert_save` writes title + summary only; a `body` / `state` /
   `requisition_id` key in vals is ignored.
5. `advert_edit_action` returns a dialog action on the slim view with
   `views`; it creates a draft when none existed; the view arch holds no field
   other than the body (static check of the XML).
6. `advert_share`: empty body refused; with a body → one mail to the hiring
   manager, `shared` in the block; plain employee → AccessError.
7. A recruiter with no access to the role (other company) cannot call any
   advert verb; an OPEN role is refused by all four.
8. `open()` with a written draft → advert final, `jd_current_id` set; calling
   `open()` again changes nothing; with no advert → `jd_current_id` empty and
   Open succeeds; with an empty-body draft → not made final, Open succeeds.
9. The old `jd_from_template` verb gives the same body as before the refactor
   (compare against the pre-change output for one seed template).
10. `load().form`: `mine` = the role's own copy; `templates` has one `usual`
    and one `current`; `removed` empty; `changed` False.
11. `form_pick` as the role's recruiter swaps the copy (old copy archived,
    `pb_form_id` new, origin = picked); as another recruiter → AccessError;
    the board's `form_copy_to_role` as recruiter is still refused.
12. `form_field_off` removes a custom question → it appears in `removed`,
    `changed` True; a locked one is refused.
13. `form_field_on` puts it back at its place with its vi_VN and id_ID labels
    intact (read the row in each language).
14. `form_field_required` flips a question; refused for a locked one.
15. `form_reset` → equal to the origin again, `changed` False.
16. Every form verb is refused on an open role and on a role that has an
    applicant.
17. The template itself is never changed by any studio form verb (compare its
    fields before/after tests 11–15).
18. `checks()` has the Advert and Application form rows, never `bad`; all four
    sign-off ways still open (P1–P3 tests pass unchanged).

Static (extend the static file; version pin "at least 19.0.2.35.0"): new
strings in both catalogues with the right flags and `#: model:` lines for the
new view's strings (OR5, OR15); the new view file in the manifest and gates;
no `pbgs-` restyle; icons exist; no vendor word (include the new view XML).

Also run `openrole_p1`, `openrole_p2`, `openrole_p3`, `recruit_p1`,
`recruit_p2` (forms — whatever tag `tests/test_forms_p2.py` carries),
`recruit_p3`, `rfit_f2`, and the whole `/pb_hiring` suite old-vs-new on the
same copy (known baseline: the same 13).

## 7. Verify, release, report

Same procedure as P1 §7 / P3 §8. Browser walk: recruiter, talent lead, a second
recruiter (read-only form step, but the advert step editable only if they may
act on the role — check what `_require_recruit` gives and show a plain line
when not); every control on steps 6 and 7; the edit dialog (type, Save, the
frame updates; Discard keeps the text; Escape); template swap with and without
text; share confirm; the candidate preview opens; Open with a written advert
and then the ROLE PAGE shows it as the advert in use; widths 1440/1180/820/390;
vi, id; keyboard; console clean (OR13 noise filtered; OR17 walk recipes).

Clone etiquette (OR14, strictly): before `ops/claude_clone.sh up` and before
`tools/release.sh` read `/opt/deploy-notes.md`; if another session has a
`claude_clone up` START with no DONE, wait and re-check (up to 20 minutes).
Write your own START/DONE lines. A server clone check is needed only if you
add a stored field or a migration; a view + assets change is covered by the
local run and the release script's own checks.

Then rebase, push `19.1`, PENDING row, `WHO=ClaudeOPENROLE tools/release.sh
<tier> pb_hiring pb_hiring` with every other ready row that has no hold, live
check on payobook.com as the demo recruiter (a DEMO-prefixed role, steps 6–7,
do NOT press the share button on the live site — it emails a real person; then
cancel the set-up; nothing by hand on rize or sudima), PENDING → Released,
push. Sydney window: Mon–Fri 1:00 am–12:59 pm and all weekend; outside it STOP
before the release and report the rest as done. **Do not release if anything
failed.**

Report `OPENROLE_P4_REPORT.md` (P1's headings). Ledger: new gotchas, phase-log
row. Commit trailer: your own truthful model attribution.

Final message: report path; "N of M" per tag + baseline; released? versions ×5;
deviations with reasons; owner decisions needed.
