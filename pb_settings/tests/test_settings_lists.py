# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P7a — "everything in place", part 2a: the twelve plain lists.

The lists are read and written by the Settings page through the ORM under the
reader's OWN rights (`ormList` in settings_inplace.js); Pay bands through
`pb.pay.bands` (tested in pb_pay) and Companies through
`pb.settings.company_list_save`. So the behaviour tested here is the model's
own: who may read, who may write, what a company sees (T1–T3), plus the code
read back out of the file — every list writes only its own model, archives
only after a confirm and never deletes (T1, T2, T8).
"""
import re
from unittest import SkipTest

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged

from .test_settings import _code, _pb_js
from .test_settings_studio import _block_after

_JS = 'static/src/js/settings_inplace.js'

#: list key -> (model, the fields its adapter reads and writes). The adapter of
#: every plain list must name exactly this model (T1).
_LISTS = {
    'comm': 'pb.hr.comm.default',
    'perDiem': 'pb.trip.policy',
    'tripCategories': 'pb.trip.expense.category',
    'claimLimits': 'pb.expense.allowance',
    'goalYears': 'pb.goal.cycle',
    'questions': 'pb.voice.library',
    'rates': 'res.currency.rate',
    'companies': 'res.company',
}
_HIRING = {
    'criteria': 'pb.hiring.criterion',
    'bgv': 'pb.hiring.bgv.template',
    'joinerDocs': 'pb.hiring.doc.template',
}

#: model -> (groups of a reader who may change it, groups of one who may only look, a value to write)
_RIGHTS = [
    ('pb.hiring.criterion', 'pb_hiring.group_hiring_admin', 'pb_hiring.group_hiring_user', {'help_text': 'SF P7a'}),
    ('pb.hiring.bgv.template', 'pb_hiring.group_hiring_admin', 'pb_hiring.group_hiring_manager', {'required': False}),
    ('pb.hiring.doc.template', 'pb_hiring.group_hiring_admin', 'pb_hiring.group_hiring_user', {'help_text': 'SF P7a'}),
    ('pb.trip.policy', 'hr.group_hr_manager', None, {'per_diem_rate': 123}),
    ('pb.trip.expense.category', 'hr.group_hr_manager', None, {'sequence': 77}),
    ('pb.voice.library', 'hr.group_hr_user', None, {'theme': 'other'}),
    ('pb.goal.cycle', 'pb_goals.group_goals_user', None, {'submission_days': 21}),
    ('pb.hr.comm.default', 'pb_hr_comm.group_comm_manager', 'pb_hr_comm.group_comm_user', {'note': 'SF P7a'}),
    ('pb.expense.allowance', 'hr_expense.group_hr_expense_manager', 'hr_expense.group_hr_expense_team_approver',
     {'note': 'SF P7a'}),
    ('res.currency.rate', 'base.group_system', None, {'inverse_company_rate': 25000.0}),
]


def _src():
    return _pb_js('pb_settings', _JS)


def _users(env, login, groups):
    names = ['base.group_user'] + [g for g in (groups or '').split(',') if g]
    names = [g for g in names if env.ref(g, raise_if_not_found=False)]
    return new_test_user(env, login=login, groups=','.join(names))


@tagged('post_install', '-at_install')
class TestListRights(TransactionCase):
    """T1 — every list reads and writes only its own model, under the reader's own rights; a reader without
    the right to change gets read-only rows (`has_access('write')` is what the page asks)."""

    def _record(self, model):
        Model = self.env[model]
        mine = [('company_id', 'in', [False, self.env.company.id])] if 'company_id' in Model._fields else []
        record = Model.with_context(active_test=False).search(mine, limit=1)
        if record:
            return record
        company = self.env.company
        make = {
            'pb.trip.policy': lambda: Model.create({'name': 'SF P7a policy'}),
            'pb.trip.expense.category': lambda: Model.create({'name': 'SF P7a category'}),
            'pb.voice.library': lambda: Model.create({'text': 'SF P7a question?'}),
            'pb.goal.cycle': lambda: Model.create({'name': 'SF P7a 2031', 'date_start': '2031-01-01',
                                                   'date_end': '2031-12-31'}),
            'pb.hr.comm.default': lambda: Model.create({'company_id': company.id, 'user_id': self.env.ref('base.user_admin').id}),
            'pb.expense.allowance': lambda: Model.create({
                'product_id': self.env['product.product'].create({'name': 'SF P7a kind', 'can_be_expensed': True}).id,
                'amount': 10, 'company_id': company.id}),
            'res.currency.rate': lambda: Model.create({'currency_id': self.env.ref('base.EUR').id, 'name': '2031-01-01',
                                                       'rate': 1.2, 'company_id': company.id}),
        }
        if model in make:
            return make[model]()
        return Model.create({'name': 'SF P7a line'})

    def test_t1_writers_write_readers_only_read(self):
        ran = 0
        for n, (model, writer_groups, reader_groups, values) in enumerate(_RIGHTS):
            if model not in self.env:
                continue
            with self.subTest(model=model):
                record = self._record(model)
                writer = _users(self.env, 'sf_p7a_w%s' % n, writer_groups)
                # the page's own probe: has_access on the empty model, as the reader
                self.assertTrue(self.env[model].with_user(writer).browse().has_access('write'))
                record.with_user(writer).write(values)
                for key, value in values.items():
                    if isinstance(value, float):
                        self.assertAlmostEqual(record[key], value, places=4)
                    else:
                        self.assertEqual(record[key], value)
                reader = _users(self.env, 'sf_p7a_r%s' % n, reader_groups)
                self.assertFalse(self.env[model].with_user(reader).browse().has_access('write'), model)
                with self.assertRaises(AccessError):
                    record.with_user(reader).write(values)
                ran += 1
        self.assertGreaterEqual(ran, 6, 'the list models are installed on the test database')

    def test_t1b_companies_through_the_settings_half(self):
        company = self.env['res.company'].create({'name': 'SF P7a company'})
        system = _users(self.env, 'sf_p7a_sys', 'base.group_system,base.group_erp_manager')
        system.company_ids = [(4, company.id)]
        Settings = self.env['pb.settings'].with_user(system)
        vn = self.env.ref('base.vn')
        row = Settings.company_list_save(company.id, {'name': '  SF P7a renamed  ', 'country_id': vn.id})
        self.assertEqual((row['name'], row['country_id']), ('SF P7a renamed', vn.id))
        self.assertEqual(company.name, 'SF P7a renamed')
        Settings.company_list_save(company.id, {'country_id': False})
        self.assertFalse(company.country_id)
        # only the two fields, never an empty name
        for bad in ({'currency_id': self.env.ref('base.EUR').id}, {'name': '   '}, {}, {'vat': 'x'}):
            with self.assertRaises(ValidationError):
                Settings.company_list_save(company.id, bad)
        # under the reader's own rights: a plain user is refused by the access list
        basic = _users(self.env, 'sf_p7a_co_basic', '')
        with self.assertRaises(AccessError):
            self.env['pb.settings'].with_user(basic).company_list_save(company.id, {'name': 'x'})
        self.assertEqual(company.name, 'SF P7a renamed')

    def test_t1c_each_adapter_names_only_its_own_model(self):
        code = _code(_src())
        block = _block_after(code, 'export const LISTS = ')
        for key, model in _LISTS.items():
            body = _block_after(block, '%s: ormList(' % key)
            self.assertIn('model: "%s"' % model, body, key)
            # no other model is ever written: a write, a create or a method call names the list's own model
            # (the goal year's Open / back to being set up), or its own server half (Companies, SF53)
            for verb, other in re.findall(r'orm\.(write|create|unlink)\(\s*"([\w.]+)"', body):
                self.assertEqual(other, model, '%s: %s on %s' % (key, verb, other))
            for other, method in re.findall(r'orm\.call\(\s*"([\w.]+)",\s*(?:"(\w+)")?', body):
                self.assertIn((other, method or 'action'), {(model, 'action'), ('pb.settings', 'company_list_save')}, key)
        for key, model in _HIRING.items():
            self.assertRegex(block, r'%s: hiringLines\("%s"' % (key, re.escape(model)))
        # the one generic writer writes cfg.model and nothing else
        orm_list = _block_after(code, 'function ormList(cfg) ')
        for call in re.findall(r'self\.orm\.(write|create|call)\(([^,]+),', orm_list):
            self.assertEqual(call[1].strip(), 'cfg.model', call)
        # Pay bands and Companies: through their own server halves
        self.assertIn('"pb.pay.bands", "save_band"', code)
        self.assertIn('"pb.pay.bands", "set_band_active"', code)
        self.assertIn('"pb.settings", "company_list_save"', code)
        # nothing in the client widens a read: no sudo, no deletes
        self.assertNotIn('sudo', code)
        self.assertNotIn('unlink', code)


@tagged('post_install', '-at_install')
class TestListArchive(TransactionCase):
    """T2 — archive is asked first and is never a delete."""

    def test_t2_archive_asks_first_and_never_deletes(self):
        code = _code(_src())
        # an "On" column (the record's `active`) asks before switching off ...
        on = _block_after(code, 'const ON_COLUMN = () => (')
        self.assertIn('ask: (row, value) => (value ? null : OFF_ASK(row.name))', on)
        # ... every onOff list uses that column, and switching is archive / unarchive
        orm_list = _block_after(code, 'function ormList(cfg) ')
        self.assertIn('value ? "action_unarchive" : "action_archive"', orm_list)
        lists = _block_after(code, 'export const LISTS = ')
        for key in ('perDiem', 'tripCategories', 'claimLimits', 'questions'):
            body = _block_after(lists, '%s: ormList(' % key)
            self.assertIn('onOff: true', body, key)
            self.assertIn('ON_COLUMN()', body, key)
        self.assertIn('ON_COLUMN()', _block_after(code, 'function hiringLines(model, required, words) '))
        # Pay bands' archive button: GsListEditor asks first (pb_guided_studio test_30); its words are set
        bands = _block_after(lists, 'bands: ')
        self.assertIn('removeAsk: (row) => ({ title: _t("Archive %s?", row.name)', bands)
        self.assertIn('[row.id, false, true]', bands, 'the archive call carries the confirm flag')

    def test_t2b_switching_off_keeps_the_record(self):
        if 'pb.hiring.criterion' not in self.env:
            raise SkipTest('Hiring not installed')
        line = self.env['pb.hiring.criterion'].create({'name': 'SF P7a archived line'})
        line.action_archive()
        self.assertTrue(line.exists())
        self.assertFalse(line.active)
        line.action_unarchive()
        self.assertTrue(line.active)


@tagged('post_install', '-at_install')
class TestListCompanies(TransactionCase):
    """T3 — company scoping: rows of another company never show (one '|' model, one 'in' model)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.mine = cls.env.company
        cls.other = cls.env['res.company'].create({'name': 'SF P7a other company'})

    def test_t3_or_rule_model_hiring_lines(self):
        if 'pb.hiring.criterion' not in self.env:
            raise SkipTest('Hiring not installed')
        Line = self.env['pb.hiring.criterion']
        shared = Line.create({'name': 'SF P7a shared line'})
        own = Line.create({'name': 'SF P7a own line', 'company_id': self.mine.id})
        theirs = Line.create({'name': 'SF P7a their line', 'company_id': self.other.id})
        admin = _users(self.env, 'sf_p7a_t3_hire', 'pb_hiring.group_hiring_admin')
        admin.write({'company_ids': [(6, 0, self.mine.ids)], 'company_id': self.mine.id})
        seen = Line.with_user(admin).with_context(active_test=False).search([('name', 'like', 'SF P7a')])
        self.assertIn(shared, seen)
        self.assertIn(own, seen)
        self.assertNotIn(theirs, seen)

    def test_t3_in_rule_model_claim_limits(self):
        if 'pb.expense.allowance' not in self.env:
            raise SkipTest('Yearly claim limits not installed')
        product = self.env['product.product'].create({'name': 'SF P7a taxi', 'can_be_expensed': True})
        Limit = self.env['pb.expense.allowance']
        own = Limit.create({'product_id': product.id, 'amount': 5, 'company_id': self.mine.id, 'year': 2031})
        theirs = Limit.create({'product_id': product.id, 'amount': 5, 'company_id': self.other.id, 'year': 2031})
        manager = _users(self.env, 'sf_p7a_t3_exp', 'hr_expense.group_hr_expense_manager')
        manager.write({'company_ids': [(6, 0, self.mine.ids)], 'company_id': self.mine.id})
        seen = Limit.with_user(manager).with_context(active_test=False).search([('product_id', '=', product.id)])
        self.assertEqual(seen, own)
        self.assertNotIn(theirs, seen)

    def test_t3b_lists_without_a_rule_narrow_in_the_page(self):
        # Per-diem policies have a company but no record rule: the page itself shows only shared
        # policies and the reader's own companies' (narrowing, never widening).
        lists = _block_after(_code(_src()), 'export const LISTS = ')
        body = _block_after(lists, 'perDiem: ormList(')
        self.assertIn('["|", ["company_id", "=", false], ["company_id", "in", activeCompanyIds()]]', body)
        if 'pb.trip.policy' in self.env:
            Policy = self.env['pb.trip.policy']
            theirs = Policy.create({'name': 'SF P7a their policy', 'company_id': self.other.id})
            own = Policy.create({'name': 'SF P7a own policy', 'company_id': self.mine.id})
            found = Policy.search(['|', ('company_id', '=', False), ('company_id', 'in', self.mine.ids),
                                   ('name', 'like', 'SF P7a')])
            self.assertIn(own, found)
            self.assertNotIn(theirs, found)

    def test_t3c_a_new_line_belongs_to_the_readers_company(self):
        lists = _block_after(_code(_src()), 'export const LISTS = ')
        for key in ('perDiem', 'goalYears', 'questions', 'claimLimits', 'comm'):
            self.assertIn('company_id: activeCompanyId()', _block_after(lists, '%s: ormList(' % key), key)
        self.assertIn('company_id: activeCompanyId()', _block_after(_code(_src()), 'function hiringLines(model, required, words) '))


