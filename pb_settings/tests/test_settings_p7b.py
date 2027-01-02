# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P7b — "everything in place", part 2b: choices, embeds and lists with a row panel.

The Settings page changes these through seams that already exist (the Learning screen's `settings_set`, the
claims pop-up's `action_save`, the calendar providers' `save_provider_configuration`, the support switch) or
through the ORM under the reader's own rights (young worker rules, announcement templates, journey checklists and
their steps, goal templates). The tests call the server the way the page does, as a real user (T1–T6), and read
the code back out of the file (T1, T2, T4, T8).
"""
import json
import re
from unittest import SkipTest

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged

from .test_settings import _code, _pb_js
from .test_settings_studio import _block_after

_JS = 'static/src/js/settings_inplace.js'
_XML = 'static/src/xml/settings_inplace.xml'
_SECRET = 'sf-p7b-calendar-secret-never-read-5521'

#: P7b list key -> its model (each adapter names exactly this model)
_LISTS = {
    'youngBands': 'pb.young.worker.band',
    'commTemplates': 'pb.hr.comm.template',
    'journeys': 'pb.journey.template',
    'goalTemplates': 'pb.goal.template',
}

#: model -> (groups that may change it, groups that may only look, values a writer writes)
_RIGHTS = [
    ('pb.young.worker.band', 'om_hr_payroll.group_hr_payroll_manager', 'om_hr_payroll.group_hr_payroll_user',
     {'max_hours_day': 7.5}),
    ('pb.young.worker.rule', 'om_hr_payroll.group_hr_payroll_manager', 'om_hr_payroll.group_hr_payroll_user',
     {'night_from': 21.5}),
    ('pb.hr.comm.template', 'pb_hr_comm.group_comm_user', None, {'subject': 'SF P7b subject'}),
    ('pb.journey.template', 'pb_lifecycle.group_lifecycle_admin', 'pb_lifecycle.group_lifecycle_user',
     {'note': 'SF P7b'}),
    ('pb.journey.template.step', 'pb_lifecycle.group_lifecycle_admin', 'pb_lifecycle.group_lifecycle_user',
     {'escalation_days': 9}),
    ('pb.goal.template', 'pb_goals.group_goals_user', None, {'kr_titles': 'One\nTwo'}),
]


def _src(rel=_JS):
    return _pb_js('pb_settings', rel)


def _users(env, login, groups):
    names = ['base.group_user'] + [g for g in (groups or '').split(',') if g]
    names = [g for g in names if env.ref(g, raise_if_not_found=False)]
    return new_test_user(env, login=login, groups=','.join(names))


@tagged('post_install', '-at_install')
class TestP7bRights(TransactionCase):
    """T1 — each list reads and writes only its own model under the reader's own rights; a reader without the
    right to change gets read-only rows (`has_access('write')`, what the page asks)."""

    def _record(self, model):
        Model = self.env[model].with_context(active_test=False)
        company = self.env.company
        found = Model.search([('company_id', 'in', [False, company.id])], limit=1)
        if found:
            return found
        if model == 'pb.young.worker.rule':
            return Model.create({'company_id': company.id})
        if model == 'pb.young.worker.band':
            rule = self._record('pb.young.worker.rule')
            return Model.create({'rule_id': rule.id, 'age_min': 0, 'age_max': 15})
        if model == 'pb.journey.template.step':
            return Model.create({'template_id': self._record('pb.journey.template').id, 'name': 'SF P7b step'})
        if model == 'pb.goal.template':
            return Model.create({'name': 'SF P7b', 'title': 'SF P7b', 'description': 'Why'})
        return Model.create({'name': 'SF P7b'})

    def test_t1_writers_write_readers_only_read(self):
        ran = 0
        for n, (model, writer_groups, reader_groups, values) in enumerate(_RIGHTS):
            if model not in self.env:
                continue
            with self.subTest(model=model):
                record = self._record(model)
                writer = _users(self.env, 'sf_p7b_w%s' % n, writer_groups)
                self.assertTrue(self.env[model].with_user(writer).browse().has_access('write'))
                record.with_user(writer).write(values)
                for key, value in values.items():
                    self.assertEqual(record[key], value)
                reader = _users(self.env, 'sf_p7b_r%s' % n, reader_groups)
                self.assertFalse(self.env[model].with_user(reader).browse().has_access('write'), model)
                with self.assertRaises(AccessError):
                    record.with_user(reader).write(values)
                ran += 1
        self.assertGreaterEqual(ran, 4, 'the list models are installed on the test database')

    def test_t1b_each_adapter_names_only_its_own_model(self):
        code = _code(_src())
        block = _block_after(code, 'export const LISTS = ')
        for key, model in _LISTS.items():
            body = _block_after(block, '%s: ormList(' % key)
            self.assertIn('model: "%s"' % model, body, key)
            # young worker bands are written through their rule (the rule's no-overlap check)
            own = {model, 'pb.young.worker.rule'} if key == 'youngBands' else {model}
            for verb, other in re.findall(r'orm\.(write|create|unlink)\(\s*"([\w.]+)"', body):
                self.assertIn(other, own, '%s: %s on %s' % (key, verb, other))
        self.assertIn('band_ids: [[1, row.id, YW_VALS(key, value)]]', _block_after(block, 'youngBands: ormList('))
        # the panels and the night window write their own models only
        cls = _block_after(code, 'export class SettingsInPlace extends Component ')
        written = set(re.findall(r'orm\.(?:write|create)\(\s*"([\w.]+)"', cls))
        self.assertEqual(written, {'pb.young.worker.rule', 'ir.attachment', 'pb.hr.comm.template',
                                   'pb.journey.template.step'}, written)
        called = set(re.findall(r'orm\.call\(\s*"([\w.]+)",\s*"(\w+)"', cls))
        self.assertLessEqual({m for m, _ in called}, {'pb.company.profile', 'pb.settings', 'pb.training',
                                                     'pb.shared.calendar', 'pb.tenancy', 'pb.leave.setup',
                                                     'pb.org.structure', 'pb.pay.bands'}, called)
        self.assertNotIn('sudo', code)
        self.assertNotIn('unlink', code)


@tagged('post_install', '-at_install')
class TestP7bArchive(TransactionCase):
    """T2 — archive is asked first and is never a delete; a poster is taken off, never deleted."""

    def test_t2_archive_asks_and_nothing_is_deleted(self):
        code = _code(_src())
        lists = _block_after(code, 'export const LISTS = ')
        for key in ('commTemplates', 'journeys', 'goalTemplates'):
            body = _block_after(lists, '%s: ormList(' % key)
            self.assertIn('onOff: true', body, key)
            self.assertIn('ON_COLUMN()', body, key)
        # young worker bands and journey steps have no `active`: no removal in place at all
        for key in ('youngBands',):
            self.assertNotIn('remove', _block_after(lists, '%s: ormList(' % key))
        cls = _block_after(code, 'export class SettingsInPlace extends Component ')
        poster = _block_after(cls, 'async removePoster(poster) ')
        self.assertLess(poster.index('this.props.studio.confirm'), poster.index('poster_ids'))
        self.assertIn('link(3)', poster)        # (3, id): taken off the template, the file stays
        # switching support access off asks first
        support = _block_after(cls, 'async saveSupport(on) ')
        self.assertLess(support.index('confirm'), support.index('support_set_allowed'))


@tagged('post_install', '-at_install')
class TestP7bCompanies(TransactionCase):
    """T3 — company scoping: the `'|'` record rule of announcement templates, and How claims are paid changes the
    reader's CURRENT company only."""

    def test_t3_templates_of_another_company_never_show(self):
        if 'pb.hr.comm.template' not in self.env:
            raise SkipTest('Announcements not installed')
        other = self.env['res.company'].create({'name': 'SF P7b other'})
        Template = self.env['pb.hr.comm.template']
        mine = Template.create({'name': 'SF P7b mine', 'company_id': self.env.company.id})
        shared = Template.create({'name': 'SF P7b shared', 'company_id': False})
        theirs = Template.create({'name': 'SF P7b theirs', 'company_id': other.id})
        user = _users(self.env, 'sf_p7b_comm', 'pb_hr_comm.group_comm_user')
        seen = Template.with_user(user).search([('name', 'like', 'SF P7b')])
        self.assertIn(mine, seen)
        self.assertIn(shared, seen)
        self.assertNotIn(theirs, seen)

    def test_t3b_claims_change_the_current_company_only(self):
        if 'pb.expense.pay.setup' not in self.env:
            raise SkipTest('Expense claims not installed')
        other = self.env['res.company'].create({'name': 'SF P7b other co'})
        manager = _users(self.env, 'sf_p7b_exp', 'hr_expense.group_hr_expense_manager')
        manager.company_ids = [(4, other.id)]
        before = other.pb_claims_paid_by
        answer = self.env['pb.settings'].with_user(manager).claims_pay_save({'paid_by': 'payrun'})
        self.assertEqual(answer['paid_by'], 'payrun')
        self.assertEqual(manager.company_id.pb_claims_paid_by, 'payrun')
        self.assertEqual(other.pb_claims_paid_by, before)


