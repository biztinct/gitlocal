# P2 fix brief (after four independent reviews, 26 Dec 2026)

Twenty cases record and pass in en, vi, id. Reviewers read the scripts and looked at one frame per step in each
language. Do ONLY the section for your role. Same rules as your original brief: no commits, no pushes, no other agents,
no product-module edits, your own files only, `node --check` (or `python3 -m py_compile`) on what you touch, never the
word "Odoo" in any text a user can see or hear. Final message: at most 200 words, what changed per file and anything
the orchestrator must verify by running.

Rule for every case author: a caption that names a button or page uses the label that is REALLY on that screen in
that language, even if the product left it in English or translated it badly (product faults are reported separately,
do not paper over them). When a caption says "tap X", X must be on screen with the orange highlight on it for at least
one second before the tap, fully visible (not under the bottom bar, not behind a toast). Use `kit.scrollTo` first.

## KIT (kit.js, run.js, catalog.js, config.js, reset.sh, hvpg.sh, README.md, seed/README.md text about commands)
1. "No server or page errors" must also fail on JSON-RPC errors (HTTP 200 with an `error` member in a JSON body from
   same-origin XHR/fetch) and must watch pages opened in a new tab or popup of the same context.
2. Sign-in on camera: when `meta.recordSignIn === true`, recording starts on the sign-in page and the kit types the
   login and password visibly (the password field stays masked) while the caption `meta.intro` ({en, vi, id}) is shown
   and spoken from time 0, held for its spoken length. Without the flag nothing changes (recording starts after sign-in).
3. Parked cases: `meta.parked = '<reason>'`. `node run.js all` skips them and lists them at the end; running one by
   name still works; `catalog.js` marks them `parked` with the reason.
4. Console lines and the end table print `PASS (1 unchecked)` when `run.json.unchecked` is not empty.
5. `kit.tap(locator)`: scroll into view, show the highlight and tap ring on the target for at least 1.0 s, then tap.
   If it already does, confirm in your report with the line numbers.
6. `hvpg.sh`: clear PGHOSTADDR, PGSERVICE, PGDATABASE, PGUSER like reset.sh. README.md and seed/README.md: every
   command that touches the practice databases (seed run, snapshot refresh `dropdb hv_seeded; createdb -T hv_demo
   hv_seeded`, app start) must name the private engine (PGHOST=127.0.0.1 PGPORT=5544, `--db_host=127.0.0.1
   --db_port=5544 --db_user=$USER`); say plainly that the shared Postgres copy of hv_seeded is stale and unused.
7. `run.js all` refreshes `out/catalog.json` at the end.

## SEED (seed/seed.py)
1. Holidays page (`leave.holidays-and-who-is-away`): Lan sees other demo companies' test holidays ("DEMO P6 walk
   Vietnam day", "DEMO P6 One none", "DEMO P7 Founders day", "DEMO S4 Company day"). Read how the page picks holidays
   (company, country, calendar) and make the practice people see only the practice company's own holidays plus real
   public ones, changing the practice company's own records where possible. Say what you changed in other records.
2. Tax sheet (`pay.see-your-tax`): the "Gross" box shows 0 while the deduction boxes show amounts. Read how the tax
   sheet computes Gross and seed the payslips so it shows the true gross; if it is a product fault that data cannot
   fix, say exactly why with file and line.
3. Give Vietnamese and Indonesian text to every seeded value that still shows in English on those screens where the
   field is translatable: the holiday name, the handbook title and summary, the HR question and reply (if the fields
   cannot hold translations, say so), the department name.

## CASES A (your six files)
- `start.sign-in-and-home`: use the kit's new `meta.recordSignIn = true` and `meta.intro` for the sign-in sentence, so
  the video opens on the sign-in page; step 4's highlight is cut by the bottom bar: scroll the target into view.
  Greeting check: compare the whole given name the seed defines, not any part of the name; if the Vietnamese screen
  greets by family name, keep the check true to the screen and list it as a product finding.
- `answers.ask-hr`: show and highlight the Ask HR entry before the form opens; make sure typing finishes inside its
  step; after sending, wait until the confirmation toast has gone before highlighting "All my questions" (the toast
  covers it); the Vietnamese recording has one blank frame during step 4: wait for the page to render before the caption.
- `answers.read-policies`: the last caption says the guide opens in a new tab but the video never shows it. Do not
  claim what is not shown: end on the highlighted Read button with a caption like "Tap Read to open the guide", keep
  the check that the PDF answers.
- `start.put-on-your-phone`: the step that says "in More" shows Home, and the "Put on home screen" entry is never
  visible: open More, scroll to that entry and highlight it. Read its three lines in the check.
- `start.turn-on-alerts`: add `meta.parked = 'needs a real push service; the practice copy has none'`.

## CASES B (your six files)
- `leave.holidays-and-who-is-away`: Indonesian caption says "Hari libur nasional" but the screen says "Public
  holidays"; use what the screen shows per language (check the .po: if the label has no Indonesian text, the screen is
  English). The last highlight cuts across Mai's dates: box the whole row. The date check compares the day number
  only: compare the full date.
- `leave.ask-for-half-a-day`: when the caption says Afternoon the boxed field still shows Full day: choose first, then
  highlight the chosen value.
- `leave.withdraw-a-request`: highlight Withdraw before tapping it.
- `leave.see-days-left`: the check finds the two cards by the pending line and never reads their names: identify them
  by leave type (data attribute or seeded name per language).
- Status checks in see-where-your-request-is, withdraw-a-request, ask-for-half-a-day: keep the class check and also
  compare the status words per language with the module's .po text.
- Better lines: `leave.see-where-your-request-is` vi "Nhãn bên cạnh đơn cho biết đơn đang chờ duyệt." id "Label di
  samping permintaan ini berarti masih menunggu persetujuan."

## CASES C (your six files plus pay.open-your-payslip.js and time.fix-a-clock-time.js)
- `pay.see-your-tax`: the table is scrolled sideways when the caption says to look across each row, so the pay period
  column is hidden: show the row from its first column. vi "Số ở trên là tổng thuế của năm đang xem." id "Angka di
  atas adalah total pajak tahun itu."
- `pay.open-your-payslip` and `pay.understand-your-payslip`: "Show amounts" must be visible and highlighted before it
  is tapped; highlight Download PDF. English caption says "base salary", the screen says "Basic salary". Indonesian:
  "tunjangan makan".
- `time.fix-a-clock-time`: step 1 talks about Home and Needs you but the picture is already the timesheet: stay on
  Home with the line highlighted, then tap. Highlight the whole time group, not one empty minute box. The caption at
  about line 142 has three sentences: make it two short ones. vi line 67: "Đây là bảng chấm công của bạn."
- `time.ask-for-overtime`: fill the hours before the caption about them ends; the result table is clipped and the
  date is hidden: scroll it so the date and status show. The screen shows the status word "Submitted" (also on
  Vietnamese and Indonesian screens): the caption must not say something the screen does not show; say the request is
  sent and point at the row. Add a check on the status text.
- `time.clock-in-and-out`: highlight the Clock out button itself, not the whole timer; vi and id step 2 should name
  the page label as shown.
- `time.read-your-timesheet`: line 44 is too long: use the three card names (Scheduled, Worked, Difference / Theo
  lịch, Đã làm, Chênh lệch / Terjadwal, Bekerja, Selisih; confirm them in the .po files).
- `time.see-and-confirm-shifts`: vi step 4 "Chạm Xác nhận cả tuần để xác nhận cả năm ca." (confirm the button label).
