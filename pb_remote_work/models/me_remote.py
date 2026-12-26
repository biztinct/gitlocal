# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""`pb.me.remote` — remote work as the employee pages see it.

THE GUARD IS HERE AS WELL AS IN THE ROUTE. Every public method takes the
session's employee and refuses one that is not the caller's own
(`employee.user_id == env.uid`). Reads and writes then run on `sudo()`
records, which keep `env.uid`, so the creator, the chatter author and the
approval engine's submitter stay the employee. Portal logins have no model
access and get none.

SUDO SWITCHES THE STOCK GUARDS OFF, SO THEY ARE RE-STATED:
  * only the answers the page asks are read (`FORM_KEYS`); the employee, the
    company, the rules record, the state and the frozen numbers are set here;
  * a request reached by id is served only when it is the caller's own;
  * equipment can only be the caller's own open hand-overs;
  * every rule is checked again on the server, inside a lock per person, so
    two quick sends cannot both pass a limit.
"""

import logging
from datetime import timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date
from odoo.tools.translate import LazyTranslate

from .remote_rules import CITY_MAX, OTHER_MAX, PHONE_MAX, TEXT_MAX
from .remote_work import feature_writes

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

#: The answers the form may post. Anything else in the request is ignored.
FORM_KEYS = ('place_kind', 'country_id', 'city', 'tz', 'date_from', 'date_to',
             'purpose', 'contact_phone', 'contact_address', 'other_item')
#: How long a send waits for another send of the same person, in ms.
LOCK_WAIT_MS = 8000
#: A refused request stays in "Needs you" this long.
REFUSED_RECENT_DAYS = 14

#: The pill words per status. A dict of single `_lt` calls on purpose.
STATUS_LABELS = {
    'draft': _lt('Sent back — your turn'),
    'submitted': _lt('Waiting for approval'),
    'blocked': _lt('Waiting — nobody can approve yet'),
    'approved': _lt('Approved'),
    'refused': _lt('Refused'),
    'withdrawn': _lt('Withdrawn'),
    'cancelled': _lt('Cancelled'),
    'hr_cancelled': _lt('Cancelled by HR'),
    'cut_short': _lt('Ended early by HR'),
}
#: My requests tones (pb_me_portal REQUEST_TONES).
STATUS_TONES = {
    'draft': 'act', 'submitted': 'wait', 'blocked': 'wait', 'approved': 'ok',
    'refused': 'no', 'withdrawn': 'off', 'cancelled': 'off',
    'hr_cancelled': 'off', 'cut_short': 'ok',
}


class PbMeRemote(models.AbstractModel):
    _name = 'pb.me.remote'
    _description = 'Remote work on the employee pages'

    # ================================================================ guards
    @api.model
    def _own_emp(self, emp):
        if not isinstance(emp, models.BaseModel) or emp._name != 'hr.employee' or not emp:
            raise AccessError(self.env._("That is not your record."))
        emp = emp.sudo()[:1]
        if emp.user_id.id != self.env.uid:
            raise AccessError(self.env._("That is not your record."))
        return emp

    @api.model
    def own_request(self, emp, rec_id):
        """The request as a sudo record when it is the caller's own, else an
        empty recordset."""
        Work = self.env['pb.remote.work'].sudo()
        try:
            emp = self._own_emp(emp)
            rec = Work.browse(int(rec_id)).exists()
        except (AccessError, TypeError, ValueError):
            return Work.browse()
        return rec if rec and rec.employee_id == emp else Work.browse()

    @api.model
    def policy_for(self, emp):
        return self.env['pb.remote.policy']._rw_for_employee(emp)

    @api.model
    def has_requests(self, emp):
        """Has the person any remote work request of their own?"""
        return bool(emp and self.env['pb.remote.work'].sudo().search_count(
            [('employee_id', '=', emp.id)], limit=1))

    @api.model
    def visible_for_user(self):
        """Is the remote work page for the session's own employee: covered by
        rules, or with requests of their own (after "Stop using these rules"
        or a move to another country they still follow and withdraw them)?
        Used by the home tile and the My Work pill: never raises (a tile must
        never break the home)."""
        try:
            user = self.env.user
            if not user or user._is_public():
                return False
            Emp = self.env['hr.employee'].sudo()
            emp = Emp.search([('user_id', '=', user.id),
                              ('company_id', '=', self.env.company.id)], limit=1) \
                or Emp.search([('user_id', '=', user.id)], limit=1)
            return bool(emp and (self.policy_for(emp) or self.has_requests(emp)))
        except Exception:   # noqa: BLE001 — a tile is never worth a broken page
            _logger.warning('pb_remote_work: the remote work tile could not be read',
                            exc_info=True)
            return False

    # ================================================================ words
    @api.model
    def dates_label(self, d1, d2):
        if not (d1 and d2):
            return ''
        if d1 == d2:
            return format_date(self.env, d1, date_format='d MMM yyyy')
        if d1.year == d2.year:
            return '%s – %s' % (format_date(self.env, d1, date_format='d MMM'),
                                format_date(self.env, d2, date_format='d MMM yyyy'))
        return '%s – %s' % (format_date(self.env, d1, date_format='d MMM yyyy'),
                            format_date(self.env, d2, date_format='d MMM yyyy'))

    @api.model
    def where_label(self, rec):
        return '%s, %s' % (rec.city or '', rec.country_id.name or '')

    @api.model
    def status_key(self, rec):
        if rec.state == 'cancelled':
            return {'withdrawn': 'withdrawn', 'hr': 'hr_cancelled'}.get(rec.cancel_kind, 'cancelled')
        if rec.state == 'approved' and rec.cut_short:
            return 'cut_short'
        if rec.state == 'submitted':
            request = rec.approval_request_id
            if request and request.state == 'blocked':
                return 'blocked'
        return rec.state

    @api.model
    def status(self, rec):
        key = self.status_key(rec)
        return {'key': key, 'label': self.env._(STATUS_LABELS[key]), 'tone': STATUS_TONES[key]}

    # ============================================================== the form
    @api.model
    def form_values(self, post):
        """Only the known answers, trimmed to the lengths the page accepts."""
        vals = {key: (post.get(key) or '').strip() for key in FORM_KEYS}
        vals['city'] = vals['city'][:CITY_MAX]
        vals['contact_phone'] = vals['contact_phone'][:PHONE_MAX]
        vals['contact_address'] = vals['contact_address'][:TEXT_MAX]
        vals['purpose'] = vals['purpose'][:TEXT_MAX]
        vals['other_item'] = vals['other_item'][:OTHER_MAX]
        if vals['place_kind'] not in ('country', 'abroad'):
            vals['place_kind'] = ''
        assets = post.getlist('asset_ids') if hasattr(post, 'getlist') else post.get('asset_ids')
        if isinstance(assets, str):
            assets = [assets]
        vals['asset_ids'] = [a for a in (assets or []) if a][:50]
        vals['cost_ack'] = bool(post.get('cost_ack'))
        return vals

    @api.model
    def copy_values(self, rec):
        """A request's answers as the form shows them ("Ask again")."""
        vals = rec._rw_vals()
        vals.update(date_from=str(rec.date_from or ''), date_to=str(rec.date_to or ''),
                    country_id=str(rec.country_id.id or ''), cost_ack=False,
                    asset_ids=[str(a) for a in vals['asset_ids']])
        return vals

    @api.model
    def evaluate(self, emp, vals, draft=None):
        emp = self._own_emp(emp)
        return self.env['pb.remote.rules'].evaluate(
            emp, self.policy_for(emp), vals, exclude_ids=draft.ids if draft else ())

    @api.model
    def page(self, emp, vals, draft=None):
        """Everything the page draws. Without rules (the person is no longer
        covered) new requests are closed: only the list is drawn."""
        emp = self._own_emp(emp)
        pol = self.policy_for(emp)
        if not pol:
            return {'closed': True, 'policy': pol, 'vals': vals, 'draft': None,
                    'meter': None, 'words': {}, 'rows': self.rows(emp)}
        Rules = self.env['pb.remote.rules']
        check = self.evaluate(emp, vals, draft=draft)
        today = Rules.person_today(emp, pol)
        equipment = [{'id': a.id, 'label': Rules.equipment_label(a),
                      'checked': str(a.id) in [str(x) for x in vals.get('asset_ids') or []]}
                     for a in (Rules.own_equipment(emp) or [])] if pol.equipment_rule else []
        countries = self.env['res.country'].sudo().search(
            [('id', '!=', pol.country_id.id)], order='name')
        tz_choices = [{'value': z, 'label': self._zone_label(z)} for z in check['tz_choices']]
        approvers = self.approvers(emp, pol)
        return {
            'policy': pol,
            'vals': vals,
            'check': check,
            'left_rows': [{'label': self.env._("Left in %s after this", row['year']),
                           'value': self.days_label(max(0, row['left_after'])),
                           'low': row['left_after'] < 0} for row in check['left']],
            # shown, never below 0; the warning colour says "over"
            'requests_left_shown': None if check['requests_left'] is None
            else max(0, check['requests_left']),
            'answered': self._answered(vals),
            'meter': self.meter(emp, pol, self._meter_year(vals, today)),
            'countries': countries,
            'tz_choices': tz_choices,
            'equipment': equipment,
            'approvers': approvers,
            'rows': self.rows(emp),
            'today': today,
            'draft': draft,
            'words': self.words(pol, approvers),
            'closed': False,
        }

    @api.model
    def days_label(self, n):
        return self.env._("1 day") if n == 1 else self.env._("%s days", n)

    @api.model
    def words(self, pol, approvers):
        """The page's sentences that carry a name or a number: built here so
        each is ONE whole sentence for the translators."""
        _ = self.env._
        Rules = self.env['pb.remote.rules']
        city, country = pol.home_city or '', pol.country_id.name or ''
        return {
            'intro_title': _("Working from home in %s is normal.", city),
            'intro_where': _("Ask here only when you will work outside %(city)s, or outside %(country)s.",
                             city=city, country=country),
            'place_country': _("In %(country)s, outside %(city)s", country=country, city=city),
            'place_abroad': _("Outside %s", country),
            'place_abroad_sub': _("At most %(hours)s from %(city)s. Needs its own approval.",
                                  hours=Rules.hours_label(pol.max_time_difference), city=city),
            'abroad_off': _("Working outside %s is not allowed under your company's rules.", country),
            'per_request': _("Working days in one request: up to %s. It all starts again on 1 January.",
                             pol.days_per_request),
            'hr_told': _("HR is told, and does not approve: %s.", approvers['hr'])
            if approvers['hr'] else '',
        }

    @api.model
    def _answered(self, vals):
        """Has the person answered enough for the summary to judge? (The
        summary stays quiet on an empty form rather than listing problems.)"""
        return bool(vals.get('place_kind') and vals.get('date_from') and vals.get('date_to'))

    @api.model
    def _zone_label(self, zone):
        """"Sydney (UTC+11:00)" — the zone's city and its offset today."""
        offset = pytz.utc.localize(fields.Datetime.now()).astimezone(
            pytz.timezone(zone)).strftime('%z')
        city = zone.split('/')[-1].replace('_', ' ')
        return '%s (UTC%s:%s)' % (city, offset[:3], offset[3:])

    @api.model
    def approvers(self, emp, pol):
        """The route in names, for the summary ("Who approves")."""
        Rules = self.env['pb.remote.rules']
        route = Rules.route(emp, pol)
        hr = Rules.hr_users(emp, pol)
        return {'steps': route['steps'], 'hr': ', '.join(hr.mapped('name'))}

    @api.model
    def _meter_year(self, vals, today):
        """The year the meter counts: the year of the first day chosen (the
        limits that will be checked), else this year."""
        try:
            first = fields.Date.to_date((vals or {}).get('date_from') or None)
        except (TypeError, ValueError):
            first = None
        return first.year if first else today.year

    @api.model
    def meter(self, emp, pol, year):
        """Days and requests of ``year``: approved, waiting, left."""
        Rules = self.env['pb.remote.rules']
        approved_days = waiting_days = approved_reqs = waiting_reqs = 0
        for rec in Rules._rw_live(emp):
            n = int((rec.day_split or {}).get(str(year), 0) or 0)
            starts = rec.date_from and rec.date_from.year == year
            if rec.state == 'approved':
                approved_days += n
                approved_reqs += 1 if starts else 0
            else:
                waiting_days += n
                waiting_reqs += 1 if starts else 0
        days_limit, reqs_limit = pol.days_per_year, pol.requests_per_year

        def pct(n, limit):
            return max(0, min(100, int(round(100.0 * n / limit)))) if limit else 0

        _ = self.env._
        days_left = max(0, days_limit - approved_days - waiting_days)
        reqs_left = max(0, reqs_limit - approved_reqs - waiting_reqs)
        return {
            'days_left_label': _("%(left)s of %(limit)s left", left=days_left, limit=days_limit),
            'reqs_left_label': _("%(left)s of %(limit)s left", left=reqs_left, limit=reqs_limit),
            'days_ok_label': _("%s approved", approved_days),
            'days_wait_label': _("%s waiting", waiting_days),
            'reqs_ok_label': _("%s approved", approved_reqs),
            'reqs_wait_label': _("%s waiting", waiting_reqs),
            'year': year,
            'this_year': year == self.env['pb.remote.rules'].person_today(emp, pol).year,
            'title_other_year': self.env._("Left in %s", year),
            'days_limit': days_limit, 'reqs_limit': reqs_limit,
            'days_approved': approved_days, 'days_waiting': waiting_days,
            'days_left': max(0, days_limit - approved_days - waiting_days),
            'reqs_approved': approved_reqs, 'reqs_waiting': waiting_reqs,
            'reqs_left': max(0, reqs_limit - approved_reqs - waiting_reqs),
            'days_pct_ok': pct(approved_days, days_limit),
            'days_pct_wait': pct(waiting_days, days_limit),
            'reqs_pct_ok': pct(approved_reqs, reqs_limit),
            'reqs_pct_wait': pct(waiting_reqs, reqs_limit),
        }

    # ============================================================ the list
    @api.model
    def steps(self, rec):
        """The route as it stands, in names: [{role, name, status}]."""
        request = rec.approval_request_id
        out = []
        # the request keeps its step titles in the language it was sent in;
        # the person's own page names the known steps in their language
        roles = {'mgr': self.env._('Your manager'), 'head': self.env._('Country head'),
                 'ceo': self.env._('CEO')}
        if request:
            for step in request.sudo().step_ids.sorted('sequence'):
                if not step.included or step.kind in ('notify', 'fast'):
                    continue
                names = ', '.join(step.seat_ids.mapped('acting_user_id.name'))
                out.append({'role': roles.get(step.key) or step.title or '', 'name': names,
                            'status': step.status})
        return out

    @api.model
    def rows(self, emp):
        emp = self._own_emp(emp)
        Rules = self.env['pb.remote.rules']
        pol = self.policy_for(emp)
        today = Rules.person_today(emp, pol) if pol else fields.Date.context_today(self)
        out = []
        for rec in self.env['pb.remote.work'].sudo().search(
                [('employee_id', '=', emp.id)], order='date_from desc, id desc', limit=50):
            st = self.status(rec)
            request = rec.approval_request_id
            # withdrawn or cancelled (by the person or by HR): the route no
            # longer means anything, so a short card with no steps
            ended = rec.state == 'cancelled'
            out.append({
                'id': rec.id,
                'rec': rec,
                'where': self.where_label(rec),
                'abroad': rec.place_kind == 'abroad',
                'dates': self.dates_label(rec.date_from, rec.date_to),
                'days': rec.working_days,
                'sub': self.env._("%(dates)s · %(days)s", dates=self.dates_label(rec.date_from, rec.date_to),
                                  days=self.env._("1 working day") if rec.working_days == 1
                                  else self.env._("%s working days", rec.working_days)),
                'status': st,
                'steps': [] if ended else self.steps(rec),
                'compact': ended,
                'block_reason': request.block_reason if request and st['key'] == 'blocked' else '',
                'note': rec.return_note or '',
                'hr_note': rec.hr_note or '',
                'sent': self.env._("Sent on %s", format_date(self.env, rec.sent_at.date(),
                                                             date_format='d MMM yyyy'))
                if rec.sent_at else '',
                'can_withdraw': rec.state in ('submitted', 'draft'),
                'can_cancel': rec.state == 'approved' and rec.date_from > today,
                # new requests need rules that cover the person
                'can_change': bool(pol) and rec.state == 'draft',
                'can_again': bool(pol) and rec.state in ('refused', 'cancelled'),
            })
        return out

    @api.model
    def waiting_on_me(self, emp):
        """``{'refused': recs, 'returned': recs}`` for "Needs you"."""
        Work = self.env['pb.remote.work'].sudo()
        since = fields.Datetime.now() - timedelta(days=REFUSED_RECENT_DAYS)
        return {
            'returned': Work.search([('employee_id', '=', emp.id), ('state', '=', 'draft')],
                                    order='date_from'),
            'refused': Work.search([('employee_id', '=', emp.id), ('state', '=', 'refused'),
                                    ('decided_at', '>=', since)], order='date_from'),
        }

    # ============================================================== actions
    @api.model
    def _rw_lock(self, emp):
        """One send at a time per person, safe under REPEATABLE READ.

        Insert-or-bump the person's row in ``pb_remote_send_lock``. If
        another send changed (or first created) that row after this
        transaction's snapshot, PostgreSQL raises a serialization failure;
        if it is still running, this waits for it (at most LOCK_WAIT_MS, then
        a lock error). Both errors are left to reach Odoo's request loop,
        which rolls back and replays the whole send; the replay sees the
        other request and counts it. Never turned into a UserError here."""
        cr = self.env.cr
        cr.execute("SET LOCAL lock_timeout = %s", ['%dms' % int(LOCK_WAIT_MS)])
        cr.execute("""
            INSERT INTO pb_remote_send_lock (employee_id, sends) VALUES (%s, 1)
            ON CONFLICT (employee_id) DO UPDATE SET sends = pb_remote_send_lock.sends + 1
        """, [emp.id], log_exceptions=False)
        cr.execute("SET LOCAL lock_timeout TO DEFAULT")

    @api.model
    def send(self, emp, vals, draft=None):
        """Create (or, for a request that was sent back, change) and send.
        Raises a UserError in plain words when a rule says no."""
        _ = self.env._
        emp = self._own_emp(emp)
        pol = self.policy_for(emp)
        if not pol:
            raise UserError(_("Remote work rules do not cover you."))
        if draft is not None and draft:
            if draft.employee_id != emp or draft.state != 'draft':
                raise UserError(_("This request can no longer be changed."))
        self._rw_lock(emp)
        Rules = self.env['pb.remote.rules']
        check = Rules.evaluate(emp, pol, vals, exclude_ids=draft.ids if draft else ())
        if not check['ok']:
            raise UserError(check['reason'])
        items = [(0, 0, {'name': Rules.equipment_label(a), 'assignment_ref': a.id})
                 for a in check['assets']]
        if check['other_item']:
            items.append((0, 0, {'name': check['other_item'], 'assignment_ref': 0}))
        record_vals = {
            'policy_id': pol.id,
            'company_id': emp.company_id.id,
            'state': 'submitted',
            'cancel_kind': False,
            'return_note': False,
            'date_from': check['date_from'],
            'date_to': check['date_to'],
            'place_kind': 'abroad' if check['abroad'] else 'country',
            'country_id': check['country'].id,
            'city': check['city'],
            'tz': check['tz'] or False,
            'time_difference': check['time_diff'] or 0.0,
            'working_days': check['working_days'],
            'day_split': check['split'],
            'purpose': (vals.get('purpose') or '').strip()[:TEXT_MAX],
            'contact_phone': (vals.get('contact_phone') or '').strip()[:PHONE_MAX]
            if check['abroad'] else False,
            'contact_address': (vals.get('contact_address') or '').strip()[:TEXT_MAX]
            if check['abroad'] else False,
            'cost_ack': True,
            'limits': {'days_per_year': pol.days_per_year,
                       'requests_per_year': pol.requests_per_year,
                       'days_per_request': pol.days_per_request,
                       'max_time_difference': pol.max_time_difference},
            'sent_at': fields.Datetime.now(),
            'abroad_approved_by': False, 'abroad_approved_at': False,
            'equipment_approved_by': False, 'equipment_approved_at': False,
        }
        Work = self.env['pb.remote.work'].sudo()
        with feature_writes():
            if draft:
                draft.item_ids.unlink()
                draft.write(dict(record_vals, item_ids=items))
                rec = draft
            else:
                rec = Work.create(dict(record_vals, employee_id=emp.id, item_ids=items))
        self.env['biz.approval.engine'].sudo().submit(rec)
        return rec

    @api.model
    def withdraw(self, emp, rec):
        _ = self.env._
        emp = self._own_emp(emp)
        rec = rec.sudo()
        if rec.employee_id != emp:
            raise AccessError(_("That is not your record."))
        if rec.state not in ('submitted', 'draft'):
            raise UserError(_("Only a request that is waiting can be withdrawn."))
        request = rec._rw_open_request()
        if request:
            self.env['biz.approval.engine'].sudo().cancel(request, _("Withdrawn by the person who asked."))
        rec.invalidate_recordset()
        if rec.state in ('submitted', 'draft'):
            with feature_writes():
                rec.write({'state': 'cancelled', 'cancel_kind': 'withdrawn'})
        return rec

    @api.model
    def cancel(self, emp, rec):
        _ = self.env._
        emp = self._own_emp(emp)
        rec = rec.sudo()
        if rec.employee_id != emp:
            raise AccessError(_("That is not your record."))
        today = self.env['pb.remote.rules'].person_today(emp, rec.policy_id)
        if rec.state != 'approved' or not rec.date_from or rec.date_from <= today:
            raise UserError(_("Only an approved request that has not started can be cancelled."))
        with feature_writes():
            rec.write({'state': 'cancelled', 'cancel_kind': 'cancelled'})
        rec.message_post(body=_("Cancelled by the person who asked."))
        return rec
