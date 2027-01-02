# SELFSERVE S4 — send-back 1 (tasks 1, 2, 4)

Independent privacy review of snapshot `6a2716150`: **NOT READY**, two must-fix items, both
about masking before text leaves the site. Much is confirmed sound: Explain sends only the
question, help, example, choices, language, country and head count; the cache is per plan;
follow-up text is not stored; `_PRIVATE_FILES`, `_LOCAL_ANSWERS`, `local_pay_answer` equal
`origin/19.1` and are enforced server-side; Start-pack pay, people and calendar uploads are never
in the inventory; invented quotes are refused; AI text is rendered escaped; actor and scope are
checked first; threads are per question and contact; the limit is reserved under the lock;
PayAI off blocks every call path; only `base.group_system` saves settings; "Use this" never
confirms or applies; one changed line in `models/access.py`; no task 3 code. Thank you.

Fix everything below. Standing rules unchanged (no "Odoo" in anything a user sees, very easy
English, en + vi_VN + id_ID, no customer names, only `pb_client_setup`, no real AI call in any
test, manifest version untouched, no pay_* files, no commit, no push). Report under
"Send-back 1".

## Must fix

M1. **Real names now leave the site** (`models/reader.py` about lines 152–159, `models/payai.py`
about lines 129–139). My brief asked to stop masking ordinary Title Case phrases ("Annual
Leave") and mask only known names; the result is a literal match on full stored names, and the
old Title Case mask is gone. Run by the reviewer with employees "Nguyễn Thị Mai", "Siti
Nurhaliza Putri", "Budi Santoso" on file: decomposed accents (NFD), two spaces / a line break /
a non-breaking space inside the name, "Mai Nguyễn Thị", "Nguyễn Mai", "Siti Putri", "Santoso,
Budi" are all SENT; "NGUYỄN THỊ HOA" (not yet an employee) is SENT, which the old mask caught.
`_payai_names` does not read `pb.cs.upload.rows` (staff-list people become employees only when
the file is confirmed). Scenario: a client uploads a staff list, has not confirmed it, uploads
an .xlsx staff or wage sheet as "handbook"; "Fill it from my files" sends every name.

The rule is now BOTH of these, applied in `prepare` and mirrored in `_quote_source`:
(a) **Known names, robustly.** Normalise all text to NFC before extraction results, places and
masking are used. Names come from employees (archived too), users, contacts, partners of the
company AND the people rows of current Start-pack people uploads (confirmed or not). For each
name mask: the full name with any whitespace (including line breaks and non-breaking spaces)
between parts; case-insensitive; accent-insensitive comparison (compare on a folded form,
mask the original span); every ordered pair of its parts ("Nguyễn Mai", "Siti Putri");
reversed order ("Mai Nguyễn Thị"); "Last, First". A single name part alone is masked only when
it is at least 4 letters and not in the safe vocabulary of (b).
(b) **Unknown names, by shape, with a safe vocabulary.** Keep the old Title Case / ALL CAPS
person mask (2–5 capitalised words), but do NOT mask a phrase when every word of it is in a
safe vocabulary built from: the words of every question, help text, example and choice of the
question set (all three languages), the company's department, job, job level, workplace,
leave type and allowance names, month and weekday names, and a short built-in list of HR and
payroll words in en / vi / id. "Annual Leave", "Head Office", "Nghỉ Phép Năm" pass; "Nguyen
Thi Hoa", "SITI PUTRI" are masked. When unsure, mask.
Tests (run the reviewer's examples): every form above is masked for Fill and for the follow-up;
pending staff-list names are masked; "Annual Leave" and ten other policy phrases in each
language are not; the proof check still accepts a true quote that contains a masked name.

M2. **Bank numbers, IDs, phone numbers and pay pass the mask** (`reader.py` about line 152,
`payai.py` about line 247). This follow-up passes `looks_private` and is sent unchanged when
the person is not on file: `Tran Van Nam 15000000, bank 12345678, +62 812 3456 7890, NIK
C1234567`. Also sent: `Rp15000000`, `USD 5000`, `$1,500`, `15 triệu`, `BCA 123 456 7890`,
`+65…`, `+91…`; a spaced 16-digit ID keeps its first four digits; a 300-character salary list
goes out. Add set-up-only patterns in `prepare`, mirrored in `_quote_source`, for: runs of 7 or
more digits allowing spaces, dots and dashes; any `+country` phone number; a currency sign or
code before or after a number (Rp, IDR, VND, ₫, đ, USD, $, SGD, S$, MYR, RM, THB, ฿, INR, ₹,
PHP, ₱, KHR, AUD, EUR, €, GBP, £); a number followed by triệu / tr / nghìn / juta / jt / ribu /
rb / k / million / lakh / crore; letter+digit identifiers of 6 or more characters. Dates,
percentages, and small rule numbers (days, hours, months, ages, counts up to 6 digits without
a currency) must survive, because questions are about such numbers. For the follow-up box: if
after masking more than a third of the typed text is masked, do not send; say "This looks like
personal or pay details. PayAI does not read those here. Ask the Payobook team instead."
Tests: each example above; a leave-policy sentence with "14 days", "3 months", "25%", "1
January 2027" is sent unchanged.

## Should fix

S1. **No limit on team messages** (`payai.py` about lines 286–307, 378–385): a contact can keep
sending; each message makes an activity and possibly an e-mail for the analyst or every
administrator. At most 10 messages per contact per day across questions (plain line when
reached); notify only when the thread was not already waiting for the team.
S2. **Plan lock held while files are read** (`reading.py` about lines 454–502): PDF reading and
OCR (up to 12 s per picture) run before the commit at `payai.py` about line 172. Extract first
without the lock, then lock, re-check versions and reserve.
S3. **The question's own file can be skipped silently** (`reading.py` about lines 169–181, 499):
shared files use the 80,000-character budget first, so a 78,000-character handbook pushes out
a 5,000-character file attached to the question and the card says "found no answer". Read the
question's own files first; when a file is left out for size, say which ("Not read: Handbook
(too long). PayAI read the first 60 pages.").
S4. **A list answer that contains a name or amount is always dropped** (`reading.py` about lines
647, 668): the quote is restored but the payload still holds `[person-1]` or `[amount]`, so the
check fails and a read is used. Restore names in the payload before the check; when an amount
blocks a proposal, say so in one plain line.
S5. **Closing a thread hides attached files** (`payai.py` about line 388 sets the answer to
`open`; `_topic_files` in `collection.py` about line 194 ignores files on open non-guided
answers, so Fill no longer sees them; "Use this" has the same effect). Do not change the
answer's state when a thread closes, and make sure "Use this" keeps the files readable.
S6. **A rejected reply gives the read back** (`payai.py` about lines 216, 253): a reply
containing `<` or `{` is refused and the read refunded although the provider was called; a
contact can ask for that again and again. Give a read back only when the call itself failed
(no reply, time-out, provider error).
S7. **Explain is refused for every private question**, including every pay question (`payai.py`
about line 79). The brief withholds only FILE reading there. Explain (question text, help,
choices, country, head count) and "What most companies choose" work for every question; only
"Fill it from my files" is replaced by the plain line.
S8. **Head count in the prompt but not in the cache key**: a changed head count can leave a stale
explanation. Put the head-count band (1–50, 51–200, 201–1,000, over 1,000) in the prompt and
in the key instead of the exact number.
S9. **The report's "what leaves the site" table is incomplete**: Fill also sends area names and
the question code; "Read everything" and "in your own words" (`pack_read`) are missing;
`POST /client-setup/read` with a question now sends shared files plus the answer's words. Make
the table complete and exact, one row per call path.
S10. Leftover "AI service" entries in the `.po` files that nothing uses: remove them.
S11. **Style build** (fixed by the checker — do not undo): `static/src/setup.scss` line 1107 had
`height: min(22em, 45vh);`, which stops the whole style bundle compiling ("Incompatible
units"); it now uses the file's own pattern `unquote("min(22em, 45vh)")`. Add a plain-Python
test that fails on any `min(`, `max(` or `clamp(` in `setup.scss` outside `unquote("…")` or
`minmax(`.

## Tests the review asks for

1. Masking of employees and pending staff: NFD, line breaks, reordered names, IDs, bank numbers
   and pay, for both Fill and follow-up (M1, M2).
2. Exact payload for Fill, with planted pay, people and PE-06 files (never sent).
3. Two contacts who can both open one question; a second company's ids.
4. PayAI off for `/client-setup/read` and `pack_read`.
5. Repeated team messages (S1); no refund after a rejected reply (S6).
6. Own file plus an oversized handbook (S3).
7. A list answer containing a name or amount (S4).

## Test results of snapshot `6a2716150` (run by me)

Local database upgraded from the released stage 2 (upgrade clean). Four groups, 935 tests.
Group C (424 tests: packs, plan, welcome, menu, review, start fill…) all pass.

Failures that ALSO fail on the released code (switched-off "client applies" path; being fixed
on another branch — do NOT touch them or their code): `TestClientApply.
test_agency_invite_cannot_send_contact_link`, `test_interactive_rehash_preserves_only_a_matching_grant`,
`test_manager_cannot_strip_or_restore_group_or_switch_account_type`, `TestGuidedClient.
test_forced_password_page_reachable_for_client`, `test_route_cards_are_separate_and_keep_the_table_open`.

Failures that are NEW with your change — fix each, saying whether the code or the test was wrong:
1. `TestSetupAnswers.test_answers_styles_compile_with_the_server_compiler` — `sass.CompileError:
   Incompatible units: 'vh' and 'em'` (S11; line 1107 is already fixed by the checker; this
   test exists and you can run it: it needs only the `sass` Python package, no database? If it
   does need a database, say so).
2. `TestGuidedClient.test_document_suggestions_partial_and_complete_and_files` and
   `TestGuidedClient.test_three_released_answers_and_waiting_cards_for_both_readers` —
   `IndexError: list index out of range` in the test helper `reopen`
   (`tests/test_guided_client.py` line 66): the helper looks for markup on the client's
   question page that your change moved or renamed (the example / detail / read buttons moved
   into the card). These are existing tests of existing behaviour: the behaviour must still
   hold; update the helper only for the moved markup.
3. `TestGuidedClient.test_hidden_usual_result_takes_no_space` (browser test) — "An empty result
   still takes up space". May have been caused by the failed style bundle; check that the empty
   PayAI / usual result containers take no space.
4. `TestPayai.test_handbook_and_own_file_propose_then_use_and_check`,
   `test_missing_proof_and_changed_answer`, `test_off_limit_private_and_live` — `KeyError: 'own'`
   in your helper `ask` (`tests/test_payai.py` line 56).
5. `TestPayaiReservation.test_last_read_and_unlocked_plan` — the test's own `cleanup` (line 344)
   deletes a company and hits `ForeignKeyViolation … biz_approval_binding_company_id_fkey`. Do
   not delete companies in a committed-transaction test: create the smallest data needed and
   remove only what the test made, in dependency order, or restructure the test so it needs no
   commit.

Not run by anyone yet: a browser walk (after this send-back), `static/tests/*.js`.
