# Codex prompt — HUDDLE P9–P11 (Calm, Plan from files, Alerts for everyone)

Paste the block below into Codex.

```
You are improving HUDDLE (module pb_huddle, live on payobook only, version 19.0.8.2.0) after a study of
its first real room. Three releases, in order: P9 Calm and correct, P10 Plan from files with several
owners, P11 Alerts for everyone. The design is finished and approved by the owner. Build it exactly as
designed, test it, release each phase to ONE database, and report back. Ask only if the pack is
contradictory or impossible; otherwise decide, note it in the report, and keep going.

REPOSITORY
- Do not build in /Users/adity/Documents/GitHub/gitlocal (unrelated untracked customer files).
- Work in a fresh worktree from origin/19.1:
    cd /Users/adity/Documents/GitHub/gitlocal && git fetch origin 19.1
    git worktree add ../gitlocal-worktrees/huddle-p9 -b huddle-p9 origin/19.1
- Everything ends up on origin/19.1 (rebase, then `git push origin HEAD:19.1`; never force-push).
- Follow AGENTS.md: release hours, docs/deploy/PENDING.md, your own clone service for testing.

READ FIRST, IN THIS ORDER
1. docs/handovers/huddle/HUDDLE_LEDGER.md          rules R1-R14, owner decisions O1-O22, gotchas G1-G72
2. docs/handovers/huddle/HUDDLE_CALM_HANDOVER.md   the whole brief for these three phases (binding)

HARD LIMITS
- Change pb_huddle only. No other module, no new server package, no new AI account, same model.
- payobook database only:  DBS=payobook tools/release.sh normal pb_huddle
- Never post, edit or delete anything in a real room. Use invented DEMO rooms on the private copy.
  No real room content (messages, names, files) in the repository, tests or reports.
- The AI saves nothing by itself. Every record needs a member's tap.
- Fallback emails carry counts and a link only: no task, message or person text.
- The word "Odoo" never appears in anything a member can see or receive. Plain words on screen.
- Direction part B (Ask over files, Ask memory, search) is NOT this build.

ORDER OF WORK (one release per phase; finish and report each before starting the next)
P9   similar() helper, chat-reader evidence and guards, keep guard, quiet chat, clock, task time,
     Tidy up; tests 201-222; walks W20-W24; real-AI replay; release 19.0.9.0.0
P10  lead plus helpers on tasks, goals, strategy, cards and file rows; plan rules in the file reader,
     Look again, asking in chat; tests 231-252; walks W25-W29; real-AI slide check; release 19.0.10.0.0
P11  per-person clock, morning note, soon reminder, email fallback, turn-on card, channel status and
     nudge; tests 261-280; walks W30-W33; release 19.0.11.0.0

Keep terminal output short. Commit per phase with clear messages. Append one report section per phase
to docs/handovers/huddle/HUDDLE_REPORT.md (handover section 6).
```