@tagged('post_install', '-at_install')
class TestP7bSecrets(TransactionCase):
    """T4 — the calendar client secret and any AI provider key never come back from a read."""

    def test_t4_calendar_secret_is_write_only(self):
        if 'pb.shared.calendar' not in self.env:
            raise SkipTest('Calendar not installed')
        admin = _users(self.env, 'sf_p7b_sys', 'base.group_system')
        Cal = self.env['pb.shared.calendar'].with_user(admin)
        try:
            rows = Cal.provider_configuration()
        except AccessError:
            raise SkipTest('calendar reader rule not met on this database')
        google = next(r for r in rows if r['key'] == 'google')
        saved = Cal.save_provider_configuration('google', {'client_id': 'sf-p7b-client', 'client_secret': _SECRET,
                                                           'paused': True}, google['revision'])
        self.assertTrue(saved['secret_saved'])
        for answer in (saved, Cal.provider_configuration()):
            self.assertNotIn(_SECRET, json.dumps(answer))
        # the step's facts never carry it either
        facts = self.env['pb.settings'].with_user(admin).step_facts(['calendars/calendars', 'calendars'])
        self.assertNotIn(_SECRET, json.dumps(facts, default=str))
        # a non-administrator is refused
        basic = _users(self.env, 'sf_p7b_cal_basic', '')
        with self.assertRaises(AccessError):
            self.env['pb.shared.calendar'].with_user(basic).provider_configuration()

    def test_t4b_ai_provider_key_is_never_read(self):
        if 'payroll.ai.config' not in self.env:
            raise SkipTest('PayAI not installed')
        Cfg = self.env['payroll.ai.config'].with_user(self.env.ref('base.user_admin'))
        Cfg.create({'provider_type': 'openai', 'purpose': 'insights', 'api_key': _SECRET, 'is_active': False})
        self.assertNotIn(_SECRET, json.dumps(Cfg.settings_connections('insights'), default=str))

    def test_t4c_the_client_never_asks_for_a_secret(self):
        code = _code(_src())
        cls = _block_after(code, 'export class SettingsInPlace extends Component ')
        # the secret is only ever SENT (client_secret in a save), never read from an answer
        self.assertNotRegex(cls, r'\.client_secret\b')
        self.assertNotIn('api_key', code)
        xml = _src(_XML)
        calendars = xml[xml.index("kind === 'calendars'"):xml.index("kind === 'about'")]
        self.assertIn('type="\'secret\'" isSet="p.secret_saved"', calendars)


