"""Test practice data and the two mail-off replies entirely in memory."""
import ast
import base64
import io
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from types import SimpleNamespace as Row
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[3]


def helpers(lang='en'):
    path = ROOT / 'tools/help-video/seed/seed.py'
    tree = ast.parse(path.read_text())
    tree.body = [n for n in tree.body if (
        isinstance(n, ast.FunctionDef) and (n.name.startswith('b4_') or n.name in {'seed', 'seed_b4', 'expect', 'monday'})
        or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in {'COMPANY', 'PEOPLE', 'DAY', 'WEEK'})]
    scope = dict(timedelta=timedelta, OFFICE=True, SCREEN=lang, LANGUAGE={'en': 'en_US', 'vi': 'vi_VN', 'id': 'id_ID'}[lang],
                 os=Row(environ={'HV_B4': 'main', 'HV_PASSWORD': 'fake'}), io=io, base64=base64,
                 utc=lambda d, hour: datetime.combine(d, time(hour)) - timedelta(hours=7),
                 Command=Row(set=lambda ids: ids), Image=Mock(), ImageDraw=Mock())
    exec(compile(tree, str(path), 'exec'), scope)
    return scope


class DB(dict):
    def flush_all(self):
        pass

    def invalidate_all(self):
        pass


class Records(list):
    def mapped(self, name):
        return [getattr(r, name) for r in self]

    @property
    def ids(self):
        return self.mapped('id')

    def search(self, domain):
        return self

    def with_context(self, **kw):
        return self


