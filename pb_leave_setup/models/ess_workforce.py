# -*- coding: utf-8 -*-
"""My Leave, extended from here — never edited (WDGAP S5-A, collision list).

Two overrides of ``pb.ess.workforce``, both keeping the method names and the
return keys the self-service team relies on (owner contract C-4):

* ``get_my_leave`` — the balance tiles ignore days that have RUN OUT (and the
  days taken from them), with the one rule ``pb.timeoff._pb_balance_numbers``
  gives the HR board; a kind that builds up says what was earned so far and
  when the next days come (``pb_earned_label`` / ``pb_next_label``, new keys,
  read by the xpath in ``views/portal_templates.xml``).
* ``_my_appliable_types`` — a kind marked "Only HR can enter this" is not
  offered on the employee's own page. Every caller (the page, apply, the
  preview) asks this one method, so it cannot be asked for by a crafted post.
"""
from odoo import _, api, fields, models


class PbEssWorkforce(models.AbstractModel):
    _inherit = 'pb.ess.workforce'

    @api.model
    def _my_appliable_types(self, emp):
        types = super()._my_appliable_types(emp)
        return types.filtered(lambda t: not t.pb_ls_hr_only)

    @api.model
    def get_my_leave(self, *args, **kwargs):
        # pass every argument through (WF2 P6c added ``again``): an override
        # that drops them breaks My Leave for everybody
        res = super().get_my_leave(*args, **kwargs)
        balances = res.get('balances') or []
        emp = self._require_own_employee()
        year = fields.Date.today().year + 1
        annual = self._my_appliable_types(emp).filtered(lambda t: t.pb_policy_category == 'annual')
        planner = self.env['pb.leave.policy.year.opening']
        for kind in annual:
            start = fields.Date.today().replace(year=year, month=1, day=1)
            plan = planner._for_dates(emp.sudo(), kind, start, start)
            if plan:
                res['advance'] = dict(
                    plan, new_label=self._leave_number(plan['new']),
                    carry_label=self._leave_number(plan['carry']),
                    reserved_label=self._leave_number(plan['booked'] + plan['waiting']),
                    left_label=self._leave_number(plan['left']))
                break
        today = fields.Date.context_today(self)
        type_ids = [b['id'] for b in balances]
        TO = self.env['pb.timeoff'].sudo()
        nums = TO._pb_balance_numbers([emp.id], type_ids, today=today)
        gone = TO._pb_expired_parts([emp.id], type_ids, today=today)
        kinds = self.env['hr.leave.type'].sudo().browse(type_ids)
        by_id = {k.id: k for k in kinds}
        Earn = self.env['pb.leave.earning'].sudo()
        reserved = TO._pb_next_year_reservations([emp.id], type_ids, today)
        kept = []
        for b in balances:
            key = (emp.id, b['id'])
            if key in reserved:
                w = max(0, b['pending'] - reserved[key]['waiting'])
                b.update(pending=w, pending_label=self._leave_pending_label(w))
            if key in gone or key in reserved:
                n = nums.get((emp.id, b['id'])) or {'allocated': 0.0, 'taken': 0.0, 'balance': 0.0}
                a, k = round(n['allocated'], 2), round(n['taken'], 2)
                if not (a or k):
                    # every day of this kind has run out and none was taken
                    # since: no longer a fact about this person (W64)
                    continue
                # TIMEOFF2 P5: the balance itself (it is a - k less any days
                # HR took away; with none it is exactly a - k, as before)
                left = round(n.get('balance', a - k), 2)
                b.update({
                    'allocated': a, 'taken': k, 'balance': left,
                    'balance_label': _('%(balance)s days left', balance=self._leave_number(left)),
                    'used_label': _('%(taken)s of %(allocated)s days used',
                                    taken=self._leave_number(k), allocated=self._leave_number(a)),
                    'low': left <= 2.0 and a > 0,
                })
            kind = by_id.get(b['id'])
            if kind and kind._pb_ls_earns():
                b.update(self._pb_ls_tile_lines(Earn, kind, emp, today))
            kept.append(b)
        # A verified zero has no native allocation. Only the latest current
        # opening for this employee counts, never an expired or replaced one.
        missing = annual.filtered(lambda t: t.id not in {b['id'] for b in kept})
        if missing:
            openings = self.env['pb.leave.policy.posting'].sudo().search([
                ('employee_id', '=', emp.id), ('company_id', '=', emp.company_id.id),
                ('leave_type_id', 'in', missing.ids), ('kind', '=', 'opening'),
                ('year', '=', today.year), ('cutover_date', '<=', today),
            ], order='id desc')
            for kind in missing:
                latest = openings.filtered(lambda p: p.leave_type_id.id == kind.id)[:1]
                if (not latest or latest.days or latest.allocation_id or not latest.review_reference
                        or not latest.opening_taken_days):
                    continue
                used = latest.opening_taken_days
                kept.append(dict(
                    id=kind.id, name=self._portal_leave_name(kind), annual=True,
                    allocated=used, taken=used, balance=0, pending=0, pending_label='', low=True,
                    balance_label=_('%(balance)s days left', balance=self._leave_number(0)),
                    used_label=_('%(taken)s of %(allocated)s days used',
                                 taken=self._leave_number(used), allocated=self._leave_number(used))))
        res['balances'] = kept
        return res

    @api.model
    def _preview_leave_core(self, emp, *args, **kwargs):
        out = super()._preview_leave_core(emp, *args, **kwargs)
        if not out.get('_vals') or not out.get('ok') or out.get('error'):
            return out
        vals = out['_vals']
        plan = self.env['pb.leave.policy.year.opening']._for_dates(
            emp.sudo(), out['_type'], fields.Date.to_date(vals['request_date_from']),
            fields.Date.to_date(vals['request_date_to']))
        if plan:
            left = plan['left']
            over = plan['short'] or out['amount'] > left + 0.00001
            out.update(self._leave_after(left, out['amount'], out['unit']),
                       left_before=left, over=over, blocked=over,
                       warning=_('Check the available days for next year.') if over else '')
        return out

    @api.model
    def _pb_ls_tile_lines(self, Earn, kind, emp, today):
        """What a building-up kind adds to its tile, in plain words."""
        posted = Earn._posted(kind, emp, today.year)
        earned_raw = sum(posted.mapped('days'))
        earned = round(earned_raw, 2)
        out = {'pb_earned': earned, 'pb_earned_label': '', 'pb_next_label': ''}
        if kind.pb_ls_earning == 'monthly':
            out['pb_earned_label'] = _('%(days)s days earned so far this year',
                                       days=self._leave_number(earned))
        when, days = Earn._next_credit(kind, emp, today)
        if when and days:
            out['pb_next_label'] = _('Next: %(days)s on %(date)s',
                                     days=(_('1 day') if round(days, 2) == 1
                                           else _('%s days', self._leave_number(days))),
                                     date=self._pb_ls_date(when))
        alloc = Earn._year_allocation(kind, emp, today.year)
        ahead = round((alloc.number_of_days or 0.0) - earned_raw, 2) if alloc else 0.0
        if kind.pb_ls_take_ahead and ahead > 0:
            out['pb_ahead_label'] = _('Includes %(days)s days not earned yet',
                                      days=self._leave_number(ahead))
        return out

    @api.model
    def _pb_ls_date(self, day):
        from odoo.tools.misc import format_date
        return format_date(self.env, day, date_format='d MMM yyyy')
