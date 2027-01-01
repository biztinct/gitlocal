# Stage 4 · PayAI beside each question

Tasks 1, 2 and 4 are built locally on `selfserve-s4`. The question card works for clients and staff. Plan and Review show open conversations and daily use. Only system administrators can save PayAI settings on Plan.

## What leaves the site

| Action | Sent | Kept on site |
| --- | --- | --- |
| Explain | On a cache miss, masked question, help, example, choices, language, country and staff count | Answers, files, names and team messages |
| Follow-up | Same context plus one checked, masked line | Original private details, earlier messages and files. No follow-up text is saved. |
| Fill from files | Language, topic and source keys, question, field and choice labels, masked text from permitted shared files and this question’s files | File bytes, filenames, other questions, answer text, notes, chats, private questions and start-pack pay, people and calendar uploads |
| Usual choice, use or reject a draft, close a conversation, save settings | Nothing | All details |
| Ask the team | With outgoing mail, a generic notice and Review link to the assigned analyst or administrators | Message, question and client details. Replies stay here. |

## Decisions

- Drafts never replace a filled answer. After launch, **Use this** fills the reply box only for **Can wait**.
- Existing readers share the reservation and refund rules. The lock is released during calls. Changed results are discarded.
- Settings use separate history. The old limit applies until first save. Otherwise defaults are 200 during set-up and 20 after launch.
- Task 3 and its pay-file tests await the other branch. Both pay options are stored only. No ledger entries, version change, commit, push or deployment.

## Route and fields

- New route `POST /client-setup/payai`. Only allow-list edit at `pb_client_setup/models/access.py:464`.
- No new models. Added fields are listed below.
- `pb.cs.read` — `action`, `question_id`, `outcome`, `charged`, `cache_key`, `explanation`
- `pb.cs.line` — `card_draft`, `card_revision`. Existing evidence can include `place`.
- `pb.cs.document.event` — `question_id`, `contact_id`, `payai_settings`

## Checks

- Passed 7 plain-Python tests, 15 Python compilations, 15 XML parses, both translation and format checks, 3 JavaScript syntax checks and `git diff --check`.
- Still needed on the clone — upgrade, database and HTTP suites, competing requests, notifications, asset build, browser tests and Chrome review at desktop and 390 px including contrast, focus and layout. No real provider called.

## Files changed

- `pb_client_setup/controllers/answers.py`
- `pb_client_setup/controllers/requirements.py`
- `pb_client_setup/i18n/id_ID.po`
- `pb_client_setup/i18n/vi_VN.po`
- `pb_client_setup/models/__init__.py`
- `pb_client_setup/models/access.py`
- `pb_client_setup/models/answers.py`
- `pb_client_setup/models/payai.py`
- `pb_client_setup/models/plan.py`
- `pb_client_setup/models/reader.py`
- `pb_client_setup/models/reading.py`
- `pb_client_setup/models/review.py`
- `pb_client_setup/models/usual.py`
- `pb_client_setup/static/src/answers_page.js`
- `pb_client_setup/static/src/plan.js`
- `pb_client_setup/static/src/plan.xml`
- `pb_client_setup/static/src/review.js`
- `pb_client_setup/static/src/review.xml`
- `pb_client_setup/static/src/setup.scss`
- `pb_client_setup/tests/__init__.py`
- `pb_client_setup/tests/test_document.py`
- `pb_client_setup/tests/test_payai.py`
- `pb_client_setup/tests/test_payai_reader.py`
- `pb_client_setup/views/answers.xml`
- `docs/handovers/clientsetup/SELFSERVE_S4_REPORT.md`
