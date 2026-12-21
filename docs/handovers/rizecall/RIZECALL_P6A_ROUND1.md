# P6A round 1: fixes after the check (tests pass: 26 on a plain copy, 26 with rize_website)

1. MUST. The default role order changes today's page. Add a sort choice `usual` ("Usual order": the order the list has today, search relevance included) and make it the default in `defaults()` and for upgraded old content. On the Rize page the default must leave "Best match" and its current sort exactly as today. `newest`, `team`, `place` stay as explicit choices. Add a test: publishing the untouched defaults draws the same role order as with nothing saved, plain and after a search.
2. Pool form limits. Keep the 30 second wait and add: at most 5 per address per hour, 3 per email per day, and 200 per company per day (after that, a kind sentence: "We cannot take more CVs today. Please try again tomorrow."). Use the same way of reading the visitor's address as the application route. Test the limits and that they wear off (move the clock in the test).
3. Pool form: run the same duplicate check as applications (`_pb_find_duplicate`, application.py about line 639) so a person who sends a CV again is flagged the same way.
4. The company's talent pool must be found whatever language made it: never look it up by a translated name. Use a stable marker (for example an external id per company or a field), and reuse an existing pool made by the method at hr_applicant_ext.py:142 in any language. Test: a pool created under vi_VN is reused.
5. Rize: its own "How hiring works" band shows as today unless the shared `steps` section is on the page (then the shared one takes its place at its position). Any other change to `order` must not hide it.
6. With nothing put live, the Rize page and the plain pages must be the same markup as before this work: no new id, data attribute or class change when `pc` is False. Add a test that renders /jobs (plain) with no saved look before and after is not possible, so instead assert that none of the new attributes or classes appear in the response when nothing is saved.
7. Pool form errors use their own words: "Please open the careers page again and send your CV once more." (not "application form").
8. After a successful send, a refresh shows the thank-you page again (or redirects to it), never a 404. Use redirect-after-post.
9. The footer section draws nothing at all when there are no links and no social pages. No empty heading.
10. Gallery photos: reuse an already re-encoded photo when the same data is anywhere in the previous version's gallery, not only at the same position, so reordering or removing one photo does not re-encode the others. A photo is only ever reused if it is exactly equal to one in the trusted saved version.
11. Tests to add: a second company/website never sees or receives the first one's values or CVs.

Same rules as the brief. Do not commit. Report in 250 words at most.
