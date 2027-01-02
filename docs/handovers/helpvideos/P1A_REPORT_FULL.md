# P1A recorder report

Reworked `config.js`, `kit.js`, `run.js` and `cases/common.js` for local Payobook practice recordings. Added `captions.js`, `catalog.js`, `cases/leave.ask-for-days-off.js`, `test/captions.js` and `README.md`. Removed `combine.js`, `sheet.py`, `rpc.py`, `scout_shots.js` and `cases/EXAMPLE-01.js`.

## Checks

1. PASS. `node --check` accepted all eight JavaScript files outside dependencies.
2. PASS. Node loaded `kit.js` without launching a browser.
3. PASS. `node tools/help-video/catalog.js` wrote the leave entry with two unrecorded screen languages and five subtitle filenames.
4. PASS. `node tools/help-video/test/captions.js` verified WebVTT timing, placement, escaping, language selection and minimum waits.
5. PASS. The case-insensitive brand search matched only the guard in `config.js`.

Synthetic clips passed H.264, yuv420p, 25 fps, square pixels, both sizes, fast start, video-only streams and failure naming. Simulations verified the seven caption sets, four checks, language resets and exit codes. Temporary media removed.

## Selectors

- `pb_me_portal_website/views/pbme_chrome.xml` 59–62 renders `nav.o_pbme_appbar a[href$="/my/work/leave"]`.
- `pb_ess_workforce/views/portal_templates.xml` 390–395 supplies `.pbme-tile`, `.pbme-tile-l` and `.pbme-tile-v`. Lines 414–423 supply `.pbew-lvlist [data-pbew-leave]`, `.pbew-lv-type`, `.pbew-lv-when` and `.pbme-badge--confirm`.
- Lines 499–536 supply `#pbew-ask`, `[data-pbew-leave-form]`, `type_id` radio labels, `.pbew-kc-n`, `date_from` and `date_to`. Lines 585–590 and 629 supply `[data-pbew-preview]`, `[data-pbew-err]`, `.pbew-big b[data-pbew-v="left_after"]` and `[data-pbew-send]`. The interaction marks pending previews `.is-stale`.

## Open

The orchestrator still needs to verify sign-in, language selection and both real recordings. Restore the seed between languages. The 4–6 January 2027 request may fall outside the 2026 allocation. Confirm coverage before recording. The required nine-to-six check remains intact.
