# -*- coding: utf-8 -*-
"""PayAI's data query layer — and the boundary it now respects.

WHAT CHANGED IN PHASE D1 AND WHY
--------------------------------
NOTE TO THE NEXT READER: ``tests/test_data_access.py`` pins the ABSENCE of the
superuser-escalation call from this file, and it greps the whole file, prose
included. Do not write that literal here even to explain it — say "the
escalation", as everything below does.

Every query below used to run under superuser rights. That made PayAI a way to read
payroll data the asking user is not allowed to read: a chat box that answers
"what does everyone earn" for somebody whose sidebar deliberately has no wage
roster in it. Worse, ``_query_individual_data`` posted employee names, job
titles and salaries to an EXTERNAL model provider on behalf of any user who
typed the word "name".

The queries now run as the asker. Two consequences are deliberate:

* Record rules apply, so a multi-company user sees the companies in their
  ACTIVE company selection rather than every company on the database. A
  figure PayAI reports is now the same figure the corresponding cockpit
  reports for that user — which it demonstrably was not before.
* A user with no read access at all gets a REFUSAL rather than a traceback,
  and the refusal names who can see the data instead of pretending it does
  not exist. Refusals never reach the model provider: the engine
  short-circuits on ``access_refused`` (payroll_ai_engine.py), so a user who
  cannot read the data does not spend a token asking about it either.

The individual-salary path carries a second, stricter gate on top of the ORM:
reading a named person's pay needs the Payroll Manager or Payroll Final
Approver group. Below that the aggregate answer is returned with the gate
note attached — the same payroll, no names.
"""

from odoo import models, fields, api, _
from odoo.exceptions import AccessError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import functools
import json
import logging
import re

from ..headcount import asked_months, is_headcount_question
from ..pay_figures import overtime_by_slip, overtime_domain, pays_overtime, slip_totals

_logger = logging.getLogger(__name__)

# The groups that may see ONE NAMED PERSON's pay. Not a claim about the ORM —
# the ORM gate is the ORM's job and still runs; this is the product's own
# statement about individually-identifying salary data leaving for a provider.
INDIVIDUAL_SALARY_GROUPS = (
    'pb_hr_payroll_base.group_payroll_base_manager',
    'pb_hr_payroll_base.group_payroll_final_approver',
)

# Optional modules, and the model whose PRESENCE IN THE REGISTRY proves the
# module is installed. The old check read ``ir.module.module`` under sudo,
# which is a privilege escalation for a question the registry already answers —
# and answers better: what the query actually needs is for ``self.env[model]``
# not to raise, which is exactly what this tests.
_OPTIONAL_MODULE_MODELS = {
    'hr_attendance': ('hr.attendance', None),
    'hr_holidays': ('hr.leave', None),
    'hr_recruitment': ('hr.applicant', None),
    # account.analytic.line exists without hr_timesheet; the employee link is
    # what that module adds, and what _query_timesheet_data reads.
    'hr_timesheet': ('account.analytic.line', 'employee_id'),
}


# =====================================================================
#  SCHEMECTX P2 — "by payroll scheme" and "by country"
# =====================================================================
#
# The owner asked to see pay grouped and filtered by the scheme that pays
# somebody and by the country that scheme belongs to. Both are one question
# with two answers, so the words that route to them, the titles they print and
# the query type they report live together here rather than three files apart.
_SC_SCHEME_WORDS = ('payroll scheme', 'pay scheme', 'by scheme', 'per scheme',
                    'each scheme', 'scheme', 'configuration')
_SC_COUNTRY_WORDS = ('by country', 'per country', 'each country', 'country',
                     'countries')

_SC_QUERY_TYPE = {
    'department': 'salary_by_department',
    'scheme': 'salary_by_scheme',
    'country': 'salary_by_country',
}
_SC_TITLE = {
    'department': 'Salary Data by Department',
    'scheme': 'Salary Data by Payroll Scheme',
    'country': 'Salary Data by Country',
}
_SC_COST_TITLE = {
    'month': 'Payroll Cost Trend (Last 6 Months)',
    'scheme': 'Payroll Cost by Payroll Scheme (Last 6 Months)',
    'country': 'Payroll Cost by Country (Last 6 Months)',
}
_SC_COST_TYPE = {
    'month': 'payroll_cost_trend',
    'scheme': 'payroll_cost_by_scheme',
    'country': 'payroll_cost_by_country',
}
_SC_UNASSIGNED = 'No payroll scheme'
_SC_NO_COUNTRY = 'No country'


def _guarded(topic):
    """Turn an AccessError into an answer.

    Dropping the escalation means the ORM can now say no, and it says no by
    raising — which in PayAI's chat surfaced as "I apologize, but I
    encountered an error: ..." with an Odoo exception string in it. Every
    query path is wrapped so that the refusal is a normal response in the
    normal shape, in the reader's language, naming who can see the data.
    """
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(self, *args, **kwargs):
            try:
                return fn(self, *args, **kwargs)
            except AccessError:
                _logger.info(
                    "PayAI: refused '%s' for uid %s — the asker's access rights "
                    "do not cover it.", topic, self.env.uid)
                return self._access_refused_response(topic)
        return wrapper
    return deco


