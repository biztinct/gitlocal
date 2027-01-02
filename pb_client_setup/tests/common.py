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


def application_client(case, mode='all', owner=None):
    """Contacts submit answers. An independent internal session reviews them."""
    from secrets import token_urlsafe
    from types import SimpleNamespace
    from unittest.mock import patch
    from odoo import Command
    from ..models import client_apply
    plan = case.plan
    owner = case.service if owner is None else owner
    plan.mode = 'client'
    users = case.env['res.users'].with_context(no_reset_password=True)
    if not plan.main_contact_id:
        user = users.create(dict(
            name='Example contact', login='apply-family@example.invalid', email='apply-family@example.invalid', lang='en_US',
            company_id=case.company.id, company_ids=[Command.set(case.company.ids)],
            group_ids=[Command.set(case.env.ref('pb_client_setup.group_cs_client').ids)]))
        plan.main_contact_id = case.env['pb.cs.contact'].create(dict(
            plan_id=plan.id, name=user.name, email=user.login, user_id=user.id))
    if not hasattr(case, 'reviewer'):
        case.password = token_urlsafe(28)
        user = users.create(dict(name='Review manager', login='setup-manager@example.invalid', lang='en_US',
            company_id=case.company.id, company_ids=[Command.set(case.company.ids)], password=case.password,
            group_ids=[Command.set([case.env.ref(g).id for g in ('base.group_user', 'pb_client_setup.group_cs_manager')])]))
        user.with_user(user)._update_last_login()
        user.invalidate_recordset(['login_date', 'log_ids'])
        case.reviewer = owner.with_user(user).with_context(allowed_company_ids=case.company.ids)
        class Session(dict):
            uid = user.id
        case.session = Session()
        signed_in = patch.object(client_apply, 'request', SimpleNamespace(session=case.session, env=case.reviewer.env))
        signed_in.start()
        case.addCleanup(signed_in.stop)
    case.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '1')
    owner.change_plan('apply_mode', case.reviewer.env.uid, mode)
    return owner.with_user(plan.main_contact_id.user_id).with_context(allowed_company_ids=case.company.ids)


def preview(case, answer):
    plan = case.reviewer._review_plan()
    return plan._run_application(lambda: plan._application_operation(answer.with_env(plan.env)))


def application_offer(case, client, question, value):
    answer = client._save_answer(question.id, 0, 'confirm', value)
    return answer, preview(case, answer)


def apply_offer(case, answer, card):
    case.assertIn('token', card, card)
    result = case.reviewer.use_answer(answer.id, answer.revision, [t['code'] for t in card['confirmations']],
                                     card['token'], password=case.password)
    case.assertEqual(result, {'saved': True})
    decision = answer._current_requirement()
    case.assertTrue(decision.applied_by_client)
    case.assertEqual(decision.applied_by.id, case.reviewer.env.uid)
    case.assertEqual(decision.permission_user_id, case.plan.apply_mode_user_id)
    case.assertTrue(case.env['pb.settings.source'].sudo().search_count([
        ('requirement_id', '=', decision.id), ('author_id', '=', case.reviewer.env.uid), ('origin', '=', 'form')]))


def refuse_offer(case, answer, message, read_setting, token='forged', ticks=None, *, exact=False):
    def snapshot():
        history = case.env['pb.settings.source'].sudo().search([('company_id', '=', case.company.id)])
        decisions = case.env['pb.cs.requirement'].sudo().search([('answer_id', '=', answer.id)])
        return (read_setting(), answer.read(['state', 'revision', 'value', 'write_date']),
                decisions.read(['decision', 'applied_by', 'reviewed', 'write_date']),
                history.read(['sentence', 'write_date']))
    before = snapshot()
    result = case.reviewer.use_answer(answer.id, answer.revision, ticks or [], token, password=case.password)
    if exact:
        case.assertEqual(result, {'error': message})
    else:
        case.assertIn(message, result['error'])
    case.assertEqual(snapshot(), before)
