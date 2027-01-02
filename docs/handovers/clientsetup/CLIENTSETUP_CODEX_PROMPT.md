# CLIENTSETUP — prompt for Codex

Paste everything below the line into Codex.

---

You are building CLIENTSETUP for Payobook: a guided client-onboarding flow in which a new
tenant's people tell us how they work and their answers become configuration. The design is
finished and approved by the owner as a clickable prototype. Your job is to build what the
prototype shows, on the product's existing building blocks, phase by phase.

## Repository

- Work in a fresh worktree created from the latest `origin/19.1`. Do not use an existing local
  checkout as your base; it may be hundreds of commits behind.
- Everything lands on `origin/19.1` (`git push origin HEAD:19.1`; if rejected, fetch, rebase,
  re-test, push again; never force-push). `19.0` is a frozen archive.
- The repository is public. Before every push check what is staged: no secrets, no customer
  files, no `RIZE/` or `outputs/` folders, invented names only.

## Read first, in this order

1. `AGENTS.md` and `CLAUDE.md` (deploy contract, release window, databases).
2. `docs/handovers/clientsetup/CLIENTSETUP_PROGRAM.md` — goal, owner rulings R1–R14, architecture
   decisions A1–A9, phases P0–P9, non-goals, report format.
3. `docs/design/client-onboarding-poc.html` — the prototype. Open it in a browser. Click every
   tab and every control: Plan (both views), Answers (all five topics, Edit on a PayAI result,
   "Not relevant to us"), Requirements (Collect: every source; then "Read everything" and the
   document with its tags, icons and filters), Into the system, Check (both data modes, all six
   areas), Settings, one page.
4. `docs/handovers/clientsetup/CLIENTSETUP_DESIGN_SPEC.md` — every screen: layout, exact words,
   states, interactions, the prototype function to read for each, where the product must differ
   from the prototype (§10), and numbered test cases (§12).
5. `docs/handovers/clientsetup/CLIENTSETUP_FACTS.md` — verified plumbing with file and line.
   Do not re-derive it. Re-check a line before leaning on it.
6. `docs/handovers/clientsetup/CLIENTSETUP_LEDGER.md` — append to it.
7. `docs/design/GUIDED_STUDIO_STANDARD.md` — the standard every screen here must meet.

## What "as per the prototype" means

- Same layout, same order of things, same density, same wording, same states and the same
  interactions as the prototype, rendered with the product's own shell, parts and tokens
  (`pb_guided_studio`), not with the prototype's private CSS.
- Where the spec gives exact strings, use them character for character (in English; add
  `vi_VN` and `id_ID`).
- If something in the prototype cannot be built as shown, do not quietly simplify it. Build the
  nearest honest version, and say so under "Deviations" in the phase report with the reason.
- Before you call a screen done, put it side by side with the prototype in a browser and list
  every visible difference in the report.

## Hard limits

- Never the word "Odoo" in anything a user can see or receive (labels, help, toasts, emails,
  exported files, translations). Technical identifiers, comments, logs and docs are exempt.
- Plain words on screen. No model names, field names or internal codes.
- The client sees no menus (R2). Enforce it on the server; test by direct URL.
- PayAI never saves a setting by itself. Every proposed line carries a word-for-word quote
  from its source, or it is discarded.
- Adapters call the existing facade methods in FACTS §4. No raw `create`/`write` on
  configuration models, no bypass of an approval route.
- Do not add fields or features to satisfy a "we can't do this yet" line (FACTS §5). Those go
  to the to-do list.
- This flow does not change settings on a tenant that is already live (A2).
- Never deploy to `abm`. Never use `--delete` against the addons root. One addons directory.
- Do not touch unrelated modules. Bump the version of every module you do change.

## Order of work

Do the phases in `CLIENTSETUP_PROGRAM.md` §5 in order, P0 first. For each phase:

1. Write a short plan for the phase at the top of its report file.
2. Build. Reuse before you write new (PROGRAM A9).
3. Tests: add automated tests for the phase's numbered cases (spec §12 and any you add); run
   the module's tests and report the exact command and result. Say which failures existed before
   your change.
4. Browser walk on a server clone with the console open: every button, every state in spec §11,
   narrow width, and the side-by-side comparison with the prototype.
5. Report: `docs/handovers/clientsetup/CLIENTSETUP_P<n>_REPORT.md` in the format of PROGRAM §7.
6. Add a row to `docs/deploy/PENDING.md`; release with `tools/release.sh` inside the Sydney
   window, combined with any other ready rows; verify versions and content on all five
   databases; update the row.
7. Go straight on to the next phase.

P0 is read-only and its deliverable is `CLIENTSETUP_QUESTION_BANK.md`: every setting in the
product turned into a plain question, with its answer shape, target and usual owner, or marked
"no setting". The owner reviews it; carry on with P1 and P2 meanwhile, and do not write the P3
question data until the review is back.

Stop and ask only for: a destructive or irreversible action, a security doubt on the client
fence (P2), or a scope question only the owner can answer. Ask the owner in plain English: what
changes on screen, what it costs, what is lost either way. No file paths or code words in
messages to the owner.

## Definition of done for the programme

A platform administrator can plan an onboarding, a client person with no menus can answer,
upload, paste and write, PayAI turns that into a requirements document with sources, the
platform administrator updates settings with one button and sees a to-do list of what the
product cannot do yet, the client checks six areas with past data or test cases and signs them
off, and Settings shows one list with the source of each value. All of it matches the prototype
except where the spec says otherwise, in three languages, live on all five databases.
