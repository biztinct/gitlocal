"""Apply the owner's confirmed India tracker rules in the Rize Odoo shell."""
from datetime import date

from odoo.exceptions import UserError

if env.cr.dbname != 'rize':
    raise UserError('This configuration belongs to Rize India.')

start = date(2026, 12, 1)
prior_end = date(2026, 11, 30)
editions = env['pb.leave.policy.edition']
family = [('code', '=', 'RIZE_TIMEOFF'), ('country_id.code', '=', 'IN')]
prior = editions.search(family + [('state', '=', 'published'), ('effective_from', '<', start),
                                  '|', ('effective_to', '=', False), ('effective_to', '>=', prior_end)])
prior.ensure_one()
family += [('company_id', '=', prior.company_id.id)]
env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
               ['pb.leave.edition:%s:%s:%s' % (prior.company_id.id, prior.country_id.id, prior.code)])
rules = {'annual_days': 20, 'carry_basis': 'service', 'carry_cap': 8, 'opening_cap': 45,
         'month_cutoff': 15, 'joiner_proration': 'half_month', 'exit_proration': 'half_month'}
active = editions.search(family + [('effective_from', '=', start), ('state', '=', 'published')])
if not active:
    draft = editions.search(family + [('effective_from', '=', date(2027, 1, 1)), ('state', '=', 'draft'),
                                      ('source_reference', 'ilike', 'India Leave Balance Tracker.xlsx')])
    draft.ensure_one()
    draft.write(dict(rules, name='Rize India · Annual leave', effective_from=start,
        interpretation_notes=(prior.interpretation_notes or '') +
            '\nIndia annual leave from 1 December 2026. Count actual service in half months. '
            'Final leave equals earned days plus carry less approved days used.'))
    prior.write({'effective_to': prior_end})
    draft.action_publish()
    active = draft
active.ensure_one()
if prior.effective_to != prior_end or any(active[key] != value for key, value in rules.items()):
    raise UserError('The published policy differs from the confirmed tracker rules.')
env.cr.commit()
print('Rize India policy active', active.id, active.effective_from, active.carry_example)