class PayrollDataQuery(models.Model):
    """
    Data query layer for PayAI.
    Translates user intent into ORM queries against payroll data.
    Returns structured data suitable for chart generation.

    Every query runs with the ASKER's access rights. See the module docstring.
    """

    _name = 'payroll.data.query'
    _description = 'PayAI Data Query Engine'

    # --- Soft Dependency Helper ---

    @api.model
    def _is_module_installed(self, module_name):
        """Check if an Odoo module is installed (soft dependency).

        Answered from the registry, not from ``ir.module.module`` — see
        ``_OPTIONAL_MODULE_MODELS``. An unknown module name is reported as not
        installed, which is the safe direction: the caller then returns the
        "install it from Apps" response instead of touching a model that may
        not exist.
        """
        model_name, needs_field = _OPTIONAL_MODULE_MODELS.get(
            module_name, (None, None))
        if not model_name or model_name not in self.env:
            return False
        if needs_field and needs_field not in self.env[model_name]._fields:
            return False
        return True

    # --- PAYAIPRIVACY: every search stays inside the asker's own reach ---

    def _reach(self, company_path='company_id', department_path=None,
               owner_path=None):
        """The domain every PayAI search carries: the asker's companies.

        WHY HERE AND NOT ONLY IN A RECORD RULE. The payroll roles' own rules
        on payslips and payslip lines say "every payslip" with no company
        term, so a search with no company in it answered for EVERY company in
        the database — to a person working in one of them. Payslip periods,
        the forecast, deductions, overtime and cost all did. The contract and
        employee searches were saved only by the platform's own company rules.
        Every search in this file now says it for itself.

        * the companies are the ones ticked in the top bar (`env.companies`),
          the same list the Payroll screens total;
        * a person held to part of the group by "Who sees what"
          (`pb.group.visibility`, when that module is installed) is held to it
          here too: their companies, and for a division limit their
          departments. PayAI used to ignore the limit altogether;
        * a row with NO company stays visible to a person with no limit
          (an applicant not yet placed), and is hidden from a limited person —
          nobody can say it is inside their limit;
        * a PAYSLIP with no company is not "everybody's": `owner_path` names
          where its real company is (the employee's), and it counts only for
          the people of that company.

        An empty list is an answer, not a fault: `in []` finds nothing."""
        ids = list(self.env.companies.ids)
        limited = False
        departments = None
        if 'pb.group.visibility' in self.env:
            Vis = self.env['pb.group.visibility']
            scope = Vis.scope_for()
            if scope.get('restricted'):
                limited = True
                ids = Vis.narrow_companies(ids)
                if scope.get('kind') == 'division':
                    departments = list(scope.get('department_ids') or [])
        if limited:
            domain = [(company_path, 'in', ids)]
        elif owner_path:
            domain = ['|', (company_path, 'in', ids),
                      '&', (company_path, '=', False), (owner_path, 'in', ids)]
        else:
            domain = [(company_path, 'in', ids + [False])]
        if departments is not None:
            if not department_path:
                # a division limit and nothing to hold it against: nothing
                return [(company_path, 'in', [])]
            domain.append((department_path, 'in', departments))
        return domain

    # --- CHATLOOK: what one bar of a chat chart stands for ---

    @api.model
    def _chart_bar(self, kind, key):
        """The people behind one bar, for the "See the N people" link.

        `key` is the department's id as the answer itself sent it
        (`drilldown_keys`), 0 for people with no department. It is an id and
        not the bar's label because a label is not a department: two can share
        a name, a name can be translated, and one can be called "Unassigned".

        Runs as the asker, never with sudo. The department must be inside the
        asker's own reach before anything is counted, so a department they may
        not see answers exactly like one that does not exist. The count is
        what THEY can open in the Employees list, and the link is left out
        when that is nothing."""
        empty = {'count': 0, 'action': False}
        if (kind != 'department' or type(key) is not int
                or key < 0 or key > 2147483647):
            return empty
        try:
            Employee = self.env['hr.employee']
            # A search by somebody who may not read employee records falls
            # back to the short public card. They could be given a count, and
            # then a list they cannot open: no link for them.
            if not Employee.has_access('read'):
                return empty
            if key and not self._reachable_departments([key]):
                return empty
            match = [('active', '=', True), ('department_id', '=', key or False)]
            reach = self._reach('company_id', 'department_id')
            count = Employee.search_count(match + reach)
        except AccessError:
            return empty
        if not count:
            return empty
        # The browser is given the department it asked about and the asker's
        # own companies, never the rest of the reach: a division limit's whole
        # department list is not the browser's to hold. With the department
        # already proved reachable the two domains find the same people.
        slim = [term for term in reach
                if not (isinstance(term, (list, tuple)) and term[0] == 'department_id')]
        return {'count': count, 'action': {
            'type': 'ir.actions.act_window',
            'name': _("Employees"),
            'res_model': 'hr.employee',
            'view_mode': 'list,form',
            'views': [[False, 'list'], [False, 'form']],
            'domain': match + slim,
            'target': 'current',
        }}

    def _reachable_departments(self, ids):
        """Of these departments, the ones inside the asker's reach."""
        if not ids:
            return []
        return self.env['hr.department'].with_context(active_test=False).search(
            [('id', 'in', list(ids))] + self._reach('company_id', 'id')).ids

    # --- Refusals ---

    def _refusal_topic(self, topic):
        """The thing that was asked for, named in the reader's language.

        Built inside the method so every literal is a real ``_()`` call the
        translation tooling can extract — a dict of bare strings wrapped at
        the call site is invisible to it.
        """
        return {
            'attendance': _('attendance records'),
            'leave': _('leave and time-off records'),
            'recruitment': _('the recruitment pipeline'),
            'timesheet': _('timesheet entries'),
            'salary': _('the wages on employment contracts'),
            'headcount': _('the employee list'),
            'overtime': _('the overtime lines on payslips'),
            'deduction': _('the deduction and contribution lines on payslips'),
            'cost': _('payslip totals'),
            'periods': _('the payslip history'),
            'department': _('the department-level payroll summary'),
            'individual': _('individual employee salaries'),
            'summary': _('the payroll overview'),
            'forecast': _('the payroll history a forecast is built from'),
        }.get(topic) or _('that payroll data')

    def _access_refused_response(self, topic):
        """A refusal in the normal answer shape.

        Honest about what happened, and it names who CAN see the data rather
        than leaving the reader to guess whether the figure exists.
        """
        # The topic is deliberately the OBJECT of the sentence, never its
        # subject: "individual employee salaries" and "attendance records" are
        # plural and "the payroll overview" is singular, and a template that
        # makes any of them the subject gets the verb wrong for the others in
        # both languages. Nothing capitalises the fragment either.
        return {
            'query_type': 'access_refused',
            'title': _('Not available with your access'),
            'data': [],
            'access_refused': True,
            'message': _(
                "I can't answer that one for you — your role is not allowed to "
                "read %(topic)s, and PayAI answers with your own access rights "
                "rather than around them.\n\n"
                "In Payobook this data sits behind the payroll roles — a "
                "Payroll Officer, a Payroll Manager or a Payroll Super "
                "Administrator can see it. Ask one of them for the figure, or "
                "ask whoever administers roles in your company to add you."
            ) % {'topic': self._refusal_topic(topic)},
            'suggested_chart': None,
        }

    def _individual_gate_note(self):
        """The note that rides along with the aggregate answer.

        Not a refusal — the question was answered, one level up. Saying so is
        the difference between a gate and a silent substitution.
        """
        return _(
            "One thing I left out: I can't list individual salaries for your "
            "role. Reading a named person's pay needs the Payroll Manager or "
            "the Payroll Final Approver group; below that I answer in "
            "aggregate only. What you have above is the same payroll, without "
            "the names."
        )

    def _module_not_installed_response(self, module_name, feature_name):
        """Return a helpful response when a required module is not installed."""
        return {
            'query_type': 'module_not_installed',
            'title': f'{feature_name} — Module Not Installed',
            'data': [],
            'message': (
                f'The {feature_name} feature requires the \'{module_name}\' module '
                f'to be installed. Please install it from Apps to enable '
                f'{feature_name.lower()} queries in PayAI.'
            ),
            'suggested_chart': None,
        }

    # --- Main Router ---

    @api.model
    def query_for_message(self, message, context=None):
        """
        Analyze the user message and fetch relevant payroll data.

        Args:
            message (str): User's natural language query
            context (dict): Optional context (employee_id, department_id, etc.)

        Returns:
            dict: Structured data with metadata
        """
        context = context or {}
        msg_lower = message.lower()

        # Route to appropriate query based on keywords
        # IMPORTANT: More specific routes must come BEFORE generic ones

        # --- Soft-dependency routes (optional modules) ---

        # Attendance (hr_attendance)
        if any(kw in msg_lower for kw in ['attendance', 'check in', 'check out', 'checkin',
                                           'checkout', 'present', 'absent', 'late arrival',
                                           'working hours', 'clock in', 'clock out']):
            if not self._is_module_installed('hr_attendance'):
                return self._module_not_installed_response('hr_attendance', 'Attendance')
            return self._query_attendance_data(msg_lower, context)

        # Leaves (hr_holidays)
        elif any(kw in msg_lower for kw in ['leave', 'absence', 'time off', 'vacation',
                                             'sick leave', 'annual leave', 'holiday',
                                             'leave balance', 'days off']):
            if not self._is_module_installed('hr_holidays'):
                return self._module_not_installed_response('hr_holidays', 'Leaves / Time Off')
            return self._query_leave_data(msg_lower, context)

        # Recruitment (hr_recruitment)
        elif any(kw in msg_lower for kw in ['recruit', 'applicant', 'hiring', 'candidate',
                                             'vacancy', 'job opening', 'interview',
                                             'application', 'onboarding', 'new hire']):
            if not self._is_module_installed('hr_recruitment'):
                return self._module_not_installed_response('hr_recruitment', 'Recruitment')
            return self._query_recruitment_data(msg_lower, context)

        # Timesheets (hr_timesheet)
        elif any(kw in msg_lower for kw in ['timesheet', 'hours logged', 'time spent',
                                             'project hours', 'time tracking', 'logged hours',
                                             'billable hours', 'time entry']):
            if not self._is_module_installed('hr_timesheet'):
                return self._module_not_installed_response('hr_timesheet', 'Timesheets')
            return self._query_timesheet_data(msg_lower, context)

        # --- Core routes (always available) ---

        # Forecast / Prediction (must come before trend, cost, etc.)
        elif any(kw in msg_lower for kw in ['forecast', 'predict', 'projection', 'next month',
                                             'next quarter', 'next year', 'future',
                                             'estimate', 'projected', 'what will']):
            return self._query_forecast_data(msg_lower, context)

        # Overtime, before the words "payslip" and "how many employees": "how
        # many employees received overtime" counts the people with overtime on
        # a payslip, not the payslips and not the whole workforce.
        # "Salary without overtime" stays a salary question.
        elif re.search(r'\b(?:overtime|ot|extra hours)\b', msg_lower) and not re.search(
                r'(?=.*\b(?:salar|wage|cost|compensation|earning))'
                r'.*\b(?:excluding|excl\.?|without|except(?: for)?|before|not including)\s+(?:any |the )?'
                r'(?:overtime|ot|extra hours)\b', msg_lower):
            return self._query_overtime_data(msg_lower, context)

        # Payroll periods/months/batches (must be before salary which matches 'pay')
        elif any(kw in msg_lower for kw in ['how many month', 'months payroll', 'payroll generated',
                                             'payroll run', 'payslip', 'pay period', 'batch',
                                             'months generated', 'payroll period', 'payroll month',
                                             'which month', 'processed payroll']):
            return self._query_payroll_periods(msg_lower, context)
        elif any(kw in msg_lower for kw in ['salary', 'wage', 'compensation', 'ctc', 'earning',
                                             'salary distribution']):
            return self._query_salary_data(msg_lower, context)
        elif is_headcount_question(msg_lower):
            if 'work location' in msg_lower or 'work-location' in msg_lower:
                return self._query_location_headcount(context)
            return self._query_headcount_data(msg_lower, context)
        elif any(kw in msg_lower for kw in ['deduction', 'tax', 'statutory', 'contribution',
                                             'social security', 'insurance', 'provident']):
            return self._query_deduction_data(msg_lower, context)
        elif any(kw in msg_lower for kw in ['cost', 'expense', 'spend', 'budget', 'total payroll']):
            return self._query_payroll_cost_data(msg_lower, context)
        elif any(kw in msg_lower for kw in ['trend', 'monthly', 'over time', 'history',
                                             'last year', 'last month', 'growth']):
            return self._query_trend_data(msg_lower, context)
        elif any(kw in msg_lower for kw in ['department', 'team', 'division', 'unit']):
            return self._query_department_data(msg_lower, context)
        elif any(kw in msg_lower for kw in ['individual', 'specific employee', 'person',
                                             'name']):
            return self._query_individual_data(msg_lower, context)
        # SCHEMECTX P2 — "by payroll scheme" and "by country" are questions in
        # their own right, not only qualifiers on a cost or salary question.
        # They sit AFTER the specific routes above so "payroll cost by country"
        # still reaches the cost query, and before the generic pay catch-all so
        # they are not answered with a department table.
        elif any(kw in msg_lower for kw in ['payroll scheme', 'pay scheme',
                                             'by scheme', 'per scheme',
                                             'each scheme', 'by country',
                                             'per country', 'each country']):
            return self._query_salary_data(msg_lower, context)
        elif any(kw in msg_lower for kw in ['pay', 'payroll']):
            # Generic pay/payroll catch-all (after more specific routes)
            return self._query_salary_data(msg_lower, context)
        else:
            # Default: return a general payroll summary
            return self._query_general_summary(context)

    # =========================================================================
    # Soft-Dependency Query Methods (optional modules)
    # =========================================================================

    @_guarded('attendance')
    def _query_attendance_data(self, message, context):
        """Query attendance data — check-ins, working hours, late arrivals."""
        Attendance = self.env['hr.attendance']

        # Default to last 30 days to keep data volume manageable
        today = fields.Date.today()
        date_from = today - timedelta(days=30)

        domain = [('check_in', '>=', date_from)] + self._reach(
            'employee_id.company_id', 'employee_id.department_id')
        if context.get('department_id'):
            domain.append(('employee_id.department_id', '=', context['department_id']))

        attendances = Attendance.search(domain, order='check_in desc')

        # Group by department
        dept_data = {}
        for att in attendances:
            dept = att.employee_id.department_id.name or 'Unassigned'
            if dept not in dept_data:
                dept_data[dept] = {'total_hours': 0, 'count': 0, 'employees': set()}
            if att.worked_hours:
                dept_data[dept]['total_hours'] += att.worked_hours
            dept_data[dept]['count'] += 1
            dept_data[dept]['employees'].add(att.employee_id.id)

        result = []
        for dept, data in sorted(dept_data.items(), key=lambda x: x[1]['total_hours'], reverse=True):
            avg_hours = data['total_hours'] / data['count'] if data['count'] else 0
            result.append({
                'department': dept,
                'total_hours': round(data['total_hours'], 1),
                'records': data['count'],
                'unique_employees': len(data['employees']),
                'avg_hours_per_day': round(avg_hours, 1),
            })

        return {
            'query_type': 'attendance_by_department',
            'title': f'Attendance Summary (Last 30 Days)',
            'data': result,
            'total_records': sum(d['records'] for d in result),
            'total_hours': round(sum(d['total_hours'] for d in result), 1),
            'date_range': f'{date_from} to {today}',
            'suggested_chart': 'bar',
            'drilldown_model': 'hr.attendance',
        }

    @_guarded('leave')
    def _query_leave_data(self, message, context):
        """Query leave/time-off data — by type, department, status."""
        Leave = self.env['hr.leave']

        # Get all leaves from this year
        year_start = fields.Date.today().replace(month=1, day=1)
        domain = [('date_from', '>=', year_start)] + self._reach(
            'employee_id.company_id', 'employee_id.department_id')
        if context.get('department_id'):
            domain.append(('employee_id.department_id', '=', context['department_id']))

        leaves = Leave.search(domain)

        # Group by leave type
        type_data = {}
        for leave in leaves:
            lt = leave.holiday_status_id.name if leave.holiday_status_id else 'Other'
            if lt not in type_data:
                type_data[lt] = {'count': 0, 'days': 0, 'approved': 0, 'pending': 0}
            type_data[lt]['count'] += 1
            type_data[lt]['days'] += leave.number_of_days or 0
            if leave.state == 'validate':
                type_data[lt]['approved'] += 1
            elif leave.state in ('draft', 'confirm'):
                type_data[lt]['pending'] += 1

        result = [
            {
                'leave_type': lt,
                'count': d['count'],
                'total_days': round(d['days'], 1),
                'approved': d['approved'],
                'pending': d['pending'],
            }
            for lt, d in sorted(type_data.items(), key=lambda x: x[1]['days'], reverse=True)
        ]

        return {
            'query_type': 'leave_by_type',
            'title': f'Leave Summary ({fields.Date.today().year})',
            'data': result,
            'total_leaves': sum(d['count'] for d in result),
            'total_days': round(sum(d['total_days'] for d in result), 1),
            'suggested_chart': 'doughnut',
            'drilldown_model': 'hr.leave',
        }

    @_guarded('recruitment')
    def _query_recruitment_data(self, message, context):
        """Query recruitment pipeline — applicants by stage, department."""
        Applicant = self.env['hr.applicant']

        applicants = Applicant.search(self._reach('company_id', 'department_id'))

        # Group by stage
        stage_data = {}
        dept_data = {}
        for app in applicants:
            stage = app.stage_id.name if app.stage_id else 'New'
            dept = app.department_id.name if app.department_id else 'Unassigned'

            stage_data.setdefault(stage, 0)
            stage_data[stage] += 1

            dept_data.setdefault(dept, 0)
            dept_data[dept] += 1

        stages = [
            {'stage': s, 'count': c}
            for s, c in sorted(stage_data.items(), key=lambda x: x[1], reverse=True)
        ]

        departments = [
            {'department': d, 'applicants': c}
            for d, c in sorted(dept_data.items(), key=lambda x: x[1], reverse=True)
        ]

        return {
            'query_type': 'recruitment_pipeline',
            'title': 'Recruitment Pipeline',
            'data': stages,
            'departments': departments,
            'total_applicants': len(applicants),
            'total_stages': len(stage_data),
            'suggested_chart': 'bar',
            'drilldown_model': 'hr.applicant',
        }

    @_guarded('timesheet')
    def _query_timesheet_data(self, message, context):
        """Query timesheet data — hours by project and employee."""
        Timesheet = self.env['account.analytic.line']

        # Last 30 days
        today = fields.Date.today()
        date_from = today - timedelta(days=30)

        domain = [
            ('date', '>=', date_from),
            ('project_id', '!=', False),  # Only project timesheets
        ] + self._reach('company_id', 'employee_id.department_id')
        if context.get('department_id'):
            domain.append(('employee_id.department_id', '=', context['department_id']))

        lines = Timesheet.search(domain)

        # Group by project
        project_data = {}
        for line in lines:
            proj = line.project_id.name if line.project_id else 'No Project'
            if proj not in project_data:
                project_data[proj] = {'hours': 0, 'entries': 0, 'employees': set()}
            project_data[proj]['hours'] += line.unit_amount or 0
            project_data[proj]['entries'] += 1
            if line.employee_id:
                project_data[proj]['employees'].add(line.employee_id.id)

        result = [
            {
                'project': proj,
                'total_hours': round(d['hours'], 1),
                'entries': d['entries'],
                'unique_employees': len(d['employees']),
            }
            for proj, d in sorted(project_data.items(), key=lambda x: x[1]['hours'], reverse=True)
        ]

        return {
            'query_type': 'timesheet_by_project',
            'title': f'Timesheet Hours by Project (Last 30 Days)',
            'data': result,
            'total_hours': round(sum(d['total_hours'] for d in result), 1),
            'total_entries': sum(d['entries'] for d in result),
            'date_range': f'{date_from} to {today}',
            'suggested_chart': 'bar',
            'drilldown_model': 'account.analytic.line',
        }

    # =========================================================================
    # Core Query Methods (always available)
    # =========================================================================

    # =================================================================
    #  SCHEMECTX P2 — the scheme, its country and its money
    # =================================================================
    def _sc_group_by(self, message, context):
        """'department' (as always), 'scheme' or 'country'.

        The caller may say so outright (`context['pb_group_by']`); otherwise the
        question's own words decide. Country is tested FIRST: "payroll cost by
        country" contains neither scheme word, but "cost by scheme in Vietnam"
        contains both and is a question about schemes.
        """
        asked = (context or {}).get('pb_group_by')
        if asked in ('department', 'scheme', 'country'):
            return asked
        text = (message or '').lower()
        if any(word in text for word in _SC_SCHEME_WORDS):
            return 'scheme'
        if any(word in text for word in _SC_COUNTRY_WORDS):
            return 'country'
        return 'department'

    def _sc_schemes_for(self, employees):
        """`{employee_id: hr.formula.config}` — who pays each of these people.

        Probed, never imported: PayAI is installable on a database with no
        formula engine and no scheme map, and on one it simply answers the way
        it always did.

        AND ASKED AS THE ASKER. Phase D1's whole promise is that nothing in
        this file reads around the questioner's own record rules, and its test
        greps the file for the escalation — prose included. The helper on the
        other side does its own narrow internal reads; this side does not lend
        it any rights it was not given.
        """
        Config = self.env.get('hr.formula.config')
        if Config is None or not employees \
                or not hasattr(Config, 'schemes_for_employees'):
            return {}
        try:
            found = Config.schemes_for_employees(employees)
        except Exception:       # noqa: BLE001 — an answer is better than
            # a traceback in a chat box. One person's bad record must not take
            # everybody's scheme away: ask again person by person.
            _logger.warning('PayAI: scheme lookup failed', exc_info=True)
            found = {}
            for employee in employees:
                try:
                    found[employee.id] = Config.schemes_for_employee(employee)
                except Exception:       # noqa: BLE001
                    _logger.debug('PayAI: scheme lookup failed for employee %s',
                                  employee.id, exc_info=True)
        return {employee_id: schemes[:1] for employee_id, schemes in found.items() if schemes}

    def _sc_narrow(self, records, schemes, context):
        """Apply a `scheme` / `country` filter from the caller's context."""
        wanted_scheme = (context or {}).get('scheme')
        wanted_country = (context or {}).get('country')
        if not wanted_scheme and not wanted_country:
            return records

        def keep(record):
            employee = record.employee_id
            scheme = schemes.get(employee.id) if employee else None
            if wanted_scheme:
                if not scheme:
                    return False
                if str(wanted_scheme).isdigit():
                    if scheme.id != int(wanted_scheme):
                        return False
                elif str(wanted_scheme).lower() not in (
                        scheme.name or '').lower():
                    return False
            if wanted_country:
                code = (scheme.country_code or '') if scheme else ''
                name = (scheme.country_id.name or '') if scheme else ''
                target = str(wanted_country).strip().lower()
                if target not in (code.lower(), name.lower()):
                    return False
            return True

        return records.filtered(keep)

    def _sc_label(self, group_by, record, scheme):
        if group_by == 'scheme':
            return (scheme.name or scheme.display_name) if scheme \
                else _SC_UNASSIGNED
        if group_by == 'country':
            if scheme and scheme.country_id:
                return scheme.country_id.name or scheme.country_code or \
                    _SC_NO_COUNTRY
            company = record.company_id or self.env.company
            return company.country_id.name or _SC_NO_COUNTRY
        return record.department_id.name or 'Unassigned'

    def _sc_money(self, record, scheme):
        """`{'name', 'symbol'}` — the money this row is written in.

        The scheme's currency, then the company's. Read straight off the
        record because it may be INACTIVE (ledger SC1): browsing answers,
        searching by name does not, and nothing here ever activates one.
        """
        currency = scheme.currency_id if (scheme and scheme.currency_id) \
            else (record.company_id or record.employee_id.company_id or self.env.company).currency_id
        return {'name': currency.name or '',
                'symbol': currency.symbol or currency.name or ''}

    @_guarded('salary')
    def _query_salary_data(self, message, context):
        """Salary by department — or, when asked, by payroll scheme or country.

        SCHEMECTX P2. Two things changed here. The grouping can now be the
        thing that decides what somebody is paid (their payroll scheme) or
        where they are paid (that scheme's country), and the answer never adds
        two currencies together: a group whose people are paid in rupees and
        dong comes back as TWO rows, each with its own money, because one
        number labelled neither is worse than two numbers labelled both.
        """
        Contract = self.env['hr.contract']

        domain = [('state', '=', 'open')] + self._reach('company_id', 'department_id')
        if context.get('department_id'):
            domain.append(('department_id', '=', context['department_id']))

        contracts = Contract.search_fetch(
            domain, ['employee_id', 'department_id', 'company_id', 'wage'])
        group_by = self._sc_group_by(message, context)
        schemes = self._sc_schemes_for(contracts.mapped('employee_id'))
        contracts = self._sc_narrow(contracts, schemes, context)

        buckets = {}
        for contract in contracts:
            scheme = schemes.get(contract.employee_id.id)
            label = self._sc_label(group_by, contract, scheme)
            money = self._sc_money(contract, scheme)
            key = (label, money['name'])
            data = buckets.setdefault(key, {
                'total': 0, 'count': 0, 'min': float('inf'), 'max': 0,
                'money': money})
            data['total'] += contract.wage
            data['count'] += 1
            data['min'] = min(data['min'], contract.wage)
            data['max'] = max(data['max'], contract.wage)

        # Calculate averages
        result = []
        for (label, _cur), data in sorted(buckets.items()):
            avg = data['total'] / data['count'] if data['count'] > 0 else 0
            result.append({
                # `department` is kept whatever the grouping is, because every
                # reader of this payload — the report builder, the chart — has
                # always addressed the label by that name. `group` is the
                # honest name for it and `group_by` says what it holds.
                'department': label,
                'group': label,
                'group_by': group_by,
                'employee_count': data['count'],
                'total_salary': round(data['total'], 2),
                'average_salary': round(avg, 2),
                'min_salary': round(data['min'], 2) if data['min'] != float('inf') else 0,
                'max_salary': round(data['max'], 2),
                'currency': data['money']['symbol'],
                'currency_name': data['money']['name'],
            })

        return {
            'query_type': _SC_QUERY_TYPE[group_by],
            'title': _SC_TITLE[group_by],
            'data': result,
            'group_by': group_by,
            'currencies': sorted({r['currency_name'] for r in result if
                                  r['currency_name']}),
            'mixed_currency': len({r['currency_name'] for r in result}) > 1,
            'total_employees': sum(d['employee_count'] for d in result),
            # One average across two currencies is a number that means
            # nothing, so it is simply not offered when the answer is mixed.
            'overall_average': 0 if len(
                {r['currency_name'] for r in result}) > 1 else round(
                sum(d['total_salary'] for d in result) /
                max(sum(d['employee_count'] for d in result), 1), 2
            ),
            'currency': self.env.company.currency_id.symbol or '$',
            'suggested_chart': 'bar',
            'drilldown_model': 'hr.contract',
        }

    @_guarded('headcount')
    def _query_location_headcount(self, context):
        domain = [('active', '=', True)] + self._reach('company_id', 'department_id')
        if context.get('department_id'):
            domain.append(('department_id', '=', context['department_id']))
        groups = self.env['hr.employee']._read_group(domain, ['work_location_id'], ['__count'])
        rows = [{'work_location': location.display_name if location else _('No work location assigned'),
                 'headcount': count} for location, count in groups]
        return {
            'query_type': 'headcount_by_work_location',
            'title': _('Employees by work location'),
            'data': sorted(rows, key=lambda row: (-row['headcount'], row['work_location'])),
            'suggested_chart': 'bar',
        }

    @_guarded('headcount')
    def _query_headcount_data(self, message, context):
        """Query headcount data."""
        Employee = self.env['hr.employee']

        domain = [('active', '=', True)] + self._reach('company_id', 'department_id')
        if context.get('department_id'):
            domain.append(('department_id', '=', context['department_id']))

        # Group by department
        groups = Employee.read_group(domain, ['department_id'], ['department_id'])

        result = []
        # CHATLOOK — which department each bar is. A name two bars share is
        # left out: nobody can say which of them was clicked.
        keys, twice = {}, set()
        for group in groups:
            dept_name = group['department_id'][1] if group['department_id'] else _('Unassigned')
            result.append({
                'department': dept_name,
                'headcount': group['department_id_count'],
            })
            if dept_name in keys:
                twice.add(dept_name)
            keys[dept_name] = group['department_id'][0] if group['department_id'] else 0
        for name in twice:
            keys.pop(name, None)
        # ...and a department outside the asker's reach gets no link either
        # (the link would answer "nothing there").
        inside = set(self._reachable_departments([k for k in keys.values() if k]))
        keys = {name: key for name, key in keys.items() if not key or key in inside}

        return {
            'query_type': 'headcount_by_department',
            'title': 'Headcount by Department',
            'data': sorted(result, key=lambda x: x['headcount'], reverse=True),
            'total_headcount': sum(d['headcount'] for d in result),
            'department_count': len(result),
            'suggested_chart': 'bar',
            'drilldown_model': 'hr.employee',
            'drilldown_kind': 'department',
            'drilldown_keys': keys,
        }

    @_guarded('overtime')
    def _query_overtime_data(self, message, context):
        """Overtime pay and the people who received it, by department.

        What counts as overtime is the rule the reports use (`pay_figures`).
        This used to add every allowance line to it. Money in two currencies
        is two rows, as in the other answers here.
        """
        today = fields.Date.context_today(self)
        start, end, asked = asked_months(message, today)
        reach = self._reach('slip_id.company_id', 'slip_id.employee_id.department_id',
                            'slip_id.employee_id.company_id')
        paid = [('slip_id.state', 'in', ['done', 'paid'])] + reach
        finished = [('state', 'in', ['done', 'paid']), ('date_from', '>=', start), ('date_from', '<=', end),
                    ] + self._reach('company_id', 'employee_id.department_id', 'employee_id.company_id')
        if context.get('department_id'):
            paid.append(('slip_id.employee_id.department_id', '=', context['department_id']))
            finished.append(('employee_id.department_id', '=', context['department_id']))
        (on_payslips,), = self.env['hr.payslip']._read_group(finished, [], ['employee_id:count_distinct'])
        by_slip = overtime_by_slip(self.env['hr.payslip.line'], paid + [
            ('slip_id.date_from', '>=', start), ('slip_id.date_from', '<=', end)])

        rows, people = {}, {}
        for slip, amount in by_slip.items():
            dept = slip.employee_id.department_id.name or 'Unassigned'
            money = self._sc_money(slip, self._sc_slip_scheme(slip))
            row = rows.setdefault((dept, money['name']), {'cost': 0.0, 'people': set(), 'money': money})
            row['cost'] += amount
            person = (slip.employee_id.id, dept, money['name'])
            people[person] = people.get(person, 0.0) + amount
        # A later correction can take the whole amount back: that person received none.
        received = {person for person, amount in people.items() if round(amount, 2) > 0}
        for person, dept, currency in received:
            rows[dept, currency]['people'].add(person)

        result = [{
            'department': dept,
            'employees_with_overtime': len(row['people']),
            'overtime_cost': round(row['cost'], 2),
            'currency': row['money']['symbol'],
            'currency_name': row['money']['name'],
        } for (dept, _currency), row in sorted(rows.items(), key=lambda item: item[1]['cost'], reverse=True)]
        currencies = sorted({r['currency_name'] for r in result})

        answer = {
            'query_type': 'overtime_by_department',
            'title': 'Overtime by Department (%s)' % asked,
            'period': asked,
            'data': result,
            'total_employees_with_overtime': len({person for person, _d, _c in received}),
            'employees_on_finished_payslips': on_payslips,
            'employees_without_overtime': on_payslips - len({person for person, _d, _c in received}),
            'counts': 'finished payslips only',
            'currencies': currencies,
            'mixed_currency': len(currencies) > 1,
            # Two currencies have no total.
            'total_overtime': None if len(currencies) > 1 else round(sum(r['overtime_cost'] for r in result), 2),
            'currency': result[0]['currency'] if len(currencies) == 1 else (
                self.env.company.currency_id.symbol or '$'),
            'suggested_chart': 'bar',
            'drilldown_model': 'hr.payslip.line',
        }
        if not result:
            answer['note'] = (
                'No overtime is on the finished payslips of this period.' if on_payslips else
                'There are no finished payslips in this period yet, so nobody has overtime pay in it.')
            Line = self.env['hr.payslip.line']
            latest = Line.search(overtime_domain(Line) + [('total', '>', 0)] + paid,
                                 order='date_from desc', limit=200).filtered(
                lambda line: pays_overtime(line.category_id.code, line.code, line.salary_rule_id.code))[:1]
            if latest:
                answer['latest_month_with_overtime'] = latest.date_from.strftime('%b %Y')
        return answer

    @_guarded('deduction')
    def _query_deduction_data(self, message, context):
        """Query deduction/contribution data.

        WHAT COUNTS AS A DEDUCTION is the scheme's own answer, not the rule
        category. A category named DED holds insurance bases and tax bases on
        an imported scheme — working figures that nobody's pay is reduced by —
        and listing them here reported ₫10.7bn of deductions against ₫290m
        actually withheld.
        """
        PayslipLine = self.env['hr.payslip.line']

        today = fields.Date.today()
        first_of_month = today.replace(day=1)

        domain = [
            ('slip_id.state', 'in', ['done', 'paid']),
            ('slip_id.date_from', '>=', first_of_month),
        ] + PayslipLine.pb_band_domain('deductions') + self._reach(
            'slip_id.company_id', 'slip_id.employee_id.department_id',
            'slip_id.employee_id.company_id')

        # Added up by the database, then each payslip in its own money. A line
        # counts by its size; where a payslip's own total says otherwise (a
        # refund, back pay), its lines are read by `pb_pay_totals` itself.
        by_slip = {}
        for slip, rule, total in PayslipLine._read_group(
                domain + [('total', '!=', 0)], ['slip_id', 'salary_rule_id'], ['total:array_agg']):
            by_slip.setdefault(slip, []).append((rule, total))
        totals = slip_totals(self.env['hr.payslip'].browse([slip.id for slip in by_slip]))
        rule_data = {}
        for slip, lines in by_slip.items():
            money = self._sc_money(slip, self._sc_slip_scheme(slip))
            size = sum(abs(t) for _rule, amounts in lines for t in amounts)
            plain = abs(totals[slip.id]['deductions'] - size) <= .005
            for rule, amounts in lines:
                row = rule_data.setdefault((rule.name or 'Other', money['name']), {'total': 0.0, 'money': money})
                row['total'] += sum(abs(t) for t in amounts) if plain else slip.line_ids.filtered(
                    lambda line, rule=rule: line.salary_rule_id == rule).pb_pay_totals()['deductions']

        result = [{
            'deduction_type': name,
            'amount': round(row['total'], 2),
            'currency': row['money']['symbol'],
            'currency_name': row['money']['name'],
        } for (name, _currency), row in sorted(rule_data.items(), key=lambda item: item[1]['total'], reverse=True)]
        currencies = sorted({r['currency_name'] for r in result})

        return {
            'query_type': 'deductions_by_type',
            'title': 'Deductions by Type (Current Month)',
            'data': result,
            'currencies': currencies,
            'mixed_currency': len(currencies) > 1,
            # Two currencies have no total.
            'total_deductions': None if len(currencies) > 1 else round(sum(d['amount'] for d in result), 2),
            'currency': result[0]['currency'] if len(currencies) == 1 else (
                self.env.company.currency_id.symbol or '$'),
            'suggested_chart': 'doughnut',
            'drilldown_model': 'hr.payslip.line',
        }

    @_guarded('cost')
    def _query_payroll_cost_data(self, message, context):
        """Query total payroll cost data."""
        Payslip = self.env['hr.payslip']

        today = fields.Date.today()
        first_of_month = today.replace(day=1)

        domain = [
            ('state', 'in', ['done', 'paid']),
            ('date_from', '>=', first_of_month - relativedelta(months=6)),
        ] + self._reach('company_id', 'employee_id.department_id',
                        'employee_id.company_id')

        payslips = Payslip.search(domain)
        totals = slip_totals(payslips)

        # SCHEMECTX P2 — cost by month, by payroll scheme, or by country.
        # A payslip already knows its scheme (`formula_config_id`), and the
        # scheme knows its country and its money, so the three groupings are
        # one walk. Currency is part of the KEY: rupees and dong are never
        # added together, they come back as two rows.
        group_by = self._sc_group_by(message, context)
        if group_by != 'department':
            payslips = self._sc_narrow_slips(payslips, context)
        buckets = {}
        order = {}
        for slip in payslips:
            scheme = self._sc_slip_scheme(slip)
            if group_by == 'scheme':
                label = (scheme.name or scheme.display_name) if scheme \
                    else _SC_UNASSIGNED
                sort_key = label
            elif group_by == 'country':
                label = ((scheme.country_id.name or scheme.country_code)
                         if (scheme and scheme.country_id) else '') \
                    or (slip.company_id.country_id.name or _SC_NO_COUNTRY)
                sort_key = label
            else:
                label = slip.date_from.strftime('%b %Y')
                sort_key = slip.date_from.strftime('%Y-%m')
            money = self._sc_money(slip, scheme)
            key = (sort_key, money['name'])
            order.setdefault(key, label)
            data = buckets.setdefault(
                key, {'label': label, 'gross': 0, 'net': 0, 'count': 0,
                      'money': money})

            # Gross and net come from the scheme's own answer for each line,
            # through the shared helper, so an answer here agrees with the pay
            # run it is quoting. Reading the rule category instead added
            # `GROSS` to `BASIC` on a scheme that reports both, and reported
            # nothing at all on a scheme that has neither category.
            data['net'] += totals[slip.id]['net']
            data['gross'] += totals[slip.id]['gross']
            data['count'] += 1

        result = [
            {
                'month': v['label'],
                'group': v['label'],
                'group_by': 'month' if group_by == 'department' else group_by,
                'gross_cost': round(v['gross'], 2),
                'net_cost': round(v['net'], 2),
                'payslip_count': v['count'],
                'currency': v['money']['symbol'],
                'currency_name': v['money']['name'],
            }
            for k, v in sorted(buckets.items())
        ]

        shape = 'month' if group_by == 'department' else group_by
        return {
            'query_type': _SC_COST_TYPE[shape],
            'title': _SC_COST_TITLE[shape],
            'data': result,
            'group_by': shape,
            'currencies': sorted({r['currency_name'] for r in result
                                  if r['currency_name']}),
            'mixed_currency': len({r['currency_name'] for r in result}) > 1,
            'currency': self.env.company.currency_id.symbol or '$',
            'suggested_chart': 'line' if shape == 'month' else 'bar',
            'drilldown_model': 'hr.payslip',
        }

    def _sc_slip_scheme(self, slip):
        """The payroll scheme a payslip was worked out by, when it has one."""
        if 'formula_config_id' not in slip._fields:
            return None
        return slip.formula_config_id or None

    def _sc_narrow_slips(self, slips, context):
        """The same `scheme` / `country` filter, applied to payslips."""
        wanted_scheme = (context or {}).get('scheme')
        wanted_country = (context or {}).get('country')
        if not wanted_scheme and not wanted_country:
            return slips

        def keep(slip):
            scheme = self._sc_slip_scheme(slip)
            if wanted_scheme:
                if not scheme:
                    return False
                if str(wanted_scheme).isdigit():
                    if scheme.id != int(wanted_scheme):
                        return False
                elif str(wanted_scheme).lower() not in (scheme.name or '').lower():
                    return False
            if wanted_country:
                code = (scheme.country_code or '') if scheme else ''
                name = (scheme.country_id.name or '') if scheme else ''
                if str(wanted_country).strip().lower() not in (
                        code.lower(), name.lower()):
                    return False
            return True

        return slips.filtered(keep)

    def _query_trend_data(self, message, context):
        """Query trend data — delegates to payroll cost trend.

        Deliberately NOT guarded: it owns no query of its own, and the
        delegate is guarded. Wrapping it would only mean a refusal named
        after the wrong topic.
        """
        return self._query_payroll_cost_data(message, context)

    @_guarded('department')
    def _query_department_data(self, message, context):
        """Query department-level summary.

        SCHEMECTX P2 — the grouping is pinned to departments here whatever the
        question's other words say. This table MERGES salary and headcount on
        the department name, and a salary half grouped by scheme would merge
        onto nothing.
        """
        context = dict(context or {}, pb_group_by='department')
        salary_data = self._query_salary_data(message, context)
        headcount_data = self._query_headcount_data(message, context)

        # A refused half must not be merged as an empty one: two zeroes in a
        # department table read as "nobody works here", which is a different
        # and much worse answer than "you may not see this".
        for part in (salary_data, headcount_data):
            if part.get('access_refused'):
                return part

        # Merge data
        dept_map = {}
        for item in salary_data['data']:
            dept_map[item['department']] = {
                'department': item['department'],
                'headcount': 0,
                'total_salary': item['total_salary'],
                'average_salary': item['average_salary'],
            }
        for item in headcount_data['data']:
            if item['department'] in dept_map:
                dept_map[item['department']]['headcount'] = item['headcount']
            else:
                dept_map[item['department']] = {
                    'department': item['department'],
                    'headcount': item['headcount'],
                    'total_salary': 0,
                    'average_salary': 0,
                }

        return {
            'query_type': 'department_summary',
            'title': 'Department-wise Payroll Summary',
            'data': list(dept_map.values()),
            'total_departments': len(dept_map),
            'suggested_chart': 'bar',
            'drilldown_model': 'hr.employee',
            'drilldown_kind': 'department',
            'drilldown_keys': headcount_data.get('drilldown_keys') or {},
        }

    @_guarded('individual')
    def _query_individual_data(self, message, context):
        """Query individual employee data — NAMES, TITLES AND SALARIES.

        This is the one path in PayAI that sends individually-identifying pay
        to an external model provider, so it carries a group gate on top of
        the ORM's. Below the gate the caller gets the aggregate answer plus a
        note saying what was withheld and why — a substitution the reader can
        see is better than a shorter list they cannot account for.
        """
        if not any(self.env.user.has_group(g) for g in INDIVIDUAL_SALARY_GROUPS):
            aggregate = self._query_salary_data(message, context)
            if aggregate.get('access_refused'):
                # The harder refusal wins: they may not see the wage table at
                # all, so there is no aggregate to fall back to.
                return aggregate
            aggregate = dict(aggregate)
            aggregate['individual_data_withheld'] = True
            aggregate['access_note'] = self._individual_gate_note()
            _logger.info(
                "PayAI: individual salary detail withheld from uid %s — "
                "neither payroll manager nor final approver.", self.env.uid)
            return aggregate

        Employee = self.env['hr.employee']
        Contract = self.env['hr.contract']

        # Try to extract employee name from message
        employees = Employee.search(
            [('active', '=', True)] + self._reach('company_id', 'department_id'), limit=20)

        result = []
        for emp in employees:
            # PAYAIPRIVACY — the wage shown beside a person is the one from
            # their own company: a second open contract in another company is
            # not inside the asker's reach just because the person is.
            contract = Contract.search([
                ('employee_id', '=', emp.id),
                ('state', '=', 'open'),
                ('company_id', '=', emp.company_id.id),
            ], limit=1)

            if contract:
                result.append({
                    'employee': emp.name,
                    'department': emp.department_id.name or 'N/A',
                    'job_title': emp.job_title or emp.job_id.name or 'N/A',
                    'salary': round(contract.wage, 2),
                })

        return {
            'query_type': 'individual_employees',
            'title': 'Employee Salary Details',
            'data': sorted(result, key=lambda x: x['salary'], reverse=True),
            'total_employees': len(result),
            'currency': self.env.company.currency_id.symbol or '$',
            'suggested_chart': 'bar',
            'drilldown_model': 'hr.employee',
        }

    @_guarded('periods')
    def _query_payroll_periods(self, message, context):
        """Query payroll periods — which months have payslips been generated."""
        Payslip = self.env['hr.payslip']

        # Counted by the database, by month and state.
        month_data = {}
        for month, state, count in Payslip._read_group(
                self._reach('company_id', 'employee_id.department_id', 'employee_id.company_id'),
                ['date_from:month', 'state'], ['__count']):
            row = month_data.setdefault(month.strftime('%Y-%m'), {
                'month': month.strftime('%b %Y'), 'draft': 0, 'done': 0, 'paid': 0, 'total': 0})
            row['done' if state in ('done', 'paid') else 'draft'] += count
            row['total'] += count

        result = [v for k, v in sorted(month_data.items())]

        return {
            'query_type': 'payroll_periods',
            'title': 'Payroll Periods Generated',
            'data': result,
            'total_months': len(result),
            'total_payslips': sum(d['total'] for d in result),
            'total_done': sum(d['done'] for d in result),
            'total_draft': sum(d['draft'] for d in result),
            'suggested_chart': 'bar',
            'drilldown_model': 'hr.payslip',
        }

    @_guarded('summary')
    def _query_general_summary(self, context):
        """Generate a general payroll summary."""
        Employee = self.env['hr.employee']
        Contract = self.env['hr.contract']

        people = [('active', '=', True)] + self._reach('company_id', 'department_id')
        open_contracts = [('state', '=', 'open')] + self._reach('company_id', 'department_id')
        active_employees = Employee.search_count(people)
        # Wages in the money of each person's scheme: two currencies have no total.
        contracts = Contract.search_fetch(open_contracts, ['employee_id', 'company_id', 'wage'])
        schemes = self._sc_schemes_for(contracts.mapped('employee_id'))
        active_contracts, wages = len(contracts), {}
        for contract in contracts:
            currency = self._sc_money(contract, schemes.get(contract.employee_id.id))['name']
            row = wages.setdefault(currency, {'contracts': 0, 'total': 0.0})
            row['contracts'] += 1
            row['total'] += contract.wage
        total_wage = sum(row['total'] for row in wages.values()) if len(wages) < 2 else None

        # Get department breakdown
        dept_groups = Employee.read_group(
            people,
            ['department_id'], ['department_id']
        )

        departments = [
            {
                'department': g['department_id'][1] if g['department_id'] else 'Unassigned',
                'count': g['department_id_count'],
            }
            for g in dept_groups
        ]

        return {
            'query_type': 'general_summary',
            'title': 'Payroll Overview',
            'data': {
                'active_employees': active_employees,
                'active_contracts': active_contracts,
                'total_monthly_wage': None if total_wage is None else round(total_wage, 2),
                'average_wage': None if total_wage is None else round(total_wage / max(active_contracts, 1), 2),
                'wages_by_currency': [{
                    'currency': currency, 'active_contracts': row['contracts'],
                    'total_monthly_wage': round(row['total'], 2),
                    'average_wage': round(row['total'] / row['contracts'], 2),
                } for currency, row in wages.items()],
                'departments': departments,
            },
            'currency': self.env.company.currency_id.symbol or '$',
            'suggested_chart': 'doughnut',
            'drilldown_model': 'hr.employee',
        }

    # =========================================================================
    # Forecast / Prediction Query
    # =========================================================================

    @_guarded('forecast')
    def _query_forecast_data(self, message, context):
        """
        Gather 12 months of historical payroll cost data for AI-powered forecasting.
        The AI engine will use this data to predict the next 3 months.
        """
        Payslip = self.env['hr.payslip']

        today = fields.Date.today()
        # Get data for last 12 months
        date_from = today - relativedelta(months=12)
        date_from = date_from.replace(day=1)  # Start of month

        domain = [
            ('state', 'in', ['done', 'paid']),
            ('date_from', '>=', date_from),
        ] + self._reach('company_id', 'employee_id.department_id',
                        'employee_id.company_id')
        if context.get('department_id'):
            domain.append(('employee_id.department_id', '=', context['department_id']))

        payslips = Payslip.search(domain)

        # What the company pays: gross and the employer's share, the reports'
        # "Total payroll cost". This used to add up every line of the payslip,
        # so gross, its parts and net pay were all counted. One row per month
        # and currency: two currencies are never added together.
        totals = slip_totals(payslips)
        monthly_data = {}
        for ps in payslips:
            money = self._sc_money(ps, self._sc_slip_scheme(ps))
            row = monthly_data.setdefault((ps.date_from.strftime('%Y-%m'), money['name']), {
                'label': ps.date_from.strftime('%b %Y'), 'total_cost': 0.0, 'employees': set(), 'money': money})
            row['total_cost'] += totals[ps.id]['gross'] + totals[ps.id]['employer_cost']
            row['employees'].add(ps.employee_id.id)

        result = [{
            'month': month,
            'label': row['label'],
            'total_cost': round(row['total_cost'], 2),
            'employee_count': len(row['employees']),
            'avg_cost_per_employee': round(row['total_cost'] / max(len(row['employees']), 1), 2),
            'currency': row['money']['symbol'],
            'currency_name': row['money']['name'],
        } for (month, _currency), row in sorted(monthly_data.items())]

        # Determine what the user wants to forecast
        forecast_focus = 'total payroll cost'
        if 'headcount' in message:
            forecast_focus = 'headcount'
        elif 'salary' in message or 'wage' in message:
            forecast_focus = 'average salary'

        return {
            'query_type': 'forecast',
            'title': f'Payroll Forecast — {forecast_focus.title()}',
            'data': result,
            'forecast_months': 3,
            'forecast_focus': forecast_focus,
            'mixed_currency': len({r['currency_name'] for r in result}) > 1,
            'currency': self.env.company.currency_id.symbol or '$',
            'suggested_chart': 'line',
            'is_forecast': True,
            'instructions': (
                'Based on the historical data provided, PREDICT the next 3 months values. '
                'In the chart, use a SOLID line for historical data and a DASHED line '
                'with a lighter color/opacity for the forecasted period. '
                'Add a fill/shaded area under the forecast to indicate uncertainty. '
                'Include your confidence level and reasoning in the insights.'
            ),
            'drilldown_model': 'hr.payslip',
        }

