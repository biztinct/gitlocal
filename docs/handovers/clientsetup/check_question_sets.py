"""Check the shipped question sets against the topic catalogue, without a database."""
import ast
from pathlib import Path
from xml.etree import ElementTree

DATA = Path(__file__).resolve().parents[3] / 'pb_client_setup/data'


def check():
    areas = ElementTree.parse(DATA / 'areas.xml').findall(".//record[@model='pb.cs.area']")
    optional = {area.get('id') for area in areas if area.find("field[@name='fixed']").get('eval') == 'False'}
    essential = {'area_pay', 'area_time', 'area_leave', 'area_claims', 'area_approvals'}
    expected = {'essential': essential,
                'professional': essential | {'area_hire', 'area_talent', 'area_learn'},
                'enterprise': optional}
    root = ElementTree.parse(DATA / 'question_sets.xml').getroot()
    assert not root.get('noupdate')
    for record in root.findall("./record[@model='pb.cs.set']"):
        fields = {f.get('name'): f for f in record.findall('field')}
        code = fields['code'].text
        assert fields['builtin'].get('eval') == 'True'
        assert fields['omitted_ids'].get('eval') == '[Command.clear()]'
        # Compare syntax trees, never run an expression from module data.
        expr = ast.parse(fields['area_ids'].get('eval'), mode='eval').body
        refs = [node.args[0].value for node in expr.elts[0].args[0].elts]
        form = ast.parse('[Command.set([' + ', '.join(f'ref({r!r})' for r in refs) + '])]', mode='eval').body
        assert ast.dump(expr) == ast.dump(form), code
        assert len(refs) == len(set(refs)), code
        assert not set(refs) - optional, (code, 'unknown or fixed', set(refs) - optional)
        assert set(refs) == expected.pop(code), (code, refs)
        print(f'{code}: {len(refs)} optional topics')
    assert not expected, ('missing', list(expected))


if __name__ == '__main__':
    check()
