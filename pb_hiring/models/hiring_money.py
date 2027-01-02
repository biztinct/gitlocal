"""Hiring owns its dated estimates. Shared rates reprice company reports and
require finance sign-off, so Hiring neither reads nor updates that table.
"""
import math
import re
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import format_date, formatLang

from .hiring_common import as_id


class Company(models.Model):
    _inherit = 'res.company'

    pb_hiring_currency_id = fields.Many2one('res.currency', string='Hiring currency')


class HiringRate(models.Model):
    _name = 'pb.hiring.rate'
    _description = 'Hiring exchange rate'
    _order = 'date_from desc, id desc'
    _rec_name = 'currency_id'

    company_id = fields.Many2one('res.company', required=True, ondelete='cascade')
    base_currency_id = fields.Many2one('res.currency', string='Hiring currency', required=True)
    currency_id = fields.Many2one('res.currency', required=True)
    date_from = fields.Date(string='Rates from', required=True)
    # digits=0: exact as typed. Rounding to many places adds float noise
    # (25000.000000000022) that the rates card would show.
    units = fields.Float(string='Units', digits=0, required=True)

    _one_rate = models.Constraint(
        'unique(company_id, base_currency_id, currency_id, date_from)',
        'There is already a rate for this currency and date.')

    @api.constrains('base_currency_id', 'currency_id', 'units')
    def _check_units(self):
        for row in self:
            if row.currency_id == row.base_currency_id:
                raise ValidationError(_("You do not need a rate for %s.", row.currency_id.name))
            if not math.isfinite(row.units) or row.units <= 0:
                raise ValidationError(_("Type a number above zero for %s.", row.currency_id.name))


class HiringRateSet(models.Model):
    """An explicitly cleared box ends an older rate. Keep blanks separate
    so even an all-empty save has a date, an author and a reversible history.
    """
    _name = 'pb.hiring.rate.set'
    _description = 'Hiring rates by date'
    _order = 'date_from desc'
    _rec_name = 'date_from'

    company_id = fields.Many2one('res.company', required=True, ondelete='cascade')
    base_currency_id = fields.Many2one('res.currency', string='Hiring currency', required=True)
    date_from = fields.Date(string='Rates from', required=True)
    blank_ids = fields.Many2many('res.currency', string='Currencies without a rate')

    _one_set = models.Constraint(
        'unique(company_id, base_currency_id, date_from)',
        'There are already rates for this date.')


class HiringMoney(models.AbstractModel):
    _name = 'pb.hiring.money'
    _description = 'Hiring money'

    @api.model
    def hiring_currency(self, company):
        company.ensure_one()
        return company.pb_hiring_currency_id or company.currency_id

    def _domain(self, company, base):
        return [('company_id', '=', company.id), ('base_currency_id', '=', base.id)]

    def _rates(self, company, on=None, currencies=None):
        base = self.hiring_currency(company)
        domain = self._domain(company, base) + [
            ('date_from', '<=', on or fields.Date.context_today(self))]
        # Read the latest quotes for an authorised amount even when the
        # reader (a manager or a shared reader) cannot open the rates card.
        Rate = self.env['pb.hiring.rate'].sudo()
        Sheet = self.env['pb.hiring.rate.set'].sudo().with_context(active_test=False)
        rates = {}
        if currencies:
            # A single quote needs at most two rows, even after years of saves.
            for cid in set(currencies) - {base.id}:
                row = Rate.search(domain + [('currency_id', '=', cid)], limit=1)
                if row and not Sheet.search_count(domain + [
                        ('date_from', '>', row.date_from), ('blank_ids', 'in', [cid])], limit=1):
                    rates[cid] = (row.units, row.date_from)
        else:
            # The guided screen needs all current rates in one pass.
            for row in Rate.search(domain):
                rates.setdefault(row.currency_id.id, (row.units, row.date_from))
            for saved in Sheet.search(domain):
                for cid in saved.blank_ids.ids:
                    if cid in rates and rates[cid][1] < saved.date_from:
                        del rates[cid]
        rates[base.id] = (1.0, False)
        return rates

    @api.model
    def about(self, amount, src, dst, company, on=None):
        unknown = dict(known=False, amount=False, currency=dst, date=False)
        if not src or not dst:
            return unknown
        if src == dst:
            return dict(unknown, known=True, amount=amount)
        rates = self._rates(company, on, (src.id, dst.id))
        if src.id not in rates or dst.id not in rates:
            return unknown
        source, start = rates[src.id]
        target, end = rates[dst.id]
        value = amount / source * target
        if not math.isfinite(value):
            return unknown
        return dict(known=True, amount=dst.round(value), currency=dst,
                    date=min(d for d in (start, end) if d))

    def _line(self, amount, src, dst, company):
        if not amount or not src or not dst or src == dst:
            return ''
        result = self.about(amount, src, dst, company)
        if not result['known']:
            return ''
        value = result['amount']
        number = formatLang(self.env, value, grouping=True, digits=0 if value % 1 == 0 else dst.decimal_places)
        symbol = dst.symbol or dst.name
        # Same shape as `money()` in role_studio_steps.js; the symbol never wraps alone.
        amount = f'{symbol}{number}' if dst.position == 'before' else f'{number}\u00a0{symbol}'
        return _("About %(amount)s (rate of %(date)s)",
                 amount=amount, date=self._rate_date(result['date']))

    def _rate_date(self, day):
        return format_date(self.env, day, date_format='d MMM y') if day else ''


