# P1 light re-check (Opus, 23 Dec 2026): SHIP

All four fixes hold. No must-fix items.

**Should fix**
1. Stale strip, `coach.js:2254` (`rn.asked && !refresh`). With the drawer open I cleared one of two entries and returned to Time: tab badge 1, strip still "2 entries". Pressing Screen guide corrected it. Done: the count is read again on returning to Time.

**Notes**
2. The opening card says "6 fields" (every tab); the Hours grid card says "Fields (2)".
3. The second-mount test (`guide_tab.test.mjs` T5) uses a stand-in, not a mounted screen.

**Confirmed**
- Show, in Chrome: Show, previous week, Overtime, back: week kept. Department and person: code and node test only.
- Wording: right in EN and VI; the lesson does not quote it.
- Lazy count, in Chrome: none with the drawer closed or on the opening card, one when the guide card opened. Answers are stored per screen, so a late one cannot reach another (by code). Officer check first, then the screen's own count.
- Other six providers: unchanged, opening strip kept (code and node only).
- Time's opening card: greeting and choices, no strip. It had none before P1 either.
- Colours: all existing; `#4A3D96` is new to `guide.scss` only.
- Looked at 1440 px: "Time · Hours grid", one sentence, amber strip, one task, fold row, one solid button (Show). Card not clipped.
- Rules clean. Untracked: mock-up, these docs, two tests, `time_hub_learn.py`.

**Ran**
- Node: 7 suites pass; `lesson_panel` 1 known failure. `gen_learn_data.py --check` passes.
- Python, `pdesk_p1c2`: all `pb_time_hub` plus `TestGuide`, 110 tests, 0 failed. Database and screenshots removed.

**Not run:** phone width, Vietnamese on screen, slow or failed count in Chrome, full `pb_learn` Python.

**Verdict: SHIP**
