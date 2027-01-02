"""Offline regressions for employee and payroll screens. No server or database required."""
import ast
import json
import unicodedata
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import MagicMock

from lxml import etree, html
import polib

ROOT = Path(__file__).resolve().parents[2]


def isolated(path, method, constants=(), **context):
    """Run the actual display helper with plain records, without importing the application."""
    tree = ast.parse((ROOT / path).read_text())
    body = [node for node in tree.body if isinstance(node, ast.Assign)
            and getattr(node.targets[0], 'id', None) in constants]
    fn, = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == method]
    fn.decorator_list = []
    exec(compile(ast.Module(body=body + [fn], type_ignores=[]), path, 'exec'), context)
    return context[method]


def catalog(module, lang):
    return polib.pofile(str(ROOT / module / 'i18n' / (lang + '.po')))


class EmployeeScreens(TestCase):
    def test_trip_and_expense_waiting_labels(self):
        expected = 'Waiting for approval'
        for module, path in [('pb_me_trip', 'models/me_trip.py'), ('pb_me_expense', 'models/expense_claim.py')]:
            source = (ROOT / module / path).read_text()
            self.assertIn(expected, source)
            self.assertNotIn('Waiting approval', source)
            for lang, label in [('vi_VN', 'Đang chờ duyệt'), ('id_ID', 'Menunggu persetujuan')]:
                self.assertEqual(catalog(module, lang).find(expected).msgstr, label)
        baseline = json.loads((ROOT / 'pb_lifecycle/tests/data/wf2p5b_english_baseline.json').read_text())
        for section, count in {'contracts': 1, 'home_strip': 1, 'home_strip_page': 2,
                               'progress': 2, 'strip': 1}.items():
            self.assertNotIn('Waiting approval', baseline[section])
            self.assertGreaterEqual(baseline[section].count(expected), count)
        for script in ['chrome_test_p3a.cjs', 'chrome_test_p6c.cjs']:
            text = (ROOT / 'tools/workflow_studio' / script).read_text()
            self.assertNotIn('Waiting approval', text)
            self.assertIn(expected, text)
        scope = json.loads((ROOT / 'tools/workflow_studio/data_p5b_scope.json').read_text())
        claims = [row for row in scope if row['module'] == 'pb_me_expense' and 'id_ID' in row['langs']]
        self.assertNotIn('Waiting approval', [row['src'] for row in claims])
        self.assertEqual(sorted(row['kind'] for row in claims if row['src'] == expected), ['model', 'python'])

    def test_claims_status_filter_and_empty_state(self):
        path = 'pb_expenses_hub/models/pb_expense_claims.py'
        status = isolated(path, '_status_words', ('STATUS',), _=str)
        first = isolated(path, '_pbf_builtin_views', _=str)(None)[0]
        self.assertEqual(first['filters'], {'status': ['submitted']})
        self.assertEqual(first['label'], 'Waiting for approval')
        self.assertEqual(status(None)['submitted'], first['label'])
        self.assertIn(('submitted', first['label'], 'amber'), status.__globals__['STATUS'])
        po = catalog('pb_expenses_hub', 'vi_VN')
        self.assertEqual(po.find(first['label']).msgstr, 'Chờ duyệt')
        template = etree.parse(str(ROOT / 'pb_expenses_hub/static/src/xml/expenses_hub.xml'))
        messages = template.xpath('//text()[contains(., "waiting for approval")]')
        self.assertEqual(len(messages), 2)
        for message in messages:
            self.assertTrue(po.find(message.strip()).msgstr)

    def test_indonesian_hr_labels(self):
        self.assertEqual(catalog('pb_me_trip', 'id_ID').find('With HR').msgstr, 'Di HR')
        self.assertEqual(catalog('pb_me_portal_comm', 'id_ID').find('HR access is required.').msgstr,
                         'Perlu akses HR.')

    def test_login_language_checks_start_with_clean_cookies(self):
        check = isolated('pb_me_portal_website/tests/test_phone_app.py',
                         'test_sign_in_words_in_the_page_language', etree=etree, html=html)
        words = {'en': ('Enter your email', 'Enter your password', 'Log in'),
                 'fr': ('Adresse', 'Mot de passe', 'Connexion'),
                 'vi': ('Nhập email của bạn', 'Nhập mật khẩu của bạn', 'Đăng nhập'),
                 'id': ('Masukkan email Anda', 'Masukkan kata sandi Anda', 'Masuk')}

        def form(key):
            return ('<form><input id="login" placeholder="%s"/><input id="password" placeholder="%s"/>'
                    '<button type="submit">%s</button></form>') % words[key]

        langs = {key: SimpleNamespace(url_code=key) for key in words}
        for default in langs:
            case = TestCase()
            case.env = MagicMock()
            case.env['res.lang'].search.side_effect = lambda domain, **kw: langs[domain[0][2][:2]]
            case.env.ref.return_value.with_context.return_value.arch_db = form('fr')
            case.site = MagicMock(default_lang_id=langs[default])
            cookies = {'frontend_lang': 'old'}
            case.opener = SimpleNamespace(cookies=cookies)

            def fetch(path):
                self.assertNotIn('frontend_lang', cookies)
                key = default if path == '/web/login' else path.split('/')[1]
                cookies['frontend_lang'] = key
                return SimpleNamespace(text=form(key))

            case._get = MagicMock(side_effect=fetch)
            check(case)
            self.assertEqual(case._get.call_count, 4)

    def test_login_inherits_unmodified_base_words_outside_vi_and_id(self):
        tree = etree.parse(str(ROOT / 'pb_me_portal_website/views/pbme_chrome.xml'))
        login, = tree.xpath("//template[@id='pbme_login_words']")
        base, = etree.parse(str(ROOT / 'web/views/webclient_templates.xml')).xpath("//template[@id='web.login']")
        # The inherited inputs must retain their translated static attributes.
        self.assertFalse(login.xpath(".//attribute[@name='placeholder' or @name='t-att-placeholder']"))
        self.assertEqual(len(base.xpath(".//input[(@id='login' or @id='password') and @placeholder]")), 2)
        self.assertEqual(len(login.xpath(".//attribute[@name='t-att']")), 2)
        for lang in ('vi_VN', 'id_ID', 'en_US', 'fr_FR', 'th_TH', None):
            own = lang in ('vi_VN', 'id_ID')
            context = {'request': SimpleNamespace(env=SimpleNamespace(lang=lang))}
            po = catalog('pb_me_portal_website', lang) if own else None
            for value in login.xpath('.//t[@t-set]'):
                expr = value.get('t-value')
                context[value.get('t-set')] = (eval(expr, {'__builtins__': {}}, context) if expr
                                                else po.find(value.text).msgstr if own else value.text)
            self.assertEqual(context['pbme_own_words'], own)
            for attr in login.xpath(".//attribute[@name='t-att']"):
                key = 'pbme_email_hint' if "'login'" in attr.getparent().get('expr') else 'pbme_password_hint'
                result = eval(attr.text, {'__builtins__': {}}, context)
                self.assertEqual(result, {'placeholder': context[key]} if own else {})
            button, = login.xpath(".//attribute[@name='t-out']")
            self.assertEqual(eval(button.text, {'__builtins__': {}}, context),
                             {'vi_VN': 'Đăng nhập', 'id_ID': 'Masuk'}.get(lang))

    def test_footer_only_repairs_the_old_default_once(self):
        repair = isolated('pb_me_portal_website/models/website.py', 'fix_footer_label')
        for active, old, count in [(False, 'Hợp pháp', 0), (True, 'Hợp pháp', 1),
                                   (True, 'Pháp lý', 0), (True, 'Custom', 0), (True, '', 0)]:
            env, view = MagicMock(), MagicMock()
            env['res.lang'].search_count.return_value = int(active)
            env['ir.ui.view'].with_context.return_value.search.return_value = [view]
            words = {'Legal': {'vi_VN': old}}
            view.with_context.side_effect = lambda lang: SimpleNamespace(
                arch_db='Legal' if lang == 'en_US' else words['Legal']['vi_VN'],
                env=SimpleNamespace(_=lambda key: 'Pháp lý'))
            view._fields['arch_db'].get_translation_dictionary.return_value = words

            def save(field, values):
                self.assertEqual((field, values), ('arch_db', {'vi_VN': {'Legal': 'Pháp lý'}}))
                words['Legal']['vi_VN'] = 'Pháp lý'

            view.update_field_translations.side_effect = save
            repair(env)
            repair(env)
            self.assertEqual(view.update_field_translations.call_count, count)
        for route in ('__init__.py', 'migrations/19.0.1.5.4/post-migrate.py'):
            self.assertIn('fix_footer_label(', (ROOT / 'pb_me_portal_website' / route).read_text())

    def test_greeting_keeps_uncertain_names(self):
        greet = isolated('pb_me_portal/models/pb_me_home.py', '_pbme_greeting_name',
                         ('VN_FAMILY_NAMES', 'VN_MARKS'), unicodedata=unicodedata)
        for name in ('Lam Kok Wai', 'Ho Siew Ling', 'Chu Wei Jie', 'Mai Schmidt', 'Le Roux Pierre',
                     'Nguyễn Văn An (Andy)', 'Tran Thi Hoa - HR', 'Do Van Minh Jr.', 'Nguyễn Thị Mai',
                     'Mai van der Berg', 'Mai van den Berg', 'Mai Forêt', 'Nguyễn Văn An Sales',
                     'Nguyen Van An Intern', 'Kiều Văn Mai', 'Kiều Văn Nam (Jim)'):
            self.assertEqual(greet(None, SimpleNamespace(name=name)), name)
        for name, expected in [('Nguyễn Văn An', 'An'), ('Nguyen Van An', 'An'),
                               ('Đoàn Văn Hùng', 'Hùng'), ('Lương Thị Hoa', 'Hoa'),
                               ('Quách Thị Lan', 'Lan'), ('Châu Minh Khoa', 'Khoa'),
                               ('Kiều Minh Khoa', 'Khoa'), ('Kieu Thi Hoa', 'Hoa'),
                               (unicodedata.normalize('NFD', 'Nguyễn Văn An'), 'An'),
                               ('Tran Thi Hoa', 'Hoa'), ('Lan Nguyen', 'Lan'), ('', '')]:
            self.assertEqual(greet(None, SimpleNamespace(name=name)), expected)

    def test_letter_language_and_vietnamese_labels(self):
        for locale, expected in [('vi_VN', ['tiếng Việt', 'tiếng Indonesia', 'tiếng Anh']),
                                 ('id_ID', ['bahasa Vietnam', 'bahasa Indonesia', 'bahasa Inggris'])]:
            po = catalog('pb_new_hire', locale)
            label = isolated('pb_new_hire/models/studio_welcome.py', '_letter_language',
                             _=lambda s: po.find(s).msgstr)
            self.assertEqual([label(None, code, []) for code in ('vi_VN', 'id_ID', 'en_US')], expected)
            self.assertEqual(label(None, 'fr_FR', [{'code': 'fr_FR', 'name': 'French / Français'}]), 'French')
        vi = catalog('pb_new_hire', 'vi_VN')
        for key in ('Use the usual one', 'Suggest who pays each team'):
            self.assertIn('chế độ lương', vi.find(key).msgstr)
        for key in ('%s, by a separate form link', 'A short form with its own link.'):
            self.assertIn('đường dẫn riêng', vi.find(key).msgstr)

    def test_missing_week_and_preselected_correction(self):
        request, controller = MagicMock(), MagicMock()
        page = isolated('pb_ess_workforce/controllers/portal.py', 'portal_my_work_timesheet', request=request)
        for data in ({}, {'week_start': '2026-12-28'}):
            controller._ess.return_value.get_my_week.return_value = data.copy()
            page(controller, fix_day='2026-12-29')
            self.assertEqual(request.render.call_args.args[1]['wk'],
                             dict(data, fix_day='2026-12-29') if data else {})


