"""Offline checks for the back-office review. No application or database needed."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace as Row
from unittest import TestCase, main
from unittest.mock import MagicMock

import polib
from lxml import etree

helpers = run_path(str(Path(__file__).with_name('test_employee_screen_review.py')))
isolated, catalog, ROOT = (helpers[key] for key in ('isolated', 'catalog', 'ROOT'))
INBOX = 'pb_approval_config/models/inbox_facade.py'
LEAVE = 'pb_timeoff/models/hr_leave_approval.py'
ENGINE = 'pb_attendance_flow/models/attendance_exception.py'


def translated(module, lang):
    po = catalog(module, lang)

    def translate(message, *args, **kw):
        entry = po.find(message)
        text = entry.msgstr if entry else message
        return text % (kw or args) if args or kw else text

    return translate


class ApprovalCards(TestCase):
    def test_dock_skips_the_employee_name_returned_as_a_count(self):
        dock = isolated(INBOX, '_dock_item', fields=Row(Datetime=Row(to_string=lambda value: value)))
        display = isolated(INBOX, '_display_title')
        chain_count = isolated('biz_approval_workflow/models/chain_shim.py', '_approval_card_count')
        inbox, record, request = MagicMock(), MagicMock(), MagicMock(submitted_at=False, subject_uids=[7])
        employee = inbox.env['hr.employee'].sudo.return_value.search.return_value
        employee.name = 'Example'
        record._chain_employee.return_value = employee
        inbox._display_title.side_effect = lambda req, person: display(inbox, req, person)
        for title in ('Trip · Example · Da Nang · 8 Feb 2027 – 10 Feb 2027',
                      'Sửa chấm công · Example · Th 3 29 thg 12',
                      'Koreksi absensi · Example · Sel 29 Des'):
            words = {'_approval_title': title, '_approval_card_count': chain_count(record, request)}
            inbox._own_words.side_effect = lambda req, hook: words[hook]
            item = dock(inbox, request, 'time')
            self.assertEqual(item['employee']['name'], 'Example')
            self.assertEqual(item['title'], title.replace(' · Example', ''))
            self.assertEqual(item['count'], '')
        words['_approval_card_count'] = '2 hours'
        self.assertEqual(dock(inbox, request, 'time')['count'], '2 hours')

    def test_half_day_is_in_the_title_only_on_the_dock_and_inbox(self):
        day = date(2027, 3, 24)
        leave = MagicMock(request_unit_hours=False, request_unit_half=True,
                          request_date_from=day, request_date_to=day)
        leave._leave_days.return_value = 0.5
        leave.holiday_status_id.name = 'Sick leave'
        leave.employee_id.name = 'Example'
        part = isolated(LEAVE, '_pb_day_part')
        leave._pb_day_part.side_effect = lambda: part(leave)
        inbox = Row(_record_of=lambda req: leave, _safe=lambda fn, default: fn())
        request = Row(res_model='hr.leave', facts={}, scope_label='Team', submitter_uid=Row(name='Example'))
        queue_count = isolated(INBOX, '_card_count')
        for tr in (lambda msg, **kw: msg % kw, translated('pb_timeoff', 'vi_VN'), translated('pb_timeoff', 'id_ID')):
            title = isolated(LEAVE, '_approval_title', _=tr, format_date=lambda *args, **kw: '24 Mar 2027')
            label = isolated(LEAVE, '_pb_day_part_label', _=tr)
            leave._pb_day_part_label.side_effect = lambda: label(leave)
            count = isolated(LEAVE, '_approval_card_count', _=tr)
            leave._approval_card_count.side_effect = lambda req: count(leave, req)
            for period, wording in [('am', 'Half day, morning'), ('pm', 'Half day, afternoon')]:
                leave.request_date_from_period = leave.request_date_to_period = period
                self.assertTrue(title(leave, request).endswith(' · ' + tr(wording)))
                self.assertEqual(count(leave, request), '')
                self.assertEqual(queue_count(inbox, request), '')
            leave.request_date_from_period, leave.request_date_to_period = 'am', 'pm'
            self.assertEqual(count(leave, request), tr('Half a day'))

    def test_dates_and_names_on_leave_cards(self):
        day = date(2027, 3, 17)
        record = MagicMock(request_date_from=day, request_date_to=day)
        record.employee_id.name = 'Example'
        record.holiday_status_id.name = 'Annual leave'
        record.holiday_status_id.with_context.return_value.name = 'Annual leave'
        record._pb_day_part_label.return_value = ''
        date_word = MagicMock(side_effect=lambda env, d, date_format: f'{d.day} thg {d.month} {d.year}')
        title = isolated(LEAVE, '_approval_title', _=translated('pb_timeoff', 'vi_VN'), format_date=date_word)
        display = isolated(INBOX, '_display_title')
        inbox = Row(_own_words=lambda req, hook: title(record, req))
        req = Row(title='Annual leave · Example')
        self.assertEqual(display(inbox, req, 'Example'), 'Nghỉ phép năm · 17 thg 3 2027')
        self.assertEqual(display(inbox, req, 'Officer'), 'Nghỉ phép năm · Example · 17 thg 3 2027')
        record.request_date_to = day + timedelta(days=2)
        self.assertIn('17 thg 3 2027 – 19 thg 3 2027', display(inbox, req, 'Example'))
        record.holiday_status_id.name = 'Local label'
        self.assertTrue(display(inbox, req, 'Example').startswith('Local label · '))
        self.assertEqual(date_word.call_args.kwargs['date_format'], 'd MMM yyyy')

    def test_one_day_and_fractional_hours_use_local_units(self):
        record = MagicMock(request_unit_hours=True, number_of_hours=1.5)
        number = MagicMock(return_value='1,5')
        count = isolated(LEAVE, '_approval_card_count', formatLang=number,
                         _=translated('pb_timeoff', 'vi_VN'))
        self.assertEqual(count(record, None), '1,5 giờ')
        self.assertEqual(number.call_args.kwargs['digits'], 1)
        record.request_unit_hours = False
        record._leave_days.return_value = 1
        self.assertEqual(count(record, None), '1 ngày')

    def test_request_kinds_are_read_from_the_record(self):
        day = date(2027, 1, 2)
        ot = MagicMock(date=day)
        ot.employee_id.name = 'Example'
        trip = MagicMock(date_from=day, date_to=day + timedelta(days=1))
        trip.employee_id.name = 'Example'
        trip.destination_city = 'Sample'
        fix = MagicMock(date=day)
        fix.employee_id.name = 'Example'
        for lang, overtime, travel, correction in [
                ('vi_VN', 'Làm thêm giờ', 'Chuyến đi', 'Sửa chấm công'),
                ('id_ID', 'Lembur', 'Perjalanan dinas', 'Koreksi absensi')]:
            for rec, module, path, word in [
                    (ot, 'pb_hr_workforce', 'overtime_request_approval', overtime),
                    (trip, 'pb_business_trip', 'pb_business_trip_approval', travel),
                    (fix, 'pb_attendance_flow', 'attendance_correction_approval', correction)]:
                path = f'{module}/models/{path}.py'
                lang_context = {'_': translated(module, lang),
                                'format_date': lambda env, d, date_format: f'{d.day} Jan 2027'}
                if rec is trip or rec is fix:
                    rec.env['pb.attendance.flow']._day_label.return_value = '2 Jan'
                    rec._chain_title.side_effect = lambda: isolated(path, '_chain_title', **lang_context)(rec)
                title = isolated(path, '_approval_title', **lang_context)(rec, None)
                self.assertTrue(title.startswith(word + ' · '), title)
                self.assertIn('2 Jan', title)
                self.assertNotIn('2027-01-02', title)
                if rec is trip:
                    self.assertIn('3 Jan', title)

    def test_sent_time_uses_reader_timezone_and_clock(self):
        render = MagicMock(return_value='local time')
        when = isolated(INBOX, '_when_label', format_datetime=render)
        obj = Row(_own_words=lambda *args: '', env=Row(user=Row(tz='Asia/Jakarta')))
        stamp = datetime(2026, 12, 29, 1, 29)
        self.assertEqual(when(obj, None, stamp), 'local time')
        render.assert_called_once_with(obj.env, stamp, tz='Asia/Jakarta', dt_format='EEE d MMM, HH:mm')
        self.assertFalse(when(obj, None, False))

    def test_amounts_keep_the_frozen_currency_and_use_the_same_display(self):
        fmt = MagicMock(return_value='250.000 ₫')
        facts = isolated(INBOX, '_facts', D=Row(FACT_TYPES={'decimal'}), formatLang=fmt, _=str)
        req = Row(process_id=Row(model_name=None), res_model='pb.expense.claim',
                  currency_id=Row(name='VND'), amount=250000,
                  facts={'amount': {'value': 250000, 'unit': 'VND'}})
        rows = facts(Row(env={}), req)
        self.assertEqual([row['amount_label'] for row in rows], ['250.000 ₫'] * 2)
        self.assertEqual([row['unit'] for row in rows], ['VND'] * 2)
        self.assertEqual(sum(call.kwargs.get('currency_obj') == req.currency_id
                             for call in fmt.call_args_list), 2)

    def test_role_words_are_distinct_from_employee_words(self):
        step = isolated('pb_me_expense/models/expense_claim.py', '_approval_step_title')
        rec = Row(env=Row(_=translated('pb_me_expense', 'vi_VN')))
        for title, expected in [('Their manager', 'Quản lý trực tiếp'),
                                ('Finance approver', 'Người duyệt tài chính'), ('Local role', None)]:
            self.assertEqual(step(rec, None, Row(title=title)), expected)
        for language in ('vi_VN', 'id_ID'):
            for module, key in [('pb_approval_config', 'Waiting for approval'),
                                ('pb_me_team', 'Your decision is recorded under your name.')]:
                self.assertNotEqual(translated(module, language)(key), key)


class WeeklyClose(TestCase):
    def test_waiting_leave_holds_weekly_close_but_hides_the_exception(self):
        day = date(2026, 12, 28)
        start = datetime.combine(day, time(8))
        middle, end = start + timedelta(hours=4), start + timedelta(hours=8)
        emp = Row(id=3, name='Example', job_title='Staff', department_id=False)
        emps = MagicMock(ids=[emp.id])
        emps.__iter__.return_value = [emp]
        emps.exists.return_value = emps
        shift = Row(id=7, employee_id=emp, date=day, planned_hours=8, actual_check_in=False,
                    start_datetime=start, end_datetime=end, compliance_status='pending',
                    shift_template_id=Row(code='Day'))
        env = MagicMock()
        env.__getitem__.side_effect = defaultdict(MagicMock).__getitem__
        env['hr.shift.planning'].sudo.return_value.search.return_value = [shift]
        env['hr.attendance'].sudo.return_value.search.return_value = []
        env['hr.overtime.request'].sudo.return_value.search_read.return_value = []
        env['pb.attendance.rule']._variance_for_company.return_value = (5, 1)
        env['pb.attendance.day.mark']._absent_map.return_value = {}
        engine = env['pb.attendance.exception.engine']
        engine.env = env
        engine._trip_days.return_value = engine._holiday_map.return_value = {}
        engine._first_contract_day.return_value = {}
        engine._missing_punch_due.side_effect = isolated(ENGINE, '_missing_punch_due').__get__(engine)
        fields = Row(Datetime=Row(now=MagicMock()), Date=Row(to_date=lambda d: d, context_today=lambda _: day))
        context = dict(fields=fields, datetime=datetime, time=time, timedelta=timedelta,
                       defaultdict=defaultdict, _=lambda msg, *args: msg % args)
        classify = isolated('pb_close/models/close.py', '_classify', ('_PLANNED_STATES', '_KINDS'),
                            format_date=lambda *args, **kwargs: day.isoformat(), **context)
        exceptions = isolated(ENGINE, '_get_exceptions', ('KIND_MISSING_PUNCH',),
                              models=Row(BaseModel=MagicMock), **context)
        close = Row(env=env, _punch_deviation=lambda shifts, punches: None)
        key = (emp.id, day.isoformat())
        full_day = ({emp.id: {key[1]}}, {})
        full_shift = ({}, {key: [(start, end)]})
        halves = ({}, {key: [(start, middle), (middle, end)]})
        missing = ['missing_punch']

        def check(state, coverage, on_close, in_exceptions, now=end + timedelta(minutes=1)):
            fields.Datetime.now.return_value = now
            engine._leave_maps.side_effect = lambda ids, df, dt, states=('validate',): (
                coverage if state in states else ({}, {}))
            rows, stats, _ = classify(close, emps, day, day, [day], day)
            self.assertEqual([r['kind'] for r in rows], on_close, state)
            self.assertEqual(stats['clean'], 0)
            self.assertEqual([r['kind'] for r in exceptions(engine, emps, day, day)], in_exceptions, state)

        for waiting in ('confirm', 'validate1'):
            check(waiting, full_day, missing, [])
            check(waiting, full_shift, missing, [])
        check('validate', full_day, [], [])
        check('validate', halves, [], [])
        check('validate', ({}, {key: [(start, middle)]}), missing, missing)
        check('refuse', full_day, missing, missing)
        check('refuse', full_day, [], [], now=middle)
        check('confirm', full_day, [], [], now=middle)

    def test_finished_shift_does_not_depend_on_saved_status(self):
        due = isolated(ENGINE, '_missing_punch_due')
        shift = Row(employee_id=Row(id=3), date=date(2026, 12, 28),
                    compliance_status='pending', actual_check_in=False,
                    start_datetime=datetime(2026, 12, 28, 22), end_datetime=datetime(2026, 12, 29, 6))
        end = shift.end_datetime
        key = (3, '2026-12-28')
        parts = {key: [(shift.start_datetime, end)]}
        short = {key: [(shift.start_datetime, end - timedelta(hours=2))]}

        def missing(now=end + timedelta(minutes=1), approved=None, waiting=None, pending=None):
            return due(None, shift, now, now.date(), approved or {}, waiting or {}, pending or {})

        self.assertFalse(missing(now=end - timedelta(minutes=1)))
        self.assertTrue(missing())
        self.assertFalse(missing(approved=parts))
        self.assertFalse(missing(pending=parts))
        self.assertFalse(missing(waiting={3: {key[1]}}))
        self.assertTrue(missing(approved=short))
        shift.actual_check_in = shift.start_datetime
        self.assertFalse(missing())

    def test_same_rule_on_both_screens_and_day_reaches_the_queue(self):
        for path in (ENGINE, 'pb_close/models/close.py'):
            self.assertIn('._missing_punch_due(', (ROOT / path).read_text())
        self.assertIn('arrival.onlyDay ? { only_day: arrival.onlyDay }',
                      (ROOT / 'pb_time_hub/static/src/js/time_hub.js').read_text())
        modal = etree.parse(ROOT / 'pb_mission/static/src/xml/pb_close_lens.xml')
        self.assertTrue(modal.xpath("//p[@class='pbmc-modal__p']/br/following-sibling::span"))


class SetupAndPayroll(TestCase):
    def test_employee_contract_type_survives_the_translation_template_merge(self):
        template = polib.pofile(str(ROOT / 'pb_new_hire/i18n/pb_new_hire.pot'))
        for lang, expected in [('vi_VN', 'Nhân viên'), ('id_ID', 'Karyawan')]:
            po = catalog('pb_new_hire', lang)
            po.merge(template)
            entry = po.find('Employee')
            self.assertIn('odoo-python', entry.comment)
            self.assertIn(('code:addons/pb_new_hire/models/studio_welcome.py', '0'), entry.occurrences)
            self.assertEqual(entry.msgstr, expected)

    def test_new_hire_examples_leave_the_prefix_to_the_guide(self):
        fields = run_path(str(ROOT / 'pb_new_hire/learn_manifest.py'))['MANIFESTS']['newhire']['fields']
        examples = {f['key']: f['example_short'] for f in fields if 'example_short' in f}
        text = isolated('pb_learn/models/learn_content.py', 'text')
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            self.assertEqual(text(examples['name'], lang), 'Nguyễn Văn Minh')
            for key in ('work_email', 'personal'):
                self.assertEqual(text(examples[key], lang), 'mai@example.com')

    def test_contract_suggestion_uses_the_original_kind(self):
        method = isolated('pb_new_hire/models/studio_welcome.py', 'contract_categories',
                          ('KIND_WORDS',), _=translated('pb_new_hire', 'vi_VN'))
        obj = MagicMock()
        country = obj._country_record.return_value
        country.with_context.return_value.name = 'Vietnam'
        source = ['Vietnam Permanent Monthly', 'Vietnam Contract Hourly', 'Local title']
        records = MagicMock()
        records.__iter__.return_value = [
            Row(id=i, name=name, _fields={'country_id'}, country_id=country) for i, name in enumerate(source)]
        records.with_context.return_value = list(records)
        obj.env['hr.contract.type'].sudo.return_value.search.return_value = records
        result = method(obj, 'VN')
        self.assertEqual([r['suggested'] for r in result], [True, False, False])
        self.assertIn('không xác định thời hạn', result[0]['name'])
        self.assertIn('lương giờ', result[1]['name'])
        self.assertEqual(result[2]['name'], 'Local title')
        records.with_context.return_value[0] = Row(id=0, name='Company name')
        self.assertEqual(method(obj, 'VN')[0]['name'], source[0])

    def test_probation_and_trip_terms(self):
        name = isolated('pb_new_hire/models/studio.py', '_trial_policy_name',
                        _=translated('pb_new_hire', 'vi_VN'))
        rule = MagicMock()
        for label, word in [('Vietnam — two months', 'Việt Nam — hai tháng'),
                            ('Indonesia — three months', 'Indonesia — ba tháng'),
                            ('Singapore — three months', 'Singapore — ba tháng'),
                            ('Custom period', 'Custom period')]:
            rule.name = rule.with_context.return_value.name = label
            self.assertEqual(name(None, rule), word)
        rule.name = 'Company wording'
        self.assertEqual(name(None, rule), rule.name)
        self.assertEqual(translated('pb_business_trip', 'id_ID')('Domestic'), 'Domestik')
        self.assertIn("@api.depends_context('lang')", (ROOT / 'pb_business_trip/models/pb_business_trip.py').read_text())

    def test_wizard_terms_and_week_labels(self):
        vi = translated('pb_payrun_wizard', 'vi_VN')
        for key, expected in [('Payroll scheme', 'Chế độ lương'), ('Open Payroll', 'Mở đợt lương'),
                              ('Payroll already exists', 'Đợt lương đã tồn tại'), ('Cancel', 'Hủy'),
                              ('Clean and Run', 'Xóa và chạy lại'), ('· net total', '· thực nhận')]:
            self.assertEqual(vi(key), expected)
        self.assertEqual(vi('Computed %(done)s of %(total)s payslips', done=3, total=3),
                         'Đã tính 3 trên 3 phiếu lương')
        old_terms = 'phương án lương|chính sách lương|chương trình (trả )?lương'
        for entry in catalog('pb_payrun_wizard', 'vi_VN'):
            self.assertNotRegex(entry.msgstr.lower(), old_terms)
        guide = run_path(str(ROOT / 'pb_payrun_wizard/learn_manifest.py'))['MANIFESTS']
        self.assertNotRegex(str(guide).lower(), old_terms)
        self.assertIn("format_date(self.env, key[1], date_format='d MMM')",
                      (ROOT / 'pb_timesheet_approval/models/timesheet_packet.py').read_text())

    def test_narrow_grids_and_full_step_labels(self):
        wizard = (ROOT / 'pb_payrun_wizard/static/src/scss/payrun_wizard.scss').read_text()
        self.assertIn('.pw-row2, .pw-kind { grid-template-columns: minmax(0, 1fr)', wizard)
        hub = (ROOT / 'pb_time_hub/static/src/scss/time_hub.scss').read_text()
        labels = hub[hub.index('.pbpath__l {'):hub.index('.pbpath__st.is-done {')]
        self.assertNotIn('ellipsis', labels)
        self.assertEqual(labels.count('white-space: normal'), 2)


if __name__ == '__main__':
    main()
