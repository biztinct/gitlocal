# RFIT F4 — proof on Rize's data, restated workbook, client pack

Read first, fully: `docs/handovers/recruit/RFIT_LEDGER.md` (rules, rulings RF-D1…D13,
gotchas RF1–RF27, the F1–F3 phase logs and F4 hand-on lists). Work ONLY in
`/Users/adity/Documents/GitHub/gitlocal-worktrees/recruit2` (branch `recruit2`).

Live now on all five DBs: `pb_hiring` 19.0.2.26.0, `pb_hiring_ai` 19.0.1.0.0.
**This phase ships no feature.** Code changes only for a defect the walk finds (then:
fix, test, own commit, `WHO=ClaudeRFIT tools/release.sh risky pb_hiring pb_hiring`,
and say so in the report). If a defect is large or a design question, do NOT build —
report it.

Inputs (read-only, in the MAIN checkout, not the worktree):
`/Users/adity/Documents/GitHub/gitlocal/outputs/rize-recruit-design-20261201/`
— `Rize Recruitment - Readiness and Implementation Design.xlsx` (sheet 1 "Hiring &
Recruitment": col E = requirement, col F = client approval/comment; the other sheets are
Codex's test verdicts REC-001…035) and `Rize Recruitment - Implementation Handoff.md`.

## Binding non-goals

- No demo records created on LIVE rize, no settings changed on live rize beyond what F1–F3
  already set (the client fills names on the Countries card themselves). Leave the Codex
  UAT leftovers on rize alone. Never touch abm. AI switch stays OFF on every live DB.
- No real AI call, no real email leaving the server, no DocuSign/Google/job-board call.
- No credentials in the repo or in any output file. The word "Odoo" in no output a client
  or user can read.

## Part 1 — the four-country walk (on a throw-away copy of rize)

Copy: `rfit_f4_clone` from last night's rize backup or a fresh dump; own addons path;
**all crons parked (active off, nextcall 2099) after restore AND after every upgrade
(RF19)**, outgoing mail servers removed, drop it and `/tmp/rfit_*` at the end. Check
`/opt/deploy-notes.md` first (RF10).

On the copy, set up what Rize would: for IN, VN, ID, SG fill the Countries lines to
"Ready" (stand-in, budget contact, signer — use DEMO-named users you create on the copy;
give the VN one `vi_VN` and the ID one `id_ID` as login language, install the languages
on the copy if missing), press "Use the recommended set" on Who sees what.

Then for EACH country run one hire end to end **as the right user for each step**
(`with_user`, through the facade verbs the screens call — not raw writes), via a script
kept in `tools/rfit_f4_walk.py` (run with odoo shell on the copy; idempotent; prints one
line per step PASS/FAIL with the evidence id):

1. Hiring manager raises a request (location, reason, interview steps, budget set so that
   ONE of the four countries goes over budget) → send in.
2. Country hand-off notices land once; over-budget notice names figures + manager's manager.
3. Request agreed → job description final → advert; referral opens; two people refer the
   same person → one candidate, first-in keeps credit; "Change who gets the credit" works.
4. Candidate applies; recruiter private note (visible only to writer + talent lead).
5. Interview arranged with two panellists; try to move forward before the result →
   the lock asks "How did the interview go?"; record Attended; scorecards in (blind until
   both are in); one panellist with no email in one country → the talent lead is told (C5).
6. Finalists: pick one → the others show "Decide"; reject one → the "Not this time" email
   renders in the candidate's language.
7. Offer drafted → "Signs for the company: <name>" shows (this closes F2's open V3) →
   sent while a sign-off is still open (advisory, RF-D2) → sign-off shows waiting/agreed/
   objected → candidate accepts → signed copy uploaded (no DocuSign) → before-they-join →
   joined / employee record handed over.
8. Staff emails in the mail queue: VN staff user got Vietnamese, ID got Bahasa, others
   English (evidence = `mail.mail` subject + first line per recipient).
9. AI debrief on the copy only: switch on as Head of hiring, provider MOCKED by a
   monkeypatch inside the script, draft → "Use this" → debrief notes carry the "Drafted
   with AI, checked by" line; show the exact text that would be sent has no names,
   contacts or pay. Switch off again.

Browser (Claude-in-Chrome tools; RF26): the copy answers at
`https://rfit_f4_clone.payobook.com` only if the name is DNS-safe — if not, name the copy
`rfitf4clone`. Sign in there as the DEMO talent lead you created (you set its password on
the copy yourself; typing it there is authorised — it is a throw-away account on a
throw-away copy; never write it into the repo). Take one screenshot per country of the
finished hire's candidate drawer, plus: Countries card all green, the interview lock
dialog, the offer panel with the signer name and the open sign-off, the Emails screen
with a Vietnamese staff email, the AI sheet with a draft (mocked). Light theme; one dark
shot. Console clean. Save PNGs to the main checkout's
`outputs/rize-recruit-design-20261201/evidence/` named `01-…png` (if the tool cannot
save files, record in the report which shots were taken and what each showed).

Anything that fails: classify **defect** (fix if small, per the rule above) /
**needs Rize** / **by design** (cite the ruling).

## Part 2 — restated workbook

Write `outputs/rize-recruit-design-20261201/Rize Recruitment - Status after build
(2026-12-01).xlsx` (main checkout; do not modify Codex's file). Sheet "Status": one row
per REC-001…035 with: ID, requirement (short), client comment (col F), Codex's verdict
(30 Nov), **status now** — exactly one of `Ready` / `Ready — needs Rize to set up` /
`Needs something from Rize` / `Not built (decision)` — what changed (one plain
sentence), how it was proven (walk step / test number / screenshot name), what Rize must
do if anything. Sheet "Totals": counts before vs now. Sheet "For Rize": the short list
below. Be strict: a row is `Ready` only with walk or test proof you can name. REC-008
has no client "ok" yet — mark the row so. REC-035: we deliberately did NOT restrict
send-in to the hiring manager (RF-D3) — status `Ready`, with the reason in plain words.
Plain English, screen words, no model/field names, no ticket codes other than REC ids.

## Part 3 — client pack (written for Rize's HR lead, not for engineers)

One file `outputs/rize-recruit-design-20261201/Rize Hiring - What is ready and what we
need from you.md` (≤ 3 pages, plain words, short sentences, tables; product name
"Payobook"; no code words, no "Odoo"):

1. What is ready now — 8–10 lines by hiring stage.
2. How private recruiter notes work (the client asked "why is this needed? Write SOP"):
   what they are for, who can read them (writer + talent lead on Rize), what must never
   go in them, how they differ from scorecards, what happens when a candidate's data is
   deleted. As numbered steps.
3. AI debrief (client asked "can we have AI debrief based on call notes?"): yes, built,
   switched off; what it does and never does; what leaves the building and what is hidden;
   what Rize must agree and connect before it is turned on.
4. Referral credit: first person to refer keeps the credit; a second referral is recorded
   against the first; the talent lead can change it with a reason.
5. Decisions we took for you (each one line + how to change it): sign-offs never hold an
   offer; over-budget tells the manager's manager and never blocks; anyone with the right
   to raise a request may send it in; one lock only (interview result); note sharing off.
6. **What only Rize can give us** (the whole list, nothing else is asked): per country —
   stand-in recruiter, budget contact, who signs offers; months to keep candidate data per
   country (current values shown); login language for each Vietnamese/Indonesian
   colleague; DocuSign account (until then recruiters upload the signed copy); Google
   calendar admin approval; job-board accounts; the agency to invite; a working outgoing
   mail address; agreement + an AI service before the AI debrief is turned on; a native
   reader to check the Vietnamese and Bahasa wording (attach the list of lines from the
   F1–F3 reports); confirmation of REC-008.

## Report back (final message)

1. Walk: per country, steps 1–9 PASS/FAIL table; defects found (fixed / reported).
2. Any release made (RESULT line, versions ×5, down time); copy dropped; live rize untouched
   (prove: row counts of requisitions/applicants/interviews/offers on live rize before = after).
3. Workbook totals before vs now; every row not `Ready` with its reason.
4. Paths of the three outputs + evidence shots.
5. Open questions that genuinely need the owner (expect none) and that need Rize.
6. Ledger updated (phase log, new gotchas), commit ids. Do not push.
