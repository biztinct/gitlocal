"""Run from any directory, without a database. Print the actual seed builders' guided sentences."""
import ast
import runpy
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENGINE = ROOT / 'biz_approval_workflow/models'
definition = runpy.run_path(str(ENGINE / 'definition.py'))
words = runpy.run_path(str(ROOT / 'pb_client_setup/models/approval_words.py'))


class English:
    @staticmethod
    def _(text, **values):
        return text % values if values else text


def helpers(tree, namespace, names):
    # Load only the pure constructors. Never import an addon or initialise its models.
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    exec(compile(ast.Module(body=selected, type_ignores=[]), '<seed>', 'exec'), namespace)


base = {'_': English._, 'env': English()}
helpers(ast.parse((ENGINE / 'chain_shim.py').read_text()), base, {'role_step', 'manager_step', 'route'})
roles = {}
for xml in [*(ROOT / 'pb_approval_config/data').glob('roles*.xml'), ENGINE.parent / 'data/biz_approval_role_data.xml']:
    for record in ET.parse(xml).iterfind(".//record[@model='biz.approval.role']"):
        roles[record.findtext("field[@name='key']")] = record.findtext("field[@name='name']")

constructors = {'_arrivals_definition', '_generic_definition', '_timesheet_definition', '_payrun_definition',
                'bankfile_definition', 'release_definition', 'journal_definition', 'payslips_definition',
                '_bank_definition', '_records_definition', '_loads_definition', '_runonly_definition'}
routes = {}
for path in sorted(ROOT.glob('*/models/*.py')):
    source = path.read_text()
    if not ('route(' in source and 'chain_shim' in source or 'definition(' in source):
        continue
    tree = ast.parse(source)
    name = path.parents[1].name + '/' + path.stem
    scope = dict(base)
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            try:
                scope[node.targets[0].id] = ast.literal_eval(node.value)
            except (TypeError, ValueError):
                pass
    more = {'_definition'} if path.name == 'scheme_seed.py' else set()
    if name in ('pb_remote_work/remote_work', 'pb_attendance_flow/attendance_correction_approval'):
        more.add('default_definition')
    builders = constructors | more
    helpers(tree, scope, builders | {'_role_step', '_safeguards', '_adapter_route', '_route_condition', 'hiring_steps'})
    for key in sorted(builders.intersection(scope)):
        args = [English()] if name == 'pb_remote_work/remote_work' else []
        routes[name + '.' + key] = scope[key](*args)
    if more or 'chain_shim' not in source:
        continue
    for call in ast.walk(tree):
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id == 'route' and call.args):
            continue
        call.keywords = []  # Deadlines and other safeguards have no part in the sentence.
        routes[name + ':' + str(call.lineno)] = eval(compile(ast.Expression(call), str(path), 'eval'), scope)

# Pay changes and reviews share the same seed.
routes['pb_pay/payreview'] = next(value for key, value in routes.items() if key.startswith('pb_pay/pb_pay_approval:'))
for name, raw in sorted(routes.items()):
    route = definition['normalise'](raw)
    for step in route['steps']:
        if step['kind'] != 'fast' and step['who'].get('mode') == 'role':
            assert step['who']['role'] in roles, step
        cond = step.get('condition')
        if cond and isinstance(cond['value'], list):
            cond['choices'] = cond['value']
            cond['value'] = ', '.join(cond['value'])
    labels = dict(amount='Amount', validation_type='Leave approval')
    line = words['sentence'](English(), route, roles, {}, labels, {}, set(), str)
    assert not any(term in line for term in ('is yes', '·', 'then Their', 'is True', 'the condition applies',
                                             'Value ', 'reviews it', 'gives final approval', 'checks the request')), line
    print(name, line)
assert len(routes) >= 60, 'Missing approval seeds'
print(len(routes), 'seeded routes checked')
