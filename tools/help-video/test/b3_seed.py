"""Exercise People setup twice on in-memory records. No application or SQL."""
import ast
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace as Row
import unittest
from unittest.mock import Mock


class Rows(list):
    def mapped(self, field):
        return [getattr(row, field) for row in self]

    def __getattr__(self, field):
        only, = self
        return getattr(only, field)


class Models(dict):
    pass


def helpers(lang='en'):
    source = Path(__file__).resolve().parents[1] / 'seed/seed.py'
    tree = ast.parse(source.read_text())
    tree.body = [n for n in tree.body if (
        isinstance(n, ast.FunctionDef) and n.name in {
            'seed', 'seed_b3', 'b3_probation', 'b3_joining', 'expect', 'monday'}
        or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in {'COMPANY', 'PEOPLE', 'DAY', 'WEEK'})]
    scope = dict(timedelta=timedelta, OFFICE=True, SCREEN=lang, LANGUAGE={'en': 'en_US', 'vi': 'vi_VN'}[lang],
                 os=Row(environ={'HV_B3': 'main', 'HV_PASSWORD': 'fake'}))
    exec(compile(tree, str(source), 'exec'), scope)
    return scope


class PeopleSeed(unittest.TestCase):
    def test_refusals_before_setup(self):
        for name, local, port, failure in [('other', True, 5544, 'practice database'),
                                           ('hv_demo', False, 5544, 'local database'),
                                           ('hv_demo', True, 5432, 'private practice port')]:
            db = Models.fromkeys(['pb.ask.hr.ticket', 'pb.policy.document'])
            db.cr = Mock(dbname=name)
            db.cr.fetchone.side_effect = [[local], [port]]
            with self.assertRaisesRegex(ValueError, failure):
                helpers()['seed'](db)
        with self.assertRaisesRegex(ValueError, 'People copy'):
            helpers()['seed_b3'](None, None, 'wrong')
        scope = helpers()
        scope['os'].environ['HV_B2'] = 'main'
        db.cr.fetchone.side_effect = [[True]]
        with self.assertRaisesRegex(ValueError, 'one practice batch'):
            scope['seed'](db)

    def test_repeated_setup(self):
        for today in (date(2026, 12, 31), date(2027, 1, 1), date(2027, 2, 1)):
            for lang in ('en', 'vi'):
                with self.subTest(today=today, lang=lang):
                    self.exercise(today, lang)

    def exercise(self, today, lang):
        s = helpers(lang)
        db = Models()
        db.company = Row(id=1, ids=[1], name=s['COMPANY'])
        db.ref = lambda key: key
        officer = Row(id=8, login='hoa@sunrise.example', company_ids=db.company, lang=s['LANGUAGE'],
                      group_ids=['hr.group_hr_manager', 'pb_lifecycle.group_lifecycle_manager'], has_group=lambda key: False)
        db.user, db.uid = officer, officer.id
        s['portal_session'] = lambda env, who: db
        staff = Rows(Row(id=i, name=name, work_phone=False, barcode=False, user_id=officer)
                     for i, (name, _) in enumerate(s['PEOPLE'].values(), 1))
        by_key = dict(zip(s['PEOPLE'], staff))
        for key in ('mai', 'lan'):
            by_key[key].parent_id = by_key['minh']
        mai = by_key['mai']
        mai.trial_date_end = mai.pb_probation_state = False
        mai._pb_set_probation_state = lambda val: setattr(mai, 'pb_probation_state', val)
        db['hr.employee'] = Row(search=lambda domain: staff)
        contract = db['hr.contract'] = Row(id=44, state='open', date_end=False)
        s['find'] = lambda model, **kw: contract if model is contract else next(r for r in staff if r.name == kw['name'])
        params = {}
        db['ir.config_parameter'] = Row(set_param=params.__setitem__, get_param=params.get)
        servers = Mock()
        servers.search_count.return_value = 0
        db['ir.mail_server'] = servers
        db['biz.approval.seed'] = Row(set_no_approval_needed=lambda company, key: Row(id=key))
        db['pb.updates.desk'] = Row(_gate=lambda: Row(_may_write=lambda model: model == 'hr.employee'))
        db['pb.orgchart'] = Row(_may_write=lambda: True)
        db['pb.job.change.board'] = Row(_can=lambda: True)
        db['pb.contract.review'] = Row(open_for=lambda c: Row(id=55))
        db['pb.contractlife'] = Row(_can_write=lambda: True, get_contract=lambda i: dict(review_id=55))
        db['pb.people'] = Row(get_employee_360=lambda i: dict(profile=dict(contract=dict(id=44), statutory=dict(bank=False))),
                              get_employee_documents=lambda i: dict(categories=[dict(code='RESUME')], documents=[]))
        db['pb.probation.policy'] = 'policy'
        db['pb.probation.review'] = 'review'
        records = {}

        def ensure(model, keys, **vals):
            if model == 'policy':
                vals['hr_reviewer_id'] = Row(id=vals['hr_reviewer_id'])
            return records.setdefault(model, Mock(id=len(records) + 1, pb_gate='manager', **keys, **vals))

        s['ensure'] = ensure
        review = ensure('review', {})
        review.action_verdict.side_effect = lambda *a, **kw: setattr(review, 'pb_gate', 'hr')
        end = today + timedelta(days=7)
        db['pb.probation'] = Row(_can_write=lambda: True, get_person=lambda i: dict(
            row=dict(review_id=review.id, trial_end=str(mai.trial_date_end)),
            sop=dict(gate=review.pb_gate, leadership=False, proposal=dict(verdict='pass'))))
        invites = Rows()
        db['pb.joining'] = Row(search=lambda domain: invites)
        db['pb.joining.board'] = Row(invite=lambda vals: invites.append(Row(id=9, email=False, **vals)),
            get_one=lambda i: dict(can_manage=True, state='invited', first_day=invites.first_day, link=dict(mode='pass_on', sent_at='')))
        first = s['seed_b3'](db, today, 'main')
        self.assertEqual(first, s['seed_b3'](db, today, 'main'))
        self.assertEqual(contract.date_end, end + timedelta(days=7))
        self.assertEqual(mai.trial_date_end, end)
        self.assertEqual((invites.first_day, invites.lang), (str(today + timedelta(days=7-today.weekday())), s['LANGUAGE']))
        self.assertEqual(len(invites), 1)
        self.assertFalse(invites.email)
        self.assertEqual(len(params), 3)
        self.assertEqual(set(params.values()), {'0'})
        servers.search.return_value.write.assert_called_with({'active': False})
        review.action_verdict.assert_called_once()
        staff.append(Row(name='Unknown'))
        with self.assertRaisesRegex(ValueError, 'practice staff only'):
            s['seed_b3'](db, today, 'main')


if __name__ == '__main__':
    unittest.main()

