# CLEANWIN C2, fix round 1 (after the browser walk of 2 January 2027)

Read `C1_WINDOW.md` and `C2_BIG_WINDOW.md` first; they still hold. Fix only what is below.
The word "Odoo" must never appear in anything a user can see (labels, titles, messages, translations).
Technical identifiers stay as they are. Do not commit, push, deploy, start agents, touch a database, or
change Python files except `__manifest__.py` versions. Keep every existing node check passing and add
checks for what you fix.

1. **Pie (and any chart without axes) draws x/y axes behind it**, small and big window: department chart,
   Expand chart, press Pie. The server's axis settings stay on. `chart_renderer.js` about 284-303.
   Switching back to Bar or Line must bring the axes back. Check every offered chart type.
2. **Expanding loses the end of the chat.** When the reader is at the bottom (within about 24 px), the big
   window must also end at the bottom, also after charts redraw; same for Collapse. When the reader is
   further up, keep the current reading-place rule. Measured: 1588/1588 became 1251/1588.
   `coach.js`, `_setWindowSize`, `_afterResize`.
3. **"Show me" on a field starts the tour but leaves the Fields panel open** over the page. Close the panel
   (and go back to the small window, as now). `coach.js`, `_fieldAct`.
4. **"Tiếng Việt" in the More menu wraps to two lines and spills out of its button.** One line, all widths.
5. **Placeholders are too faint** (1.74:1 measured) in the typing box and the Past chats search: at least
   4.5:1 against the real background, English and Vietnamese, using the existing colour tokens.
6. **At 360 px the empty typing box cuts the placeholder's second line.** Show it whole, or use a shorter
   one-line placeholder that fits in both languages.
7. **The typing box stays tall (54 px instead of 40) after sending.** It returns to its empty height
   whenever its text is emptied (send, clear chat, open another chat).
8. **At 360 px the big chart's title is cut** ("Employees by depar"). Wrap it to two lines; nothing in the
   header overlaps.
9. **Touch targets at phone widths are at least 40 px** (hit area; the drawing may stay small): chart type
   buttons, Expand, Explain, Collapse, Pin, language buttons, Read aloud, report Open, report page buttons,
   follow-up chips.
10. **Close returns keyboard focus to the "Ask PayAI" button** that opened the window, when it is still there.
11. **An answer whose whole text is empty or an empty JSON object/array (`{}`, `[]`) is never shown as is.**
    Show the plain sentence already used when PayAI could not answer; add one with its Vietnamese entry only
    if none exists. PO entries need `#. module:`, `#. odoo-javascript` and `#:` lines.
12. **Phone: the big window fills the screen**, as C2_BIG_WINDOW.md says; the small one keeps its gaps.

Report: what changed per number with file:line, checks run with results, and what you could not check.
