# RIZECALL P6A: careers page sections (data, checks, public pages)

Read `RIZECALL_LEDGER.md` first; its rules and lessons (RL4, RL5, RL6) bind you. This is part A of two. Part B (the editor screen and the links to it) follows in another brief; do not build the editor here, but keep `careers_editor()` and `careers_save()` working with the new shape so part B only changes the screen.

The owner approved the mock-up `docs/design/careers-page-editor-poc.html` (copy in this folder: `P6_MOCKUP.html`). Open it and read its `B` array: it is the list of sections, their fields and their options. The mock-up wins on what a section holds; this brief wins on how it is stored and checked.

## Facts (verified, do not work these out again)

- `pb_hiring/models/careers_look.py`: `defaults()` (line 33), `checked()` closed schema (107), `colour_tokens()`, `present()` (163), model `pb.hiring.careers.version` (no ACL, JSON `content`), `_careers_page()`, `careers_editor()`, `careers_save()` (draft, publish, restore; 12 versions kept).
- `pb_hiring/controllers/application.py`: `_careers()` (162), `jobs()` (175) builds `rows` and renders `pb_hiring.careers_list`; `careers_sample()` (131) renders the editor's preview; `pb_hiring_apply_submit` (429) is the public application POST with its spam and rate protections (`_pb_hiring_touch`, the opened-time check).
- `pb_hiring/views/careers_templates.xml`: `careers_list`, `careers_about`, `careers_links`, `careers_detail`. `pb_hiring/static/src/scss/careers_page.scss` holds the public styles, driven by `--pc-*` custom properties.
- `rize_website` has its own drawn page (`views/careers_templates.xml`, `controllers/careers.py`, `careers_look.py` for its starting values) and calls `pb_hiring.careers_about` and `careers_links`.
- The company's own talent pool is made by the method at `pb_hiring/models/hr_applicant_ext.py:142`.
- Until a company puts something live, `_careers_page()` returns False and the page is exactly the page of today. This must stay true. No database on the server has a saved look today, but stored content of the old shape must still open and render the same as before.

## What to build

### 1. Stored shape
Keep one closed JSON schema, checked by `checked()`. Add an `upgrade(content)` function that turns stored content of the old shape into the new one (new keys get their defaults) and call it wherever stored content is read, so old drafts and versions keep working. The default values must draw the same page as today: order `banner, roles, about, footer`, nothing new switched on.

New keys:
- Page style: `buttons` (`corners` | `pill`), `head` (`normal` | `large`), `gap` (`tight` | `comfortable` | `airy`), `bands` (bool, tint every second section), `menu` (bool: a strip with the logo and links that jump to the About and Open roles sections of this page).
- Banner: `banner_look` (`colour` | `photo` | `side`), `banner_align` (`left` | `centre`), `banner_height` (`short` | `medium` | `tall`), `banner_button` (texts; empty hides the button; it jumps to the roles list).
- Open roles: `roles_title` (texts), `sort` (`newest` | `team` | `place`), `mark_new` (bool: roles published in the last 7 days show "New"), `per_page` (10 | 20 | 0 for all), `empty` (texts shown when there are no roles).
- About us: `about_title` (texts), `about_side` (`left` | `right` | `none`).
- Footer: `social`: a dict with exactly `linkedin, facebook, instagram, youtube, tiktok`, each empty or an `https://` address whose host is that service's own domain (or a subdomain).
- `order`: the sections on the page, top to bottom. Allowed ids: `notice, banner, stats, about, benefits, gallery, quotes, video, steps, roles, places, faq, pool, footer`. No repeats. `roles` and `footer` are always present, `footer` is last, `notice` is first when present. A section not in `order` is hidden but keeps its content.
- `blocks`: content of the new sections, a dict with exactly these keys:
  - `notice`: `text` (texts, 160).
  - `stats`: up to 4 items of `number` (plain text, 12) and `label` (texts, 40).
  - `benefits`: `title` (texts, 80), up to 6 items of `title` (texts, 60) and `text` (texts, 140).
  - `gallery`: `title`, `look` (`mosaic` | `row`), up to 6 photos (same image rules as today, largest side 1280).
  - `quotes`: `title`, up to 3 items of `quote` (texts, 240) and `who` (texts, 80).
  - `video`: `title`, `url`: empty, or an `https://` YouTube (`youtube.com`, `youtu.be`) or Vimeo (`vimeo.com`) address from which you extract the video id with a strict pattern. Store only what was checked.
  - `steps`: `title`, up to 5 items of `title` (60) and `text` (140).
  - `places`: `title`, up to 6 items of `title` (60) and `text` (140).
  - `faq`: `title`, up to 8 items of `q` (160) and `a` (600).
  - `pool`: `title`, `text` (300), `button` (40).
- `styles`: a dict, keys only from the allowed ids except `notice, banner, footer`. Each value has exactly `bg` (`page` | `white` | `tint` | `main` | `dark` | `own`), `colour` (hex, used when `bg` is `own`), `align` (`left` | `centre`), `gap` (`page` | `tight` | `comfortable` | `airy`), `head` (`page` | `normal` | `large`). A missing key means the page style. `pool` starts with `bg: main, align: centre`.

