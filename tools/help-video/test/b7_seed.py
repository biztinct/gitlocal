"""Exercise the batch helpers without importing the application or starting a database."""
import ast
import base64
from datetime import date, timedelta
import io
import runpy
from pathlib import Path
import sys
from types import SimpleNamespace as Row
import unittest
from unittest.mock import Mock, patch


class DB(dict):
    pass


def helpers(lang='en'):
    path = Path(__file__).resolve().parents[1] / 'seed/seed.py'
    tree = ast.parse(path.read_text())
    tree.body = [n for n in tree.body if (
        isinstance(n, ast.FunctionDef) and n.name in {'seed', 'seed_b7', 'expect', 'ensure', 'b7_inbox', 'b7_history', 'b7_presentation', 'monday'}
        or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in {'PEOPLE', 'COMPANY'})]
    scope = dict(OFFICE=True, SCREEN=lang, LANGUAGE='en_US' if lang == 'en' else 'vi_VN',
                 os=Row(environ={'HV_B7': 'main', 'HV_PASSWORD': 'fake'}), Command=Row(link=lambda x: x),
                 io=io, base64=base64, Image=Mock(), ImageDraw=Mock(), translate_name=Mock(), DAY=timedelta(days=1), WEEK=timedelta(days=7))
    exec(compile(tree, str(path), 'exec'), scope)
    return scope


