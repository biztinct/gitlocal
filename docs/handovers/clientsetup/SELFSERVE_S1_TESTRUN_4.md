# S1 — real test output after Task 2 round 2 (orchestrator's local database run, 18:51)

Upgrade: 0 errors. `TestStartPack`: 48 tests, 45 passed, 3 errors, one cause.

## ERROR test_11_cached_formulas_long_cells_and_dates, test_11_calendar_text_dates, test_11_not_used_is_checked_only_for_credentials

    File ".../pb_client_setup/models/start_files.py", line 335, in _date_problem
      value=value, first=format_date(first, 'd MMMM', locale=env.lang),
    File ".../babel/dates.py", line 368, in get_month_names
      return Locale.parse(locale).months[context][width]
    AttributeError: 'NoneType' object has no attribute 'months'

`env.lang` can be empty (a user with no language, or a test environment). That would be an error
page for a real client on upload, not only a test fault. Use the framework's own date formatting
(`odoo.tools.format_date(env, value, date_format='d MMMM')`) or fall back to `en_US`, here and
wherever else the new code passes `env.lang` to a formatting library. Add a test that reads a file
with an ambiguous date as a user whose language is empty.
