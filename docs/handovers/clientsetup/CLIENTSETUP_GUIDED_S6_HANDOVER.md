# CLIENTSETUP GUIDED — stage 6: COMPANY AND PEOPLE

Owner instruction 25 December 2026: finish every remaining stage, then ask before release.
Read first: the S1–S5 handovers (pack contract and standing rules — the "Standing rules, repeated"
paragraph of the S5 handover binds here word for word), then `CLIENTSETUP_GUIDED_S6_FACTS.md`
(facts with file:line; its section 7 lists what was not verified), then the ledger.
Do not commit, push or deploy. Do not start other agents.

Stage-specific rules: no pack may send an email or an invitation, create a sign-in, or widen
anyone's access (facts 3.2 "Email" lists the services that do — never call them; for the PE-15
service never pass the key that sends joining links); personal data in answers is masked before
any AI call (facts 4.5); the logo is never uploaded through an onboarding answer; a shared
(no-company) record is never edited.

## 1. Decisions (study recommendations taken under the owner's "continue" instruction)

Built now: company details (CO-01…04), the note new joiners read (PE-15), job levels (PE-03) and team
cost centres (PE-04), site name and colour (CO-05, a note for the administrator to set in Branding), who sees which part of the business (CO-09). Hidden
from clients: NS-19, NS-30 (accounting). NOT built in this stage and left as notes with corrected
links: PE-24 (pausing hiring — live effect, not a set-up question), the country policy group
PE-18/19/20/21 and NS-02 (needs new services and a change to which rule wins — an owner decision
because existing clients' dates could change), NS-03, CO-07, CO-10, PE-02, PE-08, PE-10, PE-16,
PE-22 and every C, D, E row (facts 6.1).

## 2. What to build (facts §3 is the design; §6 the order)

| Task | Contents |
|---|---|
| 1 | T1 clean-up: correct the review links (facts 4.3), the wording (facts 4.1), the AI reading exclusions (facts 4.5); hide NS-19 and NS-30; question bank, check scripts, migration. T2 `company_details` packs for CO-01…CO-04 and `joiner_note` (PE-15) on the company-values base (refuse text longer than the limit instead of a silent cut; currency and web address fixed; ticks per facts 3.2 incl. the country-change tick); retire the old `Company` adapter mapping. T3 `cost_centres` (PE-04, with a real team link) and `job_levels` (PE-03, a level saved without a company is shared — always save with THIS company; shared levels shown fixed); retire `CostCentres`. T4 `site_brand` (CO-05: name and `#hex` colour as a note only. Open Branding to make changes. No save, tick or undo here). T5 `people_scope` (CO-09) with the stage 3 person matcher; "Everything" never widens access; tick "{name} will see fewer figures." |
| 2 | Screens on the client page and administrator review, translations, client-page and HOOT tests. |

Tests for every pack that saves settings: choices from the real setting; clean refuses with a plain sentence; save +
read back ("nothing had changed" when equal); rollback on forced mismatch; undo and refusals;
ticks required server-side; an administrator who is not the superuser; an analyst can open the
review; a second company untouched; no email queued by any save (assert the mail queue is
unchanged); old stored answers readable.

Housekeeping as in S5. Stop after each task and report in at most 250 words.
