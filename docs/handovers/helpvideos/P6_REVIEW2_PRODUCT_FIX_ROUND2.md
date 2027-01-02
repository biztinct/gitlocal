# HELPVIDEOS — second-review product fixes, round 2 (findings from an independent code review)

Same rules as P6_REVIEW2_PRODUCT_FIX_BRIEF.md (no commit/push/deploy, do not touch tools/help-video/, white-label rule: never
"Odoo" in a user-visible string, targeted translation migrations only, bump versions, keep tests in step).

Must fix
1. pb_timeoff/models/leave_calendar_mine.py (~line 421): `self.env.lang.startswith('vi')` crashes when no language is set
   (existing tests in pb_timeoff/tests/test_portal3_leave_calendar.py call page() without a language). Use
   `(self.env.lang or '')`; same in pb_timeoff/views/portal_leave_calendar.xml (~line 162) or return the short weekday labels
   from the model so the template needs no language check.
2. pb_leave_setup/models/ess_workforce.py (~lines 19, 63, 76-78, 113-123) overrides get_my_leave and rebuilds balance_label /
   used_label and "earned so far", "Next: …", "not earned yet", pending labels with its own `_num` ({:g}), always a decimal
   point — this undoes P10 for leave kinds with run-out days or next-year reservations. Use the shared leave number formatter
   everywhere, bump pb_leave_setup, add a test with an expired allocation in vi.

Smaller (fix all)
3. pb_me_portal/models/pb_me_home.py (~475): greeting short name — if BOTH the first and the last word are in the family-name
   list (Mai, Hà, Lâm, Thái, Dương are also given names), keep the full name.
4. pb_new_hire/models/studio_welcome.py (~487, 534): joiner steps are always answered through a separate per-task form link,
   whatever the sign-in choice. Keep link wording in all modes but make it distinct from the welcome link (e.g. "by a separate
   form link"), so the review list no longer contradicts "no welcome link is sent". Update the test.
5. pb_me_portal/models/pb_me_home.py (~800-809): the "missing day" link only ever points at Home's own week. Keep it simple:
   leave the behaviour as it is, make the test honest (no mock days outside the requested week), and record in the report that
   P8's link is "explicit week", not a behaviour change.
6. Lessons still name the old button: pb_learn/static/content/learn_content.json (search "Apply for" / "Đăng ký thay") and
   pb_learn/static/src/engine/screens.js (~2636). Update to the real label and bump pb_learn. Vietnamese label: use
   "Đăng ký nghỉ thay" so "on someone's behalf" is kept (and use the same in pb_timeoff's translation).
   CAUTION: pb_learn content has a generator that can wipe hand edits — edit the lesson SOURCE the module's README/generator
   names if there is one, and say in the report which file is the source.
7. Terms still mixed: pb_payruns/i18n/vi_VN.po still has "gói lương" for pay scheme (use "Chế độ lương"/"chế độ lương");
   pb_me_portal/i18n/id_ID.po still has "manajer" (use "atasan") and "SDM" (use "HR"). Correct them, with targeted migration
   entries for those stored in views (extend the migrations you already added for these versions; do not add a second version).
8. pb_me_expense (models/expense_claim.py ~48, me_expense.py ~472): "Waiting approval" → "Waiting for approval", translations
   in step, bump version.

Append a "Round 2" section to docs/handovers/helpvideos/P6_REVIEW2_PRODUCT_FIX_REPORT.md.
