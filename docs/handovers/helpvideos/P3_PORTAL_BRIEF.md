# P3 brief: help videos inside My Payobook (employee pages)

Owner approved on 27 Dec 2026 (Sydney): a "Show me how" link on each employee page and a Help videos page under More.
You build the code. You do not commit, push, deploy, start the app or touch a database. The orchestrator runs
and tests it locally and sends failures back to this session.

Read first (do not work these out again): `HELPVIDEOS_PROGRAM.md`, `HELPVIDEOS_FACTS.md`, `HELPVIDEOS_LEDGER.md`
in this folder; `tools/help-video/README.md`, `tools/help-video/catalog.js`; the repo `AGENTS.md` section
"Payobook UI standard"; how `pb_me_portal` builds its page header, its More menu and its phone bottom bar; how
`pb_me_portal` and `pb_ess_workforce` ship `i18n/vi_VN.po` and `i18n/id_ID.po`.

## Hard rules

- **White-label: the word "Odoo" never appears in anything a person can see or hear** (labels, help, errors,
  page titles, translations). Technical identifiers (`from odoo import`, ids) stay as they are.
- All visible text in very easy English, short sentences, with Vietnamese and Indonesian translations in the
  module's `i18n` files. Follow the three loading rules the other modules' `.po` files follow.
- No video file, password or customer data in the repo. Never xpath into a stock template (F-LOCAL).
- Reuse the My Payobook look: Inter, the existing colour tokens, buttons, cards. Text contrast 4.5:1 or better,
  visible keyboard focus, touch targets 44 px, no sideways scroll at 390 px.
- The feature must be invisible when no video files are present, so a release without the files changes nothing.

## What to build: new module `pb_help_videos` (depends on `pb_me_portal`)

1. **Catalogue**: `pb_help_videos/data/catalog.json`, text only. One entry per video: `key`, `group`, `role`
   (`employee` for all current ones), `shape` (`tall`), `pages` (the `/my/...` paths it belongs to, without language
   prefix), and per language (`en`, `vi`, `id`): `title`, `seconds`, `phrases` (search words). Add
   `tools/help-video/export-catalog.js` that writes this file from `tools/help-video/out/catalog.json` and the case
   files, skipping parked cases. The orchestrator will run it; also hand-write a first version from the case files
   so the module works before that.
2. **Media folder** outside the repo: system parameter `pb_help_videos.media_dir`; when empty use
   `<data_dir>/help-videos`. Layout `<key>/<lang>.mp4` and `<key>/<lang>.vtt`. Add
   `tools/help-video/export-media.sh <target dir>` that copies the voiced recordings and subtitle files from
   `tools/help-video/out/` into that layout.
3. **Media route** `/my/help-videos/media/<key>/<lang>.<ext>`: signed-in people only (portal and internal),
   `key` and `lang` must be in the catalogue, `ext` only `mp4` or `vtt`, no path from the request ever joins the
   folder path unchecked, byte-range requests work (phones need them to seek), private cache headers. Missing
   language falls back to `en`; missing file gives 404.
4. **Which videos exist**: a small cached check of the folder (refresh at most once a minute). A video with no
   file for `en` does not exist for the screens below.
5. **"Show me how" link** in the header area of every `/my` page that has at least one existing video in the
   catalogue for its path. Label "Show me how", with the length ("41 s"). It opens the player with that page's
   first video; when the page has more videos, list the others under the player ("More for this page").
   Use the page hook the portal already offers for its header; if none fits, add one small generic hook in
   `pb_me_portal` and say so in the report.
6. **Help videos page** `/my/help-videos`, linked from More (and wherever More lists its pages): groups in
   catalogue order, each row = play mark, title, length; a search box that filters as you type over titles and
   phrases; a friendly empty state for no match. The whole page is hidden from More when no video exists.
7. **Player**: one shared component. On a phone a sheet that slides up; on a wide screen a centred dialog.
   `<video controls playsinline preload="metadata">` plus a `<track kind="captions">` in the page language, shown by
   default. Title on top, Close button, Escape closes, focus stays inside while open and returns to the link after,
   playback stops on close, respects reduced motion. Tall videos must fit the screen height without scrolling.
8. **Language**: the page language picks the video (`en_US` → `en`, `vi_VN` → `vi`, `id_ID` → `id`, anything else `en`).
9. **Tests** (Python, runnable with the normal test runner): catalogue loads and every entry is well formed; page
   matching with and without a language prefix; the route refuses unknown keys, bad extensions, `..` and encoded
   slashes, and anonymous visitors; fallback to `en`; nothing is shown when the folder is empty.

## Not in this job

The "New here?" card on Home, videos in PayAI answers, anything in the back office. Design so they can be added
later from the same catalogue (keep `role` and `shape`).

## Report

Write `docs/handovers/helpvideos/P3_PORTAL_REPORT.md`: files added or changed, any change outside the new module
and why, how to try it by hand (URLs), what you could not verify without a running app, and every user-visible
string you added with its vi and id translation. Write open questions to `P3_PORTAL_NEEDS.md`.
