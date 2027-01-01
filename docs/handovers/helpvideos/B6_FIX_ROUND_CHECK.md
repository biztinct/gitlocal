# HELPVIDEOS batch 6 (Set-up) — fix round after the independent end-of-batch check

Branch `hv-batch6`. Worker edits files only: never commit, push, deploy or run the app. Standing rules: the
word "Odoo" never appears in anything a user can see or hear; easy English; vi and id translations for every
new or changed user-facing string; reuse Payobook components; bump each touched module's version; a test per fix.

## Fix (a user would trip on these)

1. **Regression: "Make a shift pattern" is no longer found.** The new `_SETUP_TASKS` filter in `_rank`
   (`pb_help_videos/videos.py`) drops every other video when a set-up phrase matches, and the shift entry in
   `_EXCLUDE` has no pattern exception. "set up a shift pattern", "add a new shift pattern", "create a new
   shift pattern", "thiết lập mẫu ca", "tạo mẫu ca" must return `office.make-a-shift-pattern` again (for
   people offered it), for a set-up administrator and for a planner without set-up rights. Review the whole
   filter for the same effect on other existing guides; add corpus lines to `offers.tsv` so this cannot recur.
2. **Letter video withheld from a hiring administrator.** `office.change-a-letters-wording` lists only
   `pb_lifecycle.group_lifecycle_admin` and `base.group_system`; the screen's own gate is write access to
   `pb.letter.template`, which `pb_hiring.group_hiring_admin` also has (they open Documents, edit Offer
   letter and Save). Offer the video (list, "Show me how", media) to everyone who passes the screen's real
   gate and to nobody else; `pb_hiring` may be absent.
3. **"Show me how" off-screen at 390 px on Your company.** `.pbco-top` does not wrap (brand, Save changes and
   the button need 369 px in a 330 px bar; the button sits at x 385–429). Make it fit without sideways scroll
   (as on the other nine screens: 44 × 44 round button).
4. **No way to start a second hand-over (product fault).** `biz_access/static/src/xml/access_studio.xml`
   (about line 26) removed the header "Hand my access over" button; the only one left is inside the
   "Nobody is covering for anybody" empty state, so once a hand-over is listed the button the video names is
   gone. Put a "Hand my access over" button on the Delegation view when hand-overs are listed (same action,
   same permission check as the empty-state button; do not change any access policy or who may hand over).
   This is the one permitted edit to `biz_access` screens; keep it minimal, with a test and vi/id strings.
   Adjust the video's case only if the button label or place differs from what it says.
5. **Old email stays in the list after a sign-in change.** After Save the header shows the new address but the
   list row keeps the old one until the search box changes. Refresh the list row after a successful save
   (screen only). Then simplify the case if it worked around this.

## Captions and takes (then the orchestrator re-records these videos)
6. `office.give-someone-access`, Vietnamese screen: 117 s against 77 s in English, 85 s of silence in gaps of
   4 s or more, first caption at 9.3 s. Find why the vi take waits so long (waits tied to English text? extra
   settle time?) and bring it in line with the English take.
7. `office.update-company-details-and-logo`: "Check the city as well" points at an empty City box — seed a
   city or point the caption at a filled field.
8. `office.set-up-a-pay-scheme`: captions say "pay schemes" / "pay items" while the screen says "Payroll
   configurations", "Operational schemas", "COMPONENTS"; "Check the currency and pay cycle" points at chips
   reading VN, VND, Regular; the practice scheme and its copy show a red "1 error · Needs review". Name what
   the screen shows (a viewer must be able to find the words), and seed a practice scheme that has no error.
9. Matcher: "update company car details" must not return the company video.

## Translations (only if straightforward; list what you skip)
10. English left on Vietnamese screens seen in these videos — add vi (and id) entries following the repo's PO
    loading rules: Access: "Access Studio", "Access category", "Shared access catalogue", "Category owners",
    "Give a role to %s", "Give selected roles", "Take back expired access now", "Staff". Your company:
    "Save changes", "not filled in", "Your logo"; fix "Lợi nhuận được kiểm tra". Approvals: "Pay run
    approval", "Editing draft v%s", "Compare published v%s with draft v%s", "Payroll check", "Who sent it?".
    Insurance: "Cancel", "Done"; window title "Hợp đồng bảo hiểm" vs button "Chính sách" (use one word).
    Pay schemes: "Open", "2 gợi ýs" (broken plural), "bản sao" capitalised as a button label.
    Update the vi captions of the affected cases to the new labels.

## List only (do not fix): put in B6_NEEDS.md
- Bank file layouts name real banks (shipped content; owner's call).
- A system-only administrator opening Workforce setup sees a raw "not allowed to access Shift Template" error.
- Signing in from an English-language browser switches the account's language.

Append a "check fixes" section to B6_SETUP_VIDEOS_REPORT.md: per item what changed, files, versions, tests,
and exactly which videos must be re-recorded. Finish with a short summary.

## Round 2 (server tests, 1 Jan 2027 evening)
Module tests on the practice copy, with the change vs `origin/19.1`: identical except two NEW failures, both
`pb_settings/tests/test_tidy3_vietnamese.py::TestTidy3Vietnamese.test_t1_every_entry_readable`:
- module `pb_approval_config`: "Vietnamese entries no screen can read":
  'Compare published v%s with draft v%s', 'Editing draft v%s', 'Pay run approval', 'Who sent it?'
- module `pb_settings`: 'Save changes', 'Saving…', 'Your logo', 'not filled in'
So these new vi entries never reach a screen (the labels stay English). Read that test and the repo's PO
loading rules (how other JS/XML strings in the same modules are made translatable and referenced), then make
each of these strings genuinely translatable at its source (or remove an entry whose source text is built in a
way that cannot be translated, and say so). Check every other entry added in item 10 (biz_access, pb_statutory,
pb_formula_studio, Indonesian files too) against the same rule. Do not edit the test. All ten videos
re-recorded and pass after the fix round; say which vi takes must be recorded again once labels change.

## Round 3 (second independent check, 1 Jan 2027 night) — small, then done
1. Search plurals: `offer("set up shifts")`, `offer("set up working weeks")`, `offer("set up shifts and working
   weeks")` return nothing; only the singular works. Fix the second pattern of
   `office.set-up-shifts-and-working-weeks` in `_SETUP_TASKS` (`pb_help_videos/videos.py`) for plurals (en; check
   the vi/id patterns for the same gap) without stealing "shift pattern(s)" from `office.make-a-shift-pattern`.
   Add corpus lines.
2. Approvals editor: the "Name" box of a step/flow does nothing (older fault, also on main): `renameWorkflow`
   reads `textContent`, which is empty for an input. Read the input's value, save on blur/Enter only when it
   changed, never save the translated display text back over the stored name when nothing was typed. Test.
3. Delegation list (biz_access screen): the date range reads "1 thg 1, 2027 to 7 thg 1, 2027" — make "to"
   translatable (vi, id). The new "Hand my access over" bar touches the first hand-over card: add the normal
   list gap.
4. `tools/tests/test_access_studio_ui.cjs` needs `jsdom`, which is not in the documented NODE_PATH; make the
   test run with what is available (or guard it to skip with a clear message) and say which.
List only (B6_NEEDS.md): remaining English on Vietnamese Approvals / Access / Pay scheme hover tips / older odd
Vietnamese on Your company (owner priority: Vietnamese on back-office screens is "basic").
No video needs re-recording unless you change a label a caption names — say so.
