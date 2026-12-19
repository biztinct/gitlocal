# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""`pb.remote.hr` — remote work as HR sees it (PORTAL3 P4).

Two screens talk only to this model:

  * "Remote work rules" (Settings › HR): ONE page per country. Load, save in
    place, start / stop using, and a try-it example that runs the SAME
    `pb.remote.rules.evaluate` and `route` the employee's send runs, on the
    unsaved answers, writing nothing (a virtual copy of the rules record).
  * "Remote work" (Workforce, beside Time Off): the requests list, a detail
    drawer, HR's cancel, and the Excel file.

THE GATE IS HERE, NOT ONLY ON THE CARD. Every public method checks the
caller's group first (rules: HR manager; requests: HR officer) and that the
record belongs to one of the companies the caller is working in. Reads then
run under sudo and return only what the screens draw. Ids that come from the
screen (people, logins, job titles, countries) are checked against the
rules' own company before anything is written.
"""

import base64
import logging
from collections import defaultdict

import pytz

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date, format_datetime
from odoo.tools.translate import LazyTranslate

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

RULES_GROUP = 'hr.group_hr_manager'
LIST_GROUP = 'hr.group_hr_user'

#: Requests per page on the list.
PAGE = 40
#: Most rows in one Excel file.
EXPORT_CAP = 5000
#: Shortest reason HR may give when cancelling.
MIN_REASON = 6
#: Search results per people box.
PEOPLE_LIMIT = 20

#: The answers the rules screen may write, by kind.
INT_KEYS = ('days_per_year', 'requests_per_year', 'days_per_request', 'office_every_weeks')
BOOL_KEYS = ('allow_abroad', 'equipment_rule', 'office_days_on')
TEXT_KEYS = ('home_city', 'home_city_aliases')

#: HR's words per status (the employee's own page speaks to the person).
#: A dict of single `_lt` calls on purpose, so the term export finds them.
HR_STATUS = {
    'draft': _lt('Sent back'),
    'submitted': _lt('Waiting'),
    'blocked': _lt('Waiting — nobody can approve yet'),
    'approved': _lt('Approved'),
    'cut_short': _lt('Ended early by HR'),
    'refused': _lt('Refused'),
    'withdrawn': _lt('Withdrawn'),
    'cancelled': _lt('Cancelled by the person'),
    'hr_cancelled': _lt('Cancelled by HR'),
}
HR_TONES = {
    'draft': 'act', 'submitted': 'wait', 'blocked': 'wait', 'approved': 'ok',
    'cut_short': 'ok', 'refused': 'no', 'withdrawn': 'off', 'cancelled': 'off',
    'hr_cancelled': 'off',
}
#: The status filter: key -> states.
STATUS_FILTER = {
    'waiting': ('submitted',),
    'approved': ('approved',),
    'sent_back': ('draft',),
    'refused': ('refused',),
    'ended': ('cancelled',),
}


class PbRemoteHr(models.AbstractModel):
    _name = 'pb.remote.hr'
    _description = 'Remote work for HR (screens)'

    # ================================================================ gates
    @api.model
    def _rh_gate(self, group):
        if self.env.su:
            return
        if not self.env.user.has_group(group):
            raise AccessError(self.env._("You cannot open remote work for HR."))

    @api.model
    def _rh_companies(self):
        return self.env.companies

    @api.model
    def _rh_policy(self, policy_id):
        self._rh_gate(RULES_GROUP)
        try:
            pol = self.env['pb.remote.policy'].sudo().with_context(active_test=False).browse(
                int(policy_id or 0)).exists()
        except (TypeError, ValueError):
            pol = None
        if not pol or pol.company_id not in self._rh_companies():
            raise AccessError(self.env._("Those rules are not in a company you work in."))
        return pol

    @api.model
    def _rh_request(self, rec_id):
        self._rh_gate(LIST_GROUP)
        try:
            rec = self.env['pb.remote.work'].sudo().browse(int(rec_id or 0)).exists()
        except (TypeError, ValueError):
            rec = None
        if not rec or rec.company_id not in self._rh_companies():
            raise AccessError(self.env._("That request is not in a company you work in."))
        return rec

    @api.model
    def _rh_bad_input(self):
        return UserError(self.env._(
            "The screen sent something this cannot read. Reload the page and try again."))

    @api.model
    def _rh_dict(self, value):
        """A screen answer that must be a dictionary (or nothing)."""
        if value in (None, False, ''):
            return {}
        if not isinstance(value, dict):
            raise self._rh_bad_input()
        return value

    @api.model
    def _rh_list(self, value):
        """A screen answer that must be a list (or nothing)."""
        if value in (None, False, ''):
            return []
        if not isinstance(value, (list, tuple)):
            raise self._rh_bad_input()
        return list(value)

    # ------------------------------------------------- "someone else saved"
    @api.model
    def _rh_claim(self, pol, revision):
        """Move the rules' edit number on by one, in ONE guarded UPDATE, only
        when the number is still ``revision`` (the number the screen loaded);
        otherwise someone else saved first. Every save, start and stop from the
        screen sends it: a call without one is refused (0 is a real number, the
        first one). Two saves at the same instant: the second waits for the
        first's row lock and, under REPEATABLE READ, fails to serialize; the
        server replays it, it now reads the new number and is refused here."""
        if revision is None or isinstance(revision, bool) or revision == '':
            raise self._rh_bad_input()
        try:
            expected = int(revision)
        except (TypeError, ValueError):
            raise self._rh_bad_input() from None
        cr = self.env.cr
        cr.execute("UPDATE pb_remote_policy SET edit_version = COALESCE(edit_version, 0) + 1 "
                   "WHERE id = %s AND COALESCE(edit_version, 0) = %s RETURNING id",
                   [pol.id, expected])
        if not cr.fetchone():
            raise UserError(self.env._(
                "Someone else changed these rules a moment ago. Reload to see their change."))
        pol.invalidate_recordset(['edit_version'])

    # ================================================================ words
    @api.model
    def _rh_date(self, day, fmt='d MMM yyyy'):
        return format_date(self.env, day, date_format=fmt) if day else ''

    @api.model
    def _rh_person(self, emp):
        """An employee as the screen shows it, with "has a login"."""
        if not emp:
            return False
        live = self.env['pb.remote.rules'].live_user(emp)
        return {'id': emp.id, 'name': emp.name or '', 'job': emp.job_id.name or emp.job_title or '',
                'login': bool(live)}

    @api.model
    def _rh_user(self, user):
        if not user:
            return False
        return {'id': user.id, 'name': user.name or '', 'job': user.login or '',
                'login': bool(user.active)}

    # ========================================================= rules screen
    @api.model
    def rules_overview(self):
        """Every rules record of the companies the reader works in, and the
        choices to add one."""
        self._rh_gate(RULES_GROUP)
        Policy = self.env['pb.remote.policy'].sudo()
        rows = []
        for pol in Policy.search([('company_id', 'in', self._rh_companies().ids)],
                                 order='company_id, country_id'):
            rows.append({'id': pol.id, 'company': pol.company_id.name or '',
                         'country': pol.country_id.name or '', 'code': pol.country_id.code or '',
                         'city': pol.home_city or '', 'in_use': pol.in_use,
                         'staff': pol._rw_staff_count()})
        companies = [{'id': c.id, 'name': c.name} for c in self._rh_companies()]
        countries = [{'id': c.id, 'name': c.name, 'code': c.code or ''}
                     for c in self.env['res.country'].sudo().search([], order='name')]
        return {'rules': rows, 'companies': companies, 'countries': countries,
                'company_id': self.env.company.id, 'can_edit': True}

    @api.model
    def rules_create(self, company_id, country_id, home_city):
        """New rules for one company and country: "Not in use yet"."""
        self._rh_gate(RULES_GROUP)
        _ = self.env._
        company = self.env['res.company'].sudo().browse(int(company_id or 0)).exists()
        if not company or company not in self._rh_companies():
            raise AccessError(_("That company is not one you work in."))
        country = self.env['res.country'].sudo().browse(int(country_id or 0)).exists()
        if not country:
            raise UserError(_("Choose the country."))
        city = (home_city or '').strip()[:80]
        if not city:
            raise UserError(_("Write the home city."))
        Policy = self.env['pb.remote.policy'].sudo()
        if Policy.search_count([('company_id', '=', company.id), ('country_id', '=', country.id)]):
            raise UserError(_("This company already has remote work rules for this country. Change those instead."))
        zones = pytz.country_timezones.get((country.code or '').upper(), [])
        tzname = zones[0] if zones else (company.partner_id.tz or self.env.user.tz or 'UTC')
        try:
            with self.env.cr.savepoint():
                pol = Policy.create({
                    'name': _("Remote work rules · %s", country.name),
                    'company_id': company.id, 'country_id': country.id,
                    'home_city': city, 'home_tz': tzname, 'in_use': False})
        except ValidationError as exc:
            raise UserError(exc.args[0]) from None
        return self.rules_load(pol.id)

    @api.model
    def rules_load(self, policy_id):
        pol = self._rh_policy(policy_id)
        return {
            'values': self._rh_values(pol),
            'problems': pol._rw_start_problems(),
            'staff': pol._rw_staff_count(),
            'locations': [{'value': str(loc.id), 'label': loc.name}
                          for loc in self.env['hr.work.location'].sudo().search(
                              [('company_id', 'in', [pol.company_id.id, False])], order='name')],
            'tz_choices': self._rh_zones(pol.country_id, pol.home_tz),
            'today': fields.Date.to_string(self.env['pb.remote.rules'].person_today(
                self.env['hr.employee'], pol)),
        }

    @api.model
    def _rh_zones(self, country, current):
        zones = list(pytz.country_timezones.get((country.code or '').upper(), []) if country else [])
        if current and current not in zones:
            zones.append(current)
        Me = self.env['pb.me.remote']
        return [{'value': z, 'label': Me._zone_label(z)} for z in zones]

    @api.model
    def _rh_values(self, pol):
        return {
            'id': pol.id,
            'revision': str(pol.edit_version or 0),
            'company': {'id': pol.company_id.id, 'name': pol.company_id.name or ''},
            'country': {'id': pol.country_id.id, 'name': pol.country_id.name or '',
                        'code': pol.country_id.code or ''},
            'in_use': pol.in_use,
            'in_use_since': self._rh_date(pol.in_use_since and pol.in_use_since.date()),
            'home_city': pol.home_city or '',
            'home_city_aliases': pol.home_city_aliases or '',
            'home_tz': pol.home_tz or '',
            'days_per_year': pol.days_per_year,
            'requests_per_year': pol.requests_per_year,
            'days_per_request': pol.days_per_request,
            'max_time_difference': pol.max_time_difference,
            'allow_abroad': pol.allow_abroad,
            'equipment_rule': pol.equipment_rule,
            'country_head': self._rh_person(pol.country_head_id),
            'ceo': self._rh_person(pol.ceo_id),
            'standin': self._rh_user(pol.ceo_standin_user_id),
            'leadership': [self._rh_person(e) for e in pol.leadership_ids],
            'hr_users': [self._rh_user(u) for u in pol.hr_user_ids],
            'office_location': str(pol.office_location_id.id or ''),
            'office_days_on': pol.office_days_on,
            'office_first_date': fields.Date.to_string(pol.office_first_date) or '',
            'office_every_weeks': pol.office_every_weeks or 1,
            'office_jobs': [{'id': j.id, 'name': j.name or ''} for j in pol.office_excluded_job_ids],
            'arrangements': [{'id': x.id, 'employee': self._rh_person(x.employee_id),
                              'note': x.note or '',
                              'date_to': fields.Date.to_string(x.date_to) or ''}
                             for x in pol.office_exception_ids],
        }

    # ---------------------------------------------------------- the answers
    @api.model
    def _rh_clean(self, pol, values):
        """The screen's answers as field values, every id checked against
        the rules' own company. Raises UserError in plain words."""
        _ = self.env._
        values = self._rh_dict(values)
        for key in ('leadership', 'hr_users', 'office_jobs', 'arrangements'):
            if key in values:
                values = dict(values, **{key: self._rh_list(values[key])})
        out = {}
        for key in INT_KEYS:
            if key in values:
                try:
                    out[key] = int(float(values[key]))
                except (TypeError, ValueError):
                    raise UserError(_("Type a whole number.")) from None
        if 'max_time_difference' in values:
            try:
                out['max_time_difference'] = round(float(values['max_time_difference']), 2)
            except (TypeError, ValueError):
                raise UserError(_("Type the largest time difference in hours, for example 5 or 5.5.")) from None
        for key in BOOL_KEYS:
            if key in values:
                out[key] = bool(values[key])
        for key in TEXT_KEYS:
            if key in values:
                out[key] = (values[key] or '').strip()[:200] or False
        if 'home_city' in values and not out.get('home_city'):
            raise UserError(_("Write the home city."))
        if 'home_tz' in values:
            tzname = (values['home_tz'] or '').strip()
            if tzname not in pytz.all_timezones_set:
                raise UserError(_("Choose a real time zone for the home city."))
            out['home_tz'] = tzname
        if 'office_first_date' in values:
            raw = values['office_first_date']
            try:
                out['office_first_date'] = fields.Date.to_date(raw) if raw else False
            except (TypeError, ValueError):
                raise UserError(_("Choose the first office day from the calendar.")) from None
        company = pol.company_id
        Emp = self.env['hr.employee'].sudo()
        User = self.env['res.users'].sudo()

        def employees(ids):
            ids = [int(i) for i in (ids or []) if str(i).isdigit()]
            found = Emp.browse(ids).exists()
            if len(found) != len(set(ids)) or any(e.company_id and e.company_id != company for e in found):
                raise UserError(_("Choose people from %s only.", company.name))
            return found

        def users(ids):
            ids = [int(i) for i in (ids or []) if str(i).isdigit()]
            found = User.browse(ids).exists()
            if len(found) != len(set(ids)) or any(
                    u.share or company not in u.company_ids for u in found):
                raise UserError(_("Choose logins that can work in %s only.", company.name))
            return found

        for key, field in (('country_head', 'country_head_id'), ('ceo', 'ceo_id')):
            if key in values:
                out[field] = employees([values[key]] if values[key] else []).id or False
        if 'standin' in values:
            out['ceo_standin_user_id'] = users([values['standin']] if values['standin'] else []).id or False
        if 'leadership' in values:
            out['leadership_ids'] = [(6, 0, employees(values['leadership']).ids)]
        if 'hr_users' in values:
            out['hr_user_ids'] = [(6, 0, users(values['hr_users']).ids)]
        if 'office_location' in values:
            raw = values['office_location']
            if raw and not str(raw).isdigit():
                raise UserError(_("Choose a work location from the list."))
            loc = self.env['hr.work.location'].sudo().browse(int(raw or 0)).exists()
            if raw and (not loc or (loc.company_id and loc.company_id != company)):
                raise UserError(_("Choose a work location for this company."))
            out['office_location_id'] = loc.id or False
        if 'office_jobs' in values:
            ids = [int(i) for i in (values['office_jobs'] or []) if str(i).isdigit()]
            jobs = self.env['hr.job'].sudo().browse(ids).exists()
            if len(jobs) != len(set(ids)) or any(j.company_id and j.company_id != company for j in jobs):
                raise UserError(_("Choose job titles from %s only.", company.name))
            out['office_excluded_job_ids'] = [(6, 0, jobs.ids)]
        return out

    @api.model
    def _rh_arrangements(self, pol, rows):
        """Replace the list of people with an existing remote arrangement."""
        _ = self.env._
        Row = self.env['pb.remote.policy.exception'].sudo()
        keep, seen = Row.browse(), set()
        for raw in self._rh_list(rows)[:500]:
            if not isinstance(raw, dict) or not isinstance(raw.get('employee') or {}, dict):
                raise self._rh_bad_input()
            emp_id = raw.get('employee_id') or (raw.get('employee') or {}).get('id')
            try:
                emp = self.env['hr.employee'].sudo().browse(int(emp_id or 0)).exists()
            except (TypeError, ValueError):
                raise self._rh_bad_input() from None
            if not emp or (emp.company_id and emp.company_id != pol.company_id):
                raise UserError(_("Choose people from %s only.", pol.company_id.name))
            if emp.id in seen:
                raise UserError(_("%s is on the list twice.", emp.name))
            seen.add(emp.id)
            try:
                date_to = fields.Date.to_date(raw.get('date_to')) if raw.get('date_to') else False
            except (TypeError, ValueError):
                raise UserError(_("Choose the end date from the calendar.")) from None
            vals = {'employee_id': emp.id, 'note': (raw.get('note') or '').strip()[:200] or False,
                    'date_to': date_to}
            row = pol.office_exception_ids.filtered(lambda r: r.employee_id == emp)[:1]
            if row:
                row.write(vals)
            else:
                row = Row.create(dict(vals, policy_id=pol.id))
            keep |= row
        (pol.office_exception_ids - keep).unlink()

    @api.model
    def rules_save(self, policy_id, values, revision=None):
        """Save the screen's answers in place. A change made by someone
        else since the screen loaded is not overwritten."""
        _ = self.env._
        pol = self._rh_policy(policy_id)
        values = self._rh_dict(values)
        vals = self._rh_clean(pol, values)
        # first: a stale screen is refused before anything is written
        self._rh_claim(pol, revision)
        try:
            with self.env.cr.savepoint():
                pol.write(vals)
                if 'arrangements' in values:
                    self._rh_arrangements(pol, values['arrangements'])
                if pol.in_use:
                    blockers = [p for p in pol._rw_start_problems() if p['kind'] == 'block']
                    if blockers:
                        raise UserError(_("These rules are in use, so this cannot be saved: %s",
                                          blockers[0]['text']))
        except ValidationError as exc:
            raise UserError(exc.args[0]) from None
        return self.rules_load(pol.id)

    @api.model
    def rules_start(self, policy_id, revision=None):
        """"Start using these rules": refused, in plain words, while anything
        is missing, and refused to a screen older than the last change."""
        _ = self.env._
        pol = self._rh_policy(policy_id)
        self._rh_claim(pol, revision)
        blockers = [p['text'] for p in pol._rw_start_problems() if p['kind'] == 'block']
        if blockers:
            raise UserError(_("Not yet. %s", ' '.join(blockers)))
        if not pol.in_use:
            pol.write({'in_use': True, 'in_use_since': fields.Datetime.now()})
        return self.rules_load(pol.id)

    @api.model
    def rules_stop(self, policy_id, revision=None):
        """Stop using the rules: nobody is covered any more; every request
        stays as it is and readable. Refused to a screen older than the last
        change."""
        pol = self._rh_policy(policy_id)
        self._rh_claim(pol, revision)
        pol.write({'in_use': False})
        return self.rules_load(pol.id)

    # ------------------------------------------------------------ people
    @api.model
    def rules_people(self, policy_id, query='', kind='employee'):
        """People, logins or job titles of the rules' company for a picker."""
        pol = self._rh_policy(policy_id)
        query = (query or '').strip()[:60]
        company = pol.company_id
        if kind == 'user':
            dom = [('share', '=', False), ('company_ids', 'in', company.ids)]
            if query:
                dom += ['|', ('name', 'ilike', query), ('login', 'ilike', query)]
            return [self._rh_user(u) for u in self.env['res.users'].sudo().search(
                dom, limit=PEOPLE_LIMIT, order='name')]
        if kind == 'job':
            dom = [('company_id', 'in', [company.id, False])]
            if query:
                dom += [('name', 'ilike', query)]
            return [{'id': j.id, 'name': j.name or ''} for j in self.env['hr.job'].sudo().search(
                dom, limit=PEOPLE_LIMIT, order='name')]
        dom = [('company_id', '=', company.id)]
        if kind == 'covered' and 'payroll_country' in self.env['hr.employee']._fields:
            dom += [('payroll_country', '=', pol.country_id.code or '')]
        if query:
            dom += [('name', 'ilike', query)]
        return [self._rh_person(e) for e in self.env['hr.employee'].sudo().search(
            dom, limit=PEOPLE_LIMIT, order='name')]

    # ----------------------------------------------------------- try it
    @api.model
    def _rh_virtual(self, pol, values):
        """The rules as the screen has them now (saved + unsaved answers),
        as a virtual record: nothing is written."""
        vals = self._rh_clean(pol, values)
        return pol.new(vals, origin=pol)

    @api.model
    def rules_preview(self, policy_id, values=None, sample=None):
        """The right-hand side: the try-it verdict for one person, place and
        dates, and the next six office days. Uses the unsaved answers;
        writes nothing."""
        _ = self.env._
        pol = self._rh_policy(policy_id)
        sample = self._rh_dict(sample)
        values = self._rh_dict(values)
        try:
            virtual = self._rh_virtual(pol, values)
        except UserError as exc:
            return {'invalid': exc.args[0], 'try': None, 'office': [], 'office_warnings': []}
        invalid = self._rh_numbers_problem(virtual)
        emp = self.env['hr.employee']
        if sample.get('employee_id'):
            try:
                emp = self.env['hr.employee'].sudo().browse(int(sample['employee_id'] or 0)).exists()
            except (TypeError, ValueError):
                raise self._rh_bad_input() from None
            if emp and emp.company_id != pol.company_id:
                emp = self.env['hr.employee']
        Rules = self.env['pb.remote.rules']
        today = Rules.person_today(emp, pol)
        preview = Rules.office_preview(virtual, today, 6, emp or None)
        office = [{'date': fields.Date.to_string(o['date']),
                   'label': self._rh_date(o['date'], 'EEE d MMM yyyy'),
                   'skipped': o['skipped'], 'holiday': o['holiday']}
                  for o in preview]
        warnings = []
        if emp and preview and all(o['skipped'] for o in preview):
            office = office[:2]
            warnings.append(_("%s does not work on these office days, so they are never asked "
                              "to come in.", emp.name))
        if not emp:
            # the list follows the company's working hours; say so when some
            # covered people follow hours without that holiday
            for gap in Rules.office_holiday_gaps(virtual, preview):
                day = self._rh_date(gap['date'], 'EEE d MMM yyyy')
                warnings.append(
                    _("1 person covered by these rules follows working hours without the "
                      "holiday on %s, so it is an office day for them.", day) if gap['count'] == 1
                    else _("%(count)s people covered by these rules follow working hours without "
                           "the holiday on %(day)s, so it is an office day for them.",
                           count=gap['count'], day=day))
        return {'invalid': invalid, 'try': self._rh_try(virtual, emp, sample) if emp else None,
                'office': office, 'office_warnings': warnings}

    @api.model
    def _rh_numbers_problem(self, pol):
        _ = self.env._
        if not 1 <= pol.days_per_year <= 366:
            return _("Working days a year must be between 1 and 366.")
        if not 1 <= pol.requests_per_year <= 366:
            return _("Requests a year must be between 1 and 366.")
        if not 1 <= pol.days_per_request <= pol.days_per_year:
            return _("Working days in one request must be at least 1 and not more than the working days a year.")
        if not 0 <= pol.max_time_difference <= 26:
            return _("The largest time difference must be between 0 and 26 hours.")
        if pol.office_days_on and not 1 <= (pol.office_every_weeks or 0) <= 52:
            return _("Office days repeat every 1 to 52 weeks.")
        return ''

    @api.model
    def sample_vals(self, sample):
        """The try-it's answers in the shape the employee's form sends. The
        person's own answers (why, phone, address, the cost tick) are filled
        so only the rules decide."""
        sample = sample or {}
        return {
            'place_kind': sample.get('place_kind') or '',
            'country_id': str(sample.get('country_id') or ''),
            'city': (sample.get('city') or '').strip()[:80],
            'tz': sample.get('tz') or '',
            'date_from': sample.get('date_from') or '',
            'date_to': sample.get('date_to') or '',
            'purpose': '-', 'contact_phone': '-', 'contact_address': '-',
            'asset_ids': [], 'other_item': '', 'cost_ack': True,
        }

    @api.model
    def _rh_try(self, pol, emp, sample):
        _ = self.env._
        Rules = self.env['pb.remote.rules']
        Policy = self.env['pb.remote.policy']
        code = Policy._rw_country_code(emp)
        if (code or '').upper() != (pol.country_id.code or '').upper():
            country = self.env['res.country'].sudo().search([('code', '=', code)], limit=1) if code else None
            return {'covered': False, 'verdict': 'not_covered',
                    'reason': _("%(name)s works in %(country)s, so these rules do not cover them.",
                                name=emp.name, country=country.name) if country
                    else _("%s has no country of work, so no rules cover them.", emp.name)}
        check = Rules.evaluate(emp, pol, self.sample_vals(sample))
        blocks = [p for p in check['problems'] if p['kind'] in ('limit', 'not_eligible')]
        inputs = [p for p in check['problems'] if p['kind'] == 'input']
        notes = [p for p in check['problems'] if p['kind'] == 'note']
        verdict = 'allowed' if check['ok'] else 'not_allowed' if (blocks or notes) else 'incomplete'
        route = Rules.route(emp, pol)
        steps = []
        for step in route['steps']:
            if step['key'] == 'mgr':
                user = Rules.live_user(emp.parent_id)
                person = emp.parent_id
            elif step['key'] == 'head':
                user = Rules.head_users(emp, pol)
                person = pol.country_head_id
            else:
                user = Rules.ceo_users(emp, pol)
                person = pol.ceo_id if Rules.live_user(pol.ceo_id) else None
            name = user[:1].name if user else (person.name if person else '')
            steps.append({'role': _('Their manager') if step['key'] == 'mgr' else step['role'],
                          'name': name or _('Nobody named'), 'ready': bool(user)})
        left = [{'year': row['year'],
                 'text': _("Days left in %(year)s after this: %(left)s of %(limit)s",
                           left=max(0, row['left_after']), limit=row['limit'], year=row['year']),
                 'low': row['left_after'] < 0} for row in check['left']]
        return {
            'covered': True,
            'verdict': verdict,
            'reason': (blocks or notes or inputs or [{'text': ''}])[0]['text'],
            'working_days': check['working_days'],
            'days_label': self.env['pb.me.remote'].days_label(check['working_days']),
            'left': left,
            'requests_left': None if check['requests_left'] is None else max(0, check['requests_left']),
            'time_diff': check['time_diff_label'],
            'tz_choices': [{'value': z, 'label': self.env['pb.me.remote']._zone_label(z)}
                           for z in check['tz_choices']],
            'steps': steps,
            'hr': ', '.join(Rules.hr_users(emp, pol).mapped('name')),
            'abroad': check['abroad'],
        }

    # =========================================================== requests
    @api.model
    def _rh_status_key(self, rec):
        return self.env['pb.me.remote'].status_key(rec)

    @api.model
    def _rh_status(self, rec):
        key = self._rh_status_key(rec)
        return {'key': key, 'label': self.env._(HR_STATUS[key]), 'tone': HR_TONES[key]}

    @api.model
    def _rh_domain(self, filters):
        filters = self._rh_dict(filters)
        dom = [('company_id', 'in', self._rh_companies().ids)]
        states = STATUS_FILTER.get(filters.get('status') or '')
        if states:
            dom.append(('state', 'in', states))
        try:
            year = int(filters.get('year') or 0)
        except (TypeError, ValueError):
            year = 0
        if 1900 < year < 3000:
            dom += [('date_from', '<=', '%04d-12-31' % year), ('date_to', '>=', '%04d-01-01' % year)]
        try:
            country = int(filters.get('country_id') or 0)
        except (TypeError, ValueError):
            country = 0
        if country:
            dom.append(('policy_id.country_id', '=', country))
        if filters.get('place') in ('abroad', 'country'):
            dom.append(('place_kind', '=', filters['place']))
        q = (filters.get('q') or '').strip()[:60]
        if q:
            dom += ['|', ('employee_id.name', 'ilike', q), ('city', 'ilike', q)]
        return dom

    @api.model
    def requests_head(self):
        """The list's filter choices."""
        self._rh_gate(LIST_GROUP)
        _ = self.env._
        Work = self.env['pb.remote.work'].sudo()
        base = [('company_id', 'in', self._rh_companies().ids)]
        years = sorted({d.year for d in Work.search(base).mapped('date_from') if d}, reverse=True)
        this_year = fields.Date.context_today(self).year
        if this_year not in years:
            years.insert(0, this_year)
        policies = self.env['pb.remote.policy'].sudo().search(
            [('company_id', 'in', self._rh_companies().ids)])
        countries = sorted({(p.country_id.id, p.country_id.name) for p in policies}, key=lambda c: c[1])
        return {
            'years': years,
            # All years by default, newest dates first: a request for next
            # January must not hide behind a "this year" filter in December.
            'year': '',
            'countries': [{'id': cid, 'name': name} for cid, name in countries],
            'has_rules': bool(policies),
            'statuses': [
                {'key': 'waiting', 'label': _('Waiting')},
                {'key': 'approved', 'label': _('Approved')},
                {'key': 'sent_back', 'label': _('Sent back')},
                {'key': 'refused', 'label': _('Refused')},
                {'key': 'ended', 'label': _('Withdrawn or cancelled')},
            ],
        }

    @api.model
    def _rh_deciding(self, rec):
        _ = self.env._
        key = self._rh_status_key(rec)
        request = rec.approval_request_id
        if key == 'blocked':
            return _("Nobody yet: %s", request.block_reason or '')
        if key != 'submitted' or not request:
            return ''
        step = request.sudo().step_ids.filtered(lambda s: s.status == 'active').sorted('sequence')[:1]
        names = ', '.join(step.seat_ids.filtered(lambda s: s.status == 'open').mapped('acting_user_id.name'))
        return names or (step.title or '')

    @api.model
    def _rh_used(self, recs, years):
        """``{(employee id, year): (days, requests)}`` held in each of
        ``years`` by waiting and approved requests, for the people of
        ``recs``, in one read."""
        Work = self.env['pb.remote.work'].sudo()
        out = defaultdict(lambda: [0, 0])
        for rec in Work.search([('employee_id', 'in', recs.employee_id.ids),
                                ('state', 'in', ('submitted', 'approved'))]):
            for year in years:
                row = out[(rec.employee_id.id, year)]
                row[0] += int((rec.day_split or {}).get(str(year), 0) or 0)
                if rec.date_from and rec.date_from.year == year:
                    row[1] += 1
        return out

    @api.model
    def _rh_row_year(self, rec, year):
        """The year a row's totals are for: the chosen year, or with all
        years shown, the year the request starts in."""
        return year or (rec.date_from.year if rec.date_from
                        else fields.Date.context_today(self).year)

    @api.model
    def _rh_row(self, rec, used, year):
        _ = self.env._
        Me = self.env['pb.me.remote']
        year = self._rh_row_year(rec, year)
        days, reqs = used.get((rec.employee_id.id, year), (0, 0))
        pol = rec.policy_id
        return {
            'id': rec.id,
            'person': rec.employee_id.name or '',
            'job': rec.employee_id.job_id.name or '',
            'where': Me.where_label(rec),
            'abroad': rec.place_kind == 'abroad',
            'dates': Me.dates_label(rec.date_from, rec.date_to),
            'date_from': fields.Date.to_string(rec.date_from),
            'working_days': rec.working_days or 0,
            'status': self._rh_status(rec),
            'deciding': self._rh_deciding(rec),
            'used': _("%(year)s: days %(days)s of %(dlimit)s · requests %(reqs)s of %(rlimit)s",
                      days=days, dlimit=pol.days_per_year, reqs=reqs,
                      rlimit=pol.requests_per_year, year=year),
            'time_difference': Me.env['pb.remote.rules'].hours_label(rec.time_difference)
            if rec.place_kind == 'abroad' else '',
            'sent': self._rh_date(rec.sent_at and rec.sent_at.date()),
        }

    @api.model
    def requests_page(self, filters=None, offset=0):
        self._rh_gate(LIST_GROUP)
        Work = self.env['pb.remote.work'].sudo()
        filters = self._rh_dict(filters)
        dom = self._rh_domain(filters)
        total = Work.search_count(dom)
        try:
            offset = max(0, int(offset or 0))
        except (TypeError, ValueError):
            raise self._rh_bad_input() from None
        recs = Work.search(dom, order='date_from desc, id desc', limit=PAGE, offset=offset)
        try:
            year = int((filters or {}).get('year') or 0)
        except (TypeError, ValueError):
            year = 0
        if not 1900 < year < 3000:
            year = 0
        used = self._rh_used(recs, {self._rh_row_year(r, year) for r in recs})
        counts = {}
        base = self._rh_domain(dict(filters or {}, status=''))
        for key, states in STATUS_FILTER.items():
            counts[key] = Work.search_count(base + [('state', 'in', states)])
        return {'rows': [self._rh_row(r, used, year) for r in recs], 'total': total,
                'offset': offset, 'page': PAGE, 'counts': counts, 'year': year}

    @api.model
    def request_detail(self, rec_id):
        _ = self.env._
        rec = self._rh_request(rec_id)
        Rules = self.env['pb.remote.rules']
        request = rec.approval_request_id
        steps = []
        roles = {'mgr': _('Their manager'), 'head': _('Country head'), 'ceo': _('CEO'),
                 'hr': _('HR is told')}
        if request:
            for step in request.sudo().step_ids.sorted('sequence'):
                if not step.included:
                    continue
                names = ', '.join(step.seat_ids.mapped('acting_user_id.name'))
                if not names and step.kind == 'notify':
                    names = ', '.join(Rules.hr_users(rec.employee_id, rec.policy_id).mapped('name'))
                steps.append({'role': roles.get(step.key) or step.title or '',
                              'names': names,
                              'status': step.status, 'notify': step.kind == 'notify'})
        decisions = []
        if request:
            for d in request.sudo().decision_ids.sorted('stamp'):
                vals = {'who': d.user_id.name or '',
                        'when': format_datetime(self.env, d.stamp, dt_format='d MMM yyyy, HH:mm') if d.stamp else ''}
                if d.action == 'approve':
                    text = _("%(who)s approved it on %(when)s.", **vals)
                elif d.action == 'return':
                    text = _("%(who)s sent it back on %(when)s.", **vals)
                elif d.action == 'reject':
                    text = _("%(who)s turned it down on %(when)s.", **vals)
                elif d.action == 'cancel':
                    text = _("%(who)s withdrew it on %(when)s.", **vals)
                else:
                    text = _("%(who)s acted on it on %(when)s.", **vals)
                decisions.append({'text': text, 'reason': d.reason or ''})
        plan = rec._rw_hr_cancel_plan(Rules.person_today(rec.employee_id, rec.policy_id))
        cancel = None
        if plan:
            cancel = {'mode': plan['mode'],
                      'text': _("The whole request is cancelled. Working days that go back: %s.",
                                plan['back']) if plan['mode'] == 'full'
                      else _("It has started. Working days already worked stay used: %(kept)s. "
                             "Working days from today on go back: %(back)s.",
                             kept=plan['kept'], back=plan['back'])}

        def stamp(user, when):
            if not user:
                return ''
            return _("%(who)s on %(when)s", who=user.name, when=self._rh_date(when and when.date()))

        split = rec.day_split or {}
        Me = self.env['pb.me.remote']
        return {
            'id': rec.id,
            'person': rec.employee_id.name or '',
            'job': rec.employee_id.job_id.name or '',
            'status': self._rh_status(rec),
            'deciding': self._rh_deciding(rec),
            'where': Me.where_label(rec),
            'abroad': rec.place_kind == 'abroad',
            'place_kind': _("Outside the country") if rec.place_kind == 'abroad'
            else _("In the country, outside the home city"),
            'dates': Me.dates_label(rec.date_from, rec.date_to),
            'original_to': self._rh_date(rec.original_date_to) if rec.cut_short else '',
            'working_days': rec.working_days or 0,
            'split': [{'year': y, 'days': n} for y, n in sorted(split.items())] if len(split) > 1 else [],
            'tz': Me._zone_label(rec.tz) if rec.tz in pytz.all_timezones_set else '',
            'time_difference': Rules.hours_label(rec.time_difference) if rec.place_kind == 'abroad' else '',
            'purpose': rec.purpose or '',
            'phone': rec.contact_phone or '',
            'address': rec.contact_address or '',
            'equipment': rec.item_ids.mapped('name'),
            'cost_ack': rec.cost_ack,
            'limits': rec.limits or {},
            'sent': self._rh_date(rec.sent_at and rec.sent_at.date()),
            'steps': steps,
            'decisions': decisions,
            'abroad_ok': stamp(rec.abroad_approved_by, rec.abroad_approved_at),
            'equipment_ok': stamp(rec.equipment_approved_by, rec.equipment_approved_at),
            'return_note': rec.return_note or '',
            'hr_note': rec.hr_note or '',
            'hr_stamp': stamp(rec.hr_by, rec.hr_at),
            'cancel': cancel,
        }

    @api.model
    def request_cancel(self, rec_id, reason):
        """HR cancels an approved request; the person is told."""
        _ = self.env._
        rec = self._rh_request(rec_id)
        reason = (reason or '').strip()[:500]
        if len(reason) < MIN_REASON:
            raise UserError(_("Write why. The person reads it."))
        today = self.env['pb.remote.rules'].person_today(rec.employee_id, rec.policy_id)
        with self.env.cr.savepoint():
            rec._rw_hr_cancel(reason, today)
        return self.request_detail(rec.id)

    @api.model
    def requests_export(self, filters=None):
        """The list as an Excel file. Every text cell is written as text,
        never as a formula (the filter kit's writer)."""
        self._rh_gate(LIST_GROUP)
        _ = self.env._
        from odoo.addons.pb_filter_kit.models.filter_mixin import _xlsx_bytes
        Work = self.env['pb.remote.work'].sudo()
        recs = Work.search(self._rh_domain(filters), order='date_from desc, id desc', limit=EXPORT_CAP)
        Rules = self.env['pb.remote.rules']
        rows = []
        for rec in recs:
            rows.append({
                'person': rec.employee_id.name or '',
                'rules': rec.policy_id.country_id.name or '',
                'city': rec.city or '',
                'country': rec.country_id.name or '',
                'abroad': rec.place_kind == 'abroad',
                'first': fields.Date.to_string(rec.date_from) or '',
                'last': fields.Date.to_string(rec.date_to) or '',
                'days': int(rec.working_days or 0),
                'status': self._rh_status(rec)['label'],
                'deciding': self._rh_deciding(rec),
                'diff': Rules.hours_label(rec.time_difference) if rec.place_kind == 'abroad' else '',
                'purpose': rec.purpose or '',
                'equipment': ', '.join(rec.item_ids.mapped('name')),
                'sent': fields.Date.to_string(rec.sent_at.date()) if rec.sent_at else '',
            })
        columns = [
            {'key': 'person', 'label': _('Person')},
            {'key': 'rules', 'label': _('Country of work')},
            {'key': 'city', 'label': _('City')},
            {'key': 'country', 'label': _('Country')},
            {'key': 'abroad', 'label': _('Abroad')},
            {'key': 'first', 'label': _('First day')},
            {'key': 'last', 'label': _('Last day')},
            {'key': 'days', 'label': _('Working days')},
            {'key': 'status', 'label': _('Status')},
            {'key': 'deciding', 'label': _('Deciding now')},
            {'key': 'diff', 'label': _('Time difference')},
            {'key': 'purpose', 'label': _('Why')},
            {'key': 'equipment', 'label': _('Equipment')},
            {'key': 'sent', 'label': _('Sent on')},
        ]
        data = _xlsx_bytes(_('Remote work'), columns, rows, [c['key'] for c in columns],
                           yes=_('Yes'), no=_('No'))
        return {'file_b64': base64.b64encode(data).decode(),
                'filename': '%s.xlsx' % _('Remote work requests'),
                'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                'count': len(rows)}
