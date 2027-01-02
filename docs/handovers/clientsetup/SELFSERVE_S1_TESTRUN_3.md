# S1 — real test output after Task 2 round 1 (orchestrator's local database run, 18:14)

Upgrade: 0 errors. `TestStartPack`: 34 tests, 33 passed, 1 failed.

## FAIL TestStartPack.test_12_routes_methods_csrf_and_real_forms

`AssertionError: 'Confirm and save people' not found` (line 420). After the upload of
`workbook([ONE + ['Ignored']], HEADER + ['Unknown'])` the page shows a problem instead of the
confirm button:

    People 1 · Departments 1 · Managers 1 · New people 1
    Check these rows before you continue.
    Row 2 · Manager's staff number · Use a manager's staff number from this file or this company.

Find out whether the fixture row names a manager who does not exist (fix the fixture) or whether
manager matching stopped recognising a staff number after the staff-number change (fix the code:
a manager's staff number must match as written, and in its letters-and-digits form, against people
in the file and existing people of the company). Say which it was in the report.
