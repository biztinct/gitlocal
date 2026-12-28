# Part of Payobook. See LICENSE file for full copyright and licensing details.

from unicodedata import normalize

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PbTripPolicy(models.Model):
    """Per-diem policy resolved by destination (country + optional city tier).

    ``per_diem_channel`` is the double-pay guard (safety rail 1): the per-diem is
    paid through payroll XOR expense, never both — exclusivity decided here and
    honoured by the two bridges.
    """
    _name = 'pb.trip.policy'
    _description = 'Business Trip Per-Diem Policy'
    _order = 'country_id, city_tier, sequence'

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    country_id = fields.Many2one(
        'res.country', string='Country',
        help='Leave blank for a global fallback policy.')
    city_tier = fields.Selection([
        ('tier1', 'Tier 1 (major city)'),
        ('tier2', 'Tier 2 (other)'),
    ], string='City Tier')
    hotel_limit = fields.Monetary(string='Hotel limit per night',
                                  help='For planning only. This is not paid automatically.')
    per_diem_rate = fields.Monetary(string='Per-Diem Rate / Day')
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id)
    per_diem_channel = fields.Selection([
        ('payroll', 'Payroll allowance'),
        ('expense', 'Expense claim'),
    ], string='Per-Diem Channel', default='payroll', required=True,
        help='Where the per-diem is paid. Exclusive — a trip never yields both '
             'a payroll allowance AND an expense claim for the same per-diem.')
    company_id = fields.Many2one(
        'res.company', string='Company',
        default=lambda self: self.env.company)

    work_country_id = fields.Many2one('res.country', string='Country of work')
    trip_type = fields.Selection([('domestic', 'Domestic'), ('international', 'International')])
    valid_from = fields.Date(string='Effective from')
    valid_to = fields.Date(string='Effective to')

    @api.constrains('hotel_limit', 'per_diem_rate', 'currency_id')
    def _check_hotel_limit(self):
        for rule in self:
            if rule.hotel_limit < 0 or (rule.hotel_limit and
                    (not rule.currency_id or rule.per_diem_rate < 0)):
                raise ValidationError(_("Choose a currency and enter non-negative travel amounts."))

    def _travel_budget(self, company, day):
        """For display only. Never add a room limit to a payment or a claim."""
        if not self or not self.hotel_limit:
            return {}
        source, target = self.currency_id, company.currency_id
        budget = {'hotel': self.hotel_limit, 'meal': self.per_diem_rate,
                  'source': source.name, 'target': target.name,
                  'digits': target.decimal_places}
        if source != target and not self.env['res.currency.rate'].sudo().search_count([
                ('currency_id', '=', source.id), ('name', '<=', day),
                ('company_id', 'in', [company.root_id.id, False])], limit=1):
            return budget
        budget['fx'] = source._convert(1, target, company, day, round=False)
        return budget

    @api.model
    def _expense_budgets(self, emp):
        company = emp.company_id
        home = self._home_country(emp)
        today = fields.Date.context_today(self)
        rules = self._rules(company, home)
        rows = []
        for country in rules.filtered('hotel_limit').country_id.sorted('name'):
            policy = rules._eligible(country, home, today)._for_city()
            budget = policy._travel_budget(company, today)
            if budget:
                def display(amount):
                    label = f"{amount:g} {budget['source']}"
                    if budget.get('fx') and budget['source'] != budget['target']:
                        value = amount * budget['fx']
                        label += f" · {value:,.{budget['digits']}f} {budget['target']}"
                    return label
                rows.append(dict(destination=country.id, name=country.name,
                                 hotel=display(budget['hotel']), meal=display(budget['meal']),
                                 exchange=display(1).replace(' · ', ' = ') if budget.get('fx')
                                 and budget['source'] != budget['target'] else '',
                                 missing=not budget.get('fx')))
        return rows

    @api.constrains('valid_from', 'valid_to', 'active', 'work_country_id', 'trip_type', 'country_id')
    def _check_scope(self):
        for policy in self:
            if policy.valid_from and policy.valid_to and policy.valid_to < policy.valid_from:
                raise ValidationError(_("The end date must be on or after the start date."))
            if policy.active and policy.work_country_id and policy.country_id and policy.trip_type:
                if (policy.country_id == policy.work_country_id) != (policy.trip_type == 'domestic'):
                    raise ValidationError(_("Check the destination. A domestic trip stays in the country of work."))

    @api.model
    def _home_country(self, employee):
        code = getattr(employee.sudo(), 'payroll_country', False)
        return self.env['res.country'].search([('code', '=', code)], limit=1) if code else self.env['res.country']

    @api.model
    def _rules(self, company, home):
        # A work-country exception takes priority over an existing destination
        # default. Rates with the latest applicable start date win a tie.
        return self.search([('active', '=', True), ('company_id', 'in', [company.id, False]),
                            ('work_country_id', 'in', [home.id, False])]).sorted(
            key=lambda r: (not r.work_country_id, not r.trip_type, not r.country_id,
                           not r.city_tier, not r.company_id,
                           -(r.valid_from.toordinal() if r.valid_from else 0), r.sequence, r.id))

    def _eligible(self, country, home, start):
        kind = ('domestic' if home == country else 'international') if home and country else False
        return self.filtered(lambda r: (not r.trip_type or r.trip_type == kind)
                             and (not r.country_id or r.country_id == country)
                             and (not r.valid_from or r.valid_from <= start)
                             and (not r.valid_to or r.valid_to >= start))

    def _for_city(self, city_tier=False):
        tier = city_tier or 'tier2'
        return self.filtered(lambda r: not r.city_tier or r.city_tier == tier)[:1]

    @api.model
    def _match(self, country, company, city_tier=False, employee=None, start=None):
        home = self._home_country(employee) if employee else self.env['res.country']
        day = fields.Date.to_date(start) or fields.Date.context_today(self)
        return self._rules(company, home)._eligible(country, home, day)._for_city(city_tier)


