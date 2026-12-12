# OPENROLE P4 — report (step 6 "Advert", step 7 "Application form", the advert at Open)

Built by Opus, 2026-12-12 (Saturday, Sydney release window open). Spec:
`OPENROLE_P4_HANDOVER.md`; rules `OPENROLE_LEDGER.md` (R1–R16, OR1–OR19).
Worktree `gitlocal-worktrees/openrole`, branch `openrole`, on `origin/19.1`
(`09677554f` + the P4 handover `0f6f29165`; nothing else landed in between).

`pb_hiring` 19.0.2.34.0 → **19.0.2.35.0**. No other module changed. **No stored
field, no migration** — tier `normal` (handover §7).

## 1. What was built

| File | What |
|---|---|
| `models/role_studio.py` | **Step 6 (advert):** `_newest_advert`, `_advert_text` (`is_html_empty` + `html2plaintext`, OR21), `_advert_words`, `_advert_written`, `_advert_block` (handover §3.1: templates of the role's company with one `usual` = `_for_role`, the newest version as `draft` — id, version, title, summary, sanitised body, words, template, state —, `shared`, newest 5 `comments`, `comments_n`, `share_to` = `_jd_manager()`, `can_edit` = `_can_recruit(role)`), `_advert_gate` (`_role(…, 'write')` = access + company + `_require_recruit`, role in `setup` — NOT `_shape_gate`), `_working_advert` (the newest draft; a new version only when there is none or the newest is final), public `advert_start`, `advert_save` (title + summary only, plain text, 120 / 300 characters), `advert_edit_action` (act_window on the slim view, `target: 'new'`, `views: [[id, 'form']]`, context `{'dialog_size': 'extra-large'}` only), `advert_share` (refuses an empty draft "Write the advert first.", an employee of another company; `jd.action_share()` otherwise); `_advert_row` (Check, never `bad`), `_advert_lines` (the true lines for "When you open it"), `_make_advert_final` (at Open, before `_open_for_candidates()`, OR22). **Step 7 (form):** `_kind_words` (how a question is answered, in plain words), `_question_row`, `_shape_of`, `_answered` (any candidate, archived too), `_form_block` (§4.1: templates with `usual` / `current`, the role's copy with its questions in order, `removed` = the template's questions not in the copy, by key, `changed` = keys/required differ, `preview_url`, `languages`; `can_shape`, `can_build`, `answered`), `_form_gate` (P2's `_shape_gate(step='form')` + "nobody has applied yet"), public `form_pick`, `form_reset`, `form_field_off`, `form_field_on`, `form_field_required`; `_form_row` (Check, never `bad`). `blank()` / `load()` carry `advert` and `form`; `_checks` adds the two `ok` rows; `_next_lines` adds the advert lines; `open()` makes a written draft final; `_shape_gate` words its refusal for the form |
| `models/requests_p3.py` | `_pb_advert_from_template(tpl=None, needs=False)` on the role — the ONE place an advert's words are put together (`{title, body, summary, template}`); `_ensure_advert` (Publish) uses it with `needs=True` (template + "What the person needs to be able to do" + the title fallback, exactly as before) |
| `models/facade_p3.py` | `jd_from_template` uses the same helper without `needs` (the template's body alone, as before — test 9) |
| `models/forms_p2.py` | `pb.hiring.form.field._pb_copy_to(form, sequence)` (one question with every language, `_copy_raw`) — `_pb_clone` now copies its rows with it; `_pb_remove()` (the remove seam, locked refused) — `form_field_remove` uses it; `pb.hiring.requisition._pb_use_form(src)` (archive the old copy, clone, write `pb_form_id`) — `form_copy_to_role` uses it and keeps `_require_write` |
| `views/role_studio_advert_views.xml` (new) | `view_pb_hiring_jd_studio_body`: a PRIMARY form on `pb.hiring.jd`, priority 200, the body only (as on the advert's own form), footer Save (primary) / Discard, no chatter, no status bar, no other field |
| `__manifest__.py` | version; the new view file |
| `static/src/js/role_studio_words.js` | steps `advert` and `form` (group "From the kind of role", after `interviews`), the P4 words and sentence getters |
| `static/src/js/role_studio_steps.js` | `StepAdvert` (template tiles with "Usual choice", title + one-line summary, the body read as a page, "Edit the text", comments card), `StepForm` (form tiles with "N questions", the questions in order with the lock + "Always asked" or a Required switch and "Take out …", "Put a question back", the source line + Reset, "See it as a candidate", "Open the form builder" for the talent lead), `advertSummary`, `formSummary`; side card 1 facts "Advert" and "Application form"; side card 2 on step 6 = THE ADVERT (words, about N minutes to read, started from, sent to, comments) and on step 7 = WHAT A CANDIDATE FILLS IN (questions, required, languages offered) |
| `static/src/js/role_studio.js` | `sideCall` / `sideRun` (one advert or form call at a time, after any pending save — the P2/P3 queued pattern; the reply redraws the block; a refusal keeps the person on the step), `advertMarkup` (ONE `markup()` per new body, LP12), `pickAdvert` (asks first when the draft has words), `advertSave`, `editAdvert` (`doAction(action, {onClose})` → `reloadSide`), `shareAdvert` (in-page question naming the person, toast "Sent to …" / "… has no work email"), `pickForm` (asks first when changed), `questionOff` (toast with Undo when the question can be put back), `questionOn`, `openBuilder` (after the pending save, the Forms screen on this role's copy); rail status for both steps (seen-pattern as `stages`) |
| `static/src/xml/role_studio.xml`, `static/src/scss/role_studio.scss` | the two step templates and the two side cards; `pbor-page` (the framed, scrolling page), `pbor-comments`, `pbor-req`; `pbor-` classes only, the shell's own switch (`pbgs-sw-b`) used, never restyled |
| `i18n/vi_VN.po`, `i18n/id_ID.po` | vi: 84 appended, 19 extended; id: 100 appended, 2 extended (flags / `code:` lines added to existing blocks, OR5); the dialog form's four strings carry their `#: model_terms:ir.ui.view,arch_db:pb_hiring.view_pb_hiring_jd_studio_body` line. Appended as text, never `polib.save()` |
| `tests/test_role_studio_p4.py` (new), `tests/test_role_studio_static.py`, `tests/__init__.py`, `tests/test_hiring.py` (R16 gate) | tag `openrole_p4`: cases 1–18 and static P4-S1…S4; the new view file joined the no-"Odoo" gate |

### When you open it — what really happens with the advert (§3.3)

Read `_become_current`, `_open_referrals`, `_on_opened`, `_ensure_job`: a
written draft is made final BEFORE the role opens, so (1) it becomes the advert
in use, (2) the job is made with its words, (3) referrals open in `_on_opened`
when the company lets them open by themselves (`pb_hiring.referral_auto`, on by
default) and the role is not confidential or a quiet replacement, and (4)
colleagues are emailed about it only when `pb_hiring.referral_announce` is on
(off by default). The Check step's numbered list says exactly that:
"The advert you wrote becomes the advert in use." + "The role opens to
referrals." (or "…, and colleagues get an email about it." when the switch is
on). With no advert, or an empty one, nothing changes and Publish still writes
one from the template, as today.

## 2. Deviations from the handover (and why)

1. **`advert_save` on a role with no advert makes version 1 with an empty body** (as §3.2 says); **`advert_edit_action` makes it from the usual template** (as §3.2 says). When the newest version is FINAL, both start the new version from the final one's words (title, body, summary, template) rather than an empty body — a new version starts from what is in use, like the advert form's own "Start a new version". Only reachable on a role being set up whose advert was made final from the old Details tab.
2. **`advert_start` writes the template's words WITH the role's "what the person needs to be able to do"** (the `needs=True` form of the helper, the words Publish has always written). The old `jd_from_template` verb keeps the template's body alone (test 9). A template swap also rewrites the title (to the role's title) and clears the one-line summary — "overwrite its title/body/summary/template", and the swap asks first when words were written.
3. **"Seen by <name>" on side card 2 is "Sent to <name> on <date>"** — the system knows the advert was sent, not that it was read. The side card's template row says "Started from" (the Vietnamese catalogue's existing "Template" = "Mẫu chung" read wrongly there).
4. **A question's kind is shown in plain words by how the page draws it** ("Short answer", "One choice", "Tick to agree", "File or link" …), and left out when it would repeat the label ("Email address · Email address"). The builder's own kind names ("Built-in: …") are not shown.
5. **`changed` compares keys and "required" only** (as §4.1), not labels or order — a label changed in the form builder does not mark the role's form as changed.
6. **The form verbs refuse when anybody has applied, archived candidates included** (a stricter reading of "has applicants"), with the plain line "People have already applied with this form, so it stays as it is." on the step; the block carries `answered` for it.
7. **`form_reset` works from an archived origin template too** (it is still the form the copy came from); `form_pick` takes active templates only. With no origin at all it refuses ("The form this one came from is no longer there. Pick a form above.").
8. **Undo after taking a question out** is offered only when the question is in the template the form came from (it is put back with `form_field_on`); a question added in the form builder cannot be put back from the studio (non-goal: no writing of questions here).
9. **The advert title refusal** clears as soon as the person types in the box again (after a refusal the box shows the saved title again, so no change event may follow).
10. **The dialog is `extra-large`** (`dialog_size`) so the advert reads at page width; that is the only context key.
11. Commit trailer `Co-Authored-By: Claude Opus 5.5` (the build agent's own attribution), as in P1–P3.

## 3. Tests

### 3.1 Numbered cases (`tests/test_role_studio_p4.py`, `P3Case`, tag `openrole_p4`)

| # | Case | Result |
|---|---|---|
| 1 | `load().advert`: the role's company's four templates only, exactly one `usual` = `_for_role` (Sales for "P3 Sales"), `draft` False; `blank()` the same with one usual | pass |
| 2 | `advert_start` → version 1 draft from the template, `jd_template_id` set; a second template overwrites the SAME row; another company's template refused on `template` | pass |
| 3 | after version 1 is final, `advert_start` makes version 2 (draft) | pass |
| 4 | `advert_save` writes title (spaces folded) + summary only; `body` / `state` / `requisition_id` in vals ignored; empty title refused on `advert_title`; a role with none gets v1 with an empty body | pass |
| 5 | `advert_edit_action`: act_window, `pb.hiring.jd`, `target: new`, `views [[slim view, 'form']]`, a draft made from the usual template, no second draft on a second call, context only `dialog_size`; the view XML holds the body only, no chatter / header, Save + Discard; priority above the default | pass |
| 6 | `advert_share`: empty draft refused ("Write the advert first."), no mail; with words → ONE mail to the hiring manager's address, `shared` in the block; a plain employee → AccessError | pass |
| 7 | a recruiter of another company → AccessError on all four advert verbs; an OPEN role → `moved` from all four, nothing written | pass |
| 8 | Open with a written draft → final, `jd_current_id` set, the job's website description = the advert; Open again changes nothing (versions, notes); no advert → opens, nothing in use, no advert line in "When you open it"; an empty draft → opens, stays a draft | pass |
| 9 | the old `jd_from_template` verb gives the same body as a version created straight from the template (the pre-change output); Publish's words still = template + needs | pass |
| 10 | `load().form`: `mine` = the role's copy, origin Standard, one `usual` and one `current`, `removed` empty, `changed` False, six locked, `can_build` only for the talent lead | pass |
| 11 | `form_pick` as the role's recruiter: new copy, old archived, origin = Field roles; another recruiter → AccessError and `can_shape` False; the board's `form_copy_to_role` as recruiter still AccessError; the template unchanged | pass |
| 12 | `form_field_off` removes "q_licence" → in `removed`, `changed` True; the locked "name" refused on `question` | pass |
| 13 | `form_field_on` puts "q_provinces" back at its place (order equal), every translated column's raw JSON equal to the template's, vi_VN and id_ID labels equal; a duplicate and a question of another template refused | pass |
| 14 | `form_field_required` flips "city" off and on; refused for the locked "email" | pass |
| 15 | `form_reset` → keys and required equal to the template again, `changed` False | pass |
| 16 | every form verb refused on a role with a candidate (step `form`, nothing changed, `answered` True) and on an open role (`moved`) | pass |
| 17 | Standard and Field roles templates byte-for-byte unchanged (ids, keys, required, sequence, every language) after picks, take-outs, put-backs, required flips and a reset; still templates, Standard still the default | pass |
| 18 | Check has an `ok` Advert row ("not written yet…", then "<template> · N words") and an `ok` Application form row ("… questions"); the ask path opens (request asked, advert final) and the replacement path opens | pass |

**18 of 18 passed.**

### 3.2 Static (`tests/test_role_studio_static.py`, `TestRoleStudioStaticP4`)

P4-S1 the new words in the words file; the dialog form's four strings (title, Save, Discard, placeholder) in both catalogues with non-empty msgstr, no vendor word and their `#: model_terms:ir.ui.view,arch_db:pb_hiring.view_pb_hiring_jd_studio_body` line; "Edit the advert" also flagged `odoo-python` (the action's name) · P4-S2 steps 6 and 7 wired after interviews / before check, both side cards, the preview a real `<a target="_blank" rel="noopener">`, no inline handler statements, no reserved `t-as`, exactly one `markup()` cache (LP12) and none in the steps file, no editor in the studio files, no `pbgs-` selector · P4-S3 the view: no "Odoo", body only, no chatter / header / notebook, primary, not inherited, never the default form · P4-S4 version ≥ 19.0.2.35.0, the view file in the manifest after `hiring_views.xml`, in the no-"Odoo" gate — **4 of 4 passed**. P1's S1–S8 read the studio files whole, so every P4 string in them is checked there too (8 of 8).

