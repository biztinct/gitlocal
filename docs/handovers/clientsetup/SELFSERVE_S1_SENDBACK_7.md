# S1 — last screen fixes (third browser walk on the final version)

The fourth code check of the closing fixes: ready, no must-fix. The walk confirmed on screen:
holiday rename then Undo works and shows "Removed: 6 people, 5 departments, …" with who and when;
the pending file is recounted; withdrawn answers; the edited answer keeps its edit with the note
naming the file; one "already here" section capped at 20 names; nothing pre-ticked; dates without
seconds; Configure names the unchecked Calendar file; no overflow at 390 px; no error pages.

Five small screen faults remain. Fix exactly these, nothing else.

1. **After the client edits a filled answer** (autosave, no reload): the line and the list status
   update, but the "Looks right" button stays and the topic's "x of y answered" does not move
   until a reload (`static/src/answers_page.js`, the in-place update added for B3). Remove or hide
   "Looks right" together with "Start empty instead", and update the topic count in the left list
   (and the "View all questions" dialog if it shows counts). Same after "Start empty instead".
   Extend the browser test to assert the button is gone and the count moved without a reload.
2. **"* must be filled"** is shown under the column-matching list, but nothing on the page has a
   star. Put the star on the must-fill details in the matching list and in the choice lists
   (Staff number *, Full name *, Department *), so the line explains something visible.
3. **File state label on the client's Start pack page.** The client sees no state at all. Show the
   same plain labels next to the file name on each card: "Ready to confirm", "Needs fixing",
   "Confirmed", "Saved" (pay files), "Replaced".
4. **Calendar file state.** A Calendar file is never confirmed by a button, yet Configure shows
   "Ready to confirm". For a Calendar file with no problems show "Read · answers filled for you to
   check" (client and administrator).
5. **"1 people"** on Configure in the late-arrival preview line ("Orchid Quality · 1 people ·
   Worker"): proper singular and plural in all three languages. Search the module for any other
   count followed by a fixed plural word that this stage added and fix those too.

Every new or changed user-visible string needs vi_VN and id_ID entries. Run every `check_*.py`.
Keep the version at 19.0.19.2.0. Do not commit, push, deploy or start other agents. Append
"Last screen fixes" to the report and stop.
