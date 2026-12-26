# P6B round 3: after the first screen walk in Chrome

The walk passed the four links, moving, all sections, section colours, save, put live, the visitor page, the CV form and going back. These remain.

0. Already fixed by the orchestrator, do not undo: `careers_editor.scss` used a bare Sass `max(340px, calc(100vh - 210px))`. The Sass compiler refused it and the whole file was dropped from the bundle, so the editor had no styling at all. It is now quoted. Add a static test that compiles `careers_editor.scss` and `careers_page.scss` with the `sass` Python module when it can be imported (skip otherwise), and one that fails on a bare `min(`/`max(` with mixed units in those files.

1. Put it live with an empty list row (for example a question row added and left empty) answers only "Add the English words too." The editor must say where: open that section's row, mark the empty field, and say for example "Questions and answers: add the English words to row 3, or remove the row." Save draft may keep accepting it, but shows the same mark as a gentle note. Best: drop fully empty rows on save instead of refusing them; refuse only a row that is half filled.
2. When Save draft or Put it live is refused for a bad web address, the message names the section and the field, and pressing it opens that section.
3. A new empty link or social row is not marked wrong until the person has typed in it and left the field.
4. Every field with an error has `aria-invalid="true"` (the non-YouTube address case does not).
5. After a move, hide, show or add, say it for screen readers in a polite live region: "About us moved up. Now 3 of 9."
6. Numbers section: add a `title` (texts, 80) like the other list sections, default empty; when empty no heading is drawn (today a fixed "Our company in numbers" shows and cannot be changed). Update the checked schema, the upgrade path for content saved without it, the editor form, tests and translations.
7. Photos of life here: an optional short description for each photo (texts, 120) used as the image's `alt`; empty means decorative (`alt=""`). Same schema care as point 6.
8. History: the newest row is the live one and says "Live". Every older row has "Use this version" (the one just below may say "Go back to this version"). After going back, the version you left stays in the list so you can return to it. Check the server keeps it (today it could not be restored).
9. Banner, Announcement bar and Footer: instead of a "Style of this section" tab that holds one sentence, do not show the two tabs for them; show the Content form with one quiet line under it: "This section takes its colours from the page style."
10. Leaving with unsaved changes uses the app's own confirm dialog with "Stay" and "Leave without saving" where the app can (the Back button and in-app links); the browser's own prompt stays only for closing the tab.
11. "Top bar with logo and menu": on a site whose own frame already draws a header (the tenant frame in `rize_website`), the choice does nothing. Let the server say whether the choice applies (a flag in the editor contract that a tenant module can switch off), and hide the choice when it does not.

Same rules as the brief. Vietnamese and Indonesian for new strings. Do not commit. Report in 200 words at most.
