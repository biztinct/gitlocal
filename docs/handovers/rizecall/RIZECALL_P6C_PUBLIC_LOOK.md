# P6C: the visitor page must look finished (plain page and the Rize page)

Function is done and tested (537 + 52 tests pass). The orchestrator looked at the visitor page with a full example in Chrome at 1440: it works, but it does not look designed. The owner's standing mandate for anything a customer sees is "best in class". This round is CSS and template structure only; do not change the stored shape, the checks or the routes. Another worker changed the editor since your last round; do not touch `careers_editor.*`.

The target for the plain page is the preview inside the approved mock-up `docs/handovers/rizecall/P6_MOCKUP.html` (tab 2, the `.page` styles and the `r:` render functions). Open it and copy its proportions.

## A. Plain page (`pb_hiring/views/careers_templates.xml`, `static/src/scss/careers_page.scss`)
Seen today: everything sits in one 1000 px box; the banner is only a heading on the page background; the announcement bar is inside the box; sections are indented about 50 px more than the roles list so left edges do not line up; numbers sit in bordered cards; headings are small; cards hold tiny text.
1. Sections are full-width bands (background edge to edge of the page area) with ONE inner container (max-width about 1080 px, the same side gutter everywhere: 34 px desktop, 18 px phone). The left edge of every section's content, the roles list and the filters is the same line.
2. Banner: `colour` look is a filled band in the main colour with a soft darker gradient, white or dark text chosen by the product, heading 34 to 48 px (larger with Heading size Large), the line under it, and the button in the button colour; `photo` look puts the photo behind with the dark overlay already required by the contrast rule; `side` look is two columns with the photo on the right, stacking on a phone. Height short / medium / tall is padding. The logo sits in the top strip when "Top bar" is on, else above the heading.
3. Announcement bar: full width, above the banner, slim (8 to 10 px padding), centred.
4. Numbers: no cards. Big numbers (28 to 36 px, main colour) with a small label under each, in an even row; 2 per row on a phone.
5. Section headings 22 to 28 px (Large: about 1.25 times), main colour (or the computed heading colour of that section), 10 to 14 px under them. Body text 15 to 16 px, never under 14. Card titles 16 px, card text 14 px.
6. Why join us / Where we work / What our people say: cards with the page's corner radius, a quiet border, comfortable padding (18 to 20 px); benefit tiles carry a small round tick badge; quotes use a large opening quote mark and the name in a smaller weight; a row never leaves one orphan card stretched or a lonely gap: use `repeat(auto-fit, minmax(240px, 1fr))` so two cards share the row evenly.
7. How we hire: numbered steps with a round number badge, joined by a thin line on desktop; stacked on a phone.
8. Photos: mosaic and row as in the mock-up, rounded with the page radius.
9. Questions: each row a full-width `<details>` with a clear hit area (at least 44 px tall), a chevron or plus that turns when open, the answer in body size.
10. No role for you yet?: a centred form at most 640 px wide on its band; inputs with the page radius, readable labels, the file field styled (own button look, file name beside it), the consent line with a 20 px box; the button uses the computed button colours.
11. Open roles: title in the section heading style; filters in one tidy row that wraps; rows/cards/teams keep today's behaviour; "New" pill beside the title.
12. Footer section: links and social in one quiet row, social as round icon buttons with accessible names (inline SVG from a fixed list, no outside requests).
13. Space between sections follows tight / comfortable / airy; tinted bands alternate only for sections without their own background.
14. Phone 390: one column, no sideways scroll, touch targets 44 px.

## B. Rize page (`rize_website/static/src/scss/careers.scss`, `views/careers_templates.xml`)
Seen today: the shared sections look like a different site between Rize's own bands. Their headings are about 20 px against Rize's 40 px; their left edge is at 58 px while Rize's content starts at 104 px; cards hold 12 px text; when the banner is not directly followed by the roles list, the tall hero ends and the search card floats alone above the list; the announcement bar is drawn under the site menu.
1. Inside the Rize frame every shared section takes Rize's band idiom: the same inner width and gutter as `.rz-cx-band` content, Rize's heading scale and weight for the section title (the look of "How hiring works at Rize"), Rize's card look (the look of the "How hiring works" cards), Rize's palette tokens as the starting colours, and the same vertical rhythm as its bands. Do it by mapping the shared `--pc-*` properties and `.pc-section` parts inside the Rize root in `careers.scss`; do not fork the shared templates.
2. A section's own background still works on the Rize page (computed colours win over the Rize defaults for that section).
3. The announcement bar sits above Rize's top bar or directly under it as a slim strip that does not overlap the hero; pick the one that keeps the top bar's floating effect intact, and say which.
4. When the roles list does not directly follow the banner, the hero ends cleanly (no overlap card), and the search card belongs to the roles section with normal spacing.
5. The "No role for you yet?" form on the Rize page looks like Rize: dark green band is fine, inputs and button in Rize's style.
6. Nothing saved: the Rize page stays exactly as it is today (unchanged rule).

## Rules
Easy English for any new words, never the vendor's name, no client name in `pb_hiring`. No bare Sass `min()`/`max()` with mixed units (a static test now compiles these files; keep it passing, and add `rize_website/static/src/scss/careers.scss` to it if it can compile alone). No new outside requests. Keep every existing test passing; add static tests where a rule above can be checked without a browser (one container class on every section template, alt texts, details/summary).

You cannot see a browser. Reason from the CSS carefully, and list in your report the exact selectors that set: the container width and gutter, heading sizes, card padding. Do not commit. Report in 250 words at most.
