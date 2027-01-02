# Prompt to paste into the coding session

```
You are building a feature called HUDDLE for Payobook (an HR + payroll product built as custom Odoo 19
modules). The design is finished and approved by the owner. Your job is to build it exactly as designed,
test it, release it to ONE database, and report back. Ask me only if something in the design pack is
contradictory or impossible; otherwise decide, note the decision in your report, and keep going.

REPOSITORY
- Main checkout: /Users/adity/Documents/GitHub/gitlocal (branch 19.1, the main branch). DO NOT build there:
  it has many unrelated untracked customer files that must never be committed.
- Create a fresh worktree from origin/19.1 on a new branch `huddle` and do all work there:
    cd /Users/adity/Documents/GitHub/gitlocal && git fetch origin 19.1
    git worktree add ../gitlocal-worktrees/huddle -b huddle origin/19.1
- Copy the design pack into the worktree and commit it first ("HUDDLE docs: design pack"):
    /Users/adity/Documents/GitHub/gitlocal/docs/handovers/huddle/   (all files)
    /Users/adity/Documents/GitHub/gitlocal/docs/design/huddle-poc.html
- Everything you build must end up on origin/19.1 (rebase onto the latest origin/19.1, then
  `git push origin HEAD:19.1`; never force-push 19.1). The release script refuses anything else.
- Core framework source for reading APIs: /Users/adity/odoo19/odoo. The repo's own copies of standard
  addons (web, mail, bus, hr_* ...) are OLDER snapshots: never trust them for an API, never deploy them.

READ THESE FIRST, IN THIS ORDER (they are the whole brief)
1. docs/handovers/huddle/HUDDLE_LEDGER.md          rules, owner decisions, designer decisions, 25 gotchas
2. docs/handovers/huddle/HUDDLE_DESIGN.md          every screen, every word, every state (binding)
3. docs/design/huddle-poc.html                     clickable prototype. Open it in a browser, press
                                                   "3 · Chat + Memory", click every control on the phone,
                                                   then scroll to the big-screen frame. It defines look,
                                                   tone, spacing and motion. Options 1 and 2 are NOT built.
4. docs/handovers/huddle/HUDDLE_FACTS.md           verified code facts with file:line. Do not re-derive
5. docs/handovers/huddle/HUDDLE_BUILD_HANDOVER.md  scope, non-goals, data model, security, server
                                                   interface, AI rules, phases P1-P6, 101 numbered tests,
                                                   browser walks, release, report format
Then read CLAUDE.md and AGENTS.md at the repo root.

WHAT YOU ARE BUILDING (one paragraph)
Huddle is a private group chat for a small founding team that keeps the record by itself. Members talk,
typed or by voice note, as they would in a messenger. After each message an AI reading proposes what it
caught - a task with an owner and a day, a date, a decision, a finished task, an idea - as a small card
under the message, and a person keeps it with one tap (Keep / Change / Not needed). Kept items feed a Today
page with progress rings, a Calendar, a Brief (vision, strategy, goals, decisions, minutes, parked ideas)
and an Ask page that answers questions from the room's own history with links to the source messages.
Voice notes in any language are written up as text and shown in English. Changing an agreed decision opens
a vote. Minutes write themselves weekly and at the end of a meeting. It is one set of OWL screens served
three ways: an installable phone web app at /huddle (own manifest, own service worker, phone alerts), the
same page at laptop width in three columns, and an entry inside the Payobook web app.

HARD RULES (full list in the ledger; these are the ones that sink the build if missed)
- New module pb_huddle with its own models. Do NOT build on core Discuss/discuss.channel.
- PAYOBOOK DATABASE ONLY. Never install, upgrade or create Huddle data on payobook_template, p0clone, rize
  or sudima; never touch abm. tools/release.sh installs on ALL FIVE databases unless you set DBS=payobook:
  every Huddle release sets it. Add pb_huddle to TENANT_SYNC_NEVER in pb_tenants.
- Private by construction: non-members get nothing from any route, RPC, bus message, alert or file URL.
  Members have read-only model access behind membership record rules; every write goes through the single
  API model after a membership check. Payobook administrators (base.group_system) keep access: they may
  join any room with one explicit tap, which is announced in the chat; before joining they get no content.
- Voice notes: the sound is deleted in the same transaction that stores its written-up text. It is kept
  only while there is no text to replace it (write-up failed, off the record, AI off).
- The AI only proposes. It never creates, changes or removes anything without a person's tap. The single
  exception: a task's owner saying it is done marks it done at once, with Undo.
- Chat never waits for AI: post commits and returns before any outside call; AI failure is invisible.
- "Off the record" messages, and every message while the room's AI switch is off, never enter any outside
  call in any role (subject, context, Ask, minutes, sound). Test each path.
- All outside AI calls go through exactly three functions in pb.huddle.ai, reusing the shared provider layer
  in pb_payroll_ai_insights. No new key store, no new Python packages, no embeddings.
- All text is plain text, rendered escaped. No markup(), no t-raw, no HTML fields. Message text is never an
  instruction to the model; every model output is validated against whitelists server-side.
- One implementation of the screens for phone, laptop and web-app entry.
- The word "Odoo" must never appear in anything a user can see or receive (screens, alerts, emails, web-app
  manifest, module name/summary, page titles). Technical identifiers are untouched.
- English only in this release, but every user-visible string goes through _t()/_() and a .pot is
  generated, so Vietnamese can be added later without code changes. Ship no .po files.
- Design system: indigo #5A4BB0 and the values in the design doc and prototype, Lucide outline icons, no
  emoji, no gradients, one solid primary button per view, Manrope/Inter. No request to any outside host from
  the phone page (fonts, scripts, images). Quality bar from the owner: "extreme WOW, intuitive,
  out-of-this-world experience, best in class" - concise screens, zero dead ends, every state designed.
- No credentials, real names, real chat text or recordings in the repo (it is public). Commit with explicit
  file staging only.

HOW TO WORK
- Before changing anything, record a test baseline for pb_payroll_ai_insights, pb_me_portal, biz_access,
  biz_deroute, pb_sidebar, pb_tenants and pb_learn on a clone database.
- Phases P1 -> P6 in order (handover section 8). At the end of each phase: run that phase's numbered tests
  plus the full suites of every module you touched (baseline failures only); do the browser walks for the
  phase at 390x844 and 1440x900 with the console open and clean; commit ("HUDDLE P1: ...") ; rebase onto
  origin/19.1 and push to 19.1; release to payobook; append any new gotcha to HUDDLE_LEDGER.md section 4.
- No test may call an outside service: mock the three AI doors and the push sender.
- A screen is not finished until you have used it in a real browser. After ANY JavaScript change also load
  the normal Payobook web app and check it still mounts (one bad service name blanks the whole client).
  Save screenshots under docs/handovers/huddle/shots/.
- The only edits allowed outside pb_huddle are the listed seams: TENANT_SYNC_NEVER in pb_tenants; a
  chat-bubble icon and the rail-list test in pb_sidebar. List every such edit in your report. If you think
  another is needed, add the smallest possible extension seam and say why.

RELEASE (the owner decided you also release, to payobook.com only, after each phase)
Follow handover section 10 exactly. Read /opt/deploy-notes.md on the server first. Two separate runs, never
mixed:
  A. shared seams (pb_sidebar, pb_tenants), only when they changed: ordinary release to all five databases.
  B. Huddle itself, ALWAYS with DBS=payobook:
       first time:  DBS=payobook tools/release.sh risky  pb_huddle +pb_huddle
       afterwards:  DBS=payobook tools/release.sh normal pb_huddle pb_huddle     (looks for pure JS/SCSS)
After each release verify: server files byte-identical to the commit; the new version in payobook;
pb_huddle NOT installed in the other four databases; the three scheduled jobs active on payobook; the web
app still loads on payobook and on rize; then write the NOTE line. If the release script does not return OK,
stop and report; do not improvise. If you need a live sign-in, ask me to sign in for you; never store a
password. Use only DEMO-prefixed people and rooms for live proofs and remove them afterwards.

WHEN YOU FINISH
Write docs/handovers/huddle/HUDDLE_REPORT.md in the format of handover section 11 (what was built per phase
with commit ids, test counts before/after, every deviation from the design and why, every edit outside
pb_huddle, walk results with screenshot paths, release results, an honest self-score against the quality
bar, new ledger entries, AI calls observed, open questions for the owner in plain non-technical English).
Then give me a short plain-English summary: what now works, exactly what I should tap to see it on my phone
and on my laptop, how I add my co-founders, and anything you need me to decide.
```
