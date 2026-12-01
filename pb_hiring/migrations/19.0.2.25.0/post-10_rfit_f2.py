# -*- coding: utf-8 -*-
"""2.24.0 -> 2.25.0 (RFIT F2) — the Countries card (RF-D12).

On the rize database ONLY, company 1 ("Rize Farms"):

1. A country line for India, Vietnam, Indonesia and Singapore, each naming
   the one hiring user that exists (login `debalina@rize.farm`) as recruiter
   and Talent lead, with the country's office time zone. The signer, the
   budget contact and the cover stand-in are left EMPTY on purpose: they
   show as "Not set" for the company to fill. No retention rows (the company
   default stays; the card shows it amber). A country that already has a
   line (in use or removed) is left exactly as it is.
2. The recommended "Who sees what" set, only where no rule exists for that
   stage and audience.

If that login does not exist the whole seed is skipped and logged. Every
other database: nothing. Idempotent; nothing is deleted or rewritten.
"""
import logging

_logger = logging.getLogger(__name__)

SEED_LOGIN = 'debalina@rize.farm'
SEED_COMPANY = 1
SEED_COUNTRIES = ('IN', 'VN', 'ID', 'SG')


def seed(env, company_id=SEED_COMPANY, login=SEED_LOGIN):
    """Returns (rules made, policies made); (None, None) when skipped."""
    from odoo.addons.pb_hiring.models.countries_f2 import default_tz
    company = env['res.company'].sudo().browse(company_id).exists()
    user = env['res.users'].sudo().with_context(active_test=False).search(
        [('login', '=', login)], limit=1)
    if not company or not user or not user.active:
        _logger.warning('pb_hiring 2.25.0 (RFIT F2): the rize seed was skipped — '
                        'company %s or login %s is missing or inactive',
                        company_id, login)
        return None, None
    Rule = env['pb.hiring.country.rule'].sudo().with_context(active_test=False)
    made = 0
    for code in SEED_COUNTRIES:
        country = env['res.country'].sudo().search([('code', '=', code)], limit=1)
        if not country:
            continue
        if Rule.search_count([('company_id', '=', company.id),
                              ('country_id', '=', country.id)]):
            continue
        Rule.create({
            'company_id': company.id, 'country_id': country.id,
            'recruiter_id': user.id, 'ta_lead_id': user.id,
            'tz': default_tz(country, company),
        })
        made += 1
    policies = env['pb.hiring.visibility.policy']._pb_apply_recommended(company)
    return made, len(policies)


def migrate(cr, version):
    if cr.dbname != 'rize':
        _logger.info('pb_hiring 2.25.0 (RFIT F2): nothing to seed on %s', cr.dbname)
        return
    from odoo import SUPERUSER_ID, api
    env = api.Environment(cr, SUPERUSER_ID, {})
    rules, policies = seed(env)
    _logger.info('pb_hiring 2.25.0 (RFIT F2): rize seed — %s country lines, %s '
                 '"who sees what" rules', rules, policies)
