"""Refresh help for trip costs, preserving custom wording."""
from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError
from odoo.addons.pb_client_setup.models.checks import check_digest, comparison_digest
from odoo.addons.pb_client_setup.question_wording import refresh_wording, stock_wording


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    refresh_wording(database)
    active = {'en_US', *dict(database['res.lang'].get_installed())}
    cr.execute("SELECT to_regclass('pg_temp.cs_trip_help_copy')")
    if cr.fetchone()[0]:
        cr.execute("SELECT * FROM pg_temp.cs_trip_help_copy")
        for old in cr.dictfetchall():
            question = database.ref('pb_client_setup.' + old['key'])
            for field, translations in stock_wording().get(old['key'], {}).items():
                custom = {lang: value for lang, value in (old[field] or {}).items()
                          if lang in active and value and value not in translations.get(lang, ())}
                if custom:
                    question.update_field_translations(field, custom)
        cr.execute("DROP TABLE pg_temp.cs_trip_help_copy")
    cr.execute("SELECT to_regclass('pg_temp.cs_approval_scope')")
    if cr.fetchone()[0]:
        cr.execute("SELECT * FROM pg_temp.cs_approval_scope")
        catalogue = cr.fetchall()
        available = set(database['biz.approval.process'].search([]).mapped('key')) if (
            'biz.approval.process' in database) else set()
        area = database.ref('pb_client_setup.area_approvals')
        for check in database['pb.cs.check'].search([
                ('area', '=', 'approvals'), ('mode', '=', 'past'), ('signed_at', '!=', False),
                ('comparison_snapshot', '=', False)], order='id desc'):
            plan = check.plan_id
            enabled = set(plan.area_ids.filtered('enabled').area_id.ids)
            omitted = set(plan.omitted_ids.ids)
            scope = sorted(ident for ident, process, applies in catalogue if ident not in omitted
                           and (not process or (process in available and (not applies or applies in enabled))))
            remember_comparison(check, area, scope)
        cr.execute("DROP TABLE pg_temp.cs_approval_scope")


def remember_comparison(check, area, scope):
    """Only retain evidence verified by the original signature. Never change it."""
    plan = check.plan_id.with_company(check.plan_id.company_id)
    source = plan._past_file('approvals')
    if not source.mapping:
        return
    _questions, saved, state = plan._check_inputs(area)
    try:
        past = plan.with_context(lang=source.mapping)._past_results('approvals', saved, source.cells)
    except UserError:
        return
    canonical = [past['rows'], past['total'], past['sample']]
    state[3] = scope
    state.extend([source.id, source.mapping])
    if check_digest(state, canonical) == check.snapshot:
        check.comparison_snapshot = comparison_digest(state, canonical)
