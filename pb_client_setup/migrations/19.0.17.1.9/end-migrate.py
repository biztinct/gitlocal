"""Verify earlier signatures once all approval providers are available."""
from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError
from odoo.addons.pb_client_setup.models.checks import check_digest, comparison_digest


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    cr.execute("SELECT to_regclass('pb_cs_upgrade_1719_scope')")
    if cr.fetchone()[0]:
        cr.execute("SELECT * FROM pb_cs_upgrade_1719_scope")
        catalogue = cr.fetchall()
        available = set(database['biz.approval.process'].search([]).mapped('key')) if (
            'biz.approval.process' in database) else set()
        area = database.ref('pb_client_setup.area_approvals')
        # Only the latest check per plan can appear on the comparison page.
        seen = set()
        for check in database['pb.cs.check'].search([
                ('area', '=', 'approvals'), ('mode', '=', 'past')], order='id desc'):
            plan = check.plan_id
            if plan.id in seen:
                continue
            seen.add(plan.id)
            if not check.signed_at or check.comparison_snapshot:
                continue
            enabled = set(plan.area_ids.filtered('enabled').area_id.ids)
            omitted = set(plan.omitted_ids.ids)
            scope = sorted(ident for ident, process, applies in catalogue if ident not in omitted
                           and (not process or (process in available and (not applies or applies in enabled))))
            remember_comparison(check, area, scope)
        cr.execute("DROP TABLE pb_cs_upgrade_1719_scope")


def remember_comparison(check, area, scope):
    """Only retain evidence verified by the original signature. Never change it."""
    plan = check.plan_id.with_company(check.plan_id.company_id)
    source = plan._past_file('approvals')
    if not source.mapping:
        return
    _questions, saved, state = plan._check_inputs(area, scope=scope)
    try:
        past = plan.with_context(lang=source.mapping)._past_results('approvals', saved, source.cells)
    except UserError:
        return
    canonical = [past['rows'], past['total'], past['sample']]
    state.extend([source.id, source.mapping])
    if check_digest(state, canonical) != check.snapshot:
        return
    # Only questions removed by the upgrade may drop out of the evidence.
    # Newly answered questions or changed rules require a normal recheck.
    _current, _saved, visible = plan._check_inputs(area)
    if any(set(visible[i]) - set(state[i]) for i in (4, 5)):
        return
    if len(visible) > 6 and set(visible[7]) - set(state[7]):
        return
    visible.extend([source.id, source.mapping])
    check.comparison_snapshot = comparison_digest(visible, canonical)
