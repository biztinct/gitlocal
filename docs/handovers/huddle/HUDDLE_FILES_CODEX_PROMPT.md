# Prompt to paste into the coding session (HUDDLE FILES — Release 1 of Huddle Next)

```
You are adding one feature to HUDDLE (module pb_huddle, already live on payobook only): Huddle reads
files that founders drop into the chat. The design is finished and approved by the owner. Build it
exactly as designed, test it, release it to ONE database, and report back. Ask only if the pack is
contradictory or impossible; otherwise decide, note it in the report, and keep going.

REPOSITORY
- Do not build in /Users/adity/Documents/GitHub/gitlocal (unrelated untracked customer files).
- Work in a fresh worktree from origin/19.1:
    cd /Users/adity/Documents/GitHub/gitlocal && git fetch origin 19.1
    git worktree add ../gitlocal-worktrees/huddle-files -b huddle-files origin/19.1
- Everything ends up on origin/19.1 (rebase, then `git push origin HEAD:19.1`; never force-push).
- Follow AGENTS.md: release hours, docs/deploy/PENDING.md, your own clone service for testing.

READ FIRST, IN THIS ORDER
1. docs/handovers/huddle/HUDDLE_LEDGER.md            rules R1-R14, owner decisions O1-O14, gotchas G1-G54
2. docs/handovers/huddle/HUDDLE_FILES_HANDOVER.md    the whole brief for this build (binding)
3. docs/design/huddle-next-poc.html                  open in a browser, tab "Try it". Steps 1, 2, 3 and 8
                                                     are this build. Steps 4-7 are later; do not build them.
4. docs/handovers/huddle/filetest/run.py + report.json   the live test that set the guards; the reader and
                                                     the prompt in it are proven starting points

HARD LIMITS
- Change pb_huddle only. No other module, no new server package, no second AI account.
- payobook database only:  DBS=payobook tools/release.sh normal pb_huddle
- The word "Odoo" never appears in anything a member can see. Plain everyday words on screen.
- The AI saves nothing by itself: rows become records only when a member taps Keep.
- Off the record, AI off, a locked file or a forgotten file means no outside call. One filter, tested.
- Nothing readable from a file is stored on a phone.

ORDER OF WORK
P7a  server: models, reader, fourth AI door, validation, ops, tests 102-130
P7b  screens: card, "What I found", passage, clash, staged-file row with the lock, Brief > Files; walks W1-W7
P7c  live check with real AI in a DEMO room (ten test files + three real Office files), then release, then
     the report (section 9 of the handover) appended to HUDDLE_REPORT.md

Keep terminal output short. Commit per phase with clear messages.
```