class EmployeeBrowserReview(TestCase):
    workforce = 'pb_ess_workforce/models/ess_workforce.py'

    def setUp(self):
        self.templates = etree.parse(str(ROOT / 'pb_ess_workforce/views/portal_templates.xml'))
        self.ess = MagicMock()
        self.ess.env.__getitem__.side_effect = defaultdict(MagicMock).__getitem__
        self.ess.env.lang = 'en_US'
        self.ess.env._.side_effect = lambda key: key
        self.today = date(2026, 12, 29)
        self.fields = MagicMock()
        self.fields.Date.context_today.return_value = self.today
        self.fields.Date.to_date.side_effect = lambda day: date.fromisoformat(day) if isinstance(day, str) else day
        self.ess.env['pb.me.home'].fmt_date.side_effect = lambda day, **kw: str(day)
        self.context = dict(fields=self.fields, datetime=datetime, time=time, timedelta=timedelta,
                            format_date=lambda env, d, **kw: str(d), _=lambda s, **kw: s % kw)

    def test_correction_form_and_submitted_label(self):
        week = isolated(self.workforce, 'get_my_week', ('_LIST_CAP',), **self.context)
        corr = self.ess.env['hr.attendance.correction'].sudo.return_value
        corr.search.return_value = [SimpleNamespace(id=1, date=self.today, state='submitted',
                                                    reason='', apply_error='')]
        card, = self.templates.xpath("//div[@id='pbew-fix']")
        self.assertEqual(card.get('t-if'), 'fixable')
        self.assertEqual(card.xpath('.//select[@name="day"]/t/@t-foreach'), ['fixable'])
        self.assertTrue(card.xpath('.//form//button[@type="submit"]'))
        empty = card.getnext()
        self.assertIn('t-else', empty.attrib)
        self.assertFalse(empty.xpath('.//button'))
        for lang in ('vi_VN', 'id_ID'):
            self.assertTrue(catalog('pb_ess_workforce', lang).find(empty.text).translated())
        # All future, already requested plus future, then one past day still open.
        for offsets, count in [([1, 2], 0), ([0, 1], 0), ([-1, 0, 1], 1)]:
            days = [{'date': (self.today + timedelta(days=i)).isoformat()} for i in offsets]
            self.ess.env['pb.time.hub'].sudo.return_value._person_week.return_value = {
                'week_start': '2026-12-28', 'days': days}
            wk = week(self.ess)
            options = eval(card.getprevious().get('t-value'), {'__builtins__': {}, 'wk': wk})
            self.assertEqual(len(options), count)
            for d in days:
                if d['fix']:
                    self.assertEqual(d['fix']['state_label'], 'Waiting for approval')

    def test_drafts_follow_who_must_act(self):
        sources = isolated('pb_me_portal/models/pb_me_home.py', '_my_requests_sources', ('REQUEST_BUCKETS',))
        extended = isolated('pb_me_expense/models/pb_me_home.py', '_my_requests_sources',
                            super=lambda: SimpleNamespace(_my_requests_sources=lambda: sources(self.ess)))
        states = {s['key']: s['states'] for s in extended(self.ess)}
        buckets = sources.__globals__['REQUEST_BUCKETS']
        expense = isolated('pb_me_expense/models/me_expense.py', '_labels', ('BUCKETS',))
        self.assertEqual(states['expense_claim']['draft'], expense(self.ess)['draft'])
        self.assertEqual(buckets[states['expense_claim']['draft'][1]], expense.__globals__['BUCKETS']['draft'])
        self.assertEqual(buckets[states['timesheet_fix']['draft'][1]], 'wait')
        self.assertEqual(states['timesheet_fix']['submitted'], ('Waiting for approval', 'wait'))
        self.assertEqual(buckets['off'], 'done')

    def test_employee_route_words_leave_renamed_steps_intact(self):
        expense = isolated('pb_me_expense/models/me_expense.py', '_employee_step_title')
        terms = MagicMock()
        trip = isolated('pb_me_trip/models/me_trip.py', '_engine_word', code_translations=terms)
        for code, manager, finance in [('en_US', 'Your manager', 'Finance approver'),
                                       ('vi_VN', 'Quản lý của bạn', 'Người duyệt tài chính'),
                                       ('id_ID', 'Atasan langsung', 'Pemberi persetujuan keuangan')]:
            self.ess.env.lang = code
            for module, translate in [('pb_me_trip', trip), ('pb_me_expense', expense)]:
                if code != 'en_US':
                    po = catalog(module, code)
                    self.ess.env._.side_effect = lambda key: po.find(key).msgstr
                    terms.get_python_translations.return_value = {'Finance approver': finance}
                for title, expected in [('Their manager', manager), ('Finance approver', finance),
                                        ('Regional reviewer', 'Regional reviewer'), (False, '')]:
                    self.assertEqual(translate(self.ess, title), expected)

    def test_hour_cells_and_tiles_use_the_page_mark_and_preserve_quarters(self):
        show = isolated(self.workforce, '_leave_number')
        self.ess._leave_number.side_effect = lambda n: show(self.ess, n)
        for page, expected in [('timesheet', 6), ('overtime', 4)]:
            tpl, = self.templates.xpath(f"//template[@id='portal_my_work_{page}']")
            cells = tpl.xpath(".//@t-out[contains(., '_leave_number')]")
            self.assertEqual(len(cells), expected)
            for mark in ('.', ',', '·'):
                self.ess._leave_decimal_point.return_value = mark
                for n, text in [(0, '0'), (-0.0, '0'), (0.0, '0'), (-8.0, '-8'), (7.75, '7' + mark + '75')]:
                    values = dict.fromkeys(('planned', 'actual', 'approved', 'sched', 'entered', 'delta'), n)
                    scope = {'env': {'pb.ess.workforce': self.ess}, 'wk': {'totals': values}, 'd': values,
                             'ot': {'total_approved': n}, 'r': values, '__builtins__': {}}
                    for expr in cells:
                        self.assertEqual(eval(expr, scope), text)
        self.assertTrue(self.templates.xpath("//td[contains(@t-attf-class, 'pbew-neg') and contains(@t-attf-class, '< 0')]"))

    def test_shift_hours_and_relative_weeks_follow_the_calendar(self):
        schedule = isolated(self.workforce, 'get_my_schedule',
                            ('_SCHEDULE_WEEKS', '_PLANNED_STATES', '_APPROVED_LEAVE_STATES', '_LIST_CAP'),
                            **self.context)
        card = isolated(self.workforce, '_shift_card', **self.context)
        show = isolated(self.workforce, '_leave_number')
        monday = isolated(self.workforce, '_monday', **self.context)
        self.ess._monday.side_effect = lambda day: monday(self.ess, day)
        self.ess._leave_decimal_point.return_value = ','
        self.ess._leave_number.side_effect = lambda n: show(self.ess, n)
        self.ess._shift_card.side_effect = lambda *args: card(self.ess, *args)
        shift = MagicMock(date=self.today, start_datetime=False, planned_hours=7.75, acked_at=False)
        self.ess.env['hr.shift.planning'].sudo.return_value.search.return_value = [shift]
        current, upcoming = schedule(self.ess, self.today)['weeks']
        self.assertEqual((current['label'], upcoming['label']), ('This week', 'Next week'))
        self.assertEqual(current['hours_label'], '7,75 h scheduled')
        self.assertEqual(current['days'][1]['shifts'][0]['hours_label'], '7,75 h')
        self.assertEqual(upcoming['hours_label'], '0 h scheduled')
        after, later = schedule(self.ess, date(2027, 1, 4))['weeks']
        self.assertEqual((after['label'], later['label']), ('Next week', '2027-01-11 – 2027-01-17'))
        self.assertEqual(schedule(self.ess, date(2031, 6, 2))['weeks'][0]['label'], '2031-06-02 – 2031-06-08')
        badge, = self.templates.xpath("//span[contains(@t-esc, 'ack_label')]")
        self.assertEqual(badge.get('t-elif'), "w['total']")

    def test_sign_in_changes_only_the_standard_error(self):
        translations = MagicMock()
        login = isolated('pb_me_portal_website/controllers/login.py', '_login_words',
                         code_translations=translations)
        source = 'Wrong login/password'
        for code, expected in [('id_ID', 'Email atau kata sandi salah'), ('vi_VN', 'Email hoặc mật khẩu không đúng.'),
                               ('fr_FR', None), ('en_US', None)]:
            env = self.ess.env
            env.lang = code
            base = source
            if expected:
                base = catalog('web', code[:2]).find(source).msgstr
                translations.get_python_translations.return_value = {source: base}
                po = catalog('pb_me_portal_website', code)
                env._.side_effect = lambda key: po.find(key).msgstr
            for value in [base, 'Account locked', '']:
                values = {'error': value}
                login(env, values)
                self.assertEqual(values['error'], expected if expected and value == base else value)
            login(env, None)

    def test_pay_bands_use_language_formatting_and_currency_precision(self):
        format_lang = MagicMock()
        money = isolated('pb_pay/models/pb_pay_bands.py', '_money', formatLang=format_lang)
        for amount, digits, position, symbol, formatted, label in [
                (18000000, 0, 'after', '₫', '18.000.000', '18.000.000 ₫'),
                (1234.5, 2, 'before', '$', '1.234,50', '$1.234,50')]:
            format_lang.return_value = formatted
            currency = SimpleNamespace(decimal_places=digits, position=position, symbol=symbol)
            self.assertEqual(money(self.ess, amount, currency), label)
            format_lang.assert_called_with(self.ess.env, amount, digits=digits)

    def test_old_indonesian_view_defaults_are_repaired_once(self):
        for module, version, view_file in [('pb_pay', '19.0.3.10.8', 'pb_pay_portal.xml'),
                                           ('pb_me_trip', '19.0.1.1.4', 'portal_templates.xml')]:
            script = run_path(str(ROOT / module / 'migrations' / version / 'post-migrate.py'))
            xml = etree.parse(str(ROOT / module / 'views' / view_file))
            name = script['VIEW'].split('.')[1]
            texts = [text.strip() for text in xml.xpath(f"//template[@id='{name}']//text()")]
            po = catalog(module, 'id_ID')
            env, view = MagicMock(), MagicMock()
            env.ref.return_value = view
            view._name = 'ir.ui.view'
            words = {}
            for key, old, new in script['TERMS']:
                self.assertIn(key, texts)
                self.assertEqual(po.find(key).msgstr, new)
                self.assertIn(('model_terms:ir.ui.view,arch_db:' + script['VIEW'], ''), po.find(key).occurrences)
                words[key] = {'id_ID': old}
            view._fields['arch_db'].get_translation_dictionary.return_value = words

            def save(field, updates):
                self.assertEqual(field, 'arch_db')
                for key, value in updates['id_ID'].items():
                    words[key]['id_ID'] = value

            view.update_field_translations.side_effect = save
            env['res.lang'].search_count.return_value = 0
            script['_apply'](env)
            view.update_field_translations.assert_not_called()
            env['res.lang'].search_count.return_value = 1
            script['_apply'](env)
            script['_apply'](env)
            for key, old, new in script['TERMS']:
                self.assertEqual(words[key]['id_ID'], new)
                words[key]['id_ID'] = 'Custom'
            script['_apply'](env)
            self.assertEqual(view.update_field_translations.call_count, 1)
            self.assertTrue(all(v['id_ID'] == 'Custom' for v in words.values()))

    def test_responsive_rules_for_reviewed_tables_and_cards(self):
        work = (ROOT / 'pb_ess_workforce/static/src/scss/ess_workforce.scss').read_text()
        self.assertTrue(self.templates.xpath("//table[contains(@class, 'pbew-overtime')]//b[@class='d-sm-none']"))
        self.assertRegex(work, r'\.pbew-overtime td:first-child\s*\{[^}]*white-space: nowrap')
        self.assertRegex(work, r'\.pbew-overtime td:nth-child\(2\)\s*\{[^}]*min-width: 11em')
        self.assertIn('repeat(auto-fit, minmax(150px, 1fr))', work)
        trip = (ROOT / 'pb_me_trip/static/src/scss/me_trip.scss').read_text()
        self.assertRegex(trip, r'\.pbtr-card-head\s*\{[^}]*grid-template-columns: auto minmax\(0, 1fr\)')
        self.assertRegex(trip, r'> \.pbtr-pill\s*\{[^}]*grid-column: 2')
        self.assertRegex(trip, r'\.pbtr-card-where\s*\{[^}]*overflow-wrap: break-word')
        tax = (ROOT / 'pb_me_portal/static/src/scss/me_portal.scss').read_text()
        self.assertRegex(tax, r'\.pbme-taxtable :is\(th, td\):first-child\s*\{[^}]*left: -12px; padding-left: 22px')


