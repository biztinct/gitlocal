# Prompt to paste into the coding session

```
You are rebuilding one set of screens in Payobook (an HR + payroll product built as custom Odoo 19 modules): the
"Leave policies" screens, where HR sets a country's leave rules (yearly days, what carries over, what is paid when
someone leaves, the other kinds of leave). The design is finished. Your job is to build it exactly as designed,
test it, release it, and report back. Ask me only if something in the design pack is contradictory or impossible;
otherwise decide, note the decision in your report, and keep going.

REPOSITORY
- Main checkout: /Users/adity/Documents/GitHub/gitlocal (branch 19.1). DO NOT build there: it is about 256
  commits behind origin/19.1 and has unrelated uncommitted files.
- Create a fresh worktree from origin/19.1 on a new branch `leavepolicy` and do all work there:
    cd /Users/adity/Documents/GitHub/gitlocal && git fetch origin 19.1
    git worktree add ../gitlocal-worktrees/leavepolicy -b leavepolicy origin/19.1
- Copy the design pack into the worktree and commit it first ("LEAVEPOLICY docs: design pack"):
    /Users/adity/Documents/GitHub/gitlocal/docs/handovers/leavepolicy/      (all files)
    /Users/adity/Documents/GitHub/gitlocal/docs/design/GUIDED_STUDIO_STANDARD.md
    /Users/adity/Documents/GitHub/gitlocal/docs/design/leave-policy-studio-poc.html
- Another session changed these same leave-policy files on 1 Dec 2026 (commits 832271697, acf1750d0, 4eb26dfac).
  Fetch and rebase before every phase commit, and re-check the facts' line numbers if those files moved.

READ THESE FIRST, IN THIS ORDER (they are the whole brief)
1. docs/handovers/leavepolicy/LEAVEPOLICY_LEDGER.md          rules, rulings and gotchas that bind everything
2. docs/design/GUIDED_STUDIO_STANDARD.md                     the owner's new standard for every set-up screen
3. docs/handovers/leavepolicy/LEAVEPOLICY_DESIGN.md          every step, word, state and rule of this screen (binding)
4. docs/design/leave-policy-studio-poc.html                  clickable prototype: open it in a browser, use the four
                                                             "Open as" buttons, walk all eight steps, play with
                                                             every example. DESIGN section 15 lists where the
                                                             prototype is simplified; the design document wins.
5. docs/handovers/leavepolicy/LEAVEPOLICY_FACTS.md           verified code facts with file:line. Do not re-derive
6. docs/handovers/leavepolicy/LEAVEPOLICY_BUILD_HANDOVER.md  scope, non-goals, architecture, phases P1-P5, 23
                                                             numbered tests, 15 browser walks, release, report
Then skim CLAUDE.md and AGENTS.md.

WHAT YOU ARE BUILDING (one paragraph)
Today the "Leave policies" button on Kinds of leave opens a stock card list called "Absence Policy Editions" and a
stock form with five tabs and internal labels. Replace both with (1) a quiet list, one row per country policy, and
(2) a guided studio in three columns, the same layout as the Add employee screen: eight steps down a left rail
with a live one-line status each (Who it covers, Yearly leave, Unused days, When someone leaves, Other kinds of
leave, Overtime limits, How people ask, Check and publish), one decision per step in the middle, and on the right
"The policy so far" plus a dark "Try it" card where HR moves a joining date, a leaving date or a number and watches
the answer change. A live policy opens in the same studio, locked, with "Change from a date". Publishing a new
version ends today's version the day before, in one go. What a policy does does not change at all.

HARD RULES (full list in the ledger and handover)
- Three modules only: NEW pb_guided_studio (the shared three-column shell, class prefix pbgs-, knows nothing about
  leave); pb_leave_setup (the list, the studio, one AbstractModel pb.leave.policy.studio, prefix pblp-); pb_timeoff
  (two pure helpers extracted from the posting code, plus plain-word names for existing actions and menus).
- Do NOT add or change any field, constraint, access rule or state of the pb.leave.policy.* models, nor their
  write/create/unlink/copy/publish methods, nor request approval, payroll, year opening or settlements.
- The only edit to posting code is handover 3.4: extract _joiner_days and _exit_months and make post_annual_credit
  and assess_exit call them with identical results, messages and order of checks. All existing policy tests must
  pass unchanged. If that is not possible, stop and report.
- The example on the right must use those same helpers on the unsaved values and must save nothing. Where the
  policy leaves a sum to HR it says "HR decides"; it never invents a number.
- Do not touch Add employee, Workforce setup or the Updates flow, and do not move them onto the new shell.
- THE WORD RULES: only the vocabulary of DESIGN section 2 on screen (never edition, absence, proration, funding,
  treatment, divisor, posting, allocation, native); a tile or card is a short title plus ONE line; no paragraph on
  a working step. Model error messages are never shown raw: use the plain-word map in handover 3.6.
- The word "Odoo" must never appear in anything a user can see (labels, messages, menu and action names, module
  name and summary, translations).
- Match the existing design system exactly: indigo #5A4BB0, the tokens and measures in the standard and FACTS
  section A (grid 236px / 1fr / 328px), Lucide icons through a cached helper, no emoji, no gradients, no new font,
  one solid primary button per bar. Quality bar from the owner: "extreme WOW, intuitive, out-of-this-world
  experience, best in class". Compare each step side by side with the prototype AND with Add employee step 3
  before calling it done.
- English, Vietnamese (vi_VN) and Indonesian (id_ID) for every new string.
- Never touch the abm database. Create, publish or change NOTHING on rize or sudima (rize has live leave policies).
  No credentials, client names or real personal data in the repo; demo records are prefixed DEMO.

HOW TO WORK
- Phases P1 -> P5 in order (handover section 4). The screen must be whole at the end of every phase. At the end
  of each: run that phase's numbered tests plus the full suites of pb_timeoff, pb_leave_setup, pb_updates and
  pb_new_hire (baseline failures only), do that phase's browser walks with the console open, commit
  ("LEAVEPOLICY P1: ...") with explicit file staging, push.
- Record a test baseline for those four modules BEFORE changing anything.
- There are no JavaScript tests for these screens. The proof is the Python and static tests in the handover plus
  real browser walks: every state in DESIGN section 13, the listed widths, three languages, keyboard only, reduced
  motion. Save screenshots under docs/handovers/leavepolicy/shots/.
- Where the facts file says NOT VERIFIED, find the answer and write it in the report.
- Append every new gotcha to LEAVEPOLICY_LEDGER.md section 4.
- Add one line to AGENTS.md pointing at docs/design/GUIDED_STUDIO_STANDARD.md as the standard for every
  configuration screen.

RELEASE (you also release)
Follow handover section 8 exactly: read /opt/deploy-notes.md on the server first; use tools/release.sh, tier risky,
  WHO="Codex LEAVEPOLICY" tools/release.sh risky pb_guided_studio,pb_timeoff,pb_leave_setup +pb_guided_studio,pb_timeoff,pb_leave_setup
for all five databases (payobook, payobook_template, p0clone, rize, sudima); verify; write the NOTE line; then do
the live proof on payobook only with a policy named DEMO. On rize only open and read the live India policy and
check the three example results in handover 8.6; press nothing that saves. If the release script does not return
OK, stop and report; do not improvise. If you need a live sign-in, ask me to sign in for you; never store a
password.

WHEN YOU FINISH
Write docs/handovers/leavepolicy/LEAVEPOLICY_REPORT.md in the format of handover section 9 (what was built, test
counts before/after, the refactor proof, every deviation and why, resolved unknowns, walk results with screenshot
paths, the honest self-score against the standard's 12-line checklist, what the shared shell still lacks, release
result, new ledger entries, open questions for the owner in plain non-technical English). Then give me a short
plain-English summary: what now works, what I should click to see it, and anything you need me to decide.
```
