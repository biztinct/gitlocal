# RIZECALL P5: hover help on Hiring, and a careers page the client can change

Read `RIZECALL_LEDGER.md` first; its rules bind you. P1 to P4 are in this worktree. Two separate pieces of work; do A, then B.

## A. Hover help on Hiring

The client asked for step-by-step help and for a short explanation when the mouse rests on a field.

Facts: the shared hover card is `pb_learn/static/src/coach/field_info.js`; product templates never import it. A module gives its texts in `<module>/learn_manifest.py` (`MANIFESTS`), found by `pb_learn/models/learn_guide.py:134`, anchored on `data-coach` or labels. Copy `pb_joining/learn_manifest.py` and `pb_new_hire/learn_manifest.py`. Tone: `docs/handovers/plainwords/PLAINWORDS_PROGRAM.md` D3 and D4, `P2C_WRITER_BRIEF.md`, word list in `CODEX_HANDOVER.md` section 1. pb_hiring has no manifest today. Texts there are en and vi; add id as well if the format takes it, else say so.

Build `pb_hiring/learn_manifest.py` for:
1. "Open a role", all nine steps and the team head's four: every field a person fills in, with what it is, one everyday example, and what changes when they fill it in. Include the new ones: where they can work, which team handles it, currency.
2. The role page (job description, request, advert, offers tab) and the board's chips.
3. The candidate drawer (including Emails and Applications) and the offer screen (including "Country that employs them").
4. Hiring set-up: every card, with Currency and rates in detail.
One card: 45 words at most, no jargon, no product history. It must open with the mouse, with keyboard focus and with a tap, and never cover the field.

Lessons: in `docs/tutorial_poc/author/data.js` update L16 (Open a role), L39 (a role), L40 (Hiring set-up) and the screen entries `hiring`, `hiringrole`, `hiringsetup`; add short answers for: "How do I set exchange rates?", "How do I open a role for any country?", "Did my email reach the candidate?", "How do I merge the same person?". Run `docs/tutorial_poc/author/tools/gen_learn_data.py`, then with `--check`. Never edit a generated file by hand.

## B. The careers page: colours and layout from a screen

The client asked for access to change the careers page's format and colours THEMSELVES. They did not ask for a new design. An administrator must do all of it from the Payobook screens.

Facts: `rize_website` holds the templates (`views/careers_templates.xml`, `views/frame_templates.xml`), the style tokens (`static/src/scss/rize.scss:9-17`, `careers.scss:12-18`) and the controller (`controllers/careers.py`). Nothing can be changed from a screen today. Traps written in the comments there: the stock advert check, and never a bare `min()` or `max()` with mixed units in Sass. That module is for one client; the setting must be a shared product feature, so other clients' job pages can use it too.

Build:
1. In `pb_hiring`, a "Careers page" card in Hiring set-up (talent lead and above), opening a guided page after `docs/design/GUIDED_STUDIO_STANDARD.md`: choices on the left, a live preview on the right (desktop and phone switch), one page, no steps.
2. Choices, all per company: logo; banner photo and heading and one line under it; main colour, button colour, background (six ready sets plus own colours); corner style (square, soft, round); font (four from fonts already shipped with the product, nothing loaded from outside); list layout (rows, cards, or grouped by team); which facts show on a card (place, team, type, date); which filters show; a short "About us" block with text and a photo; up to three footer links.
3. Own colours are checked for contrast as they are picked. Too weak: say "This text will be hard to read" and offer "Use the nearest readable colour". Text colours are worked out by the product, so nobody can publish unreadable text.
4. Work on a draft: "Save draft", "See it as a visitor" (private link for signed-in staff), "Put it live", and "Go back to the version before" with the last ten versions, who and when. Until somebody puts something live, today's page stays exactly the same, for every client.
5. Values reach the page as CSS custom properties on the page's root, written by the server from checked values only (hex colours, fixed lists, plain text). No free CSS, HTML or script. Uploaded images: png, jpg, webp, 5 MB at most, resized; no svg.
6. `rize_website` reads the same values, its current look being the starting set. The plain job pages other clients use read them as well. Candidates' pages after the list (job page, application form, thank-you page) follow the same colours and font.
7. Texts in English, Vietnamese and Indonesian, each with its own box; an empty one falls back to English.

## C. Leftovers from the screen walks
- Managers' request page: "The role", "Why is the role needed?" and its choices are plain text in `views/request_pages.xml:110,167` and raw tuples from `hiring_common.py:154` (`controllers/request_pages.py:117`): translate them in vi and id like the lines beside them. Check the whole page for others.
- The date on the public job page in the visitor's language.
- Dark mode on the board: column titles, "applied today" and the "First look" chip measure 2.9 to 3.2:1. Bring them to 4.5:1.
- "Before they join" card in Hiring set-up shows raw "{manager}" and "{name}": write "the manager", "the new person".
- Offer screen at 390 px: step tiles are cut off and the status badge wraps on three lines.

Tests: `test_careers_look.py` (tag `rizecall_p5`): nothing set means the same page as today; another company's values never show; bad colours, lists, links and files refused; draft not visible to a visitor; live, back to the version before; contrast rule; three languages. A static test that every field label of "Open a role" has help in the manifest. Both `.po` files with comment lines. The vendor's name nowhere.

You cannot reach the database. Same checks as before. Do not commit, push, deploy or start agents. Report in 400 words at most.
