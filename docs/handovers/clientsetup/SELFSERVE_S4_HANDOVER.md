# SELFSERVE S4 — PayAI beside every question (brief for the builder)

Read first: `SELFSERVE_PROGRAM.md` (rulings SS-R3, SS-R9, SS-R11), `SELFSERVE_S4_FACTS.md`
(how the AI reading already works in `pb_client_setup`, and its traps), then this brief. Stage 4
is built on top of stages 2 and 3. Build tasks 1, 2 and 4 first; task 3 needs the stage-3 pay
pages.

## The outcome

A client answering the set-up questions never has to stop and wait for us. Beside every question
there is one small **PayAI** card with four things, always in the same order:

1. **Explain this question** — what it means, why we ask, what it changes, in very easy words.
2. **Fill it from my files** — PayAI reads the files the client gave us and proposes an answer,
   with the file, the page or sheet and the exact words as proof.
3. **What most companies choose** — the usual choice and the reason (stage 2, no AI).
4. **Ask the Payobook team** — a short message to us, answered on the same question.

PayAI writes **draft answers only**. It never applies a setting, never confirms an answer for
the client, and never sees a file or answer the product already keeps away from AI.

## Standing rules (unchanged, they bind every line)

- Never the word "Odoo" in anything a user can see (labels, help, errors, e-mails, `.po`).
- Very easy English; EN + vi_VN + id_ID for every new string; no customer names in shared
  screens; invented names in tests and samples; the Guided Studio look of the existing page.
- Only `pb_client_setup` changes. Do not change `pb_payroll_ai_insights`, `pb_huddle`,
  `pb_helpdesk` or any PayAI module; call them.
- The client stays a share user behind the route allow-list. No new menu, no web client, no RPC
  to other models. Every new route goes on the allow-list and checks `_answer_actor` and
  `_question_scope` first.
- Workers do not commit, push, deploy or start other agents.
- No real AI call in any test: patch `_request_reading` / the provider as the existing tests do.

## Task 1 — the PayAI card (client page and the administrator's view of it)

1.1 **One card, four actions**, in the question's right-hand area on desktop and under the answer
on a phone. The existing "example" and "detail" show/hide buttons and the existing read button
move INTO the card: one place for help. The on-screen name is **PayAI** everywhere (today the
page says "the set-up AI service").

1.2 **Explain this question.**
- Always shows the written help at once (detail, example, and for a `usual` question the usual
  choice and its reason). Works with AI off.
- With AI on, adds "In simple words" — at most 90 words, in the reader's language, built from
  the question's own text, help and choices, plus two company facts only: country and number of
  people. No answers, no file content, no names.
- One optional follow-up box: "Ask PayAI about this question" (one line, 300 characters). The
  typed words pass `looks_private` and the masking helper before they leave; PayAI answers only
  about this question and says so when asked anything else. The answer is text, never a draft.
- Store explanations in a cache keyed by question code, language, country and a hash of the
  question's text: the same explanation is served again without a call and without using a read.
  A follow-up is never cached.

1.3 **Fill it from my files** — the existing read, made useful:
- For ONE question it must read the shared files too (handbook and other start-pack documents
  kept as `pb.cs.source`), not only the files attached to that question (FACTS trap 1). The
  private lists (`_PRIVATE_FILES`, `_LOCAL_ANSWERS`, `local_pay_answer`) stay exactly as they
  are: for those questions the button is replaced by one plain line saying why PayAI does not
  read here and what to do instead.
- Proof shows the place: keep the labels the shared document reader already returns ("page 12",
  "sheet Leave", "slide 3") and store them beside the quote. Shown as: file name, place, the
  words. Old proof without a place still renders.
- A quote that contains an amount or an e-mail must not be thrown away by the proof check
  (FACTS trap 2): check the quote against the source in its masked AND restored forms.
- Ordinary Title Case phrases ("Annual Leave", "Head Office") must not be masked as people
  (FACTS trap 3): mask only names that come from the company's people, contacts and users.
- The result is a draft proposal as today: "Use this" / "Not right". "Use this" fills the answer
  as **not checked yet**; the client still confirms it. Nothing else changes state.
- When nothing is found, say so in one line and offer the other three actions. Never invent.

1.4 **What most companies choose** — the stage-2 usual choice, shown for every question that has
one, whatever its band, with "Keep the usual choice". No AI, no read used.

1.5 **Ask the Payobook team.**
- A message box (1,000 characters) on the question. Sending records the message, who and when,
  sets the question's existing "talk" state, and shows: "Sent to the Payobook team on 2 Jan. We
  will answer here."
- The administrator sees a count of open messages on the Plan and Review screens and a list
  (client, question, message, waiting since). They answer in one box; the answer appears on the
  client's question with the date; the client can reply or press "Thanks, this is clear" to
  close it. Keep every message (no edit, no delete).
- Tell the team once per message: an in-app activity for the plan's analyst (or the
  administrator group when there is none). Send an e-mail only when the database has outgoing
  mail set up; no error and no queue build-up when it has not.
