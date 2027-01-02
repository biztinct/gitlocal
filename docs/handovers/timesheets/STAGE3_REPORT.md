# Timesheets stage 3 — report

Not committed or deployed. Walk database `ts_s3_walk`. Detail: `STAGE3_DETAIL.md`.

**Works**
- **Day view drawer:** opens from a day tile or the keyboard. Totals, chips, search with "/", ←/→ day steps, rows that expand, person view, Fix on Exceptions. Empty, loading and error states. Focus stays inside; Esc returns to the tile.
- **One time format:** `07:30 AM` and `Mon 14 Dec` on the Timeline, day view, Hours grid, Exceptions, composer, Import, Time clocks, the Excel export and the portal Timesheet and Clock pages.
- **One zone rule:** each person's work zone, said once ("Ho Chi Minh City time (GMT+7)"). No stored punch moved.
- **Stage 1 leftovers:** contrast fixed (3.94→5.12, 2.37→4.76, 4.2→9.92); "Raised by" in the approvals inbox; three names, then "+N more".

**Zone rule:** 7 person-days show a different clock time, all for one demo person (her own zone and her work schedule zone differ). 0 days changed and 0 totals changed.

**Tests:** before, 743 tests with 17 failed and 6 errors. After, 757 tests (+14 new), with no new failures. Three old format tests updated. Vietnamese check passes.

**Chrome:** 1280, 1440 and 1920 px. No overflow or console errors. No 24-hour times, seconds, ISO dates or "Odoo".

**Speed:** a 400-person day takes about 1.3 s from click to rows.

**Design bar:** 7.5/10.

**Not done:**
- Vietnamese screens were not checked in Chrome.
- The portal fix form still uses typed times.
- The shift acknowledgement page and the portal leave and overtime pages keep their old dates.
- Fix on Exceptions filters to the week, not the single day.
- A login from another zone can change a person's zone.

**Modules:** pb_time_hub, pb_wf_kit, pb_attendance_flow, pb_hr_workforce, pb_clock, pb_ess_workforce, pb_filter_kit. Release after stage 2. Treat it as risky (shared styling kits).

## Fix round 1

Not committed or deployed. Brief: `STAGE3_FIX_BRIEF.md`. Walk database `ts_s3_walk` (upgraded; DEMO department "DEMO Zone check" added: 9 people, 14 Sep – 13 Dec 2026).

**The zone rule (N1, N2): the screen now shows what pay uses.**
- One order everywhere: the zone of the person's attendance rules, then their own zone, then their work schedule, then the company schedule, then UTC. A broken zone name means UTC, as in pay. `hr.attendance._pb_local_tz` is the one ladder; pb_attendance_policy puts the rules zone first. The CLOSE lock and the week entry use it too.
- Still different from pay in one case: pay reads the zone of the rules on each shift; screens read the person's current rules. They differ only when someone changes rules in the middle of a period. The Excel clock cells already use the shift's rules.
- Pay's "signed-in user's zone" step can never be reached: the person zone and the schedule zone are both required. "No zone" is only possible as an empty name.
- Excel (N2): clock taps are kept in UTC and read in each cell's own zone, so a tap can no longer drop out when the person's zone and the rules zone differ. Tested with a night shift and the Sydney daylight-saving night (3–4 Oct 2026).
- Speed: one rules lookup per batch. A 409-person day takes about 1.1 s on the server with 39 queries. Turning the rules lookup off saves about 0.1 s and no queries. The zone helper alone handles 2,800 person-days in 0.17 s with 4 queries.

**What changes for people (old code vs new, 14 Sep – 13 Dec 2026, same result on a base copy and on the walk copy):**

| Who | Days | Shown clock times | Day a punch belongs to | Hours | Exceptions | Pay |
|---|---|---|---|---|---|---|
| Person on Sydney rules, own zone Ho Chi Minh City | 68 | +3 h / +4 h (now Sydney, the pay zone) | same | same | same | same |
| Person with no rules, own zone Sydney, schedule Ho Chi Minh City | 69 | +3 h / +4 h (now Sydney, what pay falls back to) | same | same | same | same |
| Night shift and early shift people on Ho Chi Minh City rules, own zone Sydney / UTC | — | same | same | same | 36 false "missing punch" gone, 14 real ones shown (103 → 81) | same |
| Everyone else | — | same | same | same | same | same |

Pay: 36 pay rows compared, 0 different. The walk's own month (14 Dec – 10 Jan): only Dewi Anggraini (no rules, own zone Sydney, Jakarta schedule) shows +4 h on 7 days; nothing else changes.

