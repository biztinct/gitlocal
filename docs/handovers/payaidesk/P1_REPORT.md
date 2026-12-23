# P1 report: the calmer Screen guide

Built as briefed. Nothing committed.

**Changed**
- `pb_learn`: `guide_panel.js`, `coach.js`, `guide.scss`, `learn_guide.py`, tests, regenerated content JSON.
- `pb_time_hub`: manifest (now depends on `pb_hub`), `learn_manifest.py`, `time_hub.js`, new `models/time_hub_learn.py`, tests.
- `data.js`; ledger traps T1-T8.

Upgrade both modules. No new stored fields or data files; versions not bumped.

**First round, Python:** 572 tests, 17 not passing; the checker found the same 17 at base.

**Check 2:** no strip and no row open gives zero solid buttons: nothing is chosen yet.

## Fix round 1
1. Show applies "this week, everybody, Exceptions" once per press. Returning, or reloading, keeps the person's choices.
2. Wording: "9 entries need fixing this week", "1 entry needs fixing this week"; "Tuần này có 9 mục cần sửa".
3. The count left the Guide call. Laziness is a per-provider flag (`right_now_lazy`), used by Time only; other screens are unchanged. It is read only while a Screen guide or Right now card is on screen. Slow or failed: no strip. So Time's opening card has no strip until then.
4. The two new colours are replaced with existing ones.

**Correction:** late in plus early out on one shift is ONE row, not two.

**Ran**
- Node: guide_tab 30, calm 138, calm2 109, guide_panel 131, field_help 221, library 107, plainwords_p2b 29 pass. lesson_panel 117 pass, 1 fails (also at base).
- Python, fresh copy, since dropped: all `pb_time_hub` plus the affected `pb_learn` classes, 139 tests; 2 fail, both also at base. Calm P1 and Time clocks classes pass.
- Headless Chrome: no count with the drawer closed or on the opening card. Show, change week and department, leave, return: kept. A new press applies again.

**Not run:** full `pb_learn` Python again; server clone; timing with 1,000 people; Guide switch off and a no-access login in the browser.

**Open**
- "Open field help" lists every tab's fields.
- Time has one walkthrough, hidden from anyone who cannot open Time off or Overtime.

**Self-score:** 8/10.
