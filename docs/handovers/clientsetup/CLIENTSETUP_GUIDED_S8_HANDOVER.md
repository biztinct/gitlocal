# CLIENTSETUP GUIDED — stage 8: HIRING, LEARNING, TALENT, CONNECTED SYSTEMS, PLATFORM

Owner instruction 25 December 2026: finish every remaining stage, then ask before release.
Read first: the S1–S7 handovers (pack contract and standing rules — the "Standing rules, repeated"
paragraph of the S5 handover binds here word for word), then `CLIENTSETUP_GUIDED_S8A_FACTS.md`
(hiring, learning, talent) and `CLIENTSETUP_GUIDED_S8B_FACTS.md` (connected systems, platform),
each with file:line and a "not verified" section, then the ledger.
Do not commit, push or deploy. Do not start other agents.

Stage-specific rules (binding):
- SECURITY. No pack and no adapter may grant or widen anyone's access or role, create a sign-in,
  change sign-in, two-step, password, email-server, web-address, AI-provider or support-access
  settings, or weaken any security control. Those questions are hidden from clients or become
  notes with a link to the protected screen. A pack uses the signed-in administrator's OWN
  rights: when the owning service needs a role they do not hold (talent lead, platform owner),
  the row is shown read-only with a plain reason ("Only the talent lead can save this.") — never
  sudo around it, never give the role.
- No pack may send an email, an invitation or a notice to staff, publish anything publicly
  (careers page, adverts, course pages), delete or shorten the keeping time of personal data, or
  open a goal year. Tests assert the mail queue is unchanged by every save.
- Credentials: every free-text box on these pages carries the line "Never type a password or a
  key here." and the server refuses an answer that looks like a key or password with a plain
  sentence; the AI reading skip list is extended (8B facts 4.5).
- Settings shared by every company on the site need the tick naming the other companies.

## 1. Decisions (study recommendations taken under the owner's "continue" instruction)

8A: Q2 shared settings allowed with the tick; Q4 two review-date choices only; Q6 a goal year is
NOT created by set-up in this stage; Q7 advisory sign-offs are never offered; Q8 wall birthdays
wording made clear. Left for the owner (not built, not changed): Q1 (who gets the talent lead
role), Q3 / HI-17 (keeping times for applicant data — can remove data for good), Q5 (a "Times"
card). 8B: Q1 the WS-19 access adapter is removed; Q3 PayAI "decide" stays out of set-up; Q4 the
21 technical questions are hidden from clients; Q5 support visits stay the client's own switch
(link only); Q6–Q8 the three promises that do not exist are removed from wording. Left for the
owner: Q2 (opening two settings to the client's own administrator) — until decided, those rows
are saved only by someone who holds the right today.

## 2. What to build

| Task | Contents |
|---|---|
| 1 (8B T1 + 8A task 1) | Safety and clean-up for all five areas: REMOVE the WS-19 `Access` adapter save path (old answers stay readable; requests already waiting still finish; the row links to the Roles screen); the "never type a key" line and server refusal; AI skip list; correct every review link (8A 4.2, 8B 4.3); reword (8A 4.1, 8B 4.1); hide the 21 platform/connected questions (8B §2 "Hide" column) and keep HI-12, HI-18, NS-11, NS-18, NS-29 for the implementer only; merges IN-05 → PY-13, IN-10 → PY-12, IN-15 → PY-17, CM-07 and CM-08 → CM-06, HI-19 → AP-23, OP-04 → HI-14 (naming HI-15), OP-10 → LE-10; OP-06 says Payobook does not do this yet; question bank, check scripts, migration, translations of changed question text. |
| 2 (packs, existing services only) | 8B: `payai_actions` (WS-16 — never turns "decide" on; keeps "look" as it is unless asked), `sheet_details` (IN-07), `ask_hr_owner` (CM-03, person cell with the stage 3 matcher), `policy_questions` (WS-17), `suppliers` (WS-21, rows with undo). 8A: learning values LE-09…LE-13 and LE-16 (whole-site tick, one shared snapshot; remove the old `Learning` adapter mapping); hiring people HI-01 (people picker, dates as two boxes, a country can be brought back) and HI-13 (remove `HiringPeople`); joining list HI-16 and OP-05; review form TA-05 (choose an existing goal year, whole numbers, 100 in total; never create an undeletable form — refuse instead) and TA-06 (two choices; remove `ReviewWeights`); small switches OP-07, OP-02 (without `signoff_advisory`), LE-01, TA-10 only where an existing service exists. Services that return `ok: False` are turned into plain refusals. Anything in this row that turns out to need a NEW service in another module: do not build it; leave the question as a note with the right link and say so in the report. |
| 3 | Screens on the client page and administrator review, translations, client-page and HOOT tests. |

Tests for every pack as in the S5 handover, plus: no email queued; a save by an administrator
without the needed role is refused read-only with the plain reason; whole-site tick required
when a second company exists; WS-19 can no longer write (crafted post included) and its old
answers are still shown.

Housekeeping as in S5. Stop after each task and report in at most 300 words.
