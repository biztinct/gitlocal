# Prompt to paste into the coding session

```
You are rebuilding one screen flow in Payobook (an HR + payroll product built as custom Odoo 19 modules): the
"New update" flow of People > Updates, where HR changes many people at once from a spreadsheet. The design is
finished. Your job is to build it exactly as designed, test it, release it, and report back. Ask me only if
something in the design pack is contradictory or impossible; otherwise decide, note the decision in your report,
and keep going.

REPOSITORY
- Main checkout: /Users/adity/Documents/GitHub/gitlocal (branch 19.1). DO NOT build there: it is about 210
  commits behind origin/19.1 and has unrelated uncommitted files.
- Create a fresh worktree from origin/19.1 on a new branch `updflow` and do all work there:
    cd /Users/adity/Documents/GitHub/gitlocal && git fetch origin 19.1
    git worktree add ../gitlocal-worktrees/updflow -b updflow origin/19.1
- Copy the design pack into the worktree and commit it first ("UPDFLOW docs: design pack"):
    /Users/adity/Documents/GitHub/gitlocal/docs/handovers/updatesflow/   (all files)
    /Users/adity/Documents/GitHub/gitlocal/docs/design/updates-flow-poc.html

READ THESE FIRST, IN THIS ORDER (they are the whole brief)
1. docs/handovers/updatesflow/UPDFLOW_LEDGER.md          rules, rulings and gotchas that bind everything
2. docs/handovers/updatesflow/UPDFLOW_DESIGN.md          every step, word, state, motion and measure (binding)
3. docs/design/updates-flow-poc.html                     clickable prototype: open it in a browser, walk all five
                                                         jobs, both "Arrive from" buttons and the "my own headings"
                                                         upload. It defines look, tone, order and brevity. DESIGN
                                                         section 16 lists where the prototype is simplified.
4. docs/handovers/updatesflow/UPDFLOW_FACTS.md           verified code facts with file:line. Do not re-derive
5. docs/handovers/updatesflow/UPDFLOW_BUILD_HANDOVER.md  scope, non-goals, architecture, phases P1-P4, 24 numbered
                                                         tests, 18 browser walks, release, report
Then skim docs/handovers/updates/UPDATES_LEDGER.md (gotchas G1-G98 of the module you are changing) and CLAUDE.md.

WHAT YOU ARE BUILDING (one paragraph)
Today the flow has four steps across the top, and the first one asks five things on one crowded page with a
paragraph on every card; someone who presses "Many at once" in Add employee lands there and has to find a fold in
the middle of the page. Rebuild it as FIVE steps down a left rail, cloned from the Add employee screen: 1 What to
update (five job tiles; "Add new employees" becomes its own job), 2 Your sheet (the job's options in one row, a
live preview of the sheet's real column headings, Download and Upload), 3 Match columns (what needs the person on
top, the rest folded), 4 Review changes (the same grid, a lighter surround), 5 Apply (one "What will happen" list),
then Done. "Many at once" lands on step 2 with "Add new employees" already chosen. What the server does with a
sheet does not change at all.

HARD RULES (full list in the ledger and handover)
- Almost entirely front end, in pb_updates, plus the small landing patch in pb_new_hire. The ONLY new server code
  is one read-only method, sheet_headings, built from the same code paths as the downloads (handover 3.4).
- Do not change how a file is read, matched, checked, approved, applied, scheduled or undone. Do not touch the
  review grid (rows, cells, fix row, person finder). Do not add a server kind or a draft step key.
- Keep the outside contract: the action tag, the PbUpdatesDesk class, loadHome, newUpdate, openJoinerSheet,
  canHire, state.joinerSheet, go, setKind, the .pbu-root class, and every export of updates_desk.js and
  updates_review.js. Another module patches this component.
- THE WORD RULE is the reason for this build: one decision per step; a tile or card is a short title plus ONE
  line; no paragraph on a working step; important facts stay in their shortest true form; the rest moves into a
  tooltip, the popover or a fold (DESIGN sections 3 and 12). If you add a sentence longer than its budget, you
  have a bug.
- The word "Odoo" must never appear in anything a user can see, nor on any line (comments included) of the
  pb_updates template and script files: tests read those files.
- Match the existing design system exactly: indigo #5A4BB0, the tokens the screen and the Add employee studio
  already use, Lucide icons through the screen's own icon helper (an unknown icon name silently draws a tick),
  no emoji, no gradients, one solid primary button per step. New classes are prefixed pbu-fl-. Quality bar from
  the owner: "extreme WOW, intuitive, out-of-this-world experience, best in class". Compare each step side by
  side with the prototype before calling it done.
- The screen runs in two places: as its own page, and inside the People hub beside an 80 px rail. Lay it out on
  the container's width, not the window's.
- English, Vietnamese (vi_VN) and Indonesian (id_ID) for every string of the new flow.
- No new server packages or module dependencies. Never touch the abm database. No credentials, client names or
  real personal data in the repo; demo records are prefixed DEMO.

HOW TO WORK
- Phases P1 -> P4 in order (handover section 5). The screen must be whole at the end of every phase. At the end
  of each: run that phase's numbered tests plus the full suites of pb_updates, pb_records and pb_new_hire
  (baseline failures only), do that phase's browser walks with the console open, commit ("UPDFLOW P1: ...") with
  explicit file staging, push.
- Record a test baseline for those three modules BEFORE changing anything.
- There are no JavaScript tests for this screen. The proof is the static tests in the handover plus real browser
  walks: every state in DESIGN section 14, both shells, the listed widths, three languages, keyboard only,
  reduced motion. Save screenshots under docs/handovers/updatesflow/shots/.
- Where the facts file says NOT VERIFIED, find the answer and write it in the report.
- Append every new gotcha to UPDFLOW_LEDGER.md section 4.

RELEASE (you also release)
Follow handover section 9 exactly: read /opt/deploy-notes.md on the server first, use tools/release.sh (tier
normal; pb_updates and pb_new_hire) for all five databases (payobook, payobook_template, p0clone, rize, sudima),
verify, write the NOTE line, then do the live proof on payobook only with a DEMO-prefixed person. On rize and
sudima only look at steps 1 and 2. Create nothing on rize or sudima. If the release script does not return OK,
stop and report; do not improvise. If you need a live sign-in, ask me to sign in for you; never store a password.

WHEN YOU FINISH
Write docs/handovers/updatesflow/UPDFLOW_REPORT.md in the format of handover section 10 (what was built, test
counts before/after, every deviation from the design and why, resolved unknowns, walk results with screenshot
paths, the honest self-score against the word rule and the quality bar, release result, new ledger entries, open
questions for the owner in plain non-technical English). Then give me a short plain-English summary: what now
works, what I should click to see it, and anything you need me to decide.
```
