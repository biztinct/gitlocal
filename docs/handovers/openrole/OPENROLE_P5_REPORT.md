# OPENROLE P5 — report (step 8 "Where it goes", "Open and publish", "After the offer")

Built by Opus, 2026-12-12 (Saturday night, Sydney release window open). Spec:
`OPENROLE_P5_HANDOVER.md` (its §8 addendum wins); rules `OPENROLE_LEDGER.md`
(R1–R16, OR1–OR24). Worktree `gitlocal-worktrees/openrole`, branch `openrole`,
on `origin/19.1` (`0017c616e`, the P5 handover; nothing else landed in between).

`pb_hiring` 19.0.2.35.0 → **19.0.2.36.0**. No other module changed. **One
stored relation + one stored boolean** — tier `risky`.

## 1. What was built

| File | What |
|---|---|
| `models/role_studio.py` | **Data:** on the role `pb_plan_channel_ids` (M2m `pb.hiring.channel`, relation `pb_hiring_role_plan_channel_rel`, "Places planned", `copy=False`) and `pb_plan_set` (Boolean, "Places chosen", `copy=False`, default False); an `_open_referrals` override that returns early only for a role id held in `env.cr.cache['pb_openrole_quiet_referrals']` (ledger OR26). Constants `STEPS` (the nine step keys), `QUIET_REFERRALS`, `PLACE_RANK`, `AFTER_NAMES`. **Step 8:** `_quiet_why` (confidential / quiet replacement — the referral refusal's own test), `_place_channels` (the company's channels that `_applies_to` the role; the panel's own `_ensure_for` when the company has none), `_place_ready` (careers + referral always; agency when `_agencies()` has one; board/social when `contact_email and platform_id` = `can_send`, or the board connection's `_workspace_connection(provider, company)['ready']` for LinkedIn / JobStreet — no job needed), `_place_state` (probe, company, channels, ready, planned; the usual plan = the careers page + referrals when `pb_hiring.referral_auto` is on), `_ranked`, `_place_does`, `_places_block` (§4.1: rows with `channel_id, key, name, kind, kind_line, icon, ready, why_not, on, locked, locked_why, does`, ready first in the order careers, referrals, boards/networks, agencies, then not ready; `ready_n, planned_n, planned, has_careers, confidential, quiet_line, usual, agencies=False, can_edit, can_setup, company`), `_places_gate` (`_role(…, 'write')` = access + company + `_require_recruit`, role in `setup`), public `places_save` (keeps applying + ready + unlocked ids only; a quiet role stores nothing; `agency_ids` accepted, never stored) and `places_reset`; `_places_row` (Check, never `bad`), `_place_lines` (the true "When you open it" lines), `_settle_places` (after the role opened: referrals on through the body of `p7_referrals` with its refusal, or off through its off-branch; the panel's `_p7_rows` makes every row now), `_places_done` (the done card). **After the offer:** `_prejoin_names` (the company's list, or the starting four when the company has never had one — as `_lay_out_prejoin`), `_sign_ready`, `_after_links`, public `after_offer(role_id=False, vals=None)` (letter = `offer._pick_template(role)`, signer = `_pb_country_signer()`, checks / documents = `lines_for(company)` + the `pb_hiring.docreq_trigger` label, pre-joining list, `sign.ready`; `links` only for `_can_write()`). `blank()` / `load()` carry `places` and `steps`; `_checks` adds the `places` row; `_next_lines` adds the place lines ("You can add candidates from the role." when something is planned); `_advert_lines` keeps only the advert line (referrals are the plan's now); **`open()`** reads the plan first, then sign-off → advert final → (careers planned: `pb.hiring.posting.publish_for`, else `_open_for_candidates`) → `_settle_places`, all in one savepoint; a `publish_for` failure rolls everything back and answers on step `places` |
| `static/src/js/role_studio_words.js` | step `places` (group "From the kind of role", after `form`), the P5 words and sentence getters |
| `static/src/js/role_studio_steps.js` | `StepPlaces` (ready rows with the shell's own switch, lock line for quiet roles, the folded "Not ready yet (N)" card, "Set up places" for the talent lead, usual / changed + Reset), `AfterOffer` (five read-only rows with an icon each, "Change" where given), `placesSummary`; StepCheck's `openLabel`; side card 1 fact "Where it goes"; side card 2 on step 8 = WHO WILL SEE IT |
| `static/src/js/role_studio.js` | `placeToggle` (shows at once; the whole plan saved through the P4 queue behind any pending save; only the last reply redraws), `places_reset`, `openSetup` (Hiring set-up on one card, or an existing window action, after the pending save, same tab), `loadAfter` (on entering Check; a failure = one quiet line, never blocks Open), `openPublishing` (the done card's door), rail status for `places` (seen pattern), an Open refusal keeps its `step` |
| `static/src/xml/role_studio.xml`, `static/src/scss/role_studio.scss` | step 8, the After the offer card, the done card's "Where it went", the WHO WILL SEE IT card, the Check heading "When you press Open and publish"; `pbor-` classes only (no `pbgs-` selector) |
| `static/src/js/hiring_hub.js`, `static/src/js/hiring_board.js` | `pb_publish` in the action context opens the role on its publishing panel ("Open the role's publishing") |
| `static/src/js/hiring_setup.js` | `setupFocus` "channels" / "prejoin" scrolls Hiring set-up to that card (Countries keeps its own) |
| `i18n/vi_VN.po`, `i18n/id_ID.po` | vi: 75 entries appended; id: 87 appended (the same plus the Indonesian place names, place kinds, "Open to referrals", "the new joiner" and the three document-request times, which Indonesian never had). Model lines for the two field labels and helps. Appended as text, never `polib.save()`; no existing block needed a new flag |
| `tests/test_role_studio_p5.py` (new), `tests/test_role_studio_static.py`, `tests/__init__.py`, `tests/test_role_studio_p4.py` | tag `openrole_p5`: cases 1–18 + 10b and static P5-S1…S4; P4 test 8 adjusted (§2 item 1) |

### Which e-sign check `sign.ready` uses

The offer's e-sign press is DocuSign's: `docusign.action_prepare_esign`
replaces the Documenso path without calling `super()` (FACTS §8). So
`sign.ready` = the company's `pb.hiring.connection` for provider `docusign`
exists **and** its own `_ready()` passes (`enabled and check_ok`) — the same
two checks that press makes (`docusign.py:116-119`). Documenso is not read.

### The agency chooser — not built

Adding an agency to a role (`agency_vendor_ids`, the seam `p7_agency_add`
uses) is not silent: `requisition_a3.write` → `_tell_them_about_the_agency`
posts a note, emails the hiring manager (when the closure-mail switch is on)
and sends the agency its own email. So, as the handover says, the studio
stores **no** agency: the Agencies row is a place like a board ("Choose
agencies from the role's page after opening"), Open makes its panel row and
nothing else, and the block carries `agencies: False`. Test 12 proves no
agency is stored and no extra mail is made.

## 2. Deviations from the handover (and why)

1. **One earlier test changed (§6 test 16 / addendum item 2):** P4 test 8 asserted that a role opened with **no advert** has none in use afterwards, and that an **empty** draft stays a draft with nothing in use. A default Open now publishes (the usual places), and publishing writes an advert (`_ensure_advert`) — so those two roles now save an empty plan (careers page off) before Open; the assertions themselves are unchanged. No other P1–P4 test changed; no test asserted `published` False.
2. **The usual plan has referrals only where they open by themselves** (`pb_hiring.referral_auto`, on by default). With that switch off, putting referrals in every default Open would switch on something the company chose to open by hand. Turned on by the person on step 8, referrals open as the plan says, whatever that switch. **Owner ruling (2026-12-13, via the coordinator): keep as built.**
3. **"Ready" for a board** is exactly `can_send` or the LinkedIn / JobStreet board connection being ready. A feed-only board (Careerjet, Jooble) with its feed switched on is **not** counted ready — the handover named only those two meanings.
4. **The agency chooser is not built** (§1 above) — the handover's own fallback.
5. **`_pick_template` is used as it is** — it already takes the role, so there was nothing to factor out; `after_offer` and the offer call the same method (test 14).
6. **"Change" links appear only where the person may change it** (ledger OR29). A talent lead may read but not write the background-check and document lists and the letter templates, so for a talent lead only "Who signs" (Hiring set-up › Countries) and "Before the first day" (Hiring set-up's list) carry "Change"; the Head of hiring sees all five. Links to a screen that only lets you read would read as broken. **Owner ruling (2026-12-13): keep as built.**
7. **Two lock lines, not one:** "A confidential role is never advertised" / "A quiet replacement is never advertised" — the handover gave only the second; a confidential new role is not a replacement.
8. **Every place's panel row is made at Open**, not only the planned boards' (ledger OR25). The panel would make them on its first read anyway; made in the opening's own transaction, the role page's two first panel reads (the quiet one and "Open the role's publishing") no longer race into "A role is on each channel once" — the walk hit that error toast before this change.
9. **Order of the planned places** in the rail line, the Check row, the side card and the done card is the step's own (careers page, referrals, boards and networks, agencies), not the channels' set-up order.
10. **"Background checks (n)"** is drawn as the row title with the count in the value ("6 checks, 5 required"), and each row lists up to five names ("… and 1 more").
11. **Pre-joining names** fill `{manager}` with the role's reporting manager and `{name}` with "the new joiner" — the offer fills them with the candidate's real name later.
12. **The Check heading** follows the button: "When you press Open and publish" / "When you press Open the role" (one new string).
13. Commit trailer `Co-Authored-By: Claude Opus 5.5` (the build agent's own attribution), as in P1–P4.

## 3. Tests

### 3.1 Numbered cases (`tests/test_role_studio_p5.py`, `P3Case`, tag `openrole_p5`)

| # | Case | Result |
|---|---|---|
| 1 | rows = only the role's company's channels that apply; JobStreet (ID) listed for an Indonesia role, VietnamWorks never; a Vietnam role the other way round; ready first, careers then referrals; a not-ready row says "Not set up for … yet"; no engineer word in any row | pass |
| 2 | fresh studio role: careers + referrals on, `pb_plan_set` False, nothing stored; `blank()` the same | pass |
| 3 | `places_save` keeps careers + JobStreet; drops a not-ready one (LinkedIn), one that does not apply (VietnamWorks), another company's and a missing id; sets `pb_plan_set` | pass |
| 4 | confidential AND quiet replacement: every row locked and off, `places_save` with careers stores nothing, Open does not publish, no referrals | pass |
| 5 | plain employee → AccessError on all three verbs; recruiter of another company → AccessError; open role → `moved` on `places` | pass |
| 6 | `places_reset` → usual plan, `pb_plan_set` False, relation empty | pass |
| 7 | careers planned → open, `published`, job on the careers page, an advert in use, one advert pack per board record (state `ready`, as `publish_for` makes); a second `open()` changes nothing (packs, notes, mails) | pass |
| 8 | careers off → open, not published, job not on the careers page, no packs, no done-card places | pass |
| 9 | never visited step 8 → usual plan → published | pass |
| 10 | referrals planned + written advert, with referrals NOT opening by themselves → open after Open (the `p7_referrals` body); no advert written → Open succeeds, referrals closed, done line "Referrals open once the advert is written" | pass |
| 10b | referrals off + written advert + careers on, referral switches both ON → after Open referrals closed, `referral_announced_on` empty, no "Know someone for…" mail; a control role with referrals planned IS announced; the guard is gone after Open | pass |
| 11 | a board planned → its panel row `not_posted`, no pack, no board listing reference, no mail to the board's address, the opening makes exactly as many mails as the same Open with no place | pass |
| 12 | an agency planned (and `agency_ids` sent) → no agency on the role, its panel row `not_posted`, no extra mail, nothing to the agency's address, no "is working on this role" note | pass |
| 13 | `publish_for` patched to raise → refusal on `places`, role still `setup`, request still `none` (the sign-off rolled back too), not published, guard gone; a later Open works | pass |
| 14 | `after_offer` letter = `_pick_template` (no company letter of its own; then the country-named one beats the plain one); signer = `_pb_country_signer()`; counts = `lines_for(company)`; the starting four pre-joining items; writes nothing (offers, checks, document requests, pre-joining rows, the role's write date); before the first save from company + country | pass |
| 15 | `links` absent for a recruiter; for the talent lead signer → Countries with the country, pre-joining → set-up; window-action links only with write access | pass |
| 16 | one `ok` Where-it-goes row (also "kept quiet" for a confidential role); the four sign-off ways still open (ask → asked, figures → sent in, agreed as talent lead → agreed, none → agreed) | pass |
| 17 | `_act_new_role` role: setup, no plan; board `publish` opens and advertises it as before; `republish` never doubles the packs; `copy()` carries no plan | pass |
| 18 | `STEPS`, `blank()['steps']`, `load()['steps']` = the nine keys in DR1's order | pass |

**19 of 19 passed.**

### 3.2 Static (`tests/test_role_studio_static.py`, `TestRoleStudioStaticP5`)

P5-S1 every P5 string (the P5 words, the step-8 and card templates, the server's step-8 / after-the-offer section) in both catalogues with a non-empty msgstr and the right flag; the two field labels with their `#: model:` line; the place names in both · P5-S2 no engineer word (connection, API, feed, token, environment, connector, catalogue) and no vendor word in those strings or their translations · P5-S3 `roleSteps()` keys = `STEPS`, StepPlaces / WHO WILL SEE IT / AfterOffer / `openLabel` wired, the fold is a `<details>`, no inline handler statements, no reserved `t-as`, the `pb_publish` door in the hub and the board · P5-S4 no `pbgs-` selector, every place and card icon exists, version ≥ 19.0.2.36.0 — **4 of 4 passed**. P1's S1–S8 read the studio files whole, so every P5 string there is checked again (8 of 8).

### 3.3 Runs

| Run | Result |
|---|---|
| `openrole_p5` alone, fresh copy of `or5_base` | **19 of 19** (before the static tests were added) |
| `openrole_p1…p5,recruit_p1,recruit_p3,recruit_p7,recruit_boards,recruit_connect,recruit_catalogue,rfit_f2`, one run, before the P4-test-8 change | 280 of 281 — the one failure was P4 test 8 (§2 item 1), as predicted; changed, then |
| per tag inside the whole-module run of the final code (§3.4) | `openrole_p1` 29 of 29 · `openrole_p2` 23 of 23 · `openrole_p3` 22 of 22 · `openrole_p4` 22 of 22 · `openrole_p5` **23 of 23** (19 + 4 static) · `recruit_p1` 19 of 19 · `recruit_p3` 40 of 40 · `recruit_p7` 13 of 13 · `recruit_boards` 27 of 27 · `recruit_connect` 43 of 43 · `recruit_catalogue` 11 of 11 · `rfit_f2` 18 of 18 |
| whole `/pb_hiring`, new code | 11 failed + 2 errors of 727 — the same 13 as the old code (§3.4) |
| server clone (`claude_clone`, p0clone copy, June core, commit `2edac5f3b`) `openrole_p1…p5,recruit_p1` | **138 of 138**; upgrade 0 ERROR, `pb_hiring_role_plan_channel_rel` and `pb_plan_set` exist, 19.0.2.36.0 |

The committed code is byte-identical to the tree the local runs used (checked file by file).

### 3.4 Baseline (R12) — same DB copy, old code vs new code

Base: local copy `or5_base` (`or4_base` + `-u pb_hiring` on `0017c616e` = the released P4 code + the P5 handover). Old code = `git archive` of `0017c616e`; new = this phase (`2edac5f3b`). Each run on its own fresh copy of the same base, at the same time (re-run in full after the owner's pause).

| Run | Tests | Failed + errors |
|---|---|---|
| old code | 704 | 11 + 2 |
| new code | 727 (+23 new) | 11 + 2 — **identical list** (`diff` empty) |

The 13 pre-existing ones (same set as P2–P4): TestA3SourceGates.t1 (two offer letters), TestClientReview.test_hiring_only_cannot_read_access_directory, TestRecruitInterviewsP5.test_07b, TestRecruitJoining.test_11, TestRecruitPrivacy 02 / 02b / 08, TestRecruitPrivacyFiles.test_02, TestRegistersP9 06 / 08, TestTheCover.test_t7, TestTheOffer t4 ×2.

## 4. Browser walk

Headless Google Chrome through `playwright-core` (OR7); local copy `or5_walk`
(from `or5_base`, `pb_hiring` on this phase's code) with DEMO fixtures in
company 1 (DEMO Farms): DEMO Rita Recruiter, DEMO Tara Talentlead, DEMO Vi /
Id recruiters, JobStreet and VietnamWorks given an email contact (ready), one
DEMO agency, a Vietnam country rule (recruiter Rita, signer Tara), a "DEMO
Vietnam offer letter". Then the server clone as admin (Vietnamese). Screenshots
read, then deleted.

| Check | Result |
|---|---|
| Rail has nine steps; step 8 "Where it goes" in "From the kind of role", "Step 8 of 9", "Where should this role be seen?" / "Pick the places. It goes out when you open the role." | pass |
| Indonesia role: Ready now = Careers page (on), Employee referrals (on), JobStreet (Indonesia), Agencies, each with its true line; "Not ready yet (13)" folded by default, each row "Not set up for DEMO Farms yet"; no VietnamWorks; the recruiter sees no "Set up places" | pass |
| Side card WHO WILL SEE IT "2 places when you open it" + one line per place; side card 1 "Where it goes · Careers page + 1 more"; "The usual places" | pass |
| Keyboard: Tab to the JobStreet switch, Space → on, "3 places", "Changed for this role", Saved; careers off; rail "Suggested — check it" until left, then "Employee referrals + 1 more"; Reset → the usual places | pass |
| Vietnam role (talent lead and recruiter): VietnamWorks listed, no JobStreet; talent lead's "Set up places" → Hiring set-up scrolled to its places card, same tab | pass |
| Quiet replacement: every row locked and off with "A quiet replacement is never advertised", band and side card "Kept quiet — only the hiring team sees it", rail "Not advertised", Check row "Where it goes: kept quiet — only the hiring team sees it" | pass |
| Check: "Open and publish" (one solid primary), heading "When you press Open and publish", row "Where it goes: Careers page, Employee referrals, JobStreet (Indonesia)", the true lines (advert written from the usual template, careers page, referrals, "Still to do from the role's page: JobStreet (Indonesia). Nothing is sent now.") | pass |
| After the offer: five rows (letter, who signs + "Online signing is not set up yet", 6 checks / 5 required, 6 documents · when, 4 things before the first day); recruiter: no Change; talent lead: Change on Who signs and Before the first day (OR29), the Vietnam letter and signer read right; a Change link leaves for its screen | pass |
| **Open and publish (local copy only)**: done card "Where it went" — Careers page ✓, Employee referrals ✓, JobStreet "Still to do" + "Open the role's publishing" → the role page with its publish panel open (after the OR25 fix: no error message); database open / advertised / referrals open; the local careers page `/jobs` lists the job | pass |
| Careers page off (talent lead and recruiter): "Open the role", "Referrals stay closed." / "It is not advertised anywhere yet."; opened: no "Where it went", database open / not advertised / referrals closed | pass |
| The usual-set-up shortcut from step 3 → Check with "Open and publish" (step 8 never visited) | pass |
| Widths 1440 / 1180 / 820 / 390 on step 8 and Check: no sideways scroll | pass |
| OS dark (Indonesian, 390): studio light (OR1), no sideways scroll | pass (by design) |
| vi_VN: "Vị trí này sẽ được đăng ở đâu?", "Sẵn sàng ngay", "Trang tuyển dụng", "Mở và đăng tuyển", "Sau lời mời nhận việc"; id_ID: "Di mana peran ini akan terlihat?", "Siap sekarang", "Halaman karier", "Buka dan tayangkan", "Setelah penawaran kerja" | pass |
| Console: no error from these screens (copies' missing-file 500s filtered, OR13) | pass |
| Server clone (admin, Vietnamese): step 8 ready rows + "Chưa sẵn sàng (2)", a switch saves, Reset, After the offer with Change links (admin = Head of hiring, all rows), "Mở và đăng tuyển"; Cancel this set-up (never opened) | pass |

Not changed and seen in the walk: background-check and document NAMES are the
company's own seeded English words on the Vietnamese / Indonesian screen (data,
not screen words — §8).

## 5. Guided Studio standard — section 10 checklist

| # | Item | P5 |
|---|---|---|
| 1 | 5–8 steps, groups, last step "Check and …" | **9** (DR1's recorded exception); Required / From the kind of role / Finish |
| 2 | Rail status lines are live data | ✓ "Careers page + 1 more", "Employee referrals + 1 more", "Not advertised"; "Suggested — check it" until seen |
| 3 | Headings are questions, one lead line | ✓ "Where should this role be seen?" / "Pick the places. It goes out when you open the role." |
| 4 | Choices with consequences are tiles, usual one tagged | places are switches (several at once); "The usual places" / "Changed for this role" + Reset |
| 5 | Side card 1 so far + readiness; side card 2 follows the step, real sums | ✓ fact "Where it goes"; WHO WILL SEE IT = the real count of planned places and what Open does for each |
| 6 | Drafts save themselves; Saved shown; any step reachable | ✓ every switch saves at once, in order, with Saved |
| 7 | Last step lists issues with jumps, one primary | ✓ the Where-it-goes row (never a blocker), the true lines, ONE primary "Open and publish" / "Open the role" |
| 8 | Live record opens in the same screen, locked | not in P5 (P6) |
| 9 | Empty, loading, error, narrow states | ✓ "No place is ready yet.", quiet role, "Could not read this", loading line, 390 px |
| 10 | Tokens, Lucide, no emoji, no gradients, one solid primary | ✓ (dark: OR1) |
| 11 | No code word, no "Odoo", translatable | ✓ (S1, S4, P5-S1, P5-S2) |
| 12 | Walked with the console open | ✓ (§4) |

## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh risky pb_hiring pb_hiring` at `23e51d605`
(code commits `3dd4e0d19`, `2edac5f3b` + the docs commit; nothing else had
landed on `19.1`), Sunday 13 December 2026, 1:21 am Sydney — weekend, inside
the window. Paused 11:35 pm–12:55 am at the owner's request before the release
(the whole-module runs were stopped and re-run in full afterwards).
`/opt/deploy-notes.md`: no open START (my clone was dropped at 12:18 UTC with
its DONE line). `PENDING.md`: no other row.

Run `pbrel-20261212-142128-1568`, **RESULT: OK**. Timings: backup 0 s (nightly
2026-12-11, 18 h old, all five), stop 16 s, upgrades payobook 35 s,
payobook_template 25 s, p0clone 26 s, rize 26 s, sudima 26 s (all `errors=0`),
crons 67/45/54/97/95 before = after, warm 26 s; 167 s down, 184 s in all.

| Database | pb_hiring | `pb_hiring_role_plan_channel_rel` | roles with places chosen |
|---|---|---|---|
| payobook | 19.0.2.36.0 | made | 0 |
| payobook_template | 19.0.2.36.0 | made | 0 |
| p0clone | 19.0.2.36.0 | made | 0 |
| rize | 19.0.2.36.0 | made | 0 |
| sudima | 19.0.2.36.0 | made | 0 |

Nothing created or changed by hand on rize or sudima.

Live check (payobook.com, `demo.recruiter`, signed in through
`/web/session/authenticate`): Hiring › Open a role → "DEMO Studio check P5",
first department → draft 1030 → step 8 "Where should this role be seen?":
Careers page (on), Employee referrals (on), VietnamWorks (Vietnam), Agencies;
"Not ready yet (13)" folded; side card "2 places when you open it"; one switch
→ Saved, then Reset → Check: "Where it goes: Careers page, Employee referrals",
the After the offer card ("Offer letter — Vietnam", "Nobody named yet — the
recruiter chooses on the offer · Online signing is not set up yet", 6 checks / 5
required, 6 documents · When the background check is clear, the pre-joining
list); the button read **"Open and publish" and was NOT pressed** → Cancel this
set-up → back on Hiring. Database: role 1030 `closed`, request `none`, not
advertised, referrals closed, no advert pack, places not chosen. Console clean.

## 7. New gotchas

OR25–OR30 added to `OPENROLE_LEDGER.md`.

## 8. Open questions for the designer / owner

1. **Boards are "ready" only when they can be emailed or their board connection is checked** — on payobook.com and the tenants most boards will sit in "Not ready yet" until someone gives them a contact address in Hiring set-up. Fine, or should "post it by hand" boards (LinkedIn) count as ready?
2. **Agencies are never chosen in the studio** (adding one emails people at once). Keep it on the role's own page, or give agencies a quiet "choose now, tell them at Open" path later?
3. **Background-check and document names stay in English** on Vietnamese and Indonesian screens — they are the company's own seeded list, not screen words. Translate the seeded lists in P7?
4. **The publish panel's first-view race (OR25)** is fixed for roles opened from the studio only. Roles opened by other doors can still show "A role is on each channel once" if the panel is opened twice at once on first view — worth a small fix in the panel itself?
