# SELFSERVE S4 — facts (how PayAI is built today, read 2 January 2027)

Read-only fact finding by an Explore agent on the stage-2 worktree (uncommitted stage-2 work
included). Nothing was run. `CS` = `pb_client_setup`, `AI` = `pb_payroll_ai_insights`. Line
numbers are of that day; re-check before relying on one.

**Headline.** Most of stage 4 already exists inside `CS`: an AI reader with word-for-word quote
proof, draft proposals, the usual choice and a request to the team. It does not use the PayAI
drawer. The client sign-in cannot reach the drawer, the PayAI Desk or the help desk.

## 1. Modules

| Module | Role |
|---|---|
| `pb_payroll_ai_insights` | Core: connections (`payroll.ai.config`), providers, masking (`models/ai_redaction.py`), chat |
| `pb_payai_actions` | "PayAI does it": `@payai_action` registry, cards, `rpc_confirm_task` |
| `pb_payai_desk` | Ask why about one record; raises a help desk ticket; `without_ai` word matching |
| `pb_payai_reports` | Explain this report / chart (`report_planner.explain` → items + state written/off/no_ai/empty/refused) |
| `pb_me_payai` | Employees ask about policy files on the portal: `pb.policy.answer`, one send point `_send`, plain states and sources — the closest pattern for a server-rendered page |
| `pb_huddle` | File reading WITH places: `doc_reader.read_places` ("page 3", "sheet Tax", "slide 7"), `doc_validation.checked_quote` |

`CS` already depends on `AI`.

## 2. The `CS` AI path today

- `POST /client-setup/read` → `reading._read_collection` → `_request_reading` (60 s timeout).
- Connection: purpose `client_setup`, then `insights`, then any other non-OCR active row of this
  company. Model: `onboarding_model`, then the general model. No set-up-specific on/off switch.
- No connection → the read button is disabled with a reason (`reading.py` near 248).
- Limit: 20 reads per plan per day, parameter `pb_client_setup.daily_reads`, rows in `pb.cs.read`
  (no settings field found).
- Text: `reader.file_text` — PDF (PyPDF2, 40 pages), XLSX (openpyxl), DOCX/TXT, pictures
  (pytesseract); `.doc` / `.xls` upload but give no text. `reader.validated` drops any suggestion
  whose quote is not word for word in the source. Proof is `pb.cs.line.evidence`
  `{key, quote, kind, revision}`, shown as file, date and quote — **no page or cell**. `CS`
  already calls Huddle's reader but throws the place labels away (`reader.py` 110–112).
- Privacy: `_PRIVATE_FILES`, `_LOCAL_ANSWERS`, `local_pay_answer` list the questions whose answers
  and files never go to AI (most pay, time, claims, approval-holder and company-detail
  questions); `credentials.looks_private` blocks passwords and keys; `_answer_actor` and
  `_question_scope` limit what each person sees; masking through `ai_redaction`.
- Drafts: `pb.cs.line` proposals → `_decide_proposal` / `pack_suggestion` write answers, never
  settings. Request to the team: `pack_request` makes a `pb.cs.line` of kind `todo`; "Let's talk
  about this one" sets state `talk`. Nobody is notified by either.
- Help already on a question: `example`, `detail` (show/hide), `band='usual'` + `usual_answer` +
  "Keep the usual choice".
- Page wording: "the set-up AI service … uses one read" — it does not say PayAI.

## 3. The client page

- HTTP controller `/client-setup/answers`, QWeb template, one CSS bundle and one plain script
  (`static/src/answers_page.js`): no Owl, no `orm`, no `_t`; labels come from the server.
- The client is a share user in `group_cs_client`, never staff; a route allow-list
  (`models/access.py` 80–100) blocks everything else, including RPC and `/my/helpdesk`.
- Stored files: `pb.cs.upload` (people, calendar, pay), handbook uploads as `pb.cs.source` with
  `start_pack=True`, files on one question `pb.cs.answer.file`.

## 4. Traps

1. A read for ONE question ignores the handbook: `_inventory` skips the shared library and reads
   only that question's own files and words. Start pack uploads are never read by AI.
2. Quotes holding money or an e-mail fail the proof check (masked before sending; only names are
   restored).
3. Title Case phrases are masked as names ("Annual Leave" can reach the AI as `[person-1]`).
4. New routes must be added to the allow-list or the client is redirected.
5. Explaining would use up the 20 reads if it shares the counter.
6. The plan lock is taken BEFORE the AI call (`_read_collection`; `_document_actor`): a slow call
   blocks colleagues.
7. A client cannot raise a help desk ticket even with the route open (`_role` is −1 for a share
   user without an employee record).
8. The `AI` chat RPCs are unsuitable for clients (need the PayAI role; can query company data).
9. Live companies are read-only for reading and drafting.
10. Other limits for reference: Desk 100 per person per month (`payai.desk.usage`, atomic
    reserve / give back); employee policies 10 per person and 200 per company per day.
11. Languages: `CS` ships vi and id; the main chat only adds an answer-language line for
    Vietnamese; `policy_answer.py` maps all three; `CS` sends `env.lang` in the prompt.
12. Tests fake the AI by patching `_request_reading` or `reading.get_provider`; "no AI" by
    patching `_connection`.