**Others**
- N3: grey text in the day view now uses a darker grey. Its lowest text is 6.84:1 (was 4.41:1). The whole drawer's lowest is 4.76:1.
- N4: the first column heading ("Person" / "Day") is translatable: "Người" / "Ngày".
- N5: one date style through one formatter in the browser, including the week picker's month. Newer Chrome writes Vietnamese weekdays as "Thứ 2"; the server writes "Th 2". The browser now writes "Th 2" too, so "Th 2 28 thg 9" reads the same on every screen.
- N6: the day view follows "Needs review" / "With entries". Fri 2 Oct: the tile and the day both say 3 of 4 people clocked in (Needs review) and 8 of 9 (All).
- N7: Excel "Period: Mon 28 Sep 2026 to Sun 4 Oct 2026". The Excel file is English only, as before.
- N8: on a phone each row shows the full name, then "In" and "Out" times side by side, then the shift, the bar, hours and status. Nothing scrolls sideways.
- N9: a night shift's row shows "10:00 PM – 06:00 AM +1" ("Next day" on hover), and "· next day" when the row is open.
- Vietnamese: the minutes label "tôi" is now "ph" ("40ph"); "late this week" is now "đi muộn trong tuần này".
- Portal "Request a fix": the typed boxes are now three simple lists (hour, minutes, AM/PM) plus "Times are in Ho Chi Minh City time (GMT+7)". 07:30 AM / 04:30 PM was saved as 00:30 / 09:30 UTC. An hour with no AM/PM gives "Pick the hour and AM or PM for the clock-in time."

**Tests:** the ten suites, before: 645 tests, 23 old failures (17 failed, 6 errors). After: 655 tests (+10 new), the same 23 old failures by name, no new failures. Three of the new tests failed on the first run because of test setup mistakes. They were fixed. A rerun of the pb_time_hub, pb_wf_kit, pb_ess_workforce and pb_attendance_policy suites after the last change ran 280 tests: all new tests pass, and the 11 failures are all on the old list. One older test now expects the new Excel period line. Vietnamese check passes for the five modules with new words.

**Chrome:** 1440 and 390 px, English and Vietnamese, on the Timeline, day view (Sat 3 Oct, DEMO Zone check), Hours grid, Exceptions, Excel and the portal fix form. No overflow, no "Odoo", no ISO dates or seconds. The only console errors are the walk copy's missing logo and favicon files: they are missing from its file store, not caused by the code. Screenshots deleted.

**Found, not fixed (outside this brief):**
- On the Sydney daylight-saving night (3–4 Oct), the night shift is 7 real hours. The Sydney rules say normal hours end 8 hours after the start, so the day cannot be worked out: "Normal-hours boundary must be inside the shift." The day shows "No clock-in or clock-out" and 0 hours, even though the person tapped in and out. The Excel file lists the taps. The day view says "No clock records on this day", because it does not read connector taps that never became a clock record. Stage 2 / the attendance engine owns this.
- Filter counts on the Exceptions screen (Draft, Applied, Today… and "0") measure 1.82–2.42:1, and "More filters" measures 2.56:1. These are older filter-kit colours.
- Words still in English on Vietnamese Timesheets screens: Week / Fortnight / Month, Edit weekly entries, Download Excel / Preparing Excel…, All employees, With entries, "to review" / "days to review", Name A to Z / Z to A, Previous / Next period, Period total, Retry, Loading attendance…, Department, Job, Company, employees, Missing check-out, Show in each day, Scroll dates…, and the Timeline weekday headers Mon–Sun. Some older portal overtime and clock words are also untranslated.
- Other zone code outside Timesheets keeps its own order: `pb_today._tzinfo`, `pb_young_worker._emp_tz_name`, the time clock page's "today" (`pb_clock` clock_lens), and the empty day's zone line (company schedule).
- Walk copy: one DEMO fix request ("DEMO walk: picker check", DEMO Chi Le, Mon 14 Dec) was sent during the portal check.

**Modules (this round):** pb_hr_workforce 19.0.4.27.1, pb_attendance_policy 1.6.0, pb_close 1.4.0, pb_time_hub 1.8.1, pb_wf_kit 1.7.1, pb_attendance_flow 1.9.1, pb_ess_workforce 1.7.7. Stage 3's pb_clock 1.6.5 and pb_filter_kit 1.5.2 are unchanged. pb_attendance_policy and pb_close jump past stage 2's 1.5.3 and 1.3.4; keep the higher number when merging.
