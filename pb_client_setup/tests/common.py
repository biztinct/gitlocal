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