class PbTripExpenseCategory(models.Model):
    """Expense-line category (Meals, Lodging, Transport…). The product mapping
    used to spawn draft ``hr.expense`` records is added by the expense bridge."""
    _name = 'pb.trip.expense.category'
    _description = 'Business Trip Expense Category'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    # Only the administrator's review calls these private methods. Use one
    # language for identity even when the two people use different languages.
    @api.model
    def _setup_shared(self):
        return bool(self.env['res.company'].sudo().with_context(active_test=False).search_count(
            [('id', '!=', self.env.company.id)], limit=1))

    @api.model
    def _setup_lock(self):
        self.check_access('write')
        # One row for the whole list, even when empty. A concurrent writer
        # must retry with a fresh snapshot before checking names again.
        self.env.cr.execute("UPDATE ir_model SET id = id WHERE model = %s", (self._name,))

    @api.model
    def _setup_trip_issue(self, category_id):
        self.check_access('write')
        lines = self.env['pb.business.trip.line'].sudo().with_context(active_test=False)
        domain = [('category_id', '=', category_id)]
        if lines.search_count(domain + [('trip_id.company_id', '!=', self.env.company.id)], limit=1):
            return _('Other companies also use this list. Ask your Payobook team.')
        if lines.search_count(domain, limit=1):
            return _('A trip already uses this cost. You cannot undo the addition.')
        return False

    @api.model
    def _setup_name_key(self, name):
        return normalize('NFC', ' '.join(name.split()).casefold())

    @api.model
    def _setup_state(self, row):
        name = row.get('name')
        if not isinstance(name, str) or not name.strip() or len(name) > 200 or '\x00' in name:
            raise ValidationError(_('Enter a trip cost name of up to 200 characters.'))
        name = normalize('NFC', name)
        key = self._setup_name_key(name)
        items = self.with_context(active_test=False, lang='en_US').search([])
        # A cost already listed in any page language is the same cost.
        matches = self.browse()
        for lang in {'en_US', *dict(self.env['res.lang'].get_installed())}:
            matches |= items.with_context(lang=lang).filtered(
                lambda item: self._setup_name_key(item.name) == key)
        if len(matches) > 1:
            raise ValidationError(_('The trip cost name “%s” is already in use.', name))
        item = matches.with_context(lang='en_US')
        return dict(id=item.id or False, name=item.name if item else name, active=bool(item and item.active))

    @api.model
    def _setup_save(self, row, before):
        self._setup_lock()
        if set(row) != {'name'} or self._setup_state(row) != before:
            raise ValidationError(_('Check the trip cost named “%s” again.', row['name']))
        if before['id']:
            if not before['active']:
                self.browse(before['id']).write({'active': True})
            return before['id']
        last = self.with_context(active_test=False).search([], order='sequence desc', limit=1)
        return self.with_context(lang='en_US').create(dict(name=before['name'], sequence=(last.sequence or 0) + 1)).id

    @api.model
    def _setup_undo(self, before, saved):
        self._setup_lock()
        if (before['active'] or not saved['active'] or not saved['id']
                or before['id'] not in (False, saved['id']) or before['name'] != saved['name']
                or self._setup_state(saved) != saved):
            raise ValidationError(_('Check the trip cost named “%s” again.', saved['name']))
        reason = self._setup_trip_issue(saved['id'])
        if reason:
            raise ValidationError(reason)
        self.browse(saved['id']).write({'active': False})
