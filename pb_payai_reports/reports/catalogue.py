"""The planner and providers share the same closed list of choices."""

def mark(label):
    """Translation literals are registered in ReportEngine._labels."""
    return label


DIMENSIONS = {
    'company': mark('Company'), 'department': mark('Department'), 'job': mark('Job title'),
    'country': mark('Country'), 'employment_type': mark('Employment type'), 'gender': mark('Gender'),
    'scheme': mark('Pay scheme'), 'month': mark('Month'), 'employee': mark('Employee'),
    'deduction_type': mark('Deduction type'), 'leave_type': mark('Leave type'), 'stage': mark('Stage'),
}

PEOPLE = 'month company department'
PAY = PEOPLE + ' country scheme'
SLIP = 'hr.payslip'
LINE = 'hr.payslip.line'


def _measure(label, model, dimensions, fmt='integer', *, pay=False, tone='neutral', chart='bar', help_text=''):
    return dict(label=label, help=help_text, model=model, dimensions=dimensions.split(), format=fmt,
                is_pay=pay or fmt == 'money', tone=tone, default_chart=chart)


MEASURES = {
    'headcount': _measure(mark('Headcount'), 'hr.employee',
                          'company department job country employment_type gender scheme', tone='up_good'),
    'joiners': _measure(mark('People who joined'), 'hr.employee', PEOPLE, tone='up_good'),
    'leavers': _measure(mark('People who left'), 'hr.employee', PEOPLE, tone='up_bad'),
    **{key: _measure(label, SLIP, PAY + ' employee', 'money', tone='up_bad')
       for key, label in (
           ('payroll_gross', mark('Gross pay')), ('payroll_net', mark('Net pay')),
           ('payroll_deductions', mark('Deductions')), ('payroll_employer_cost', mark('Employer contributions')),
           ('payroll_total_cost', mark('Total payroll cost')))},
    'payslip_count': _measure(mark('Payslips'), SLIP, PEOPLE + ' scheme', pay=True),
    'average_gross': _measure(mark('Average gross pay'), SLIP, PAY, 'money', tone='up_bad'),
    'overtime_pay': _measure(mark('Overtime pay'), LINE, PEOPLE, 'money', tone='up_bad',
                             help_text=mark('Pay for extra hours.')),
    'overtime_hours': _measure(mark('Overtime hours'), SLIP, PEOPLE, 'number', pay=True),
    'deduction_by_type': _measure(mark('Deductions by type'), LINE, 'deduction_type month department',
                                  'money', chart='donut'),
    'contract_wage': _measure(mark('Current contract pay'), 'hr.contract',
                               'department job scheme employee', 'money', tone='up_bad'),
    'leave_days': _measure(mark('Approved leave days'), 'hr.leave', 'leave_type month department', 'decimal'),
    'attendance_hours': _measure(mark('Hours worked'), 'hr.attendance', 'month department', 'decimal'),
    'open_roles': _measure(mark('Open positions'), 'hr.job', 'department stage'),
    'applicants': _measure(mark('Applicants'), 'hr.applicant', 'department stage'),
}


def describe(catalogue=None, translate=None):
    """Return an independent, serialisable catalogue keyed by measure."""
    _ = translate or str
    source = MEASURES if catalogue is None else catalogue
    return {key: dict(spec, key=key, label=_(spec['label']),
                      help=_(spec['help']) if spec['help'] else '', dimensions=list(spec['dimensions']))
            for key, spec in source.items()}
