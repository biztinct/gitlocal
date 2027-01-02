"""Exercise the Set-up seed without connecting to a database."""
import ast
from datetime import date
from pathlib import Path
from types import SimpleNamespace as Row
import unittest
from unittest.mock import Mock


def helpers(lang='en'):
    path = Path(__file__).resolve().parents[1] / 'seed/seed.py'
    tree = ast.parse(path.read_text())
    tree.body = [node for node in tree.body if (
        isinstance(node, ast.FunctionDef) and node.name in {'seed', 'seed_b6', 'expect', 'ensure'}
        or isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in {'PEOPLE', 'COMPANY'})]
    scope = dict(OFFICE=True, SCREEN=lang, LANGUAGE='en_US' if lang == 'en' else 'vi_VN',
                 os=Row(environ={'HV_B6': 'main', 'HV_PASSWORD': 'fake'}), Command=Row(set=list))
    exec(compile(tree, str(path), 'exec'), scope)
    return scope


class DB(dict):
    pass


class SetupSeed(unittest.TestCase):
    def test_refuse_wrong_target_before_any_changes(self):
        for name, local, port, error in [('other', True, 5544, 'practice database'),
                                         ('hv_demo', False, 5544, 'local database'),
                                         ('hv_demo', True, 5432, 'private practice port')]:
            db = DB.fromkeys(['pb.ask.hr.ticket', 'pb.policy.document'])
            db.cr = Mock(dbname=name)
            db.cr.fetchone.side_effect = [[local], [port]]
            with self.assertRaisesRegex(ValueError, error):
                helpers()['seed'](db)
        s = helpers()
        s['os'].environ['HV_B5'] = 'main'
        db.cr.fetchone.side_effect = [[True]]
        with self.assertRaisesRegex(ValueError, 'Choose one practice batch'):
            s['seed'](db)
        with self.assertRaisesRegex(ValueError, 'Set-up database'):
            s['seed_b6'](Row(cr=Row(dbname='other')), None, 'main')
        for lang, variant in [('id', 'main'), ('en', 'wrong')]:
            with self.assertRaisesRegex(ValueError, 'Set-up copy'):
                helpers(lang)['seed_b6'](db, None, variant)

    def test_repeat_both_languages_across_year_boundary(self):
        for lang in ('en', 'vi'):
            with self.subTest(lang=lang):
                self.exercise(helpers(lang))

    def exercise(self, s):
        db = DB()
        db.cr = Row(dbname='hv_demo')
        db.company = co = Row(name=s['COMPANY'], id=1, ids=[1], uses_default_logo=True, logo='stock')
        db.ref = lambda xmlid: Row(id=xmlid)
        hoa = Row(id=2, login='hoa@sunrise.example', company_ids=co, lang=s['LANGUAGE'],
                  group_ids=Row(ids=[]), _fields={}, has_group=lambda group: group in hoa.group_ids.ids)
        hoa.write = Mock(side_effect=lambda vals: setattr(hoa.group_ids, 'ids', vals['group_ids'][0]))
        db.user = hoa
        staff = Mock()
        staff.mapped.side_effect = lambda field: [hoa] if field == 'user_id' else [name for name, _ in s['PEOPLE'].values()]
        db['hr.employee'] = Row(search=lambda domain: staff)
        db['ir.mail_server'] = Mock()
        db['ir.mail_server'].search_count.return_value = 0
        db['res.users'] = users = Mock()
        users.with_context.return_value = users
        db['pb.letter.template'] = letters = Mock()
        db['hr.formula.config'] = Mock()
        db['hr.formula.rule'] = rules = Mock()
        vy = Row(id=3, login='finance@sunrise.example', name='Vy Ho', company_ids=co, has_group=lambda group: False)
        store = {('hr.employee', 'Hoa Pham'): Row(user_id=hoa), ('res.users', vy.login): vy,
                 ('hr.formula.config', 'HV_SUNRISE_VN'): Row(id=4, country_code='VN', state='active')}
        def find(model, **key):
            name = next(name for name, table in db.items() if table is model)
            return store.get((name, key.get('code') or key.get('login') or key.get('name')))

        def identity(values):
            self.assertEqual(values['config_id'], 4)
            self.assertEqual(values['code'], 'EMPKEY')
            self.assertEqual(values['column_type'], 'input')
            self.assertTrue(values['is_text_component'])
            store['hr.formula.rule', 'EMPKEY'] = Row(id=10, **values)
            return store['hr.formula.rule', 'EMPKEY']

        rules.create.side_effect = identity

        def create(values):
            reviewer = Row(id=5, name=values['name'], company_ids=co)
            store['res.users', values['login']] = reviewer
            return reviewer

        def blank(kind, title):
            letter = Row(id=6, name=title)
            store['pb.letter.template', title] = letter
            letters.browse.return_value = letter
            return dict(id=letter.id)

        users.create.side_effect = create
        s.update(find=find, portal_session=lambda db, emp: db)
        db['pb.doc.studio'] = studio = Mock()
        studio.with_context.return_value = studio
        studio.create_blank.side_effect = blank
        studio.open.return_value = {'body': 'Dear ${employee_name}'}
        db['pb.access'] = board = Mock()
        board.can_manage.return_value = True
        board._roles_route_live.return_value = False
        board.people.return_value = [{'id': vy.id}]
        board.passport.return_value = {'header': {'kind': 'staff', 'desk': {'email': vy.login}}}
        board.get_board.return_value = {'mine': [{'id': 7}], 'delegations': []}
        board.studio_data.return_value = {'people': [{'id': vy.id}], 'role_ids': [7], 'delegation_ids': []}
        db['pb.role.profile'] = Mock()
        db['pb.role.profile'].search.return_value.filtered.return_value.id = 7
        db['pb.company.profile'] = Row(_may_edit=lambda: True)
        db['pb.workforce.setup'] = Row(_can_edit=lambda: True)
        db['pb.formula.studio'] = Row(_can_edit=lambda: True, get_problems=Mock(
            return_value={'ok': True, 'counts': {'error': 0}}))
        db['pb.approval.matrix'] = Mock()
        db['pb.approval.matrix'].user_options.return_value = [{'id': 5, 'eligible': True}]
        db['pb.approval.matrix'].get_matrix.return_value = {'areas': [{'rows': [{'process_key': 'payrun', 'workflow_id': 8}]}]}
        db['pb.statutory.wizard'] = db['pb.statutory.proposal'] = db['vietnam.insurance.policy'] = Mock()
        db['pb.bank.layout.studio'] = Mock()
        db['pb.bank.layout.studio'].get_board.return_value = {
            'layouts': [{'id': 9, 'key': 'generic', 'file_type': 'csv', 'shipped': True}]}
        seed = lambda day: s['seed_b6'](db, day, 'main')
        first = seed(date(2026, 12, 31))
        self.assertFalse(co.logo)
        co.uses_default_logo, co.logo = False, 'custom'
        self.assertEqual(first, seed(date(2026, 12, 31)))
        self.assertEqual(co.logo, 'custom')
        self.assertEqual(dict(first, today='2027-01-01'), seed(date(2027, 1, 1)))
        users.create.assert_called_once()
        rules.create.assert_called_once()
        users.with_context.assert_called_with(no_reset_password=True)
        studio.create_blank.assert_called_once()
        hoa.write.assert_called_once()
        self.assertNotIn('base.group_system', hoa.group_ids.ids)
        board._roles_route_live.return_value = True
        self.assertTrue(seed(date(2027, 1, 1))['access_route'])
        db['pb.formula.studio'].get_problems.return_value['counts']['error'] = 1
        with self.assertRaisesRegex(ValueError, 'practice configuration errors'):
            seed(date(2027, 1, 1))
        board.can_manage.return_value = False
        with self.assertRaisesRegex(ValueError, 'practice access manager'):
            seed(date(2027, 1, 1))


if __name__ == '__main__':
    unittest.main()
