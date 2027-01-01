"""Currencies of the raw amounts compared by the approval engine.

Read the source of future requests, not a sample of past approvals. In
particular a single foreign pay scheme is not a mixed-currency company.
"""
MONEY_FACTS = frozenset((
    'amount control_total wage net_amount amount_total annual_total monthly_total '
    'budget_cost new_wage budget proposed net_total gross_total award_amount '
    'monthly_cost estimated_total advance employee_share employer_share unspent claimed allowance_left'
).split())

# The approval amounts for runs and exported files are sums of payslip
# amounts. Their context can say company currency even for a foreign scheme.
# Files carry raw scheme totals too, including pay-data-only imports.
# Settlement imports explicitly copy the scheme's currency to the settlement.
SCHEME_AMOUNTS = {'payrun', 'bankfile', 'release', 'fundpay', 'backpay', 'loads', 'runonly', 'fnf'}
# These forms allow a currency to be chosen independently of the company.
FREE_CURRENCY = {'loan', 'awards', 'recognition', 'training_claim', 'hiring_request'}
COMPANY_AMOUNTS = {'generic', 'expense', 'contract', 'fx', 'paychange', 'payreview', 'journal'}


def _read(pack, key, load):
    return pack._usual_read(key, load) if pack is not None else load()


def _currencies(env, company, key, *, pack=None):
    own = company.currency_id
    scope = [('company_id', '=', company.id)]
    if key in SCHEME_AMOUNTS:
        if 'hr.formula.config' not in env:
            return own
        currencies = _read(pack, ('scheme_currencies', company.id), lambda: env['hr.formula.config'].sudo().search([
            ('company_id', 'in', [False, company.id]), ('state', '=', 'active')]).currency_id)
        # Traditional payroll without a scheme uses the company currency.
        if key in ('payrun', 'bankfile', 'release') and 'hr.payslip' in env:
            slips = env['hr.payslip'].sudo()
            if 'formula_config_id' in slips._fields:
                domain = scope + [('formula_config_id', '=', False), ('state', 'not in', ['cancel', 'done'])]
                if 'pb_formula_config_id' in env['hr.payslip.run']._fields:
                    domain.append(('payslip_run_id.pb_formula_config_id', '=', False))
                if _read(pack, ('traditional_slips', company.id), lambda: slips.search_count(domain, limit=1)):
                    currencies |= own
        return currencies or own
    if key == 'scaleraise' and 'pb.pay.scale' in env:
        scales = env['pb.pay.scale'].sudo().search([
            '|', ('company_ids', '=', False), ('company_ids', 'in', company.ids)])
        return scales.currency_id
    if key == 'newhire' and 'pb.new.hire' in env:
        # A hire may have no scheme. The studio prices the wage by country.
        studio = env['pb.new.hire'].sudo().with_company(company)
        currencies = studio._currencies()
        codes = {(currencies.get(code or '') or studio._company_currency())['name']
                 for code, label in studio._countries()}
        return own | env['res.currency'].sudo().with_context(active_test=False).search([('name', 'in', list(codes))])
    if key in ('trip', 'tripadvance') and 'pb.trip.policy' in env:
        # Policies are global. A trip without one defaults to its company.
        return own | _read(pack, 'trip_currencies', lambda: env['pb.trip.policy'].sudo().search([]).currency_id)
    if key == 'training_request' and 'pb.training.outside.course' in env:
        return own | env['pb.training.outside.course'].sudo().search(scope).currency_id
    if key == 'hiring_offer' and 'pb.hiring.country.rule' in env:
        # offer._compute_salary_currencies also allows a role's hiring
        # country, even when the company has no office there.
        markets = env['pb.hiring.country.rule'].sudo().search(scope).country_id
        offices = env['hr.work.location'].sudo().search(scope).address_id.country_id
        roles = env['pb.hiring.requisition'].sudo().search(scope)
        countries = markets | offices | roles.country_id | roles.pb_reach_country_ids
        if any(r.pb_reach == 'anywhere' for r in roles):
            countries = env['res.country'].sudo().search([])
        return countries.currency_id | roles.currency_id | env['pb.hiring.money'].sudo().hiring_currency(company)
    if key == 'jobchange':
        # action_send freezes the destination employer's currency. Only
        # employers available together to a preparer can be destinations.
        if 'pb.job.change' not in env:
            return own
        staff = env['res.users'].sudo().search([('company_ids', 'in', company.ids), ('share', '=', False)])
        companies = company
        for user in staff:
            if len(user.company_ids) > 1 and env['pb.job.change'].with_user(user)._may_prepare():
                companies |= user.company_ids
        return companies.currency_id
    if key in FREE_CURRENCY:
        # A requisition can fall back to its original amount without a quote.
        return own | _read(pack, 'free_currencies', lambda: env['res.currency'].sudo().search([]))
    if key in COMPANY_AMOUNTS:
        return own
    return env['res.currency'].browse()


def money_unit(env, company, process_key, *, pack=None):
    return _read(pack, ('money_unit', company.id, process_key),
                 lambda: _money_unit(env, company, process_key, pack))


def _money_unit(env, company, process_key, pack):
    currencies = _currencies(env, company, process_key, pack=pack)
    if len(currencies) != 1:
        return False
    # Company-specific records can still carry a different currency after
    # set-up changes. Do not silently relabel those amounts.
    process = pack.process if pack is not None else env['biz.approval.process']._by_key(process_key)
    model = process.model_name
    # A bank file and release can carry the company's label on an
    # unconverted scheme sum. Inspect the source, never that label.
    if model and model in env and process_key not in (
            'loads', 'runonly', 'contract', 'expense', 'fx', 'payrun', 'bankfile', 'release'):
        records = env[model].sudo()
        if all(name in records._fields and records._fields[name].store for name in ('company_id', 'currency_id')):
            if records.search_count([('company_id', '=', company.id), ('currency_id', '!=', False),
                                     ('currency_id', '!=', currencies.id)], limit=1):
                return False
    return currencies.name
