"""Run the actual Leave seed twice on small invented records without a server."""
import ast
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace as Row
import unittest
from unittest.mock import Mock


def helpers(lang='en'):
    path = Path(__file__).resolve().parents[1] / 'seed/seed.py'
    tree = ast.parse(path.read_text())
    tree.body = [node for node in tree.body if (
        isinstance(node, ast.FunctionDef) and node.name in {'seed', 'seed_b5', 'b5_dates', 'b5_booking', 'monday', 'expect', 'ensure'}
        or isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in {'PEOPLE', 'COMPANY', 'WEEK', 'DAY'})]
    scope = dict(timedelta=timedelta, OFFICE=True, SCREEN=lang, LANGUAGE='en_US' if lang == 'en' else 'vi_VN',
                 os=Row(environ={'HV_B5': 'main', 'HV_PASSWORD': 'fake'}), Command=Row(set=list))
    exec(compile(tree, str(path), 'exec'), scope)
    return scope


class Table(list):
    def search(self, domain):
        return self

    def mapped(self, field):
        return [getattr(row, field) for row in self if getattr(row, field)]

    def browse(self, key):
        return next(r for r in self if r.id == key)

    def with_context(self, **kwargs):
        return self

    def create(self, values):
        span = (values.get('request_date_to', values['request_date_from']) - values['request_date_from']).days
        row = Row(id=len(self) + 1, number_of_days=span + 1, state='confirm', **values)
        row.with_user = lambda user: row
        row.sudo = lambda: row
        row.action_approve = lambda: setattr(row, 'state', 'validate')
        self.append(row)
        return row


class DB(dict):
    flush_all = invalidate_all = lambda self: None


