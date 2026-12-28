# Employee pages still needing work

## A4 · Public holidays can reveal another company's calendar

**Keep this issue open.** The employee page, its data and its translations belong to `pb_timeoff`. That module is outside the A brief. No access rules, holiday code or records were changed. The employee link on More does not control direct access to the page.

- `pb_timeoff/controllers/portal.py:75` calls `my_year`. In `pb_timeoff/models/pb_holidays.py:676`, that method starts with the all-company result from `year` at line 223. It moves the employee's calendar to the front and keeps other companies and countries. If the employee lookup fails, the full result can remain.
- `pb_timeoff/views/portal_holidays.xml:73` renders the headline and, at line 112, every returned column. Its text and the controller's translated terms need checking against the two language files in that module. Some entries exist. I could not verify why the recorded page stayed in English.
- The fix belongs in the employee reader. Resolve the employee from the signed-in account. Return only that employee's company and working calendar, including shared holidays for that company. The existing calendar filter is in `_column` at line 298. With no safe match or a failed lookup, return no holiday data. Check the next holiday, next year, home counter and subtitle too. Leave the authorised staff board unchanged. Review access to the separate all-company reader from an employee login.

### Two-company regression test for the owning module

Add this method to `TestTimeoff2P4` in `pb_timeoff/tests/test_timeoff2_p4.py`. It reuses the two companies and three work calendars created there. The existing test at line 314 checks the **first** column only. This checks **every** column. This test is supplied here because the module is out of scope. It has not been installed or run.

```python
def test_employee_holidays_only_show_their_work_calendar(self):
    board = self._H()
    day = self.wed.isoformat()
    board.add(self.company.id, 'Local day', day, country='VN')
    board.add(self.company.id, 'Other location', day, country='ID')
    board.add(self.solo.id, 'Other company', day)
    for user, country, expected in (
        (self.plain, 'VN', 'Local day'),
        (self.plain_id, 'ID', 'Other location'),
    ):
        reader = self.env['pb.holidays'].with_user(user).with_company(self.company)
        data = reader.my_year(self.wed.year)
        self.assertEqual([(c['company_id'], c['country_code']) for c in data['companies']],
                         [(self.company.id, country)])
        self.assertEqual([r['name'] for r in data['companies'][0]['rows']], [expected])
        self.assertEqual(data['next']['name'], expected)
        self.assertNotIn('Other company', str(data))
```

With the same employees, open **More → Public holidays** and the direct address `/my/holidays`. Test English, Vietnamese and Indonesian at 390 and 1280 px. Switch years, including a year with no local holiday. Check that the other company's name, holidays and totals never appear, even in the returned page source. Repeat with an unlinked account and a missing calendar.

## Checks for the coordinator

The A brief reserves the running app, database tests and Chrome review for the coordinator. A5 and A7 still need a screen-by-screen comparison with the recording. The separate leave calendar at `/my/leave-calendar` also belongs to `pb_timeoff`. It already requests local month and weekday names in `models/leave_calendar_mine.py:297,410`. If it still shows English, check the page language there. Native phone date controls follow the device and were left alone.

For A8 and A9, check real widths, keyboard focus, colour contrast and the last table column. For A11, check the exact recorded half-day choice as well as saved requests. No screenshot or browser measurement was made in this worktree.
