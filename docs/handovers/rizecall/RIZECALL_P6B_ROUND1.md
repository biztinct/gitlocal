# P6B round 1: fixes after the check

Another worker has just changed part A files (pool form, Rize page) in this worktree. Do not undo them.

1. MUST. Preview for another company. `careers_editor.js:127-128` scopes load and save to the role's or website's company, but the preview call at `:181` sends no company, so `careers_sample` refuses it ("Open the website for this company…") when the editor is opened from the public bar or the publishing panel for a company that is not the first selected one. Send the same company scope with the preview call. Add a test for the sample route with a second company.
2. MUST. Help hint wording. `docs/tutorial_poc/author/data.js:686` (en) and `:1290` (vi) still hold the old `fhHint` text; commit a71be673f changed only the generated file to "Point to ⓘ or a dotted label for help. Click to keep it open." Put that wording (and its Vietnamese from that commit: `git show a71be673f`) into `data.js`, regenerate, run `--check`. After regenerating, `git diff` of `pb_learn/static/content/learn_content.json` against 7feb2df12 must show only careers lessons.
3. Undo: one step is one edit of a field (group key presses in the same field until it loses focus or 1 second passes), a move, a toggle or an add/remove.
4. After a move with the arrows, keep keyboard focus on the same arrow of the moved row (or on its other arrow when that one became disabled).
5. Auto-scroll while dragging must scroll the box that really scrolls (the sections list). Check which element has the overflow.
6. A half-typed web address (video, social, footer link) must not break the whole preview: mark that one field with an easy sentence under it and draw the preview with the last good value of that field.
7. `back()` returns without piling breadcrumbs (restore the previous action instead of opening a new one where the action service allows it).
8. Remove the `careers_public` help card (hover help never runs on the public page).
9. Do not restyle shared buttons inside the editor: give the editor's own tabs and rows their own classes instead of `.pbce-tabs button` and `.pbce-fields button:disabled`.
10. Lesson "hirecolour" in Vietnamese: use the section's Vietnamese name "Về chúng tôi".
11. Clicking a section in the preview: do not rely on listeners inside the sandboxed frame. Use the overlay of hit areas outside the frame (positions read from the frame's document, which the parent may read because the frame is same-origin), recomputed on load, resize and scroll, or keep your way only if you can explain why it is certain to work in Chrome without `allow-scripts`. Say which you chose.

Same rules as the brief. Do not commit. Report in 200 words at most.