### 3.3 Runs

| Run | Result |
|---|---|
| `openrole_p4` alone, fresh copy of `or4_base` | **18 of 18** (first run, before the static tests were added) |
| `openrole_p1,openrole_p2,openrole_p3,openrole_p4,recruit_p1,recruit_p2,recruit_p3,rfit_f2` + `TestSourceGates`, one run, working tree | **199 of 199** |
| the same, one run, `git archive` of the committed code (`d7029b83d`, rebased as `0ad15caaa` with no change to these modules) | **199 of 199** |
| per tag | `openrole_p1` 29 of 29 · `openrole_p2` 23 of 23 · `openrole_p3` 22 of 22 · `openrole_p4` **22 of 22** (18 + 4 static) · `recruit_p1` 19 of 19 · `recruit_p2` (forms + apply page) 23 of 23 · `recruit_p3` 35 of 35 · `rfit_f2` 18 of 18 · `TestSourceGates` 8 of 8 |
| whole `/pb_hiring`, new code | 11 failed + 2 errors of 704 — the same 13 as the old code (§3.4) |

No server clone run: this phase adds no stored field and no migration (handover §7: a view + assets change is covered by the local run and the release script's own checks).

### 3.4 Baseline (R12) — same DB copy, old code vs new code

Base: local copy `or4_base` (from `tf2_p7_walk`, `-u all` on the code of `0f6f29165` = `origin/19.1` + the P4 handover). Old code = `git archive` of that commit; new = this phase (snapshot of the worktree, OR18). Each run on its own fresh copy of the same base, at the same time.

| Run | Tests | Failed + errors |
|---|---|---|
| old code | 682 | 11 + 2 |
| new code | 704 (+22 new) | 11 + 2 — **identical list** (`diff` empty) |

The 13 pre-existing ones (same set as P2 and P3): TestA3SourceGates.t1 (two offer letters), TestClientReview.test_hiring_only_cannot_read_access_directory, TestRecruitInterviewsP5.test_07b, TestRecruitJoining.test_11, TestRecruitPrivacy 02 / 02b / 08, TestRecruitPrivacyFiles.test_02, TestRegistersP9 06 / 08, TestTheCover.test_t7, TestTheOffer t4 ×2.

## 4. Browser walk

Headless Google Chrome through `playwright-core` (OR7); local copy `or4_walk`
(from `or4_base`, `pb_hiring` on this phase's code), logins DEMO Rita
Recruiter, DEMO Tara Talentlead, DEMO Sam Second (recruiter), DEMO Vi / Id
recruiters. No server clone (no stored field). Screenshots read, then deleted.

| Check | Result |
|---|---|
| New role saved → rail "6 Advert · Suggested — check it", "7 Application form · Suggested — check it"; step 6 "Step 6 of 8 · From the kind of role", "What will candidates read?", "Start from a template. Change the words to fit this role." | pass |
| Tiles Field / Sales (Usual choice) / Tech / Finance roles with their family word; empty state "No advert yet — pick a template above."; side card "Not written yet" | pass |
| Pick the usual template (nothing written → no question): title, one-line summary, the advert drawn as a framed page that scrolls inside itself; side card "77 words · About 1 minute to read · Started from Sales roles · It becomes the advert in use when you open the role."; side card 1 "Advert: Sales roles · 77 words" | pass |
| Title and summary typed → Saved; title emptied → "Give the advert a title." under the box and in the band, the box back to the saved title; typing again clears it | pass |
| Swap to Tech roles with words written → "Replace the advert's text with Tech roles? / The words you changed are replaced by the template's. / Replace the text · Keep my text" (safe default Keep); Keep → still Sales; Replace → Tech | pass |
| Edit the text → dialog "Edit the advert", one field (the advert), no chatter, no status bar, footer Save / Discard; a line typed + Save → dialog closes, the frame shows the line, side card 84 words; Discard keeps the text; Escape closes the dialog | pass |
| Send it to <hiring manager> for comments (local copy only, no mail server) → "Send the advert to DEMO Rita Recruiter? / They get an email with a link to read it and leave a comment. / Send it · Not now" → toast "Sent to …", card "Sent to … on 12/12/2026"; with six DEMO comments (local copy): the newest five and "6 comments"; side card "Comments 6" | pass |
| Step 7 "What do candidates fill in?" — tiles Standard (Usual choice, 11 questions) / Field roles 12 / Senior roles 13 / Tech roles 12; 11 rows in order, six with the lock and "Always asked", five with a Required switch (label "Required: <question>") and "Take out <question>"; side card "11 questions · 9 required · Offered in English, Tiếng Việt, Bahasa Indonesia" | pass |
| Required off → source line "From the form Standard · changed for this role · Reset"; Take out LinkedIn → toast with Undo, "Put a question back" lists it; Undo → back; take out again, put back from the list → back in place | pass |
| Pick Field roles on a changed form → "Use Field roles? / The questions you changed for this role are replaced. / Use this form · Keep my questions"; Keep; Reset → "From the form Standard"; pick Field roles (unchanged → no question) → 12 rows | pass |
| See it as a candidate → real link `target=_blank rel=noopener`, opens `/hiring/preview/<copy>` in a new tab with the form (21 inputs) | pass |
| Second recruiter on Rita's role: advert editable (any recruiter who may act on the role — `_require_recruit` lets every hiring-group member act), form read-only: 4 tiles and 6 switches disabled, no take-out, no put-back, line "Its recruiter or the talent lead can change the application form"; preview link still there | pass |
| Talent lead: may shape the form; "Open the form builder" → Application forms screen on the role's copy | pass |
| Check: "Advert: Tech roles · 84 words", "Application form: Field roles · 12 questions" (ok rows); "When you press Open the role": "… The advert you wrote becomes the advert in use. / The role opens to referrals. / …" | pass |
| Open with a written advert (replacement, No sign-off needed, Field roles advert) → done card lists the same lines → Go to the role → Details › Advert & publishing: "v1 · … / In use / From Field roles · final 12 Dec"; database: role open, `referral_open` true, advert final and in use | pass |
| Widths 1440 / 1180 / 820 / 390 on both steps: no sideways scroll on the page or the shell | pass |
| OS dark (390): studio stays light (OR1) | pass (by design) |
| vi_VN: "Ứng viên sẽ đọc gì?", "Bắt đầu từ một mẫu / Tin tuyển dụng / Góp ý", "84 chữ · Khoảng 1 phút để đọc", "Ứng viên điền những gì?", "Luôn hỏi", "12 câu hỏi · 11 câu bắt buộc"; id_ID: "Apa yang akan dibaca kandidat?", "Iklan lowongan", "Selalu ditanyakan", "Yang diisi kandidat · 12 pertanyaan · 11 wajib"; rails in the language | pass |
| Keyboard: Tab from the first form tile → the other tiles → "Required: …" → "Take out …" per row; Alt+↑ → step 6, Ctrl+Enter → step 7, Alt+↓ → Check | pass |
| Escape on the studio's own in-page questions | **does not close them** — pre-existing for every studio question since P2 (ledger OR20); the buttons work |
| Console: no error from these screens; only the copies' missing-file 500s (OR13), filtered | pass |

## 5. Guided Studio standard — section 10 checklist

| # | Item | P4 |
|---|---|---|
| 1 | 5–8 steps, groups, last step "Check and …" | 8 of the planned 9 (Required / From the kind of role / Finish) |
| 2 | Rail status lines are live data | ✓ "Tech roles · 84 words" / "Not written yet", "Field roles · 12 questions" / "… · changed for this role"; "Suggested — check it" until seen |
| 3 | Headings are questions, one lead line | ✓ "What will candidates read?", "What do candidates fill in?" |
| 4 | Choices with consequences are tiles, usual one tagged | ✓ advert templates and forms as tiles with "Usual choice"; a swap over changed words asks first (safe default keeps them) |
| 5 | Side card 1 so far + readiness; side card 2 follows the step, real sums | ✓ facts "Advert" / "Application form"; THE ADVERT (real word count, "about" a reading time at 200 words a minute), WHAT A CANDIDATE FILLS IN (real counts, languages offered) — no invented minutes |
| 6 | Drafts save themselves; Saved shown; any step reachable | ✓ every change saves at once, one after another, with Saved |
| 7 | Last step lists issues with jumps, one primary | ✓ + the Advert and Application form rows (never blockers) and the true advert lines in "When you open it" |
| 8 | Live record opens in the same screen, locked | not in P4 (P6) |
| 9 | Empty, loading, error, narrow states | ✓ "No advert yet — pick a template above.", nobody to send to + Go to step 3, refusals in the band and under the box, read-only lines, 390 px |
| 10 | Tokens, Lucide, no emoji, no gradients, one solid primary | ✓ "Edit the text" outline, share ghost; dark: OR1 |
| 11 | No code word, no "Odoo", translatable | ✓ (S1, S4, P4-S1, P4-S3) |
| 12 | Walked with the console open | ✓ (§4) |

## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh normal pb_hiring pb_hiring` at `c1760d279`
(code commits `94fb1ae83`, `dfab7d7f4` — the tested `d7029b83d` rebased twice
over LEAVESETUP P3's commits, no change to `pb_hiring`, `pb_guided_studio` or
`pb_import_kit`), Saturday 12 December 2026, 10:23 pm Sydney — weekend,
inside the window. `/opt/deploy-notes.md`: LEAVESETUP P3 had released at 11:21
UTC (DONE) and dropped its clone; no open START. `PENDING.md`: LEAVESETUP P3's
row was already released (they recorded it in `18b2056e8`); no other ready row.
No server clone was used (no stored field).

Run `pbrel-20261212-112304-5441`, **RESULT: OK**. Timings: backup 0 s (nightly
2026-12-11, 15 h old, all five), stop 5 s, upgrades payobook 32 s,
payobook_template 24 s, p0clone 24 s, rize 24 s, sudima 25 s (all `errors=0`),
crons 67/45/54/97/95 before = after, warm 21 s; about 2.5 minutes down.

| Database | pb_hiring |
|---|---|
| payobook | 19.0.2.35.0 |
| payobook_template | 19.0.2.35.0 |
| p0clone | 19.0.2.35.0 |
| rize | 19.0.2.35.0 |
| sudima | 19.0.2.35.0 |

Nothing created or changed by hand on rize or sudima.

Live check (payobook.com, `demo.recruiter`, signed in through
`/web/session/authenticate`): Hiring › Open a role → "DEMO Studio check P4",
first department → draft 1029 → step 6 "What will candidates read?" with Field /
Sales / Tech / Finance roles (Field = Usual choice) → picked Field roles: the
page drawn, "Saved", side card "93 words · About 1 minute to read · Started from
Field roles"; the share button read "Send it to DEMO Recruiter for comments" and
was **not pressed** → step 7 "What do candidates fill in?": the demo company's five
forms (incl. its own "Standard (my version)"), 12 questions, 6 locked; took one
out → toast with Undo, "Put a question back" listed it; side card "11 questions ·
8 required · Offered in English, Tiếng Việt, Bahasa Indonesia" → Check rows
"Advert: Field roles · 93 words", "Application form: Standard · 11 questions",
"When you open it" with the two advert lines → Cancel this set-up: back on Hiring
after 3.3 s. Database: role 1029 `closed`, one draft advert, **0** advert-share
emails queued. Console clean.

## 7. New gotchas

OR20–OR24 added to `OPENROLE_LEDGER.md`.

## 8. Open questions for the designer / owner

1. **Escape does not close the studio's own questions** ("Replace the text?", "Use this form?", "Send the advert to …?", and P2/P3's template questions). The web client takes the Escape key first. The fix is a small change in the shared guided screen (`pb_guided_studio`), which also covers Leave policies and Add employee — do it in a later phase?
2. **Opening a role with a written advert now opens it to referrals at once** (where referrals open by themselves, which is on by default; colleagues are emailed only if that announcement switch is on — it is off by default). Before P4 a role opened from the studio had no advert in use, so referrals waited for Publish. The Check step says so before the press. Is that the wanted behaviour, or should referrals still wait for Publish?
3. **The advert is written in the recruiter's own language** (a Vietnamese recruiter gets the Vietnamese template) — the same as the Details tab today. Fine for now?
4. **Comments come only from the share page**; the studio shows the newest five and the count. Replying to a comment is not in the studio (the role page has it).
5. **A question added in the form builder for this role only** cannot be put back from the studio after it is taken out (only the template's questions can). Acceptable?