@tagged('post_install', '-at_install')
class TestListsStatic(TransactionCase):
    """The steps and the shell: every P7a list is a real step, the big builders beside a list keep their
    Open button, and new lines that would change what people are paid start switched off."""

    def test_p7a_steps_and_kept_buttons(self):
        code = _code(_src())
        block = _block_after(code, 'export const INPLACE = ')
        for ref in ('announcements/comm_responsibles', 'pb_pay.action_pb_pay_band', 'hiring/hiring_criteria',
                    'hiring/hiring_bgv_lines', 'hiring/hiring_doc_lines', 'pb_business_trip.action_pb_trip_policy',
                    'pb_business_trip.action_pb_trip_expense_category',
                    'pb_expense_allowance.action_pb_expense_allowance', 'pb_goals.action_pb_goal_cycle',
                    'voice/voice_library'):
            self.assertIn('"%s": { kind: "list"' % ref, block)
        # P8b: the two lists are now TABS beside their builders (Group room, Tenants); the list spec is unchanged
        self.assertIn('{ id: "rates", card: "rates", spec: { kind: "list", list: "rates", card: "rates"', block)
        self.assertIn('{ id: "companies", card: "companies", spec: { kind: "list", list: "companies", card: "companies"',
                      block)
        studio = _pb_js('pb_settings', 'static/src/xml/settings_studio.xml')
        self.assertIn('t-foreach="keptCards(step)"', studio)
        self.assertIn('t-foreach="moreCards(step)"', studio)
        lists = _block_after(code, 'export const LISTS = ')
        # a per-diem policy and a claim limit start switched off (a rate or a limit of nothing changes pay)
        self.assertIn('active: false', _block_after(lists, 'perDiem: ormList('))
        self.assertIn('active: false', _block_after(lists, 'claimLimits: ormList('))
        # dates are the shell's date cells; a held pay band change says so instead of applying
        self.assertIn('type: "date"', lists)
        self.assertIn('if (answer && answer.held) {', code)

    def test_p7a_goal_year_dates_default_to_the_calendar_year(self):
        if 'pb.goal.cycle' not in self.env:
            raise SkipTest('Goals not installed')
        lists = _block_after(_code(_src()), 'export const LISTS = ')
        self.assertIn('date_start: `${year}-01-01`, date_end: `${year}-12-31`', lists)
        cycle = self.env['pb.goal.cycle'].create({'name': 'FY 2031', 'date_start': '2031-01-01', 'date_end': '2031-12-31'})
        self.assertEqual(cycle.state, 'draft')
        self.assertEqual(fields.Date.to_string(cycle.date_end), '2031-12-31')