- Reuse the existing `pb.cs.line` todo / talk records where they fit; do not build a second
  ticket system and do not use the help desk (the client cannot reach it).

1.6 **No AI.** With no connection, PayAI switched off, or the day's reads used up, the card
still shows 1 (written help), 3 and 4. Action 2 and the follow-up box show one line with the
reason ("PayAI is not switched on for this site. Ask the Payobook team." / "Today's 200 PayAI
reads are used. They are back tomorrow."). Nothing on the page breaks or waits.

## Task 2 — settings (Plan screen, administrators only)

A folded section "PayAI during set-up" on the Plan screen, editable only by `base.group_system`,
with the same who-and-when history as "Who applies the answers":

2.1 **PayAI help during set-up**: on / off. Default on. Off hides actions that need AI.
2.2 **What PayAI may read in pay files** (SS-R3): "Formulas and headings only" (default) ·
"The whole workbook, with names, ID numbers, e-mails, bank accounts and other private details
hidden". Help text under each choice says in one sentence what leaves the site.
2.3 **Reads a day**: 200 while the site is being set up, 20 after go-live (SS-R11). Two number
fields with those defaults; the old parameter `pb_client_setup.daily_reads` stays as the
fallback for plans that never opened the section. The page shows "Used today: 12 of 200".
2.4 Counting: a file read and a follow-up question use one read each; a cached explanation uses
none; a new explanation uses one. Reserve the read before the call and give it back when the
call fails (see how the Desk does it) so two people pressing together cannot pass the limit.

## Task 3 — PayAI on the pay pages (after stage 3; administrators only, never the client)

3.1 **"What is this column?"** On the stage-3 "Check what we read" step, for columns the reader
could not place, PayAI proposes for each: what it is in plain words, whether it adds to pay,
takes away, is a company cost or is information only, and which standard pay item it looks
like. The administrator accepts or changes each line. Nothing is placed without a press.
3.2 **"Explain this difference"**. On a replay cause, PayAI explains in plain words what the
file does that the draft scheme does not, and which of the offered fixes fits. Text only.
3.3 **What leaves the site**, by the setting of 2.2:
- *Formulas and headings only*: the heading labels, each column's kind, the formulas in their
  row-relative form, the labels of fixed cells, counts (people, columns) and, for 3.2, the
  cause's own description and counts. **No cell values, no names, no staff numbers, no amounts.**
- *Whole workbook, private details hidden*: the above plus the people rows with: the name
  replaced by "Person 1…", the staff number by "Staff 1…", every `private` column dropped, every
  free-text column dropped, dates cut to the month. Amounts stay.
- Build ONE function that makes this package from the stage-3 reading and the setting, and a
  test that plants names, staff numbers, bank, ID, tax and insurance numbers, e-mails and phone
  numbers in a sample and asserts none of them is anywhere in the package, in both modes.
3.4 **Show before sending.** The first time for each file, a panel "This is what PayAI will
receive" shows the package (first 20 lines and the size) with "Send to PayAI" / "Cancel".
3.5 **Record every send**: file, mode, who, when, size and a hash of the package. Shown as a
short history on the pay page. The package itself is not stored.
3.6 With PayAI off or no connection these two buttons are not shown; the pay pages work fully
without them (stage 3 never needs AI).

## Task 4 — plumbing and safety

4.1 **Do not hold the plan lock while waiting for PayAI** (FACTS trap 6): check and reserve
under the lock, release it, call, then take it again to store the result; drop a result whose
question changed meanwhile and say "The answer changed while PayAI was reading. Try again."
4.2 Time limit 60 seconds as today; a slow or failed call shows one plain line and gives the
read back.
4.3 After go-live, PayAI reading and drafting stay available only for "Can wait" questions
(they can be answered after go-live); everything else stays read-only as today.
4.4 Answer language: the reader's language (en / vi / id) stated in the request, for every
action.
4.5 Audit: each PayAI action on a question is one `pb.cs.read` row (who, which action, which
question, outcome, time taken). The administrator's Review screen shows the day's count.
4.6 Tests (all with fakes): each action with AI on, off and over the limit; the cache; the
place in the proof; the two quote faults and the Title Case fault; private questions never
send; a second contact cannot see the first contact's follow-up or team messages outside their
question scope; two reads at once at the limit; the lock is free during a call; the egress
tests of 3.3; the client route allow-list; every new string in the three languages.
4.7 Screen checks will be done by the orchestrator in Chrome at desktop and 390 px: keep the
card inside the page at both widths, 4.5:1 contrast, visible keyboard focus, no layout jump
when a result arrives.

## Not in stage 4

- The PayAI chat drawer on the client page; free chat about anything; voice.
- PayAI applying settings, confirming answers, or creating records.
- Sending pay files to AI from the client's page, or without the panel of 3.4.
- Changes to other modules.

## Report

`SELFSERVE_S4_REPORT.md` per `SELFSERVE_PROGRAM.md` §6, plus a table "what leaves the site" for
each action (fields sent, fields never sent) and the list of new routes.