class PayrollAndLeave(TestCase):
    def test_number_marks_follow_the_active_language(self):
        env = MagicMock()
        env._.side_effect = lambda text, **values: text % values
        employee = SimpleNamespace(env=env)
        path = 'pb_ess_workforce/models/ess_workforce.py'
        employee._leave_decimal_point = lambda: decimal(employee)
        decimal = isolated(path, '_leave_decimal_point')
        leave = isolated(path, '_leave_number')
        money = isolated('pb_payruns/models/pb_payruns.py', '_screen_money')
        gap = isolated('pb_payruns/models/pb_payruns.py', '_money_words')
        currency = SimpleNamespace(symbol='$', decimal_places=2)
        for code, point, sep in [('en_US', '.', ','), ('vi_VN', ',', '.'), ('id_ID', ',', '.'),
                                 ('fr_FR', ',', '\u202f'), ('de_DE', ',', '.'), ('sr@latin', ',', ''),
                                 ('pl_PL', ',', False), ('de_CH', '.', "'"), (None, '.', ',')]:
            env.lang = code
            lang = env['res.lang']._get_data
            lang.return_value = SimpleNamespace(decimal_point=point, thousands_sep=sep)
            self.assertEqual(leave(employee, 29.5), '29' + point + '5')
            self.assertEqual(leave(employee, 9), '9')
            self.assertEqual(money(employee, 50200000, currency, True), '$50' + point + '2 million')
            self.assertEqual(money(employee, -1234.5, currency), '−$1' + (sep or '') + '234' + point + '50')
            self.assertEqual(gap(employee, -1200000, '₫'), '₫' + (sep or '').join(['1', '200', '000']))
            lang.assert_called_with(code=code or 'en_US')

    def test_run_and_period_stay_distinct(self):
        po = catalog('pb_payruns', 'vi_VN')
        self.assertEqual({e.msgid for e in po if 'kỳ lương' in e.msgstr.lower()},
                         {'Period', 'Pay period ends', 'Latest period first', 'Oldest period first'})
        for key in ('Pay run', 'Pay runs', 'Pay Runs', 'Loading pay runs…', 'Kind of run', 'Extra run'):
            self.assertIn('đợt lương', po.find(key).msgstr.lower())
        self.assertEqual(po.find('Pay run rejected').msgstr, 'Đã từ chối đợt lương')
        self.assertEqual(po.find('The pay run was rejected.').msgstr, 'Đợt lương đã bị từ chối.')
        manifests = run_path(str(ROOT / 'pb_payruns/learn_manifest.py'))['MANIFESTS']
        fields = {f['key']: f for f in manifests['payrun_detail']['fields']}
        for key in ('money', 'scheme', 'roster'):
            title = fields[key]['column']
            self.assertEqual(title['vi'], po.find(title['en']).msgstr)

    def test_wizard_distinguishes_runs_from_pay_periods(self):
        po = catalog('pb_payrun_wizard', 'vi_VN')
        for entry in po:
            if 'kỳ lương' in entry.msgstr.lower():
                self.assertIn('period', entry.msgid.lower(), entry.msgid)
            if entry.msgid.startswith(('This pay run ', 'This extra run ')):
                self.assertTrue(entry.msgstr[0].isupper(), entry.msgid)
                self.assertIn('đợt lương', entry.msgstr.lower(), entry.msgid)
        for key in ('Period', 'Select period'):
            self.assertIn('kỳ lương', po.find(key).msgstr.lower())
        for key in ('People picked for this extra run', 'payslip(s) in this run.',
                    '%(names)s and %(more)s other runs', 'Only a draft payroll run can be computed.',
                    'This payroll run only', 'Edited for this run', 'Value for this run'):
            self.assertIn('đợt lương', po.find(key).msgstr.lower())

    def test_only_shipped_payroll_defaults_change_once(self):
        for module, version in [('pb_payruns', '19.0.3.6.7'), ('pb_payrun_wizard', '19.0.1.49.4')]:
            script = run_path(str(ROOT / module / 'migrations' / version / 'post-migrate.py'))
            self._check_defaults(script, catalog(module, 'vi_VN'))

    def _check_defaults(self, script, catalog_vi):
        for code, model, field, xid, source, defaults, new in script['TERMS']:
            if xid == 'pb_payruns.field_hr_payslip__payslip_run_id':
                self.assertEqual(new, 'Đợt lương')
                self.assertIn(catalog_vi.find(source).msgstr, defaults)
            else:
                self.assertEqual(new, catalog_vi.find(source).msgstr)
            self.assertIsInstance(defaults, tuple)
            if source == 'Pay Runs':
                self.assertIn('kỳ lương', defaults)
            if source == 'Payslip Batches':
                self.assertIn('Bảng lương', defaults)
            for previous in (*defaults, 'Customer wording', '', new):
                with self.subTest(record=xid, previous=previous):
                    env, record = MagicMock(), MagicMock()
                    env['res.lang'].search.return_value.mapped.return_value = [code]
                    env.ref.side_effect = lambda key, **kw: record if key == xid else None
                    record._name = model
                    stored = {source: {code: previous}}
                    record.with_context.side_effect = lambda lang: {
                        'help': '', 'field_description': '',
                        field: source if lang == 'en_US' else stored[source][code]}
                    record._fields[field].get_translation_dictionary.return_value = stored

                    def save(name, terms):
                        self.assertEqual(name, field)
                        value = terms[code]
                        stored[source][code] = value[source] if field == 'arch_db' else value

                    record.update_field_translations.side_effect = save
                    script['_apply'](env)
                    script['_apply'](env)
                    changed = previous in defaults and previous != new
                    self.assertEqual(stored[source][code], new if changed else previous)
                    self.assertEqual(record.update_field_translations.call_count, int(changed))


if __name__ == '__main__':
    main()