"texts" means the existing `_texts()` shape: `en`, `vi`, `id`, plain text, the given limit. Keep the rule that English is required where something is shown. Every list and every length is capped. Unknown keys are refused. Images already re-encoded are reused unchanged, as today (compare against the previous content at the same place).

Size: all photos of one version together stay under 6 MB after re-encoding, or the save is refused with an easy sentence.

### 2. Colours of one section
The product works out every text colour; a user never picks a text colour. For a section with its own background, compute on the server, from checked values only: the background, the text colour (black or white, whichever reads better), the heading colour (the main colour when it has 4.5:1 on that background, otherwise the text colour), the button colour (the button colour when it has 3:1 on that background, otherwise the text colour) and the button's text colour. Emit them as `--pc-*` custom properties in that section's `style` attribute, built only from hex values and fixed lists, exactly like `present()` does today. Add these pairs to the contrast test. Publishing is refused when any pair is below 4.5:1 for text.

### 3. Public pages
- Draw the sections in `order`, each as its own template in `pb_hiring/views/careers_templates.xml`, with styles in `careers_page.scss`. One `<section>` each, a real heading level, images with empty `alt` unless they carry meaning, lists as lists. Phone width 390: no sideways scrolling, grids fall to one or two columns.
- `faq` uses `<details>`/`<summary>` (no script).
- `video` draws a button with the title. A small public script (new file, added to the frontend bundle) swaps it for the player on press: `https://www.youtube-nocookie.com/embed/<id>` or `https://player.vimeo.com/video/<id>`, built from the checked id only. Nothing loads from outside before the press. The editor preview (a sandboxed frame without scripts) shows the button only.
- `roles`: apply `sort`, `mark_new`, `per_page`, `roles_title`, `empty`. Keep the old numeric filter links and paging working.
- `rize_website`: its drawn banner stays the banner and its drawn list stays the roles list. Draw the other sections with the shared templates at their place in `order`, before or after the list. Its starting values stay in `rize_website/careers_look.py`. With nothing put live, its page stays as it is today.
- The job page, the application form and the thank-you page keep following the page colours and font as today. Sections appear on the list page only.

### 4. "No role for you yet?"
A visitor leaves their name, email, an optional phone and message, and a CV file, with the consent line the application form already uses.
- A public POST route beside `pb_hiring_apply_submit`, with the same protections it has (read them and reuse them, do not weaken any): CSRF, the opened-time check, the per-address limits, file type and size checks for the CV.
- It makes one application with no role, in the company of the website, placed in that company's own talent pool through the existing method, marked with a source that says it came from the careers page. It must show in Hiring where pool people already show (`facade_p4.py:934`). The person gets the same thank-you page style; no email is required to work (outgoing email is off on some systems; never fail because of it).
- Only available when the section is on the live page of that company. In a draft preview the form is drawn but sending is refused, like the application form does in preview.
- Tests: wrong company never receives it; the limits hold; a bad file is refused; nothing is created in preview.

### 5. Editor contract for part B
`careers_editor()` returns the upgraded values plus what the screen needs to draw choices without hard-coding them: the allowed section ids in their default order, which ones are fixed, the limits (items, lengths), the option lists. `careers_sample()` renders the new sections in the preview with example content. Leave `careers_editor.js` and `careers_editor.xml` working: they may ignore the new keys but must pass them back unchanged on save.

## Rules that are easy to miss
- The vendor's name never appears in anything a user sees. Very easy English, short sentences. Shared screens serve every client: no client name, country or currency in shared code.
- No free CSS, HTML or script from a user ever reaches a page. No user text inside a `style` attribute.
- Gates on the server first. `sudo()` only for named, commented reads or writes.
- Vietnamese and Indonesian entries for every new visible string in `pb_hiring/i18n/vi_VN.po` and `id_ID.po`, following ledger rule 5 (and `rize_website/i18n` if you add strings there).
- QWeb refuses `t-field` on `dd`, `li`, `tr`, `td`. Never a bare Sass `min()`/`max()` with mixed units.
- Bump versions: `pb_hiring` to `19.0.2.49.0`, `rize_website` to `19.0.1.7.0`.

## Tests
`pb_hiring/tests/test_careers_sections.py`, tag `rizecall_p6`, and extend `test_careers_look.py` where its cases change: defaults draw the page of today; old stored content upgrades and renders; every new key refuses bad values, unknown keys, too many items, too long text, bad hosts for social and video; order rules; section colours and the contrast pairs; each section renders on the list page (render every template, RL5); another company's values never show; the pool route cases above; three languages with fallback to English. Keep every existing test of `test_careers_look.py` passing or change it with a reason in your report.

You cannot reach a database. Check Python with `python3 -m py_compile`, XML with a parser, `.po` files with `msgfmt -c` if it is there. Do not commit, push, deploy, connect to any server or start other agents.

Report in 400 words at most: files changed, the final stored shape (short), what you checked, anything left open, anything in this brief you decided differently and why.