class AcrossSeed(unittest.TestCase):
    def test_real_local_report_rules_for_both_typed_questions(self):
        root = Path(__file__).resolve().parents[3]
        rules = runpy.run_path(str(root / 'pb_payai_reports/reports/rules_planner.py'))
        case = (root / 'tools/help-video/cases/office.ask-payai-for-a-report.js').read_text()
        for question in ('Report on headcount by department', 'Báo cáo số nhân viên theo phòng ban'):
            self.assertIn(question, case)
            self.assertTrue(rules['is_report_request'](question))
            plan = rules['rules_plan'](question, {'headcount': {'dimensions': ['department', 'month']}})
            self.assertIn({'type': 'table', 'measure': 'headcount', 'group_by': ['department']}, plan['items'])

    def test_only_private_office_snapshots(self):
        db = DB.fromkeys(['pb.ask.hr.ticket', 'pb.policy.document'])
        for name, local, port, why in [('other', True, 5544, 'practice database'),
                                       ('hv_demo', False, 5544, 'local database'),
                                       ('hv_demo', True, 5432, 'private practice port')]:
            db.cr = Mock(dbname=name)
            db.cr.fetchone.side_effect = [[local], [port]]
            with self.assertRaisesRegex(ValueError, why):
                helpers()['seed'](db)
        s = helpers()
        s['os'].environ['HV_B6'] = 'main'
        db.cr.fetchone.side_effect = [[True]]
        with self.assertRaisesRegex(ValueError, 'Choose one practice batch'):
            s['seed'](db)
        for lang, variant in [('id', 'main'), ('en', 'wrong')]:
            with self.assertRaisesRegex(ValueError, 'Across areas copy'):
                helpers(lang)['seed_b7'](db, None, variant)

    def test_repeat_across_year_and_refuse_external_connections(self):
        for lang in ('en', 'vi'):
            with self.subTest(lang=lang):
                self.exercise(helpers(lang))

    def exercise(self, s):
        db = DB()
        db.cr = Row(dbname='hv_demo')
        db.company = co = Row(name=s['COMPANY'], id=1, ids=[1], country_id=Row(id=5))
        co.logo = None
        co.with_context = lambda **kwargs: co
        s['Image'].new.return_value.save.side_effect = lambda out, kind: out.write(b'practice')
        db['hr.department'] = Mock()
        db['res.lang'] = Mock()
        language = Row(date_format='%m/%d/%Y')
        db.ref = lambda xmlid: Row(id=xmlid)
        people = {}
        for i, (key, (name, title)) in enumerate(s['PEOPLE'].items(), 1):
            login = key + '@sunrise.example'
            user = Row(id=i, login=login, email=login, company_ids=co, lang=s['LANGUAGE'])
            people[key] = Row(id=i, user_id=user, name=name, work_email=login, job_title=title,
                              department_id=Row(id=11), parent_id=False, expense_manager_id=Row(id=None))
        db.user = hoa = people['hoa'].user_id
        hoa.group_ids = Row(ids=[])
        hoa.has_group = lambda g: g in hoa.group_ids.ids
        hoa.write = Mock(side_effect=lambda vals: hoa.group_ids.ids.extend(vals['group_ids']))
        db.uid = hoa.id
        db.flush_all = Mock()
        db['hr.employee'] = Row(search=lambda domain: Row(mapped=lambda key: [p.name for p in people.values()]))
        db['ir.mail_server'] = Mock()
        db['ir.mail_server'].search_count.return_value = 0
        db['payroll.ai.config'] = config = Mock()
        config.get_active_config.return_value = None
        db['ir.config_parameter'] = Row(get_param=lambda *a: '0')
        db['pb.payai.report.planner'] = planner = Mock()
        planner._provider.return_value = None
        planner.plan_for.return_value = ({'measure': 'headcount'}, 'rules', [])
        db['pb.payai.report.engine'] = Mock()
        db['pb.payai.report'] = Row(rpc_is_report=lambda q: True)
        db['pb.report.builder'] = Row(can_open=lambda: True)
        db['pb.ask.hr'] = Row(_can_act=lambda: True)
        db['pb.filing.flow'] = db['pb.filing.proposal'] = Mock()
        db['pb.payrun.results'] = Row(get_grid=lambda *a: {'row_count': 3})
        db['hr.payslip.run'] = Mock()
        db['pb.approval.inbox'] = Row(get_request=lambda i: {'state': 'pending', 'mine': True},
                                      _can_bulk=lambda r: (r.id != 88, ''))
        history = []
        db['pb.audit.console'] = Row(get_stream=lambda f: {'rows': history})
        lan = people['lan']
        lan.with_env = lambda env: lan
        def write(values):
            history.append(dict(key=len(history), employee={'name': lan.name}, actor={'name': 'Hoa Pham'},
                                old=lan.job_title, new=values['job_title']))
            lan.job_title = values['job_title']
        lan.write = Mock(side_effect=write)
        store = {}
        def record(i):
            request = Row(id=i, ensure_one=lambda: None)
            request.with_env = lambda env: Row(sudo=lambda: request)
            rec = Row(id=i, state='draft', approval_request_id=request, invalidate_recordset=lambda: None)
            rec.action_submit = Mock(side_effect=lambda: setattr(rec, 'state', 'submitted'))
            return rec
        def find(model, **key):
            if model is db['res.lang']:
                return language
            if model is db['hr.employee']:
                return next(p for p in people.values() if p.name == key['name'])
            if model is db['hr.payslip.run']:
                return Row(id=7)
            return store.get((model, tuple(sorted(key.items()))))
        def ensure(model, key, **values):
            for k in key:
                self.assertNotIn('date', k)
            return store.setdefault((model, tuple(sorted(key.items()))), record(len(store) + 1))
        for name in ('pb.ask.hr.ticket', 'pb.business.trip', 'pb.expense.claim', 'product.product'):
            db[name] = Mock()
            db[name].sudo.return_value = db[name]
        def new_claim(emp, file, amount, *args):
            self.assertEqual((emp.id, file[2], amount), (lan.id, 'application/pdf', 150000))
            store[(db['pb.expense.claim'], (('company_id', 1), ('employee_id', lan.id)))] = claim = record(88)
            return claim
        def send(claim):
            claim.action_submit()
            return claim
        db['pb.me.expense'] = Row(new_claim=Mock(side_effect=new_claim), send=Mock(side_effect=send))
        s.update(portal_session=lambda *a: db, find=find, ensure=ensure)
        with patch.dict(sys.modules, {'reportlab.pdfgen': Row(canvas=Mock())}):
            first = s['seed_b7'](db, date(2026, 12, 5), 'main')
            # Simulate the ORM converting the assigned user id back to a record.
            lan.expense_manager_id = hoa
            again = s['seed_b7'](db, date(2027, 1, 1), 'main')
        for key in ('requests', 'event', 'ticket'):
            self.assertEqual(first[key], again[key])
        self.assertEqual(len(set(first['requests'])), 3)
        self.assertEqual(lan.write.call_count, 1)
        self.assertEqual(language.date_format, '%Y-%m-%d')
        self.assertEqual(co.logo, base64.b64encode(b'practice'))
        self.assertNotEqual(lan.department_id, people['mai'].department_id)
        self.assertGreater(db['pb.me.expense'].new_claim.call_args.args[4].day, 12)
        hoa.write.assert_called_once()
        db['pb.me.expense'].send.assert_called_once()
        db['pb.me.expense'].new_claim.assert_called_once()
        config.search.return_value.write.assert_called_with({'is_active': False})
        planner._provider.return_value = object()
        with self.assertRaisesRegex(ValueError, 'no report provider'):
            s['seed_b7'](db, date.today(), 'main')
        config.get_active_config.return_value = object()
        with self.assertRaisesRegex(ValueError, 'no chat connection'):
            s['seed_b7'](db, date.today(), 'main')
        lan.work_email = 'outside@example.invalid'
        with self.assertRaisesRegex(ValueError, 'practice recipient'):
            s['seed_b7'](db, date.today(), 'main')


if __name__ == '__main__':
    unittest.main()
