# RIZECALL P3: read the job description on the role page, and an email log for each candidate

Read `RIZECALL_LEDGER.md` first; its rules bind you. P1 and P2 are already in this worktree.

## Goal

1. Anyone who may open a role reads its full job description there, without opening an editor, a form or the careers page.
2. On a candidate, the hiring team sees every email sent to that person and what really happened to it: gone, waiting, or failed and why.

## Verified facts

- The text lives on `pb.hiring.jd` (`models/jd.py:26-78`): `title`, `body` (Html), `summary`, `version`, `state`, `is_current`. The role has `jd_ids`, `jd_current_id` and plain `requirements`.
- `get_requisition` (`models/pb_hiring.py:458`) sends `jds` WITHOUT the body. Overrides: `facade_p7.py`, `pb_hiring_a3.py`. A list that fails for a reader must answer empty, never break the page (comment at about :500).
- Role page: template `pb_hiring.RoleDetails` (`static/src/xml/hiring_board.xml` about 1015); its tabs are `detailSections` (`hiring_board.js` about 1702): "Request", "Advert and publishing". Other modules extend this template by xpath: do not reorder its markup.
- Candidate drawer: `get_candidate` (`models/board_p1.py` about 965, overridden in `facade_p4`, `facade_p5`, `facade_p6`, `cv_extraction`, `forms_p2`, `rules_rfit`, `staff_moves`), template in `static/src/xml/hiring_board_p1.xml`. The gate for hiring-team-only data is `can_recruit`.
- Every Hiring email is a `mail.mail` row kept after sending (`auto_delete: False`) with `model` and `res_id`. Candidate emails hang on `hr.applicant` (`comms_p8.py:318-347`, `journey.py:805`, `forms_p2.py:937`, `facade_p5.py:150`, `joining_p6.py:481`, `automation_p8.py:531`, `hr_applicant_ext.py:278`), on the offer (`offer.py:738`, `joining_p6.py`), on the interview (`interview.py:706`), and on document requests (`docreq.py:263`). `pb_joining/models/messages.py:82` deletes its mail after sending and its body can hold a one-time code.
- The same records also carry emails to STAFF (panel, approvers, recruiter). The candidate's log must show only mail addressed to the candidate.
- `_pb_note_sent` writes "Email sent" in the notes when the email is only queued. That is the confusion to remove.
- State: `mail.mail.state` (`outgoing`, `sent`, `exception`, `cancel`), `failure_reason`. `biz_mail_debrand/models/mail_mail.py:24-49` sets `cancel` with a reason when the address is blocked. "sent" means our mail server handed it over, not that it was read.
- Offer, scheduling, document and joining emails contain private links (`/hiring/o/<token>` and others).

## Build

### 1. Job description on the role page
- A new section "Job description", first in `detailSections` and open by default when the page has no other section asked for. "Request" and "Advert and publishing" stay as they are.
- It shows the version in use; with none, the newest version with a chip "Draft, not in use yet". Title, then the body as a readable page (max width about 70 characters, the product's type scale, lists and headings styled, long words wrap). Under it, when filled, "What we are looking for" with `requirements` if the body does not already contain the same text.
- One line above: "Version 3, in use since 12 Dec 2026". Buttons for people who may edit: "Edit the advert" (the existing door). "Copy the text" for everyone who can read it.
- Empty state: "No job description yet." with the existing button to write one for those who may, and for others nothing more.
- Server: send the body only for the version shown, through the same access check as the page, sanitised. Confidential roles keep their rules. A person who raised the request can read it.

### 2. Emails on a candidate
- New section "Emails" in the candidate drawer, hiring team only (`can_recruit`, decided on the server; hiring managers, panellists, agencies and candidates receive no key at all).
- A new server method `get_candidate_emails(applicant_id, offset)` loads it when the section is opened, 20 at a time, newest first. Do not add it to `get_candidate`.
- Which emails: `mail.mail` rows hanging on this applicant, their offers, interviews, document requests and joining record, where the candidate's own address (compare normalised, include the address the applicant has now and the ones on those records) is among the recipients. Build the record list from ids of THIS applicant after the normal access check; only then read mail with sudo. Never search by address alone: two candidates or two companies may share one.
- Each row: subject, date and time, to which address, state in plain words with colour AND word:
  - "Sent" (with the time). Help on hover: "It left our mail server. We cannot see whether it was opened."
  - "Waiting to go" (amber). When it has waited over an hour, or the company has no outgoing mail server: "Waiting: email may be switched off. Ask your administrator."
  - "Did not go" (red) with one plain reason: wrong address, address blocked, mailbox refused it, or "The mail server did not answer". Map the common failure types; show "Ask your administrator" otherwise. Never print a raw server error; keep it out of the payload.
  - "Stopped" for cancelled.
- Opening a row shows the email as sent, read only, inside the drawer. Remove every link target and every code before it leaves the server: links show as their text followed by "(private link)". No scripts, no remote images, no tracking.
- "Try again" on "Did not go" rows: puts that same email back in the queue, for the hiring team, once per press, with a confirm line "Send this email to <address> again?". Not offered when the address is blocked, when the private link in it has expired or the offer is no longer open, or for mail older than 30 days. Write a note in the candidate's history.
- Make pb_joining keep its mail (`auto_delete` False) ONLY if no code or token stays in the stored body; otherwise leave it and show the joining email as a plain row "Joining invitation" from the joining record if that already holds a date. Say what you chose.
- The history note from `_pb_note_sent` becomes "Email queued: ..." in all three languages. Do not rewrite old notes.
- Empty state: "No emails to this person yet."

### 3. Small repairs found while testing P1
- Candidate drawer in dark mode: "CV profile", "CV review and reminders", "Extract CV", "Find panel availability" (`hiring_board_p1.xml` about 334-345) use stock classes that are almost invisible (1.1:1 and 2.5:1). Use the drawer's own heading and button styles.
- The offer prints "VNDa month": put a space between the amount and "a month" and the same for a year, in every language (`hiring_board.xml` about 1190).
- The budget sentence shows twice on the role page. Show it once.

Versions: next `pb_hiring`; a small bump on any other module you touch.

## Tests: `pb_hiring/tests/test_email_log.py`, tag `rizecall_p3`

1. The job description: in use, only a draft, none; a requester, a hiring manager, a stranger, another company, a confidential role.
2. The log lists applicant, offer, interview and document emails to the candidate; never one addressed to staff on the same record; never another candidate's with the same address; never another company's.
3. Each state and each reason in words; no raw error text in the payload.
4. No token, code or link target in any payload or opened body.
5. Not hiring team: refused, and `get_candidate` has no email key.
6. Try again: allowed and refused cases; a second press does nothing while it is waiting.
7. Paging and query count with 200 emails.
8. Translations in vi and id with their comment lines; the vendor's name nowhere.

You cannot reach the database. Check with `py_compile`, `node --check`, XML parse and a `.po` compile. Do not commit, push, deploy or start agents. Report in 300 words at most: files, checks, choices made, anything left out.
