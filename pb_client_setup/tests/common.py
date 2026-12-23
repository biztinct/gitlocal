"""Shared prerequisites for questions that are only asked once set-up starts."""


def start_pay_scheme(plan, name='Monthly'):
    if 'pb.blueprint.studio' not in plan.env:
        return
    studio = plan.env['pb.blueprint.studio'].with_company(plan.company_id)
    result = studio.bp_start(dict(name=name, country_code='VN', cycle_type='regular',
                                  template_key='blank', situations={}), 'guided-' + name.lower())
    if not result.get('ok'):
        raise AssertionError(result)
