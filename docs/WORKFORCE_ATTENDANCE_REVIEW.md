# Check attendance before each pay period closes

Use the company switcher to choose the employer. An attendance manager or system administrator can change attendance settings. Use a person with roster publishing rights for the roster steps. Check the working dates in the employee's local time.

## When someone starts or changes shifts

1. Open **Workforce → Timesheets → Attendance & hours → Time clocks**. Check that the clock number identifies the right employee. Check a recent clock-in and clock-out. Keep the original punches. If two people could own the same number, ask HR to identify the right person.
2. Open **Workforce → Settings → Set up Workforce → Who works what**. Search for the person, tick their name and choose **Give a working week**. Check the first day, working days, shift and rest days. Check existing assignments before saving. Use **One-off shift** for a temporary change. A working week can repeat even when the current published roster ends.
3. Open **Workforce → Settings → Overtime rules → Employee groups and dated arrangements**. Choose **Search**. Check the group and start date. Use **Add arrangement** or **Edit**, then **Save employee setting**. Set any approved shorter paid day, early work or probation separately. Avoid overlapping dates.
4. Open **Workforce → Roster → Roster board**. Check the first day and a rest day. Use **Patterns → Make drafts** to fill a new period. Check the people, dates, leave and holidays before choosing **Publish**. Check the last published date every week. **Set up Workforce → Check and go live → Publish more weeks** also lets a manager extend the roster.

## When the overtime rule changes

Open **Workforce → Settings → Overtime rules**. Check **Use from** and every staff group, including temporary groups. A group can follow the same rule as another group without moving any employees. In a company with several groups, assign each new hire a group.

For example, if only complete half hours count, select **Count full blocks** and enter **30** in **Minutes in each full block**. A shift ending at 16:30 earns two hours of overtime at 18:54 and two and a half at 19:00, assuming all the extra time qualifies. Check the result in the preview. Also test an early arrival, a late finish and a shift that crosses an unpaid break after midnight.

Choose **Save and activate** once the examples are correct. **Attendance updates** shows progress for past roster dates from the start date. Wait for **Waiting** to reach zero for the affected dates. Check **Needs review** separately. Submitted or approved overtime and closed days stay protected.

## When a person taps twice

Open **Workforce → Timesheets → Attendance & hours → Time clocks → How punches become days**. Check **Taps closer than this count once**. With two minutes selected, clock-outs at 20:35:58 and 20:36:00 represent the same end of a shift when matching shifts automatically. The last clock-out stays on the record. A tap at 20:37:58 is exactly two minutes after the first and needs a separate check. Set the value to zero only if every tap should count separately.

Two taps at arrival alone do not prove a complete shift. Check the previous night and the following morning. Keep the original records and confirm any missing time with the supervisor.

## When hours are missing

| What you see | What to check |
| --- | --- |
| No punches | Check the source download and the connector's last contact. Check leave, holidays and the employee's start date. A blank day alone does not prove absence. |
| One punch or an early morning punch | Check the previous shift and the following morning first. Request a correction if a punch really is missing. Never supply a guessed time. |
| Punches without a published roster | Check the employee's assignment and actual shift. Add or publish the confirmed date on the roster board. A later working week does not fill older gaps. |
| Several possible shifts | Compare the punches with the workshop log. Confirm the matching shift only when the evidence is clear. Check that the next day's arrival stays on the next shift. |
| Holiday or rest day | Check the calendar and the type of day on that roster entry. A worked holiday and a paid holiday off have different records. |
| An approved or closed day | Follow the company's reopening and approval process. Do not change a settled period just to clear a warning. |

For one published day, open **Overtime rules → Check and recalculate open attendance**. Set **From** and **To**, enter an employee name or code and select **Show attendance**. Choose **Recalculate** to try the rules again. Choose **Use this shift and calculate** only if a supervisor has confirmed the shift.

For multiple corrected days, open **Attendance updates → Days needing review → Check again after fixes**. Check the results in **Workforce → Timesheets → Attendance & hours → Hours grid**. Compare the first and last punches, unpaid breaks, payable hours and requested overtime. Resolve exceptions and obtain approvals before closing the period. A draft overtime request still needs approval.
