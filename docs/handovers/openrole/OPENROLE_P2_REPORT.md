# OPENROLE P2 — report (named stage templates, step 4 "Stages", the usual set-up)

Built by Opus, 2026-12-12 (Saturday, Sydney release window open). Spec:
`OPENROLE_P2_HANDOVER.md` (its §8 addendum wins); rules `OPENROLE_LEDGER.md`
(R1–R16, OR1–OR8). Worktree `gitlocal-worktrees/openrole`, branch `openrole`,
rebased on `origin/19.1`.

`pb_hiring` 19.0.2.32.0 → **19.0.2.33.0**. No other module changed.

## 1. What was built

| File | What |
|---|---|
| `models/hiring_common.py` | `P_STARTERS_LAID = 'pb_hiring.stage_starters_laid'` (per company: `<prefix>.<company id>` = '1'; not a switch, no default) |
| `models/board_p1.py` | `STARTERS` (three starter templates); on `pb.hiring.stage.preset`: `_named_domain(company)`, `_is_named()`, `_named_name_taken(company, name, exclude)` (unique by company + lower(name), English names), `_ensure_starters(company=None)`; on the role: `_pb_country_preset()` (empty here) and `_pb_default_preset()` = country rule's Stage set → `_match`; `_pb_default_stage_ids()` now reads `_pb_default_preset()` (same answer as before); `_act_preset_save` accepts a name-only template (+ optional kind), refuses a duplicate name in plain words, a rename or a kind on edit no longer touches the stages (stages are written only when `stage_ids` is sent), names ≤ 60; `_act_preset_delete`'s `saved` carries `scorecard_family`; `get_setup` presets carry `named`, `scorecard_family`, `kind_label` and the page gets `kinds`; `_avg_days(req, cards, domain=None, limit=5000)` (optional domain, same sums) |
| `models/countries_f2.py` | the country Stage set override moved from `_pb_default_stage_ids` to `_pb_country_preset` (identical rule: active, same company, non-empty) |
| `models/journey.py` | `seed_journey` calls `_ensure_starters()` right after `_ensure_standard()` |
| `migrations/19.0.2.33.0/post-10_openrole_p2.py` (new) | `_ensure_starters` for every company with a Standard preset, logs the count |
| `models/role_studio.py` | field `pb_stage_preset_id` (M2o preset, `ondelete='set null'`, `copy=False`, index, "Stage template"); facade: `_stage_rows`, `_optional`, `_start_ids`, `_optional_of`, `_usual_preset` (addendum order), `_role_usual`, `_role_base`, `_stages_changed`, `_busy`, `_busy_refusal`, `_can_shape`, `_stages_block`, `_write_stages`, `_shape_gate`, public `stage_plan`, `stages_save`, `stages_reset`, `template_from_role`; `blank()`/`load()` carry `stages`; create passes `pb_visible_stage_ids` + `pb_stage_preset_id` (+ the template's kind when none was chosen); a write that changes kind/department/country on an unchanged draft re-applies the usual template; `_checks` adds the `ok` row "Stages: <template> · N stages" (step `stages`) |
| `static/src/js/role_studio_words.js` | step `stages` (group `optional`, after `team`), rail group "From the kind of role", the P2 words and sentence getters |
| `static/src/js/role_studio_steps.js` | `StepStages` (tiles, list, add back, Reset, kind-changed line, Save as a new template form, Manage templates), `journeyRows`, `daysToOffer`, `stagesSummary`; side card 1 fact "Stages" (follows `stage_plan` before a save); side card 2 on step 4 = THE CANDIDATE'S JOURNEY with Play it |
| `static/src/js/role_studio.js` | `refreshPlan` (stage_plan on kind/department/country change), one stage call at a time after any pending save (`stageCall`), `pickTemplate` (confirm only when changed), `removeStage` (+ Undo toast), `addStage`, `resetStages`, `saveTemplate`, `requiredAnswered` / `showUsual` / `openUsual`, rail status for `stages`, `noSkip` |
| `static/src/xml/role_studio.xml`, `static/src/scss/role_studio.scss` | step 4 template, footer-extra "Open with the usual set-up", `skip="noSkip"`, the journey card; `pbor-` classes only |
| `static/src/js/hiring_setup.js`, `static/src/xml/hiring_setup.xml` | "Add a template" (name + kind + optional department/country), click a non-Standard template's name to rename it (Undo), a template shows its kind under its name; matrix, preview and Undo unchanged |
| `i18n/vi_VN.po`, `i18n/id_ID.po` | vi: 54 + 2 model entries appended; id: 59 + 2 appended (no existing block needed a new flag). Appended as text, never `polib.save()` |
| `tests/test_role_studio_p2.py` (new), `tests/test_role_studio_static.py`, `tests/__init__.py` | tag `openrole_p2`: cases 1–18 and static P2-S1…S5 |

### The starter templates (exact stage keys)

Optional stages only — the always-on working stages (`screening`, `shortlist`,
`offer`, `post_offer`) show on every role anyway. Sequence 10 / 20 / 30, so
they come first among named templates.

| Name (vi / id) | Kind | Optional keys | Stages shown |
|---|---|---|---|
| Technical roles (Vị trí kỹ thuật / Peran teknis) | `tech` | `phone`, `assignment`, `discussion_1`, `discussion_2` | 8 |
| Functional roles (Vị trí chức năng / Peran fungsional) | `non_tech` | `phone`, `discussion_1`, `discussion_2`, `discussion_3`, `reference` | 9 |
| Field and operations roles (Vị trí hiện trường và vận hành / Peran lapangan dan operasional) | `operations` | `phone`, `discussion_1` | 6 |

(`phone` is the product's "Recruiter review" stage; there is no "phone screen"
key. `panel_review` "Hiring manager review" is in none of them.)

## 2. Deviations from the handover (and why)

1. **The journey card's days use the company's stage history while the role has none of its own** (ledger OR9). `_avg_days` is keyed by the role's job and a role being set up has no job until it is opened, so the handover's source would have shown "No history yet" on every draft forever. Same sums, wider set of stays: `_avg_days` gained an optional `domain` (+ `limit`); the board's own call is unchanged. Still never a made-up number: the big line shows only when every working stage before the offer has history.
2. **"I cover that recruiter" uses `_covered_uids()`, not `_cover_scope()`.** `_cover_scope()` is empty for anyone in a hiring group, so a recruiter standing in for a colleague could never shape that colleague's role. `_can_shape` = talent lead, or the role's recruiter, or anyone standing in for that recruiter.
3. **"Save as a new template" is an inline form inside its card** (name + kind, Enter saves, Escape closes), not a dialog or `GsRowPanel`: two fields, and the rest of the step stays visible while naming it.
4. **The kind-changed line's "Reset" applies the NEW usual template** (asked first with the same question as a tile pick). The quiet line's own "Reset" calls `stages_reset` (back to the template the role follows). Both are needed: §4.3 and §4.4 describe two different resets.
5. **Template tiles** = the company's named templates, then the role's own or usual template when it is a department/country preset (scope `matched`), then Standard. Each row also carries `stage_ids` (its optional stages) so a pick sends the template's own stages.
6. **"Empty working set" is read as "no optional stage left"**: refused with "Keep at least one stage between the shortlist and the offer." (the always-on stages are always written with the set).
7. **One P1 test line changed**: P1's static S8 pinned `version == '19.0.2.32.0'`, which no later phase can pass; it now checks "at least 19.0.2.32.0" (ledger OR11). Every other `openrole_p1` test is unchanged and passes.
8. **`preset_save` edit writes stages only when `stage_ids` is sent** (ledger OR10). Without this the new rename-by-click would have emptied the template. The matrix toggle always sends them, so its behaviour is unchanged.
9. **Starters**: a company with no Standard preset yet is skipped (the seed comes back on the next load); a company with an ARCHIVED named template counts as having one of its own. Name uniqueness is checked among named templates only, on the English names.
10. **Typical days on each stage row** ("About 3 days") are shown from the same numbers as the journey card; the board's busy count per stage is in the payload but not drawn (the refusal names the stage and the count).
11. Kind labels on tiles stay the system's ("Tech", "Non-tech", "Operations", "Go-to-market") in every language — addendum item 9; "Standard" has no Indonesian name (only Vietnamese was ever seeded) — pre-existing, left for P6/P7.

## 3. Tests

### 3.1 Numbered cases (`tests/test_role_studio_p2.py`, `P3Case`, tag `openrole_p2`)

| # | Case | Result |
|---|---|---|
| 1 | starters made once; second call none; a removed one not re-made; a company with its own named template gets none; a fresh company gets three | pass |
| 2 | talent lead makes a name-only template; duplicate name (any case) refused in words; recruiter → AccessError | pass |
| 3 | rename + kind keep the stages; duplicate rename refused; delete → `saved` → restore gives name + kind + stages back | pass |
| 4 | a new preset with no name and no department/country still refused ("Pick a department, a country, or both.") | pass |
| 5 | studio create, kind `tech`, country with no Stage set → Technical's stages, `pb_stage_preset_id`, kind `tech` | pass |
| 6 | kind with no named template → Standard; a department preset beats Standard; the country rule's Stage set wins over a named template of the chosen kind (kind stays the chosen one) | pass |
| 7 | `_act_new_role` and a direct create: Standard's stages, no `pb_stage_preset_id` | pass |
| 8 | `load().stages`: one `usual`, scopes, counts, library always-on / optional / on, `changed` False, `can_shape` | pass |
| 9 | the role's recruiter removes Assignment: board loses it, another role and the template keep it, `changed` True | pass |
| 10 | another recruiter → AccessError, sees `can_shape` False; talent lead ok | pass |
| 11 | always-on cannot be removed; a set with no optional stage and an empty set refused on `stages` | pass |
| 12 | a candidate in Assignment → refusal naming the stage; nothing changed | pass |
| 13 | reset → the template's stages, `changed` False | pass |
| 14 | `template_from_role`: talent lead ok (equal set, kind, role follows it); recruiter AccessError; duplicate name refused on `template_name` | pass |
| 15 | new kind on an unchanged draft → new template; on a changed draft → stages kept, `kind_moved`, `usual_id` = the new kind's template | pass |
| 16 | `stage_plan` writes nothing and plans the kind's template | pass |
| 17 | `stages_save` / `stages_reset` on an open role refused (`moved`) | pass |
| 18 | `checks()` has one `ok` Stages row naming the template; `open()` still works | pass |

**18 of 18 passed.**

### 3.2 Static

P2-S1 new strings of the edited set-up page, board_p1 and the step words in both
catalogues (flag, `code:` occurrence, non-empty msgstr, no "odoo") · P2-S2 starter
names plain, vi + id, optional keys only · P2-S3 step 4 wired after team / before
check, footer-extra, `noSkip`, no inline handler statements, no reserved `t-as`,
no `pbgs-` selector, reduced motion · P2-S4 icons of the edited set-up page and the
toast's Undo icon exist · P2-S5 version, migration file, field shape —
**5 of 5 passed**. P1's S1–S8 read the role-studio files whole, so every P2 string
in them is also checked there (8 of 8).

### 3.3 Runs

Final code = the two commits (`git archive` of HEAD), each run on its own fresh copy of `or2_base`:

| Tag | Result |
|---|---|
| `openrole_p2` | **23 of 23** (18 numbered + 5 static) |
| `openrole_p1` | 29 of 29 (unchanged except OR11) |
| `recruit_p1` | 19 of 19 |
| `recruit_p3` | 35 of 35 |
| `rfit_f2` | 18 of 18 |
| the five together, one run | **124 of 124** |
| `pb_lifecycle` workflow-studio stage tests (`test_wf2p3b_t12…`, `test_wf2p4a_t13…`, pb_lifecycle installed locally) | 2 of 2 |
| whole `/pb_hiring` | 11 failed + 2 errors of 660 — the same 13 as before (§3.4) |
| server clone (`claude_clone`, June core) `openrole_p1,openrole_p2,recruit_p1` | **71 of 71** |

### 3.4 Baseline (R12) — same DB copy, old code vs new code

Base: local copy `or2_base` (from `tf2_p7_walk`, every module upgraded to the code of `d9a3eb29c` = `origin/19.1` + the P2 handover). Old code = `git archive` of that commit; new = this phase. Both runs on fresh copies of the same base, at the same time.

| Run | Tests | Failed + errors |
|---|---|---|
| old code | 637 | 11 + 2 |
| new code | 660 (+23 new) | 11 + 2 — **identical list** (`diff` empty) |

The 13 pre-existing ones: TestA3SourceGates.t1 (two offer letters), TestClientReview.test_hiring_only_cannot_read_access_directory, TestRecruitInterviewsP5.test_07b, TestRecruitJoining.test_11, TestRecruitPrivacy 02 / 02b / 08, TestRecruitPrivacyFiles.test_02, TestRegistersP9 06 / 08, TestTheCover.test_t7, TestTheOffer t4 ×2. None touches this phase (P1 saw the same set plus two icon-registry tests that now pass on 19.1).

## 4. Browser walk

Headless Google Chrome through `playwright-core` (OR7); local copy `or2_walk`
(from `tf2_p7_walk`, every module on `origin/19.1` code), logins DEMO Rita
Recruiter, DEMO Tara Talentlead, DEMO Sam Second (recruiter), DEMO Vi / Id
recruiters; then the server clone as admin. Screenshots read, then deleted.

| Check | Result |
|---|---|
| New role, kind Tech, step 1 → side card "Stages: Technical roles · 8 stages" before any save (stage_plan) | pass |
| Step 4 heading / lead / eyebrow "Step 4 of 5 · From the kind of role"; tiles Technical (Usual choice) / Functional / Field / Standard with "N stages · kind"; list in board order with lock + "Always there"; "Add a stage back" lists Hiring manager review, Discussion 3, Reference check with meanings | pass |
| Remove Assignment → list shrinks, toast "Assignment is off this role's stages." + Undo, line "… · changed for this role" + Reset, Saved; Undo puts it back | pass |
| Add Reference check back; Reset → template's stages | pass |
| Pick a template on an unchanged role: no question; on a changed role: "Use Technical roles? / The stages you changed for this role are replaced. / Use this template · Keep my stages" | pass |
| Rail: step 4 "Suggested — check it" until opened, then "<template> · N stages"; Check row "Stages: Technical roles · 8 stages"; side card fact | pass |
| Shortcut: hidden while a required step has a problem; once answered, team step footer shows "Open with the usual set-up" beside Save and continue; no "Skip to the end"; it lands on Check and open | pass |
| Kind changed on step 1 of an unchanged draft → step 4 shows the new kind's template; of a changed draft → stages kept and "The kind of role changed — Reset to use Functional roles"; Reset asks, then applies it | pass |
| Talent lead: "Save as a new template" (name, kind pre-set to the role's kind) → toast, new tile selected; duplicate name → field error + band; "Manage templates" → Hiring set-up | pass |
| Hiring set-up: rows show the kind under named templates; "Add a template" with name + kind; click name → rename → Enter (Undo toast); empty add → "Give the template a name, or pick a department or a country." | pass |
| A second recruiter on someone else's draft: no remove / add-back buttons, tiles disabled, no template card, line "Its recruiter or the talent lead can change the stages" | pass |
| Journey card: chain of the role's working stages; "No history yet — days appear after your first hires" without full history; with DEMO stage history on the local copy "About 12 days from applying to an offer" (2 + 3 + 2 + 3 + 2, the role's stages before the offer) | pass |
| Play it walks the dot (motion on); hidden under reduced motion | pass |
| Widths 1440 / 1180 / 820 / 390: no sideways scroll on the page or the shell root | pass |
| OS dark: studio stays light (OR1), cards white, readable | pass (by design) |
| vi_VN and id_ID: heading, lead, eyebrow, card titles, tiles, "Luôn có" / "Selalu ada", rail, journey, facts, Check row in the language | pass |
| Keyboard: Tab order tiles → remove buttons (labelled "Remove X for this role") → add-back buttons → Back → Save and continue; Alt+↑ / Alt+↓ / Ctrl+Enter move | pass |
| Console: no error from this screen; only the copies' missing-file 500s (website logo, favicon, bus worker bundle — filestore not copied, OR13) | pass |
| Server clone (p0clone copy, June core): upgrade 0 errors in its own run, column `pb_stage_preset_id`, pb_hiring 19.0.2.33.0, starters laid for its one company; `openrole_p1,openrole_p2,recruit_p1` **71 of 71**; step 4 walked as admin (tiles, remove + Undo toast, Save as a new template), Check row, Cancel this set-up | pass |

### "Cancel this set-up" loose end (addendum item 5)

Reproduced the press and timed from the confirm click until the studio was gone
and the Hiring page was drawn: local copy **1.25 s**; server clone **0.65 s**
and **0.55 s** (two runs). The return never stalled or failed. The live P1 check
looked at the address only three seconds after the press with a fixed wait; on
payobook.com the board it returns to is the heaviest of the four databases.
After the P2 release, on payobook.com as the demo recruiter, the same press took **3.6 s** to leave the studio and draw Hiring again (the page then showed Hiring). So the P1 observation was the slow return to a heavy Hiring board, not a stall or a failure. No code change. (Small polish for later: the studio could keep its buttons dimmed until the Hiring page is drawn, so the 3–4 seconds do not look like nothing happened.)

## 5. Guided Studio standard — section 10 checklist

| # | Item | P2 |
|---|---|---|
| 1 | 5–8 steps, groups, last step "Check and …" | 5 of the planned 9; Required / From the kind of role / Finish |
| 2 | Rail status lines are live data | ✓ "Technical roles · 8 stages", "… · changed for this role"; "Suggested — check it" before it is opened |
| 3 | Headings are questions, one lead line | ✓ |
| 4 | Choices with consequences are tiles, usual one tagged | ✓ template tiles, "Usual choice" |
| 5 | Side card 1 so far + readiness; side card 2 follows the step, real sums | ✓ "Stages" fact; journey card uses the board's own typical-days sums, never a made-up number |
| 6 | Drafts save themselves; Saved shown; any step reachable | ✓ every stage change saves at once with Saved; steps locked only until step 1 is saved (P1) |
| 7 | Last step lists issues with jumps, one primary | ✓ + Stages row |
| 8 | Live record opens in the same screen, locked | not in P2 (P6) |
| 9 | Empty, loading, error, narrow states | ✓ (no history line; refusal band; 390 px) |
| 10 | Tokens, Lucide, no emoji, no gradients, one solid primary | ✓ the shortcut is an outline button; dark: OR1 |
| 11 | No code word, no "Odoo", translatable | ✓ (S1, S4, P2-S1) |
| 12 | Walked with the console open | ✓ (§4) |

## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh risky pb_hiring pb_hiring` at `2a5b00033`
(Saturday 12 December 2026, 7:52 pm Sydney — weekend, inside the window).
`/opt/deploy-notes.md` had no open START once LEAVESETUP's clone `up` finished
(08:52 UTC); `PENDING.md` had no other row.

Run `pbrel-20261212-085228-15332`, **RESULT: OK**. Timings: backup 0 s (nightly
2026-12-11, 13 h old, all five), stop 32 s, upgrades payobook 32 s,
payobook_template 26 s, p0clone 26 s, rize 32 s, sudima 29 s (all `errors=0`),
crons 67/45/54/97/95 before = after, warm 26 s; about 3.5 minutes in all.

| Database | pb_hiring | Companies with the three starters (read-only SQL) |
|---|---|---|
| payobook | 19.0.2.33.0 | 3 of 4 active companies (1, 2, 6). Company 5 (the demo world) already had three named templates of its own — "DEMO Field roles", "DEMO Tech roles", "DEMO Commercial roles" — so it got none, by design (test 1). Company 7 is archived and has no Standard. |
| payobook_template | 19.0.2.33.0 | 1 of 1 |
| p0clone | 19.0.2.33.0 | 1 of 1 |
| rize | 19.0.2.33.0 | 2: company 1, and the archived company 377 (it has a Standard preset, which is what the migration looks for) |
| sudima | 19.0.2.33.0 | 1 of 1 |

Every starter: Technical roles = 4 optional stages (`tech`), Functional roles = 5
(`non_tech`), Field and operations roles = 2 (`operations`); the laid flag is set
for each of those companies. Laid by the module's own upgrade code only —
nothing created or changed by hand on rize or sudima.

Live check (payobook.com, `demo.recruiter`, signed in through
`/web/session/authenticate`): Hiring › Open a role → "DEMO Studio check P2",
first department, kind Tech → saved as draft 1027 → step 4: tiles DEMO Field
roles / DEMO Tech roles / DEMO Commercial roles / Standard (Usual choice — the demo
company's templates carry no kind), the role's 10 stages in the company's own
order, journey card "No history yet…" → removed a stage (toast + Undo, "changed
for this role") → Undo → Check and open shows "Stages: Standard · 10 stages" →
Cancel this set-up: back on Hiring after 3.6 s; role 1027 closed. Console clean.

## 7. New gotchas

OR9–OR14 added to `OPENROLE_LEDGER.md`.

## 8. Open questions for the designer / owner

1. **The demo company on payobook.com keeps its own three DEMO templates and got no starters** (rule: a company that already has named templates is left alone). Those DEMO templates have no kind of role, so in the demo company a role's kind never picks a template and Standard is always the usual one. Give them kinds in Hiring set-up (a talent lead can now do it), or leave them?
2. **Starter templates are now on rize and sudima** (Technical, Functional, Field and operations), laid by the upgrade as the handover asked. A rize role whose country has its own stage set still uses that set first. Tell Rize, or remove the starters there?
3. **Kind-of-role names** stay "Tech", "Non-tech", "Go-to-market" in every language (addendum 9) — still for P6.
4. **Typical days on step 4 come from the whole company's history** until the role has its own (deviation 1). If the owner prefers "this kind of role's" history only, that is a small change.
5. **Cancelling a set-up takes about 3.6 s on payobook.com** before Hiring shows; nothing is lost, but nothing moves on screen meanwhile. Worth a small "keep the buttons dimmed until Hiring is drawn" fix in a later phase?