class HiringSetupMoney(models.AbstractModel):
    _inherit = 'pb.hiring'

    def _refresh_currency_budgets(self, company, checked_before=None):
        # A confirmed figure can put the role currency in budget_currency_id.
        # Read the actual department currencies for the same year as _read_budget.
        # The lead may refresh only these derived fields in the current company,
        # including on confidential roles. Never run the send-in or flag actions.
        Role = self.env['pb.hiring.requisition'].sudo().with_company(company)
        first, last, _fy = Role._fy_window()
        groups = self.env['pb.budget.line'].sudo()._read_group([
            ('company_id', '=', company.id), ('department_id', '!=', False),
            ('period_month', '>=', first), ('period_month', '<=', last),
        ], ['department_id', 'currency_id'])
        currencies = {}
        for department, currency in groups:
            if currency:
                currencies.setdefault(department.id, set()).add(currency.id)
        # Mixed-currency budgets stay unknown regardless of the rate.
        single = {key: next(iter(ids)) for key, ids in currencies.items() if len(ids) == 1}
        if not single:
            return
        roles = Role.search([
            ('company_id', '=', company.id), ('state', 'in', ['setup', 'open']),
            ('department_id', 'in', list(single)),
        ])
        affected = roles.filtered(lambda r: r.currency_id.id != single[r.department_id.id])
        if checked_before:
            affected = affected.filtered(lambda r: not r.budget_checked_on or fields.Date.context_today(
                r, timestamp=r.budget_checked_on) < checked_before)
        for role in affected.with_context(tracking_disable=True, mail_notrack=True):
            # _leg gives each role its own savepoint, including the write.
            role._leg('currency budget refresh', lambda r=role: r._refresh_budget(silent=True))

    @api.model
    def _refresh_started_rates(self):
        """Rates may be typed ahead. The daily run applies them to the saved
        budget answers once their day comes. Only answers older than that day
        are read again, so a missed week is caught up and repeats write nothing."""
        today = fields.Date.context_today(self)
        Sheet = self.env['pb.hiring.rate.set'].sudo()
        for company in Sheet.search([('date_from', '<=', today)]).company_id:
            base = self.env['pb.hiring.money'].hiring_currency(company)
            latest = Sheet.search([('company_id', '=', company.id), ('base_currency_id', '=', base.id),
                                   ('date_from', '<=', today)], limit=1)
            if latest:
                self._refresh_currency_budgets(company, checked_before=latest.date_from)

    def _rate_currency(self, value):
        currency = self.env['res.currency'].with_context(active_test=False).browse(
            as_id(value)).exists()
        if not currency:
            raise UserError(_("Choose a currency."))
        return currency

    def _act_currency_set(self, payload):
        self._require_write()
        # The lead may change just this setting on the current company.
        company = self.env.company.sudo().with_context(tracking_disable=True, mail_notrack=True)
        choice = payload.get('currency_id')
        currency = self._rate_currency(choice) if choice is not False else False
        if currency and not currency.active:
            raise UserError(_("Switch on %s first.", currency.name))
        before = company.pb_hiring_currency_id.id
        company.pb_hiring_currency_id = currency and currency.id
        self._refresh_currency_budgets(company)
        return {'before': before, 'note': _("Hiring currency saved.")}

    def _act_currency_switch_on(self, payload):
        self._require_write()
        currency = self._rate_currency(payload.get('currency_id'))
        if not currency.active:
            # The only global change this verb permits is activation.
            currency.sudo().write({'active': True})
        return {'note': _("%s is now in use.", currency.name)}

    def _act_rates_save(self, payload):
        self._require_write()
        company = self.env.company
        money = self.env['pb.hiring.money']
        base = money.hiring_currency(company)
        if payload.get('base_currency_id', base.id) != base.id:
            raise UserError(_("The hiring currency changed to %s. Check the rates again.", base.name))
        try:
            day = fields.Date.to_date(payload.get('date_from'))
        except (TypeError, ValueError, AttributeError):
            day = False
        if not day or day > fields.Date.add(fields.Date.context_today(self), years=1):
            raise UserError(_("Choose a date for %s up to one year from today.", base.name))
        values = payload.get('rates')
        if not isinstance(values, list):
            raise UserError(_("Check the rates for %s.", base.name))
        stamp = dict(company_id=company.id, base_currency_id=base.id, date_from=day)
        seen, blanks, lines = set(), [], []
        for item in values:
            cur = self._rate_currency(item.get('currency_id') if isinstance(item, dict) else False)
            if cur == base:
                raise UserError(_("You do not need a rate for %s.", cur.name))
            if cur.id in seen:
                raise UserError(_("Enter only one rate for %s.", cur.name))
            seen.add(cur.id)
            raw = item.get('units')
            if raw is None or isinstance(raw, str) and not raw.strip():
                blanks.append(cur.id)
                continue
            try:
                if isinstance(raw, bool):
                    raise ValueError
                if isinstance(raw, str):
                    raw = raw.strip()
                    if not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?|\.[0-9]+', raw):
                        raise ValueError
                    raw = raw.replace(',', '')
                units = float(raw)
                if not math.isfinite(units) or round(units, 14) <= 0:
                    raise ValueError
            except (TypeError, ValueError, OverflowError):
                raise UserError(_("Type a number above zero for %s.", cur.name)) from None
            lines.append(dict(stamp, currency_id=cur.id, units=units))
        domain = money._domain(company, base) + [('date_from', '=', day)]
        # Only this company's selected base and day may be replaced. No direct
        # write ACL exists. Validate every input before replacing any row.
        Rate = self.env['pb.hiring.rate'].sudo()
        Sheet = self.env['pb.hiring.rate.set'].sudo().with_context(active_test=False)
        old, sheet = Rate.search(domain), Sheet.search(domain)
        before = [dict(currency_id=r.currency_id.id, units=r.units) for r in old]
        before.extend(dict(currency_id=cid, units=None) for cid in sheet.blank_ids.ids)
        # Undo sends remove_empty (even when false) and the complete snapshot.
        # An ordinary edit omits optional rows that were previously cleared.
        if 'remove_empty' not in payload:
            blanks.extend(cid for cid in sheet.blank_ids.ids if cid not in seen)
        remove_empty = not before and not sheet
        old.unlink()
        sheet.unlink()
        if lines:
            Rate.create(lines)
        if values or not payload.get('remove_empty'):
            Sheet.create(dict(stamp, blank_ids=[(6, 0, blanks)]))
        self._refresh_currency_budgets(company)
        return {'before': before, 'remove_empty': remove_empty,
                'date_from': str(day), 'base_currency_id': base.id,
                'note': _("Rates saved.")}

    def _money_setup(self):
        company = self.env.company
        money = self.env['pb.hiring.money']
        base = money.hiring_currency(company)
        today = fields.Date.context_today(self)
        domain = money._domain(company, base)
        sheets = self.env['pb.hiring.rate.set'].with_context(active_test=False).search(domain)
        rows = self.env['pb.hiring.rate'].search(domain)
        # Read the active Countries card only, including inactive currencies.
        rules = self.env['pb.hiring.country.rule'].sudo().search([('company_id', '=', company.id)])
        needed = set(rules.mapped('country_id.currency_id').ids) | {company.currency_id.id}
        history = {}
        for sheet in sheets:
            history[str(sheet.date_from)] = {cid: '' for cid in sheet.blank_ids.ids}
        for row in rows:
            history.setdefault(str(row.date_from), {})[row.currency_id.id] = row.units
        needed.discard(base.id)
        current = {}
        latest = None
        for day in sorted(history):
            if day <= str(today):
                current.update(history[day])
                latest = fields.Date.to_date(day)
        missing = any(not current.get(cid) for cid in needed)
        stale = latest and latest < today - timedelta(days=90)
        last = sheets.sorted(lambda item: (item.write_date, item.id), reverse=True)[:1]
        choices = self.env['res.currency'].with_context(active_test=False).search([], order='name')
        return {
            'company': company.id, 'base': base.id, 'can_edit': self._can_write(), 'today': str(today),
            'choices': [dict(id=c.id, name=c.name, active=c.active) for c in choices],
            'needed': sorted(needed), 'history': history,
            'date_labels': {day: money._rate_date(fields.Date.to_date(day)) for day in history},
            'last': _("Last saved by %(name)s on %(date)s", name=last.write_uid.name,
                      date=money._rate_date(fields.Date.context_today(
                          self, timestamp=last.write_date))) if last else '',
            'chip': _("Rates missing") if missing else _("Check the rates") if stale else _("Up to date"),
            'tone': 'amber' if missing or stale else 'ok',
        }

    @api.model
    def get_setup(self):
        result = super().get_setup()
        if self._hiring_group():
            data = result['money'] = self._money_setup()
            cards = result['cards']
            index = next(i for i, card in enumerate(cards) if card['key'] == 'countries')
            cards.insert(index + 1, {
                'key': 'money', 'title': _("Currency and rates"), 'icon': 'coins',
                'status': _("Hiring currency"), 'inline': True, 'action': False,
                'chip': data['chip'], 'chip_tone': data['tone']})
        return result
