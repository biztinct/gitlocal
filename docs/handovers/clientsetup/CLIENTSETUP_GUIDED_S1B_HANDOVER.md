# CLIENTSETUP GUIDED — stage 1b (owner decisions of 23 December 2026)

Read first: `CLIENTSETUP_GUIDED_S1_HANDOVER.md` (the stage 1 brief; every rule in it still binds)
and the ledger `CLIENTSETUP_LEDGER.md`. Work in this worktree on top of commit `b1147b443`.
Do not commit, push or deploy. Report in at most 300 words.

Standing rules, repeated: the word "Odoo" never appears in a user-visible string; very easy
English; no customer names; Lucide icons, no emoji; every new string gets a `vi_VN.po` and
`id_ID.po` entry; the server decides every permission.

## B1. The administrator may switch on "Use approval paths" from the draft (owner: yes, with a tick)

Today `LeaveApprovalPack.blocked()` holds a draft back with "This needs approval paths. Turn on
Use approval paths in Who approves." when the company is not on approval paths
(`company.pb_lp_adopted` false) and the answer needs them (`_needs_paths(payload)`).

Change: in exactly that case the draft is no longer held back. Instead:

1. The review row carries one extra acknowledgement (same tick-box mechanism as the engine
   warnings; it must also keep the row out of a batch save, as acknowledgements do today).
   Its text comes from Leave set-up's own preview, `pb.leave.setup.adoption_preview()` for that
   company: a heading line "This also turns on Use approval paths for this company." followed by
   the preview's `changes` lines and `warnings` lines in their own wording (do not rewrite them;
   they are already translated). The "Today" / "After" lines of the preview may be shown under it
   if the row layout has room; the `changes` and `warnings` are mandatory.
2. On Confirm and save with the tick: inside the same savepoint as the rest of the save, call the
   owning module's own service `pb.leave.setup.adopt_paths()` (it checks `_ls_require_adopt`),
   with the company pinned the way the pack already pins it, then run the existing approval-paths
   branch of `_save`. Read back and compare as now. Any failure rolls the switch-on back too.
   Without the tick the server refuses (never trust the browser).
3. Permission: `save_access` in this case requires what `adopt_paths` requires plus what the
   paths branch requires. If the administrator lacks it, the row is held back with the screen's
   own words: "Only a Time off administrator can switch this on."
4. Before/After: "In settings now" keeps showing the company route as today. Add one line to the
   After lines: "Approval paths" → "Turned on".
5. Snapshot and undo. The snapshot must record that the company was not on approval paths and the
   main path of every kind in scope (and the long-leave values) as they are right after the
   switch-on seeds them and before our change. Undo, allowed only while current still equals what
   was saved (existing rule): put each kind's main path back, restore long-leave values, then call
   `pb.leave.setup.unadopt()`; read back that `pb_lp_adopted` is false and that the company route
   reads the same as the stored before. If any other approval-path change was made in the company
   since the save (any `pb.leave.path.use` or `pb.leave.path` of the company written after the
   save — use a cheap, honest test and say which), refuse the undo with a plain reason and point
   to Leave set-up.
6. Try an example must work on the draft before the switch-on (it already runs on unsaved steps);
   it must not write.
7. Not in scope: a company not on approval paths whose answer does NOT need them keeps today's
   behaviour (company route, or the existing held-back reasons). The cross-company and
   group-exception holds still apply after the switch-on check; evaluate them as they would be
   once switched on, before offering the tick, so the tick is never offered for a save that would
   then be refused.
8. Tests (pb_client_setup/tests/test_packs.py and the review tests): tick missing → refused,
   nothing changed; tick given → adopted, path set for the kinds in scope only, read back; failure
   in the path save → not adopted; undo → not adopted, kinds' main paths as before, route
   unchanged; undo refused after another path change; lacking permission → held back with the
   words above; batch save skips the row; a multi-company case where another company's leave is
   untouched.

## B2. Payday is asked only after pay set-up has started (owner: keep the save rule, change when it is asked)

The save rule stays: payday saves only when the company has exactly one draft pay scheme.

Change what the CLIENT sees: while the company has no draft pay scheme, the payday question is
not asked. Show it in the question list as a quiet "Later" item with one line: "We will ask this
after your pay set-up has started." It cannot be opened or answered, is not counted in "questions
left" or progress, and does not stop the client finishing the rest. As soon as exactly one draft
pay scheme exists it becomes a normal question. An answer already given stays stored and is
handled as today (the administrator sees the existing held-back reason).

Build it as a general pack hook (for example `ready(company)` returning False or a plain reason)
so later packs can use it; only the payday pack uses it now. The administrator's review shows the
same item with "Not asked yet: there is no draft pay scheme." and a link to the pay scheme screen
(use the destination's real title, as the held-back reasons do). More than one draft scheme keeps
today's behaviour.

Tests: no scheme → listed as Later, not counted, posting an answer to it is refused by the
server; one draft scheme → asked normally; an old stored answer is kept.

## Housekeeping

- Bump `pb_client_setup` to `19.0.11.1.0`; bump the `answers_page.js?v=` label in
  `views/answers.xml`. Bump `pb_leave_setup` only if you change it (prefer not to).
- Append ledger rows (CS54 onwards) for both decisions and anything you had to decide.
- Run: pb_client_setup tests only (the command is in the stage 1 brief / run log), and say the
  counts. Do not run the full pb_leave_setup suite (the orchestrator runs it).
- Report: what changed per file, test counts, anything you could not do, every assumption.