class Hiring(unittest.TestCase):
    def test_refuse_wrong_target(self):
        for name, local, port, error in [('live', True, 5544, 'practice database'),
                                         ('hv_demo', False, 5544, 'local database'),
                                         ('hv_demo', True, 5432, 'private practice port')]:
            db = DB.fromkeys(['pb.ask.hr.ticket', 'pb.policy.document'])
            db.cr = Mock(dbname=name)
            db.cr.fetchone.side_effect = [[local], [port]]
            with self.assertRaisesRegex(ValueError, error):
                helpers()['seed'](db)
        s = helpers()
        with self.assertRaisesRegex(ValueError, 'Hiring copy'):
            s['seed_b4'](None, None, 'other')
        s['os'].environ['HV_B3'] = 'main'
        db.cr.fetchone.side_effect = [[True]]
        with self.assertRaisesRegex(ValueError, 'one practice batch'):
            s['seed'](db)

    def test_repeated_setup(self):
        for day in (date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 4)):
            for lang in ('en', 'vi', 'id'):
                with self.subTest(day=day, lang=lang):
                    self.exercise(day, lang)

    def exercise(self, today, lang):
        s = helpers(lang)
        db = DB()
        db.cr = Row(dbname='hv_demo')
        co = db.company = Row(name=s['COMPANY'], id=1, ids=[1], country_id=Row(code='VN', id=2))
        team = Row(id=15, manager_id=None)
        db.ref = lambda xmlid: Row(id=xmlid)
        staff = db['hr.employee'] = Records()
        for i, (key, (name, _)) in enumerate(s['PEOPLE'].items(), 1):
            groups = ['base.group_user', 'hr.group_hr_user'] if key == 'hoa' else ['base.group_portal']
            user = Row(id=i, login=key + '@sunrise.example', company_ids=co, lang=s['LANGUAGE'], _fields={},
                       group_ids=Row(ids=groups))
            user.write = lambda values, u=user: setattr(u.group_ids, 'ids', values['group_ids'][0])
            user.has_group = lambda name, u=user: name in u.group_ids.ids or (
                name == 'hr_recruitment.group_hr_recruitment_user' and 'pb_hiring.group_hiring_user' in u.group_ids.ids)
            staff.append(Row(company_id=co.id, id=i, ids=[i], name=name, user_id=user, department_id=team))
        params = {}
        db['ir.config_parameter'] = Row(set_param=params.__setitem__, get_param=params.get)
        for model in ('ir.mail_server', 'pb.hiring.connection', 'pb.hiring.automation.rule', 'pb.hiring.channel'):
            db[model] = Mock()
            db[model].search_count.return_value = 0
        for model in ('pb.hiring.country.rule', 'hr.job', 'pb.hiring.requisition', 'hr.applicant'):
            db[model] = Records()
        db['hr.recruitment.stage'] = Row(_pb_stage=lambda name: Row(id=name))
        db['ir.attachment'] = Mock()
        db['ir.attachment'].create.return_value = Row(id=80)
        meetings = db['pb.hiring.interview'] = Records()
        feedback = Row(id=66, panel_employee_id=staff[0], state='pending', reminder_count=0,
                       _address=lambda: staff[0].user_id.login, ensure_one=lambda: None)

        def meeting(vals):
            self.assertGreater(vals['start'].date(), today)
            record = Row(**vals)
            record.write = lambda fields: vars(record).update(fields)
            record._mint_feedback = lambda: setattr(feedback, 'due_at', record.feedback_due_at)
            record.feedback_ids = feedback
            meetings.append(record)
            return record

        meetings.create = meeting
        offers = {}
        roles = db['pb.hiring.requisition']

        def draft(rid, values):
            if rid not in offers:
                req = next(r for r in roles if r.id == rid)
                r = offers[rid] = Row(id=rid + 100, state='draft', _name='pb.hiring.offer',
                                     currency_id=Row(name='VND'), applicant_id=req.selected_applicant_id,
                                     start_date=values['start_date'])
                r.action_add_line = lambda line: setattr(r, 'monthly_total', line['amount'])
                r.write = lambda fields: vars(r).update(fields)
                r.action_record_signed = lambda **kw: setattr(r, 'state', 'signed')
            return offers[rid]

        db['pb.hiring.offer'] = Row(draft_for=draft)

        def find(model, **key):
            return next((r for r in model if all(getattr(r, k) == v for k, v in key.items())), None)

        def ensure(model, keys, **vals):
            if found := find(model, **keys):
                return found
            r = Row(id=len(model) + 10, **keys, **vals)
            model.append(r)
            if model is db["hr.job"]:
                r.website_published = False
            if model is db['hr.applicant']:
                r._pb_next_stage = lambda: Row(pb_key='shortlist')
            if model is roles:
                r.selected_applicant_id = r.jd_current_id = False
                r._ensure_advert = lambda: setattr(r, 'jd_current_id', 65)
                r.job_id = Row(id=r.job_id, website_published=False)
            for key in ('recruiter_id', 'pb_requisition_id'):
                if hasattr(r, key):
                    setattr(r, key, Row(id=getattr(r, key)))
            return r

        def session(env, emp):
            result = DB()
            result.user = emp.user_id
            can_recruit = lambda: emp.user_id.has_group('pb_hiring.group_hiring_user')
            result['pb.hiring'] = Row(can_open=lambda: can_recruit() or team.manager_id == emp, _can_recruit=can_recruit,
                                      get_publish_panel=lambda rid: {'on_page': False},
                                      get_requisition=lambda rid: {'journey': {'offer': vars(offers[rid])}},
                                      get_candidate=lambda app: {'stage_key': 'screening',
                                                                 'scorecards': [{'rows': [vars(feedback)]}],
                                                                 'joining': {'expected': str(today)}})
            def localized(lang):
                self.assertEqual(lang, s['LANGUAGE'])
                return Row(get_board=lambda: dict(allowed=True, can_recruit=can_recruit(), can_raise=True,
                           interviews=[{'applicant_id': meetings[0].applicant_id}] if can_recruit() else []))
            result['pb.hiring'].with_context = localized
            result['hr.applicant'] = Row(has_access=lambda mode: can_recruit() and mode in ('read', 'create'))
            result['pb.hiring.role.studio'] = Row(blank=lambda: {'mode': 'request'})
            return result

        s.update(find=find, ensure=ensure, portal_session=session)
        first = s['seed_b4'](db, today, 'main')
        self.assertEqual(first, s['seed_b4'](db, today, 'main'))
        self.assertEqual(find(staff, name='Hoa Pham').user_id.group_ids.ids,
                         ['base.group_user', 'pb_hiring.group_hiring_user'])
        self.assertEqual(team.manager_id.user_id.group_ids.ids, ['base.group_user'])
        self.assertEqual((len(roles), len(meetings), len(offers), db['ir.attachment'].create.call_count), (3, 1, 2, 2))
        self.assertEqual({o.state for o in offers.values()}, {'signed', 'hr_ok'})
        self.assertTrue(all(a.email_from.endswith('@sunrise.example') for a in db['hr.applicant']))
        for key in ('candidate_mail', 'offer_mail', 'platform_mail', 'notify_mail'):
            self.assertEqual(params['pb_hiring.' + key], '0')
        db['ir.mail_server'].search.return_value.write.assert_called_with({'active': False})
        db['pb.hiring.connection'].search.return_value.write.assert_called_with({'enabled': False})
        db['pb.hiring.automation.rule'].search.return_value.write.assert_called_with({'active': False})

    def test_interview_list_and_panel_share_the_candidate_read_boundary(self):
        path = ROOT / 'pb_hiring/models/filters_w3.py'
        names = {'_pbf_base_domain', '_pbf_can_list_interviews', '_pbf_spec_interviews',
                 'get_interviews_page', '_pbf_page_args'}
        methods = [fn for fn in ast.walk(ast.parse(path.read_text()))
                   if isinstance(fn, ast.FunctionDef) and fn.name in names]
        for fn in methods:
            fn.decorator_list = []
        scope = dict(fields=Row(Datetime=datetime), timedelta=timedelta, IV_WINDOW_DAYS=42,
                     PAGE={'interviews': 60}, PAGE_MAX=240)
        exec(compile(ast.Module(body=methods, type_ignores=[]), str(path), 'exec'), scope)
        board = type('Board', (), {name: scope[name] for name in names})()
        apps = Mock()
        board.env = {'hr.applicant': apps}
        apps.has_access.return_value = False
        board._can_read = lambda: True
        board._pbf_kind = lambda: 'interviews'
        board._pbf_co_ids = lambda: [1]
        board._pbf_for = lambda kind: board
        board._pbf_covered = lambda: []
        board._pbf_records = Mock(side_effect=AssertionError('Unexpected interview lookup'))
        page = board.get_interviews_page({'when': ['week']}, 'Sales')
        self.assertEqual(page, {'allowed': True, 'restricted': True, 'rows': [], 'total': 0, 'offset': 0})
        self.assertEqual(board._pbf_base_domain(), [('id', '=', 0)])
        self.assertEqual(board._pbf_spec_interviews(), [])
        apps.sudo.assert_not_called()
        board._pbf_covered = lambda: [13]
        domain = board._pbf_base_domain()
        self.assertIn(('requisition_id.recruiter_id', 'in', [13]), domain)
        self.assertIn(('company_id', 'in', [1]), domain)
        self.assertIn(('applicant_id.pb_merged_into_id', '=', False), domain)
        board._pbf_covered = lambda: []
        apps.has_access.return_value = True
        self.assertEqual(board._pbf_base_domain()[0:2], [
            ('company_id', 'in', [1]), ('applicant_id.pb_merged_into_id', '=', False)])
        board._can_read = lambda: False
        self.assertFalse(board.get_interviews_page()['allowed'])

    def test_board_preview_respects_applicant_access(self):
        path = ROOT / 'pb_hiring/models/pb_hiring.py'
        tree = ast.parse(path.read_text())
        fn, = [f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == '_interview_rows']
        fn.decorator_list = []
        scope = dict(fields=Row(Datetime=datetime), timedelta=timedelta)
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(path), 'exec'), scope)
        apps, interviews = Mock(), Mock()
        board = Row(env={'hr.applicant': apps, 'pb.hiring.interview': interviews}, _interview_row=lambda iv: iv.id)
        apps.has_access.return_value = False
        self.assertEqual(scope['_interview_rows'](board, [1], 5), [])
        apps.has_access.assert_called_once_with('read')
        interviews.search.assert_not_called()
        apps.has_access.return_value = True
        interviews.search.return_value = [Row(id=4)]
        self.assertEqual(scope['_interview_rows'](board, [1], 5), [4])
        domain, = interviews.search.call_args.args
        self.assertIn(('applicant_id.pb_merged_into_id', '=', False), domain)
        self.assertIn(('company_id', 'in', [1]), domain)
        interviews.sudo.assert_not_called()

    def test_mail_off_receipts_and_labels(self):
        for file, method, key, off, on in [
            ('pb_hiring', '_act_schedule', 'P_CANDIDATE_MAIL', 'Candidate email is off.', 'has the invitation'),
            ('pb_hiring_a3', '_act_send_offer', 'P_OFFER_MAIL', 'Offer email is off.', 'Sent to Nam'),
        ]:
            path = ROOT / ('pb_hiring/models/' + file + '.py')
            tree = ast.parse(path.read_text())
            fn, = [f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == method]
            fn.decorator_list = []
            for enabled in (True, False):
                switch = Mock(return_value=enabled)
                scope = {key: key, 'flag': switch, 'as_id': int,
                         '_': lambda msg, *args, **kw: msg % (args or kw) if args or kw else msg}
                exec(compile(ast.Module(body=[fn], type_ignores=[]), str(path), 'exec'), scope)
                env = {'pb.hiring.interview': Mock(), 'pb.hiring.requisition': Mock()}
                env['pb.hiring.interview'].schedule.return_value = Row(id=8, candidate_name='Nam', round_no=1)
                api = Mock(env=env)
                api._offer.return_value = Mock(id=8, state='sent', candidate_name='Nam')
                reply = scope[method](api, {'requisition_id': 1})
                api._require_recruit.assert_called_once()
                switch.assert_called_once_with(env, key)
                self.assertEqual(reply['id'], 8)
                self.assertIn(on if enabled else off, reply['note'])
                if not enabled:
                    for lang in ('vi_VN', 'id_ID'):
                        self.assertIn('msgid "' + reply['note'] + '"', (ROOT / f'pb_hiring/i18n/{lang}.po').read_text())
        po = (ROOT / 'pb_hiring/i18n/id_ID.po').read_text()
        for source, label in [('Send it to them', 'Kirim ke kandidat'), ('How it happens', 'Format wawancara')]:
            self.assertIn(f'msgid "{source}"\nmsgstr "{label}"', po)


if __name__ == '__main__':
    unittest.main()
