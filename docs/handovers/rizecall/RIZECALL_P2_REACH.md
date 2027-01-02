# RIZECALL P2: roles for several countries or anywhere

Read `RIZECALL_LEDGER.md` first; its rules bind you. P1 (hiring currency) is already in this worktree: reuse `pb.hiring.money`.

## Goal

When opening a role, people answer "Where can this person work?" with one country, several countries, or anywhere in the world. This is for freelance and consulting roles, and for roles that can sit in any of the company's countries. A role for one country must behave exactly as it does today.

## The central decision (ledger RD5)

`pb.hiring.requisition.country_id` stays and stays required where it is required today. Its meaning: the country whose team HANDLES the role. It still decides the recruiter, talent lead, stage template, sign-off and reporting. About 100 places read it; do not change them except those listed here.

## Verified facts

- Required check: `requests_p3.py:736`, `role_studio.py` `request_check` ("Choose the country."), `role_studio.js` step 1 check.
- Country select: `role_studio.xml:137-148`, `StepRole` in `role_studio_steps.js:241`; summaries at `role_studio_steps.js` near 691 and 718 (`where`). Field lists: `WHITELIST`, `FIELD_STEP` (`role_studio.py:82-178`), `_payload` (:635), `_clean` (:1119), `_edit_rule` (:740), and the field list in `role_studio.js:45-56`.
- Channels: `channels_p7.py` `_applies_to`.
- Public application form: `controllers/application.py:146` `_pb_role_country`, currency at :276-279 and :341-342. Default candidate country: `forms_p2.py:420`.
- Careers page: `rize_website/controllers/careers.py` `_rz_card` (`where`) and :212.
- Other "where" words: `posting.py:149`, `job_board_workspace.py:41`, `staff_mail_f3.py:189,258`, `mail_template_data.xml:41-42`, `mail_template_p7.xml:60`, `mail_template_requests.xml:192-193`, `agency_portal.py:95`, `pb_hiring_internal/controllers/portal.py:64`, `requests_p3.py:955`, `request_pages.xml`.
- Offer country: `offer.py:212-243` (currencies), `:372-390` (letter), `offer_cost.py:92,109,195-197` (cost calculation), `joining_p6.py:993` (papers, payroll country), `pb_doc_studio_hiring/models/offer.py:82-87`, `pb_joining/models/hiring.py:43`, `pb_new_hire/models/hiring.py:320`. The offer signer comes from `pb.hiring.country.rule` (`countries_f2.py`).
- The candidate's own country is `hr.applicant.pb_country_id`.

## Build

1. **Data** on the role: `pb_reach` (`one` default, `several`, `anywhere`) and `pb_reach_country_ids`. `several` needs at least two countries. Changing to `one` or `anywhere` clears the list. Existing roles read as `one`; add a migration only if the default does not fill old rows.
2. **One helper** on the role, `_pb_where_words()`, returns the words in the reader's language: one country: what is shown today. Several: "India, Vietnam or Indonesia" (more than four: first three "and N more"). Anywhere: "Anywhere in the world". Use it in every "where" place listed above, public ones included. A city or work location shows as today for `one`; for the others it shows only as the person typed it.
3. **Guided screen, step 1**: question "Where can this person work?" with three tiles: "One country", "Several countries", "Anywhere". Several: pick countries as removable chips, usual countries first. For Several and Anywhere the country select is relabelled "Which country's team handles this role?" with the line "This decides the recruiter, the talent lead and the sign-off." For One country the screen looks as it does today below the tiles. Same in request mode for a team head, in the summary side cards, in edit mode (follow the country field's lock rules, but a role with an offer out cannot be narrowed to exclude that offer's country), and on the public request page.
4. **Where it goes**: a place applies when it covers the handling country or any listed country; for `anywhere`, every active place of the company applies. Automatic job feeds still send the handling country as the location, with the where words in the text if the feed has a free text field.
5. **Candidates**: for `several` and `anywhere` the form does not pre-fill the candidate's country, and expected pay is asked in the company's hiring currency. For `several`, a candidate from another country is still accepted; show a quiet note "Lives outside this role's countries" on their card and drawer, for the hiring team only.
6. **Offers**: new `pb_hire_country_id` on `pb.hiring.offer`, label "Country that employs them". For `one` it follows the role's country and is not shown. Otherwise: start with the candidate's country when the company has an active Countries line for it, else empty, and it must be chosen before the offer can be sent (one plain sentence). One helper `_pb_hire_country()` on the offer (chosen, else role country, else company country) replaces the role country in every offer place listed in the facts, in all the modules named there, including who signs. Changing it updates the currency only while no pay lines have been typed. For `several` and `anywhere`, the hiring currency is also an allowed offer currency.
7. **Filters and reports** keep using the handling country. In the country filter and the numbers, do not add new buckets.

Versions: next `pb_hiring` version, and a small bump on each other module you change. Keep those changes to one or two lines each.

## Do not touch

Stage templates, recruiter routing, retention, analytics, the markup order of `pb_hiring.RoleDetails`.

## Tests: `pb_hiring/tests/test_role_reach.py`, tag `rizecall_p2`

1. A `one` role: payloads, where words, places, form currency and country, offer country and currency equal today's.
2. Validation: several with fewer than two refused; switching clears the list; another company's role refused.
3. Where words in English, Vietnamese and Indonesian for 2, 4 and 6 countries and anywhere.
4. Places for each reach.
5. Form: no pre-filled country, hiring currency, the outside note, and that the candidate never sees the note.
6. Offer: start country with and without a Countries line; sending refused until chosen; currency, cost calculation, letter and signer follow it; joining and new-hire country follow it.
7. Edit mode: narrowing refused with an offer out.
8. Request mode and the public request page save it.
9. Static: translations in both languages with their comment lines; no vendor name.

You cannot reach the database. Check with `py_compile`, `node --check`, XML parse and a `.po` compile. Report in 300 words at most: files changed, checks, anything left out or doubtful.
