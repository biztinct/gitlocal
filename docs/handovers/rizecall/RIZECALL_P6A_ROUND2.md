# P6A round 2: fixes after the second check (33 tests pass on both copies)

Part B (the editor screen and links) has been added to this worktree by another worker since your last round. Do not undo or restyle its changes; touch only what these points need.

1. MUST. Rize "New" badge (`rize_website/controllers/careers.py:177-180`, `views/careers_templates.xml:175`). With Rize's untouched defaults put live, the badge must behave exactly as today: shown when the role was published 0 to 7 days ago, or created then when it has no published date, and only when the "date" fact is on. Keep today's rule as the rule for `mark_new` on the Rize page, and use the same rule (published date, else created date, 0 to 7 days) on the plain page. `mark_new` off hides it. Test both.
2. MUST. Rize's "What you would help build" band (`rize_website/views/careers_templates.xml:274`) must not disappear when `order` changes. It belongs to Rize's drawn page: show it as today in every case. (Only "How hiring works" gives way, and only to the shared `steps` section, as fixed in round 1.)
3. Talent pool lookup (`hr_applicant_ext.py:37,47`): never send CVs into an archived pool. If the marked or adopted pool is archived, make a new active one and move the marker to it.
4. A CV sent from the careers page is not a rejection. Today it runs `_pb_keep_in_touch`, and `journey.py:470-476` then moves it to the "CV reject" stage, which counts it as rejected. Put the person in the pool without that stage change and without any rejection reason, email or count. It must still show where pool people show in Hiring (`facade_p4.py:934`), marked as coming from the careers page. Test that no rejection is recorded and that reports of rejections do not count it.
5. Double press on Send: the visitor must end on the thank-you page, once, with one application. Disable the button on submit in the small public script, and on the server treat a second identical send from the same session inside the 30 second wait as already received (redirect to the thank-you page, create nothing). The thank-you receipt must survive it.
6. Email limit: before counting, lower-case the address, and for counting only, drop a `+tag` in the local part. Do not strip dots. Store the address as typed on the application.
7. One sentence for every limit, so nothing tells a stranger that an email was used: "We could not take your CV just now. Please try again later." The company-per-day sentence may stay as it is.
8. `pb.hiring.pool.limit`: add an access line (system administrators, read only) so loading gives no warning. It is still written only through the named `sudo()` path.

Same rules as the brief. Do not commit. Report in 200 words at most.
