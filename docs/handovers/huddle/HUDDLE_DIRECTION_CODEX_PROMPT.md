# Prompt to paste into the coding session (HUDDLE DIRECTION, part A — Release 2a of Huddle Next)

```
You are adding the next feature set to HUDDLE (module pb_huddle, live on payobook only, version
19.0.7.0.0): goals with a person and a number, goals spotted by Huddle, vision wording suggestions,
the plan on one page, and a private weekly gut check. The design is finished and approved by the
owner. Build it exactly as designed, test it, release it to ONE database, and report back. Ask only
if the pack is contradictory or impossible; otherwise decide, note it in the report, and keep going.

REPOSITORY
- Do not build in /Users/adity/Documents/GitHub/gitlocal (unrelated untracked customer files).
- Work in a fresh worktree from origin/19.1:
    cd /Users/adity/Documents/GitHub/gitlocal && git fetch origin 19.1
    git worktree add ../gitlocal-worktrees/huddle-direction -b huddle-direction origin/19.1
- Everything ends up on origin/19.1 (rebase, then `git push origin HEAD:19.1`; never force-push).
- Follow AGENTS.md: release hours, docs/deploy/PENDING.md, your own clone service for testing.

READ FIRST, IN THIS ORDER
1. docs/handovers/huddle/HUDDLE_LEDGER.md               rules R1-R14, owner decisions O1-O17, gotchas G1-G60
2. docs/handovers/huddle/HUDDLE_DIRECTION_HANDOVER.md   the whole brief for this build (binding)
3. docs/design/huddle-next-poc.html                     tab "Try it": step 4, the Gut check card in step 5,
                                                        and the big-screen frame. Nothing else is this build.

HARD LIMITS
- Change pb_huddle only. No other module, no new server package.
- payobook database only:  DBS=payobook tools/release.sh normal pb_huddle
- A goal's owner and number are OPTIONAL. Never refuse a save for lacking them.
- The AI saves nothing by itself. Gut-check answers are never readable by another person.
- The word "Odoo" never appears in anything a member can see. Plain words: goal, number, what you count.
- Part B (Ask memory, Ask over files, search) is NOT this build.

ORDER OF WORK
P8a  server: goal fields, strategy keys + migration, health and coach rules, goal card and file-row kind,
     vision capture and the two suggestion ops, gut check; tests 141-166
P8b  screens: goal sheet, Goal spotted card, Suggest wording, Plan (wide columns with highlight; phone
     Brief chips), gut-check card; walks W8-W14
P8c  live check with real AI in a DEMO room on the private copy, release, then the report (section 9)
     appended to HUDDLE_REPORT.md

Keep terminal output short. Commit per phase with clear messages.
```
