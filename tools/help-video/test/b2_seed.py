"""Run Time seed helpers on in-memory records. No app or SQL connection."""
import ast
import base64
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from types import SimpleNamespace as Row
from unittest.mock import Mock


class Models(dict):
    pass


def helpers():
    path = Path(__file__).resolve().parents[1] / 'seed/seed.py'
    source = ast.parse(path.read_text())
    source.body = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in {
        'monday', 'expect', 'seed', 'b2_clocks', 'seed_b2', 'b2_requests'}]
    scope = dict(base64=base64, datetime=datetime, time=time, timedelta=timedelta,
                 DAY=timedelta(days=1), WEEK=timedelta(days=7), OFFICE=True, SCREEN='en', COMPANY='Sunrise',
                 TZ='Asia/Ho_Chi_Minh', os=Row(environ={'HV_B2': 'main', 'HV_PASSWORD': 'fake'}),
                 utc=lambda d, h: datetime.combine(d, time(h)) - timedelta(hours=7))
    exec(compile(source, str(path), 'exec'), scope)
    return scope


class TimeSeed(unittest.TestCase):
    def test_guards_before_writes(self):
        for db, local, port, message in [('other', True, 5544, 'practice database'),
                                         ('hv_demo', False, 5544, 'local database'),
                                         ('hv_demo', True, 5432, 'private practice port')]:
            shell = Models.fromkeys(['pb.ask.hr.ticket', 'pb.policy.document'])
            shell.cr = Mock(dbname=db)
            shell.cr.fetchone.side_effect = [[local], [port]]
            with self.assertRaisesRegex(ValueError, message):
                helpers()['seed'](shell)
        for variant in ('not-main', ''):
            with self.assertRaisesRegex(ValueError, 'Time copy'):
                helpers()['seed_b2'](None, None, variant)

    def test_second_request_is_created_once_and_both_are_eligible(self):
        for language in ['en', 'vi']:
            scope = helpers()
            manager = Row(id=5, share=True, _can_hold_approval_seat=lambda company: True)
            people = dict(lan=Row(id=1, parent_id=Row(user_id=manager)), minh=Row(user_id=manager))
            db = Models({'hr.leave.type': Row(id=11)})
            db.company = Row(id=7)
            office = Models()
            inbox = office['pb.approval.inbox'] = Mock()
            inbox._can_bulk.return_value = (True, '')
            records = {}

            def add(day, note):
                index = len(records) + 1
                approval = Mock(id=index + 10)
                approval.with_env.return_value.sudo.return_value = approval
                row = Mock(id=index, request_date_from=day, state='confirm', number_of_days=1)
                row._leave_open_request.return_value = Requests([approval])
                records[note] = row
                return {'id': index}

            class Requests(list):
                @property
                def id(self):
                    return self[0].id

                def with_env(self, user):
                    return self[0].with_env(user)

            def apply(sick, first, last, note, period_from):
                self.assertEqual((sick, first, last, period_from), (11, '2027-01-28', '2027-01-28', 'full'))
                return add(date.fromisoformat(first), note)

            add(date(2027, 1, 21), 'First visit')
            leaves = Mock()
            leaves.sudo.return_value = leaves
            leaves.browse.side_effect = lambda n: list(records.values())[n - 1]
            session = {'hr.leave': leaves, 'pb.ess.workforce': Row(apply_leave=apply)}
            scope.update(SCREEN=language, SAMPLE={'medical': 'First visit'},
                         find=lambda model, **kw: records.get(kw['name']) if model is leaves else model,
                         portal_session=lambda db, employee: session)
            for _ in range(2):
                result = scope['b2_requests'](db, office, people)
                self.assertEqual(result, dict(leave=[1, 2], approvals=[11, 12], manager=5))
            self.assertEqual(inbox._can_bulk.call_count, 4)
            leaves.browse.assert_called_once_with(2)
            inbox._can_bulk.return_value = (False, 'individual approval')
            with self.assertRaisesRegex(ValueError, 'can approve together'):
                scope['b2_requests'](db, office, people)

    def test_repeat_after_month_and_year_changes(self):
        for language in ['en', 'vi']:
            for i in range(14):
                today = date(2026, 12, 28) + timedelta(days=i)
                with self.subTest(today=today, language=language):
                    self.exercise(today, language)

    def exercise(self, today, language):
        scope = helpers()
        scope.update(SCREEN=language, LANGUAGE=language)
        monday = scope['monday'](today)
        week = [(monday + timedelta(days=i)).isoformat() for i in range(-7, 0)]
        locked, saved = [], {}
        people = {key: Row(id=i, pb_clock_code=False) for i, key in enumerate(['hoa', 'lan', 'minh', 'mai'], 1)}
        company = Row(id=1, ids=[1], name='Sunrise', _fields=['pb_workforce_workspace_enabled'],
                      pb_workforce_workspace_enabled=True)
        office = Models()
        office.user = Row(login='hoa@sunrise.example', id=1, company_ids=company, lang=language, has_group=lambda g: False)
        db = Models.fromkeys(['hr.employee', 'hr.shift.planning', 'hr.attendance', 'pb.clock.device', 'pb.clock.punch'])
        for model in db:
            db[model] = model
        db.company = company
        servers = db['ir.mail_server'] = Mock()
        servers.search_count.return_value = 0
        db['biz.approval.seed'] = Row(set_no_approval_needed=lambda co, key: Row(id=77))

        def ensure(model, key, **more):
            index = model, tuple(sorted(key.items()))
            if index not in saved:
                row = saved[index] = Row(id=len(saved) + 1, **key, **more)
                if model == 'hr.shift.planning':
                    row.state = 'draft'
                    row.action_publish = lambda: setattr(row, 'state', 'published')
                elif model == 'pb.clock.device':
                    row._listening = lambda: row.state == 'allowed'
                    office['pb.clock.lens'] = Row(get_lens=lambda: dict(
                        can_manage=True, devices=[dict(id=row.id, listening=True)],
                        unknown=dict(rows=[dict(code='7316', punches=2, suggestion=False)])))
                elif model == 'pb.clock.punch':
                    row.employee_id = False
            return saved[index]

        def period(week_start):
            self.assertEqual(week_start, week[0])
            return dict(stats=dict(clean=15, days_locked=len(locked)), handoff=dict(regular=120),
                        all_locked=locked == week, can_lock=True)

        def lock(days):
            self.assertEqual(locked, [])
            locked.extend(days)
            return dict(locked=locked)

        def parse(content, name, mode):
            self.assertEqual((name, mode), ('attlog.dat', 'punches'))
            day = monday - timedelta(days=13)
            self.assertEqual(base64.b64decode(content).decode().splitlines(),
                             [f'     8042\t{day} {h}:00:00\t{i}\t1\t0\t0' for i, h in enumerate(['08', '17'])])
            return dict(preview=dict(new=2, people=1, unknown_count=0, bad=0))

        office['pb.attendance.flow'] = Row(import_parse=parse, import_modes=lambda: [dict(key='days'), dict(key='punches')])
        office['pb.close'] = Row(get_close_data=period, lock_days=lock)
        office['pb.today'] = Row(get_today_data=lambda: dict(day=str(today), rows=[
            dict(id=2, is_late=True), dict(id=3, state='not_started')]))
        office['pb.shift.patterns'] = Mock()
        scope.update(PEOPLE={k: (k, '') for k in people}, find=lambda model, **key: people[key['name']],
                     ensure=ensure, practice_shift=lambda db: Row(id=7), portal_session=lambda db, who: office,
                     b2_requests=lambda db, office, people: {})
        first = scope['seed_b2'](db, today, 'main')
        self.assertEqual(first, scope['seed_b2'](db, today, 'main'))
        self.assertEqual(len(saved), 6)
        self.assertEqual(locked, week)
        self.assertFalse(company.pb_workforce_workspace_enabled)
        servers.search.return_value.write.assert_called_with({'active': False})
        self.assertEqual([r.date for (m, _), r in saved.items() if m == 'hr.shift.planning'], [today, today])
        self.assertEqual(first['last_contact'], str(monday - timedelta(days=14)))
        self.assertEqual(people['minh'].pb_clock_code, '8042')
        self.assertFalse(people['mai'].pb_clock_code)


if __name__ == '__main__':
    unittest.main()
