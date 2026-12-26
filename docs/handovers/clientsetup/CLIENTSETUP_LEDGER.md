# CLIENTSETUP — ledger (rulings and gotchas)

Append a row whenever you hit something the next phase must know. Never delete a row; strike it
and say what replaced it.

| No. | Date | What | Why it matters |
|---|---|---|---|
| CS1 | 2026-12-12 | Owner: Settings becomes one list; no First time / Later on tabs. | PROGRAM R13, spec §8. |
| CS2 | 2026-12-13 | Owner: outcome labels are fixed wording (PROGRAM R7). | Earlier labels confused the owner. Do not improvise synonyms. |
| CS3 | 2026-12-13 | Owner: the requirements document is one line per requirement, not cards. | Must stay readable at 50–60 pages (R9). |
| CS4 | 2026-12-13 | Owner: onboarding only; menu Settings pages and platform settings stay for good. | R1. No second settings system. |
| CS5 | 2026-12-13 | Owner: the client sees no menus; Plan is the platform administrator's screen. | R2, R3. Enforce on the server. |
| CS6 | 2026-12-13 | Owner: Check must work with generated test cases when the client has no data. | R10. |
| CS7 | 2026-12-13 | Claude: "practice copy" in the prototype = the tenant before go-live; the words do not appear in the product. | PROGRAM A2. No sandbox exists (FACTS G6). Owner told on 13 Dec. |
| CS8 | 2026-12-13 | Claude: the flow runs inside the tenant database; apex-database settings become "Needs you" lines. | PROGRAM A1. |
| CS9 | 2026-12-13 | Four things clients commonly ask for have no setting today (FACTS G1–G4). | They are to-do lines. Do not add fields without the owner's go-ahead. |
| CS10 | 2026-12-13 | The owner's local checkout is far behind `origin/19.1`. | Always start from a fresh worktree on `origin/19.1`. |
| CS11 | 2026-12-13 | The prototype's people, files, counts and PayAI results are canned. | Spec §10. |
| CS12 | 2026-12-13 | Full-block overtime already exists in the dated Workforce rules. The engine validates the block length and applies it in `pb_attendance_policy/work_rules_engine.py`. | Keep T7 and the onboarding to-do disposition until the owner resolves the mismatch. No new field is needed. |
| CS13 | 2026-12-13 | The employee portal precedent explicitly retains internal-user permissions in `pb_me_portal/models/ess_landing.py`. | A welcome-page redirect alone cannot satisfy the client permission requirement. Keep invitations disabled until the account boundary has been decided and verified. |
| CS14 | 2026-12-13 | Owner: propose the existing full-block overtime setting. An administrator checks it before applying it. | Supersedes the overtime example in CS9 and resolves CS12. T7 retains a genuinely unsupported receipt rule and covers the overtime proposal separately. |
| CS15 | 2026-12-13 | Owner: use restricted client accounts with a handover at launch. | Supersedes the internal-user premise in A3. Keep sign-in, menu-free welcome, assignment limits and a separately authorised handover. |
| CS16 | 2026-12-13 | Existing settings do not always carry a source. | P1 shows unknown history explicitly. Do not infer the person or the date from today's values, or display superseded provenance after a private update. |
| CS17 | 2026-12-13 | The owner requested changes to the 352-question bank. The detailed amendments are pending. | Keep the review open and hold P3 question data until the revised bank is approved. |
| CS18 | 2026-12-13 | Owner approved all 352 questions and requested a sample answer and simple explanation under every question. | Resolves CS17. Keep Examples and Details independent globally and per question. Help is guidance only. |
| CS19 | 2026-12-13 | The owner approved dedicated test accounts on p0clone and asked that Chrome checks run independently of their own windows. | Use the private database for write tests and an isolated Chrome session for released-screen checks. The owner does not need to sign in or keep a window focused. |
| CS20 | 2026-12-14 | Owner chose to share only the question, its example and its explanation when passing a question to a colleague. | Preserve earlier answers and files privately. The colleague starts with a blank answer. |
| CS21 | 2026-12-14 | The company editor changes the caller’s home company. The toolbar can show another company. | When they differ, stop a profile change and explain who can do it. The test checks both companies. |
| CS22 | 2026-12-14 | The calendar’s fixed day is in the pay month. | Keep the fifth and tenth of the following month for review. Never move a pay day into the wrong month to fit a choice. |
| CS23 | 2026-12-14 | The normal Roles screen can send a grant to Approvals. | Use the same screen service. Record the source only after a grant takes effect. Refuse a delayed onboarding approval after launch or after the form answer changes. |
| CS24 | 2026-12-14 | An amount after an extra approval applies to that step. | The original approver always sees the request. A second approver for amounts above 500 sees 501 and does not see 500. |
| CS25 | 2026-12-14 | The pay calendar belongs to one draft scheme. | Open that draft in Pay rules when it is the only visible one. Require a single draft to save a cut-off or pay day. Never choose the first of several. |
| CS26 | 2026-12-14 | The source library contains private notes and uploads. | Scope both the attachment and the document to the signed-in plan. A person asked one question can contribute their own material and cannot open other people's files by guessing a link. |
| CS27 | 2026-12-14 | Sending a document and confirming it are separate decisions. | Use the current plan, contact and revisions for confirmation. Never use translated text as the version. Keep comments and earlier decisions when a document changes. |
| CS28 | 2026-12-14 | An empty page has no number. The template can omit a numeric zero. | Render a string zero and default it again in the editor. Check the first autosave in Chrome and read it back after leaving the page. |
| CS29 | 2026-12-14 | A quotation can be real while a proposed number is invented. | Require exact source evidence and discard a structured proposal with a number absent from the quote. Show the value to the person before accepting it into the form. An administrator still reviews it. |
| CS30 | 2026-12-14 | Work out my rules and Read everything have different scopes. | Limit a single read to that question. Keep the collection's read history separate. A colleague can review their own results even without the surrounding area. A handoff retires evidence attached to the old answer. |
| CS31 | 2026-12-14 | A question can have the same wording as another. | Match the sheet, wording, answer guidance, example and explanation together. Leave an ambiguous answer for review. Never guess by row number. |
| CS32 | 2026-12-14 | A downloaded workbook can outlive the assignment or the plan. | Bind it to the company and plan. Check current scope, referral, earlier answers and live status again at import. Keep existing answers private and leave settings unchanged. |
| CS33 | 2026-12-14 | A check depends on the rule result as well as the answer. | Recompute results in a stable language before trusting a signature. Reject a stale decision, keep the other areas intact and leave the existing launch requirements in force. |
| CS34 | 2026-12-14 | A prior test-case approval can hide a new comparison. | Invalidate the old approval for that area as soon as a replacement file passes validation. Rejection in either mode must reopen the area. |
| CS35 | 2026-12-14 | A sample stands for rows with the same reason and result. | Count each group, keep one unchanged row for context, and validate every mapped line. Never treat an unsupported calculation as a match. Name the exact measure that was checked. |
| CS36 | 2026-12-15 | An existing company can have no plan and still need new questions. | Allow plans and assignments after launch. Keep configuration changes in the authorised settings screens. |
| CS37 | 2026-12-15 | An old answer may differ from the current setting. | Keep answers, change requests and reviews in history. Show a current value only when it can be read reliably. |