@tagged('post_install', '-at_install')
class TestP7bGates(TransactionCase):
    """T5 — How claims are paid and the Learning switches refuse a user without the real gate."""

    def test_claims_list_follows_company_with_two_payment_forms(self):
        if 'pb.expense.pay.setup' not in self.env:
            raise SkipTest('Expense claims not installed')
        manager = _users(self.env, 'sf_p7b_claims_list', 'hr_expense.group_hr_expense_manager')
        settings = self.env['pb.settings'].with_user(manager)
        forms = settings.env['pb.expense.pay.setup'].create([{'paid_by': 'payrun'}, {'paid_by': 'finance'}])
        ref = 'pb_expense_payroll.action_pb_expense_pay_setup'
        # Save the older form last too. Neither creation order nor the last
        # form opened tells us which option the company is using.
        for form in (forms[0], forms[1], forms[0]):
            form.action_save()
            item = settings.claims_pay()
            self.assertEqual(item['paid_by'], form.paid_by)
            label = next(r['label'] for r in item['routes'] if r['value'] == item['paid_by'])
            self.assertEqual(settings.step_facts([ref])['facts'][ref][0]['value'], label)

    def test_t5_claims_pay_gate(self):
        if 'pb.expense.pay.setup' not in self.env:
            raise SkipTest('Expense claims not installed')
        basic = _users(self.env, 'sf_p7b_claims_basic', '')
        Settings = self.env['pb.settings'].with_user(basic)
        read = Settings.claims_pay()
        self.assertFalse(read['can_write'])
        with self.assertRaises(AccessError):
            Settings.claims_pay_save({'paid_by': 'payrun'})
        self.assertNotEqual(basic.company_id.pb_claims_paid_by, 'payrun')
        manager = _users(self.env, 'sf_p7b_claims_mgr', 'hr_expense.group_hr_expense_manager')
        Mgr = self.env['pb.settings'].with_user(manager)
        self.assertTrue(Mgr.claims_pay()['can_write'])
        # only its own two fields, a real route
        for bad in ({'company_id': 1}, {}, {'paid_by': 'cash'}):
            with self.assertRaises(ValidationError):
                Mgr.claims_pay_save(bad)
        if 'allow_over' in self.env['pb.expense.pay.setup']._fields:
            self.assertTrue(Mgr.claims_pay_save({'allow_over': True})['allow_over'])
            self.assertTrue(manager.company_id.pb_expense_allow_over)
            self.assertFalse(Mgr.claims_pay_save({'allow_over': False})['allow_over'])

    def test_t5b_learning_switches_head_of_training_only(self):
        if 'pb.training' not in self.env or not hasattr(self.env['pb.training'], 'settings_set'):
            raise SkipTest('Learning not installed')
        basic = _users(self.env, 'sf_p7b_learn_basic', '')
        with self.assertRaises(AccessError):
            self.env['pb.training'].with_user(basic).settings_set({'day1': True})
        head = _users(self.env, 'sf_p7b_learn_head', 'pb_training.group_training_admin')
        answer = self.env['pb.training'].with_user(head).settings_set({'manager_days': 4})
        self.assertEqual(answer['values']['manager_days'], 4)
        self.assertTrue(answer['can_write'])


