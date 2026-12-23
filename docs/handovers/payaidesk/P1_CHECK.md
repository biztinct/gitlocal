# P1 independent check (Opus, 22 Dec 2026) — verdict FIX FIRST (items 1 and 2)

1. MUST `pb_time_hub/static/src/js/time_hub.js:139-145`: the strip's Show keeps wiping the user's filters. Workforce
   keeps `timeArrival` (`pb_mission.js:307`, cleared only at :614) and remounts Time on each return
   (`pb_mission.xml:113-115`): after Show, pick another week, visit Overtime, return → week, department and person
   reset. Done: `this_week` applies once per press, with a test.
2. MUST `pb_time_hub/models/time_hub_learn.py:46-48`: "days" is wrong — the count is one row per person per problem
   ("9 days" over 6 calendar days; 1,000 people → "6005 days"). The screen says "9 to fix". Done: "entries".
3. SHOULD speed: the count adds ~30 queries (Guide: 2 without), ~2 s with 1,000 people; it runs with the drawer
   closed (`coach.js:511,641`) and field help waits for it. Done: load separately or on drawer open.
4. SHOULD `guide.scss:518,520`: `#C9C1EA`, `#4A3C9A` are new colours. Done: existing tokens.
Notes: count equals the screen's badge in 4 of 4 weeks, officer-gated, company-limited; the shared engine reads with
sudo as the screen does. pb_learn Python: the same 17 fail at base and with the change — P1 caused none. Node as
reported. pb_hub dependency: no cycle. JSON: beyond labels only L21 Exceptions step and sc_wftime change. No browser
walk by the checker. Rules clean.
