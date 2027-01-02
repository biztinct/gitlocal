# S1 Task 1 — corrections, round 1 (from the independent check)

No must-fix faults. Fix these, keep everything else of Task 1 as it is.

1. **Live sites: review work on a "Can wait" question must still count.** `models/ongoing.py` (the
   `todo` list near line 140) and `controllers/answers.py` (`counted_ids`, near line 516) drop every
   `later` question. Before go-live that is right. On a LIVE site a "Can wait" question whose status
   is `due` or `changed` (a review was asked for, or the answer changed) is real work: it must count
   in `left`, `first`, `next_open` and "Next question to check", and the contact must get the
   reminder. Case to test: live site, the administrator asks for a topic review, a contact's only due
   questions are "Can wait" → welcome shows them to check and the reminder finds the contact.
2. **One number for "Can wait".** The fold heading ("Can wait · N questions"), the position line
   ("Can wait · n of m") and the welcome card ("· N can wait") must use the same N: questions the
   reader can open (a prerequisite-blocked entry is not counted, though it still shows in the fold).
   Test with a blocked "Can wait" question (for example one that needs departments first).
3. **One helper.** `models/plan.py` (near line 224) and `models/ongoing.py` test `q.band == 'later'`
   directly. Route both through the display-band helper (brief 1.3).
4. **A topic with only "Can wait" questions** must not read "0 questions". In the left list and on
   the welcome card show "N can wait" alone.
5. **Plan screen** (`static/src/plan.xml`, "About N questions"): show the counted number and add
   "· M can wait" when M > 0, so it agrees with the welcome page.
6. `static/src/answers_page.js`: the `sessionStorage` read near the `keepListPlace` call sits outside
   any `try`; a browser that blocks storage would stop the whole page script. Guard it (fall back to
   no memory).
7. `views/answers.xml`, band heading in the left list: an `<h4>` with no `<h3>` above it. Use a level
   that fits the page outline, or a non-heading element with the same look (keep the dialog's
   h2 / h3 / h4 order).
8. Tests to add: the old saved-list format still restores (`{top,left,open:[topic indexes]}`); band
   order for a contact who has only some questions of a topic; a test that scans every new
   user-visible string of this task for question codes and the forbidden vendor word.

Append "Task 1 · round 1 corrections" to SELFSERVE_S1_REPORT.md (what changed, what you ran).