@tagged('post_install', '-at_install')
class TestP7bPanels(TransactionCase):
    """T6 — Journey checklist steps save on the right checklist; a template's message is sanitised as the model's
    own field does."""

    def test_t6_steps_save_on_their_own_checklist(self):
        if 'pb.journey.template' not in self.env:
            raise SkipTest('Lifecycle not installed')
        admin = _users(self.env, 'sf_p7b_life', 'pb_lifecycle.group_lifecycle_admin')
        Template = self.env['pb.journey.template'].with_user(admin)
        a = Template.create({'name': 'SF P7b A'})
        b = Template.create({'name': 'SF P7b B'})
        Step = self.env['pb.journey.template.step'].with_user(admin)
        step = Step.create({'template_id': a.id, 'name': 'Laptop ready', 'sequence': 10})
        step.write({'offset_days': -3, 'escalation_days': 2, 'blocking_ff': True})
        self.assertEqual(a.step_ids, step)
        self.assertFalse(b.step_ids)
        self.assertEqual(a.step_count, 1)
        # the panel reads the steps of ITS checklist only
        rows = Step.search_read([('template_id', '=', a.id)], ['name'])
        self.assertEqual([r['name'] for r in rows], ['Laptop ready'])

    def test_t6b_message_is_sanitised(self):
        if 'pb.hr.comm.template' not in self.env:
            raise SkipTest('Announcements not installed')
        user = _users(self.env, 'sf_p7b_comm_w', 'pb_hr_comm.group_comm_user')
        tpl = self.env['pb.hr.comm.template'].with_user(user).create({'name': 'SF P7b message'})
        tpl.write({'body_html': '<p>Hello <b>team</b></p><script>alert(1)</script><img src="x" onerror="alert(2)">'})
        self.assertIn('<b>team</b>', tpl.body_html)
        self.assertNotIn('<script', tpl.body_html)
        self.assertNotIn('onerror', tpl.body_html)
        # a poster goes on and comes off; the file is kept
        poster = self.env['ir.attachment'].with_user(user).create({
            'name': 'poster.png', 'datas': 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA'
                                           '60e6kgAAAABJRU5ErkJggg==',
            'res_model': 'pb.hr.comm.template', 'res_id': tpl.id})
        tpl.write({'poster_ids': [(4, poster.id)]})
        self.assertEqual(tpl.poster_ids, poster)
        tpl.write({'poster_ids': [(3, poster.id)]})
        self.assertFalse(tpl.poster_ids)
        self.assertTrue(poster.exists())


    def test_t6c_young_worker_bands_never_overlap(self):
        if 'pb.young.worker.rule' not in self.env:
            raise SkipTest('Young worker rules not installed')
        manager = _users(self.env, 'sf_p7b_yw', 'om_hr_payroll.group_hr_payroll_manager')
        Rule = self.env['pb.young.worker.rule'].with_user(manager)
        rule = Rule.create({'company_id': manager.company_id.id, 'band_ids': [
            (0, 0, {'age_min': 0, 'age_max': 15}), (0, 0, {'age_min': 15, 'age_max': 18})]})
        first = rule.band_ids.sorted('age_min')[0]
        # the page writes a band through its rule, so the rule's own check runs
        with self.assertRaises(ValidationError):
            rule.write({'band_ids': [(1, first.id, {'age_max': 16})]})
        rule.write({'band_ids': [(1, first.id, {'max_hours_day': 3.5})]})
        self.assertEqual(first.max_hours_day, 3.5)


@tagged('post_install', '-at_install')
class TestP7bStatic(TransactionCase):
    """The embeds: shown as they are, with no back chip and no page header of their own inside Settings."""

    def test_embeds_hide_their_own_chrome(self):
        code = _code(_src())
        embed = _block_after(code, 'export class SettingsEmbed extends Component ')
        self.assertIn('breadcrumbs: []', embed)
        scss = _src('static/src/scss/settings_studio.scss')
        for rule in ('.pbsf-embed .pbtn-wn-head { display: none; }', '.pbsf-embed .pbcal > h1 { display: none; }'):
            self.assertIn(rule, scss)
        # the embedded components are found at run time, never imported (no dependency on their modules)
        for name in ('"pb_training_required_settings"', '"pb_tenancy_whats_new"', '"pb_tenancy_plan_usage"',
                     '"pb_settings_embed"'):
            self.assertIn(name, code)
        for module in ('pb_training', 'pb_tenancy', 'pb_hiring', 'pb_payroll_ai_insights'):
            self.assertNotIn('from "@%s/' % module, _src())
