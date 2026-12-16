# RIZECALL P4: one person, all their applications, and merging duplicates

Read `RIZECALL_LEDGER.md` first; its rules bind you. P1 to P3 are in this worktree.

## Goal

1. Open a candidate and see every application that person has made, with role, date, stage and result.
2. When the same person is on the SAME role twice, merge the two into one, safely, and take it apart again if it was a mistake.

## The central decision (ledger RD7, add it)

There is no separate "person" record in this version: an application (`hr.applicant`) is the only record. Two applications for DIFFERENT roles are never merged: each has its own stage, offer and history. They are LINKED as one person. Only two applications on the SAME role can be merged.

## Verified facts (pb_hiring/models unless said)

- `forms_p2.py:888-891`: `pb_possible_duplicate_id`, `pb_same_person_id` (each points to one application). `_pb_find_duplicate` (:899) matches normalised email or sanitised phone in the same company within some months, sets the flag, blocks nothing. `_act_same_person` (:1344) links two records. The drawer shows one possible duplicate (`hiring_board_p1.xml:360-370`); the list has a "Possible duplicates" view (`filters_w3.py:625-649`, :707).
- Stock `application_count` matches email, phone, LinkedIn and pool across everything: do not use it, it ignores our access rules.
- Other rules that match people and must keep working: agency 6-month rule (`agency_p7.py:144-200`), referral claims (`referral.py:144-213`: the first claim keeps the credit), Resume bank copy (`facade_p4.py:1101`, `pb_origin_applicant_id`).
- Records that point to an application: interview (`interview.py:70`), offer (`offer.py:109`), background check (`bgv.py:84`, unique per role and applicant), stage log (`stage_log.py:31`), referral (`referral.py:45`), automation run (`automation_p8.py:680`), booking (`booking.py:29`), share (`privacy_p4.py:120`, unique per applicant and user), note (`privacy_p4.py:208`), agency submission (`agency_p7.py:102`), board event (`job_boards.py:956`), the role's chosen candidate (`requisition.py:218`), joining (`pb_joining`, `applicant_id`), files (`ir.attachment`), messages, activities, calendar events, emails (`mail.mail`). Feedback, document requests and pre-joining follow their interview or offer. Grep every module again for `hr.applicant` before you write the list; a new pointer must not be forgotten.
- Erasing: `_pb_anonymise` (`privacy_p4.py:438-501`), protected cases (:416-436).
- P3 email log: `email_log.py`, built from records of one applicant.

## Build

### 1. "Applications" in the candidate drawer
- Hiring team only, decided on the server. A compact list: role, "Applied 12 Dec 2026", stage or result in words, recruiter, and "This one" on the open one. A row opens that application.
- It holds: applications confirmed as the same person, and applications in the same company with the same normalised email. Those that match only by phone or LinkedIn are listed apart under "Could be the same person" with two buttons: "Same person" and "Not the same person". "Not the same" is remembered and never suggested again for that pair.
- Only applications on roles this reader may open. Leave out the others without a count. Never another company.
- On the applicants list and board card, a small "3 applications" mark when there is more than one the reader may open. Work it out for the page in one query, not one per card.
- Linking is for a group, not only a pair: if A = B and B = C, all three show together. Choose the simplest storage that does this and carry over today's `pb_same_person_id` links. "Not the same person" on a linked one takes it out of the group.

### 2. Merge on the same role
- Button "Merge into one" appears when two applications of one person are on the same role. It opens an in-page panel (no pop-up over a drawer), with the two side by side: name, email, phone, applied on, stage, source or agency, files, interviews, notes.
- The person picks which one to keep; suggested: the one further along, else the older. Where both have a different value (phone, location, LinkedIn, portfolio, expected pay, notice) they tap the one to keep; empty ones fill by themselves. One line says what will happen: "Everything from the other application moves here. The other one is put away."
- On confirm, in one transaction with both rows and the role locked (use the waiting lock from `role_reach.py`): interviews, notes, files, shares (no double for one user), stage history, activities, bookings, referrals, agency rows, automation runs and board events move. Messages stay on the old record and the kept one gets a note. Consent: keep the later consent date with ITS text. Emails are not rewritten: the email log of the kept one also reads the records merged into it.
- The other application is archived with "Merged into <name>", leaves every list, count, funnel and reminder, no automation fires for the move, and no email goes to the candidate. The role's numbers must not count the person twice, before or after.
- Refuse with one plain sentence when: either has an offer past draft, both have an offer, both have a background check, either is hired or joined, either is erased, the two are on different roles or companies, or one is already merged. An application with a draft offer must be the one kept.
- Agency and referral: both claims stay visible; credit and ownership follow today's rule (the earlier one). If they belong to two different agencies, show a warning line and keep the earlier owner.
- "Take apart" on the kept one, for 30 days, by the talent lead: puts back what was moved, as long as it is still there, and restores the overwritten values; new things added since stay on the kept one. Keep a small record of each merge (who, when, what moved, old values) and use it for this. That record is erased when the person is erased, and erasing the kept one also erases those merged into it.
- A candidate who uses an old private link of the merged one (booking, documents) lands on the right place or on the usual kind "no longer open" page; never an error.

### 3. New applications
- `_pb_find_duplicate` keeps setting the suggestion. If the same person (same email) applies again to the SAME open role, the hiring team sees "Applied again on 12 Dec" on the first one with "Merge into one". Nothing is merged by itself.

Also: easy English, all three languages, light and dark, desktop and 390 px, keyboard use, the drawer's own styles. Never name the vendor.

## Tests: `pb_hiring/tests/test_same_person.py`, tag `rizecall_p4`
1. The list: same email, confirmed group of three, "not the same", other company, confidential role, a hiring manager and an agency see nothing.
2. Merge moves every kind of record above; a static test fails when a module has a field pointing to `hr.applicant` that the merge does not name as moved, kept or ignored.
3. Each refusal.
4. No mail, no automation, numbers count the person once.
5. Take apart restores both; after 30 days refused; things added later stay.
6. Two people merging at once: one wins, the other gets a plain sentence.
7. Erasing the kept one clears the merged one and the merge record.
8. Old private links.
9. Query count on a board of 200 cards.
10. Translations with their comment lines.

You cannot reach the database. Check with `py_compile`, `node --check`, XML parse, Sass and a `.po` compile. Do not commit, push, deploy or start agents. Report in 300 words at most.
