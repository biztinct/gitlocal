"""Shared prerequisites for questions that are only asked once set-up starts."""


def start_pay_scheme(plan, name='Monthly'):
    if 'pb.blueprint.studio' not in plan.env:
        return
    studio = plan.env['pb.blueprint.studio'].with_company(plan.company_id)
    result = studio.bp_start(dict(name=name, country_code='VN', cycle_type='regular',
                                  template_key='blank', situations={}), 'guided-' + name.lower())
    if not result.get('ok'):
        raise AssertionError(result)


def plain_section(case):
    """An earlier plain choice for legacy correction and import tests only.

    All shipped sections now use guided forms. Keep the catalogue untouched
    and route this separate test question to the real section writer.
    """
    from unittest.mock import patch
    from ..models.question_editor import CHOICES
    from ..models.setting_adapters import ADAPTERS, Section

    if not hasattr(case, '_plain_section'):
        original = case.env.ref('pb_client_setup.q_wf_24')
        key = 'TEST-PLAIN'
        case._plain_section = original.copy(dict(bank_key=key, adapter_key=False, name='Example staff choices'))

        def section(env, question):
            writer = Section(env, question)
            writer.key = original.bank_key
            return writer

        for registry, value in ((CHOICES, CHOICES[original.bank_key]), (ADAPTERS, section)):
            scoped = patch.dict(registry, {key: value})
            scoped.start()
            case.addCleanup(scoped.stop)
    return case._plain_section


def admin_only_setup(env):
    # Model a new site inside the rolled-back test transaction. Do not run
    # unrelated partner deactivation, leaver, or HR workflows on demo data.
    others = env['pb.cs.plan']._apply_staff_logins()
    if others:
        others.flush_recordset(['active'])
        env.cr.execute('UPDATE res_users SET active = false WHERE id IN %s', [tuple(others.ids)])
        others.invalidate_recordset(['active'])
        others.modified(['active'])
    env['ir.config_parameter'].sudo().set_param('web.base.url.freeze', 'True')


def confirm_application(case, owner, mode):
    from secrets import token_urlsafe
    from unittest.mock import Mock
    page = owner.change_plan('apply_mode', key=case.plan._apply_target(), value=mode)
    if mode == 'team':
        return page
    case.assertEqual(page['apply_mode'], 'team')
    case.assertEqual(page['apply_pending'], mode)
    token = page['apply_link'].rsplit('/', 1)[-1]
    password = token_urlsafe(28)
    login = Mock()
    public = case.env['pb.cs.plan'].with_user(case.env.ref('base.public_user'))
    case.assertTrue(public._confirm_application(token, None, password, password, login))
    login.assert_called_once()
    case.assertEqual(login.call_args.args[0], case.plan.main_contact_id.sudo().user_id)
    case.password = password
    return owner.read_plan()


def application_client(case, mode='all', owner=None):
    """Use a real portal sign-in and the normal Plan action for each pack family."""
    from secrets import token_urlsafe
    from odoo import Command
    plan = case.plan
    owner = case.service if owner is None else owner
    plan.mode = 'client'
    if not plan.main_contact_id:
        user = case.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example contact', login='apply-family@example.invalid', email='apply-family@example.invalid', lang='en_US',
            company_id=case.company.id, company_ids=[Command.set(case.company.ids)],
            group_ids=[Command.set(case.env.ref('pb_client_setup.group_cs_client').ids)]))
        plan.main_contact_id = case.env['pb.cs.contact'].create(dict(
            plan_id=plan.id, name=user.name, email=user.login, user_id=user.id))
    account = plan.main_contact_id.sudo().user_id
    if not account.login_date:
        account.password = token_urlsafe(28)
        account.with_user(account)._update_last_login()
        account.invalidate_recordset(['login_date', 'log_ids'])
    # Pack tests need their existing staff for the actual answers. Isolate
    # just those fixtures from the site check, without changing any user.
    if not hasattr(case, '_pack_staff'):
        from unittest.mock import patch
        read_staff = type(plan)._apply_staff_logins
        case._pack_staff = plan._apply_staff_logins()
        scoped = patch.object(type(plan), '_apply_staff_logins', lambda row: read_staff(row) - case._pack_staff)
        scoped.start()
        case.addCleanup(scoped.stop)
    case.env['ir.config_parameter'].sudo().set_param('web.base.url.freeze', 'True')
    case.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '1')
    confirm_application(case, owner, mode)
    return owner.with_user(plan.main_contact_id.user_id).with_context(allowed_company_ids=case.company.ids)


def application_offer(client, question, value):
    answer = client._save_answer(question.id, 0, 'confirm', value)
    plan, person = client._answer_actor()
    return answer, plan._application_card(answer, person)


def apply_offer(case, client, answer, card):
    case.assertIn('token', card, card)
    client._client_apply(answer.id, card['revision'], [t['code'] for t in card['ticks']], card['token'], password=case.password)
    decision = answer._current_requirement()
    case.assertTrue(decision.applied_by_client)
    case.assertEqual(decision.applied_by.id, client.env.uid)
    case.assertEqual(decision.permission_user_id, case.plan.apply_mode_user_id)
    case.assertTrue(case.env['pb.settings.source'].sudo().search_count([
        ('requirement_id', '=', decision.id), ('author_id', '=', client.env.uid), ('origin', '=', 'form')]))


def refuse_offer(case, client, answer, message, read_setting, token='forged', ticks=None, *, exact=False):
    from odoo.exceptions import UserError
    def snapshot():
        history = case.env['pb.settings.source'].sudo().search([('company_id', '=', case.company.id)])
        decisions = case.env['pb.cs.requirement'].sudo().search([('answer_id', '=', answer.id)])
        return (read_setting(), answer.read(['state', 'revision', 'value', 'write_date']),
                decisions.read(['decision', 'applied_by', 'reviewed', 'write_date']),
                history.read(['sentence', 'write_date']))
    before = snapshot()
    try:
        client._client_apply(answer.id, answer.revision, ticks or [], token, password=case.password)
    except UserError as exc:
        if exact:
            case.assertEqual(str(exc), message)
        else:
            case.assertIn(message, str(exc))
    else:
        case.fail('The client change should have been refused')
    case.assertEqual(snapshot(), before)
