# -*- coding: utf-8 -*-
"""LEAVEUNIFY — the one-time Rize repair, through the same code as the screen.

Run with `odoo-bin shell -d rize` AFTER the LEAVEUNIFY modules are released.
It does nothing a Time off administrator could not do on Workforce ›
Settings › Leave set-up › Rules and requests; it only does it once, in order,
and writes a plain report. Without APPLY it changes nothing (a preview).

    exec(open('tools/leaveunify_rize_repair.py').read())
    preview(env)            # what would happen, nothing written
    apply(env, 'APPLY')     # do it

Order (owner decisions, 13 December 2026):
1. The Time off route: the broken "only when" rule is removed, so the manager
   is always asked (manager only; HR is not a step, as edited on 9 Dec).
2. Every Rize leave policy: people ask online from tomorrow; the request,
   approved on screen, is the notice for long annual leave.
3. Requests that need attention, on the page's own rows:
   - approved by people, not recorded -> "Record it" (as the approver);
   - approved with nobody asked -> "Send it again" (to the manager);
   - waiting with no approval request -> "Send it for approval".
The administrator whose name is on the repair is the one passed as `as_login`.
"""
from odoo import fields
from odoo.addons.biz_approval_workflow.models import definition as D

AGREED = 'Owner instruction, 13 December 2026: people ask online, managers approve on screen.'


def _company(env):
    company = env['res.company'].search([('name', '=', 'Rize Farms')], limit=1)
    assert company, 'Rize Farms not found'
    assert env.cr.dbname == 'rize', 'this repair is for the rize database only'
    return company


def _route_fix(env, company, apply_it):
    """A new version of the Time off route without the broken rule."""
    workflow = company._lp_legacy_workflow()
    version = workflow.published_version_id
    d = D.normalise(version.definition)
    broken = [s for s in d['steps'] if D.condition_never_true(s.get('condition'))]
    if not broken:
        return 'Time off route: nothing to fix.'
    for step in broken:
        step['condition'] = None
    line = 'Time off route "%s" v%s: %s step(s) lose a rule with no answer.' % (
        workflow.name, version.revision, len(broken))
    if not apply_it:
        return line + ' (preview)'
    engine = env['biz.approval.engine']
    Version = env['biz.approval.workflow.version']
    drafts = workflow.version_ids.filtered(lambda v: v.status == 'draft')
    draft = drafts[:1] or Version.create({
        'workflow_id': workflow.id,
        'revision': max(workflow.version_ids.mapped('revision')) + 1,
        'status': 'draft', 'definition': d})
    draft.write({'definition': d})
    checks = engine.validate_for_publish(draft.id)
    assert not checks['errors'], checks['errors']
    engine.publish(draft.id, draft.draft_revision, None,
                   'LEAVEUNIFY: the manager is always asked (owner, 13 Dec 2026)',
                   [w['code'] for w in checks['warnings']])
    return line + ' Published v%s.' % draft.revision


def _policies(env, company, admin, apply_it):
    Setup = env['pb.leave.setup'].with_user(admin).with_company(company)
    start = fields.Date.today() + __import__('datetime').timedelta(days=1)
    lines = []
    for row in Setup.get_asking()['policies']:
        if row['online'] or not row['live']:
            lines.append('%s: already online or starts later (%s).' % (row['country'], row['from']))
            continue
        lines.append('%s: people ask online from %s.' % (row['country'], start))
        if apply_it:
            Setup.set_policy_asking(row['id'], True, start, AGREED)
    return lines


def _requests(env, company, admin, apply_it):
    Setup = env['pb.leave.setup'].with_user(admin).with_company(company)
    lines = []
    for row in Setup.get_attention()['rows']:
        lines.append('Leave %s (%s, %s): %s -> %s' % (
            row['leave_id'], row['kind'], row['start'], row['problem'], row['action']))
        if apply_it:
            Setup.fix_request(row['key'])
    return lines


def _run(env, apply_it, as_login):
    company = _company(env)
    admin = env['res.users'].search([('login', '=', as_login)], limit=1)
    assert admin, 'no user %s' % as_login
    report = [_route_fix(env, company, apply_it)]
    report += _policies(env, company, admin, apply_it)
    report += _requests(env, company, admin, apply_it)
    if apply_it:
        env.cr.commit()
    for line in report:
        print(line)
    return report


def preview(env, as_login):
    """`as_login`: the Time off administrator whose name goes on the repair."""
    report = _run(env, False, as_login)
    env.cr.rollback()
    return report


def apply(env, word, as_login):
    assert word == 'APPLY', 'say APPLY to change the database'
    return _run(env, True, as_login)
