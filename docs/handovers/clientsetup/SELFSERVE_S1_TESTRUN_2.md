# S1 Task 2 — real test output (orchestrator's local database run, snapshot of 17:50)

17 tests: 2 failed, 14 errors. Upgrade itself: 0 errors. Last lines of each traceback:

```
### ERROR TestStartPack.test_01_contact_can_read_but_cannot_confirm
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_02_other_company_on_every_route
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_03_live_blocks_confirm_and_upload
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_04_05_06_company_counts_closed_jobs_replay_and_no_mail
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_07_row_errors_and_stale_files
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_08_local_headings_rematch_and_merge
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_09_seat_limit
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_10_changed_and_in_use
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_10_contract_stops_entire_undo
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_10_legacy_match_keeps_blank_details_and_restores_team
  File ".../odoo19/odoo/odoo/orm/models.py", line 4956, in _create
    records._validate_fields(name for data in data_list for name in data['stored'])
  File ".../odoo19/odoo/odoo/orm/models.py", line 1268, in _validate_fields
    check(records)
  File ".../odoo19/odoo/addons/hr/models/hr_employee.py", line 1316, in _verify_barcode
    raise ValidationError(_("The Badge ID must be alphanumeric without any accents and no longer than 18 characters."))
odoo.exceptions.ValidationError: The Badge ID must be alphanumeric without any accents and no longer than 18 characters.

### ERROR TestStartPack.test_10_undo_and_archiving
  File ".../odoo19/odoo/odoo/orm/models.py", line 4956, in _create
    records._validate_fields(name for data in data_list for name in data['stored'])
  File ".../odoo19/odoo/odoo/orm/models.py", line 1268, in _validate_fields
    check(records)
  File ".../odoo19/odoo/addons/hr/models/hr_employee.py", line 1316, in _verify_barcode
    raise ValidationError(_("The Badge ID must be alphanumeric without any accents and no longer than 18 characters."))
odoo.exceptions.ValidationError: The Badge ID must be alphanumeric without any accents and no longer than 18 characters.

### ERROR TestStartPack.test_11_round_trip_and_calendar
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### FAIL TestStartPack.test_12_routes_methods_csrf_and_real_forms
Traceback (most recent call last):
  File ".../pb_client_setup/tests/test_start_pack.py", line 408, in test_12_routes_methods_csrf_and_real_forms
    self.assertEqual(response.status_code, 303)
AssertionError: 500 != 303

### FAIL TestStartPack.test_kept_files_and_shared_library
Traceback (most recent call last):
  File ".../pb_client_setup/tests/test_start_pack.py", line 440, in test_kept_files_and_shared_library
    self.assertEqual(self.client._source_file(source.id), source.attachment_id)
AssertionError: pb.cs.source(3,) != ir.attachment(121554,)

### ERROR TestStartPack.test_limits_and_failed_apply_rolls_back_structure
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'

### ERROR TestStartPack.test_staff_roles_and_stored_values_only
  File ".../pb_client_setup/models/start_people.py", line 122, in _people
    for title in (rec.name, rec.code, rec.with_context(lang='en_US').name):
                            ^^^^^^^^
  File ".../biz_access/models/studio_policy.py", line 282, in __getattribute__
    return super().__getattribute__(name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'hr.contract.type' object has no attribute 'code'
```