class LeaveSeed(unittest.TestCase):
    def test_stop_before_writes(self):
        for name, local, port, error in [('live', True, 5544, 'practice database'),
                                         ('hv_demo', False, 5544, 'local database'),
                                         ('hv_demo', True, 5432, 'private practice port')]:
            db = DB.fromkeys(['pb.ask.hr.ticket', 'pb.policy.document'])
            db.cr = Mock(dbname=name)
            db.cr.fetchone.side_effect = [[local], [port]]
            with self.assertRaisesRegex(ValueError, error):
                helpers()['seed'](db)
        with self.assertRaisesRegex(ValueError, 'Leave database'):
            helpers()['seed_b5'](Row(cr=Row(dbname='other')), None, 'main')
        with self.assertRaisesRegex(ValueError, 'Leave copy'):
            helpers('id')['seed_b5'](Row(cr=Row(dbname='hv_demo')), None, 'main')

    def test_month_boundaries_and_weekdays(self):
        days = helpers()['b5_dates']
        for year in (2026, 2027, 2028):
            for month in range(1, 13):
                first = date(year, month, 1)
                approved, pending = days(first)
                self.assertEqual(days(first.replace(day=28)), (approved, pending))
                self.assertEqual([d.weekday() for d in approved + pending], [1, 1, 4, 4])
                self.assertEqual({d.month for d in approved + pending}, {month})
        self.assertEqual([d.day for group in days(date(2027, 1, 1)) for d in group], [5, 19, 8, 22])

    def test_booking_avoids_the_holiday_and_locked_weeks(self):
        s = helpers()
        for year in (2026, 2027, 2028):
            for month in range(1, 13):
                today = date(year, month, 1)
                locked = set(s['b5_booking'](today, set()))
                days = s['b5_booking'](today, locked)
                self.assertTrue(locked.isdisjoint(days))
                self.assertEqual([d.weekday() for d in days], [0, 1, 2])
                self.assertEqual({d.month for d in days}, {month})
                self.assertNotIn(s['monday'](today) + timedelta(days=23), days)
        with self.assertRaisesRegex(ValueError, 'No open'):
            s['b5_booking'](today, {today + timedelta(days=n) for n in range(31)})

    def test_same_result_and_ids_across_two_passes(self):
        for today in (date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 31), date(2028, 2, 29)):
            for lang in ('en', 'vi'):
                with self.subTest(today=today, lang=lang):
                    self.exercise(today, lang)

    def exercise(self, today, lang):
        s = helpers(lang)
        db = DB()
        db.cr = Row(dbname='hv_demo')
        db.company = Row(id=1, ids=[1], name=s['COMPANY'], pbme_alerts_on=True)
        locked = today.replace(day=25)
        db['pb.wf.lock'] = Row(_locked_dates=lambda company, days: {locked})
        freeze = db['pb.timesheet.freeze'] = Mock()
        freeze.sudo.return_value.frozen_map.return_value = {(1, today.replace(day=12)): True}
        db.ref = lambda name: Row(id=name)
        mail = db['ir.mail_server'] = Mock()
        mail.search_count.return_value = 0
        team = db['hr.employee'] = Table()
        for i, (key, (name, _)) in enumerate(s['PEOPLE'].items(), 1):
            user = Row(id=i, login=key + '@sunrise.example', company_ids=db.company, group_ids=Row(ids=[]),
                       lang=s['LANGUAGE'], has_group=lambda group: False, _fields={})
            user.write = lambda vals, u=user: setattr(u.group_ids, 'ids', vals['group_ids'][0])
            team.append(Row(id=i, company_id=1, name=name, user_id=user if key != 'mai' else False))
        db.user = team[-1].user_id
        db['hr.leave.type'] = [Row(id=i, company_id=1, pb_policy_code='HV-' + k)
                               for i, k in enumerate(('annual', 'sick'), 1)]
        jan = today.replace(month=1, day=1)
        grants = db['hr.leave.allocation'] = [Row(id=i, employee_id=emp, holiday_status_id=kind, state='validate',
            number_of_days=30 if kind == 2 else 12, date_from=jan - timedelta(days=56) if emp == 2 else jan,
            date_to=False) for i, (emp, kind) in enumerate([(1, 1), (2, 1), (3, 1), (2, 2)], 1)]
        leaves = db['hr.leave'] = Table()
        refusal = leaves.create(dict(employee_id=2, holiday_status_id=2, request_date_from=today.replace(day=28) + timedelta(days=4)))
        refusal._leave_open_request = lambda: Row(id=9, seat_ids=Row(filtered=lambda fn: Row(acting_user_id=Row(ids=[4]))))
        db['pb.approval.inbox'] = Row(get_request=lambda rid: dict(state='pending', mine=rid == 9))
        db['pb.leave.setup'] = Row(_can_write=lambda: True, get_kind=lambda k: dict(path_id=1),
            get_board=lambda: dict(paths=[dict(id=1, ready_key='manager'), dict(id=2, ready_key='both')]))
        db['pb.leave.policy.studio'] = Row(_can_manage=lambda: True)
        db['pb.holidays'] = Row(_can_edit=lambda: True)
        def apply(emp, kind, start, end, note):
            return vars(leaves.create(dict(employee_id=emp, holiday_status_id=kind,
                request_date_from=date.fromisoformat(start), request_date_to=date.fromisoformat(end), name=note)))

        def calendar(scope, month, only_off):
            self.assertEqual((scope, month, only_off), ({'country': 'VN'}, today.strftime('%Y-%m'), True))
            return dict(rows=[dict(employee=dict(id=e.id), cells={str(r.request_date_from): dict(
                leave=dict(state='approved' if r.state == 'validate' else 'waiting'))
                for r in leaves if r.employee_id == e.id}) for e in team])

        def panel(emp, kind):
            self.assertEqual((emp, kind), (1, 1))
            return dict(requests=[dict(id=r.id, change=dict(id=r.id, can_shorten=r.state == 'validate'))
                                  for r in leaves if r.employee_id == emp])

        def preview(facts, change):
            booking = leaves.browse(facts['id'])
            self.assertEqual(change, dict(action='shorten', date_from=str(booking.request_date_from),
                                          date_to=str(booking.request_date_to - timedelta(days=1))))
            return dict(after=dict(amount=2), old=9, new=10)

        db['pb.timeoff'] = Row(get_person_panel=panel, preview_approved_change=preview,
            _check_removed_days=lambda booking, days: self.assertTrue(days.isdisjoint({locked, today.replace(day=12)})),
            get_scope=lambda: dict(default_country='VN'), apply_on_behalf=apply,
            get_calendar_people=calendar, get_change_form=lambda *a: dict(left=7, refusals={'add': ''}),
            get_holiday_calendar=lambda **k: dict(targets=[1]), get_queue_page=lambda **k: dict(cards=[dict(id=1)]))
        s['find'] = lambda rows, **kw: next((r for r in rows if all(getattr(r, k) == v for k, v in kw.items())), None)
        s['portal_session'] = lambda env, emp: env
        first = s['seed_b5'](db, today, 'main')
        self.assertEqual(first, s['seed_b5'](db, today, 'main'))
        self.assertEqual((len(grants), len(leaves), first['requests']), (4, 6, [2, 3, 4, 5]))
        self.assertEqual((first['booking'], first['booking_left'], leaves[-1].number_of_days), (6, 9, 3))
        self.assertEqual(len(first['booking_dates']), 3)
        mail.search.return_value.write.assert_called_with({'active': False})
        grants[0].date_to = jan - timedelta(days=1)
        with self.assertRaisesRegex(ValueError, 'valid practice allowance'):
            s['seed_b5'](db, today, 'main')


if __name__ == '__main__':
    unittest.main()
