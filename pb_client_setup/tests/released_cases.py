"""Shared inputs for the offline and installed pack checks."""

MARKER = 'unaccounted cell'


# These converters can be exercised with ordinary released answers. The same
# extra cell must fail even when the rest of the row is known to be valid.
BASES = {
    'shifts': {'rows': [{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': '60'}]},
    'leave_approval': dict(rows=[dict(kind='manager')]),
    'pay_closing_day': {'rows': [{'0': '20', '2': 'next pay'}]},
    'payday': dict(choice='last_working', words=''),
    'claim_payment': dict(choice='payrun', words=''),
    'claim_over_limit': dict(choice='yes', words=''),
}

# Resolving these base rows needs real people, roles, settings, staff groups,
# installed services or a country catalogue. The installed domain suites
# supply those. Still exercise the extra-cell guard before those lookups.
DATABASE_BASES = {
    'approval_path': dict(rows=[dict(kind='manager')]),
    'approval_holders': {'rows': [{'0': '', '1': '', '2': 'Finance approver', '3': 'Ana'}]},
    'approval_cover': {'rows': [{'0': 'Ana', '1': 'Ben'}]},
    'late': {'rows': [{'from': '1', 'to': '', 'outcome': 'hour', 'who': 'all'}]},
    'pay_change_alert': {'rows': [{'0': '20'}]},
    'trip_cost_types': dict(rows=[dict(name='Taxi')]),
    'leave_starters': dict(country='VN', keys=['annual']),
}

# These guided forms have no converter for old rows. Only a new submission
# against the installed settings can be valid. Refusing the base row tells
# us nothing about extra cells. Prove conversion preserves the entire original
# answer and marks it as earlier, including the unexpected cell.
NEW_FORM_ONLY = set('''
rule_clock_window rule_night rule_rates rule_shifts ot_limits workforce_menu clock_extra_hours
clock_handling self_service_time hours_for_pay company_details joiner_note site_brand
week_people late_groups leave_unit leave_hr_only leave_document leave_past_dates
leave_limits leave_service_steps leave_pay leave_allowance leave_extra_checks leave_kinds
work_weeks repeating_roster shift_cover schedule_budget days_off other_name_account
claim_year_limits tax_year_start normal_days pay_month_dates job_levels cost_centres
people_scope overtime_rules
payai_actions sheet_details ask_hr_owner policy_questions course_reminders certificate_reminders
course_limit course_feedback training_reports learning_guide country_courses hiring_people budget_people
joining_list joining_papers interview_rules agency_wait review_scores review_date
'''.split())


def pair(key):
    if key in NEW_FORM_ONLY:
        base = {'rows': [{'0': '20'}]}
    else:
        base = BASES[key] if key in BASES else DATABASE_BASES[key]
    if 'rows' in base:
        return base, dict(rows=[dict(base['rows'][0], extra=MARKER)])
    return base, dict(base, extra=MARKER)


def extra_cells(key, columns_old):
    marker = MARKER
    if key in ('approval_path', 'leave_approval'):
        rows = [dict(kind='manager'), dict(kind='manager2'), dict(kind='role', name='HR lead'),
                dict(kind='person', name='Ana'), dict(kind='amount', amount='500', currency='VND')]
        columns = ['kind', 'name', 'amount', 'currency']
    elif key == 'late':
        rows = [{'from': '1', 'to': '', 'outcome': 'hour', 'who': 'all'}]
        columns = list(rows[0])
    elif key == 'shifts':
        rows = [{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': '60'}]
        columns = [*rows[0], 'break_minutes']
    elif columns_old:
        columns = [str(i) for i in range(len(columns_old))]
        rows = [{'0': '20'}]
        if key == 'approval_holders':
            rows = [{'0': '', '1': '', '2': 'HR lead', '3': 'Ana'}]
        if key == 'pay_closing_day':
            rows = [{'0': '20', '2': 'next pay'}]
    else:
        columns, rows = [], []
    cases = []
    if columns_old:
        # Even a sparse sheet may contain only the last or first cell.
        cases.extend({'rows': [{column: marker}]} for column in columns)
    for row in rows:
        for column in set(columns + ['99', 'extra']) - row.keys():
            prefix = [dict(kind='manager'), dict(kind='role', name='HR lead')] if row.get('kind') == 'amount' else []
            cases.append(dict(rows=[*prefix, dict(row, **{column: marker})]))
    if rows:
        cases.append(dict(rows=rows, extra=marker))
    else:
        cases.extend([dict(choice='yes', words='', extra=marker), dict(words='Note', extra=marker)])
    if key == 'pay_closing_day':
        cases.append({'rows': [{'0': '20', '2': marker}]})
    return cases
