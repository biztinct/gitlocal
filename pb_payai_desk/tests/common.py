# -*- coding: utf-8 -*-
"""One company, real approval routes, and people who may or may not see them.

Everything is asked with `with_user(...)`: a test's own environment is the
superuser, which the Desk refuses (PA12).
"""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import fields

from odoo.addons.biz_approval_workflow.tests.common import (
    ApprovalCase, build, role_step,
)
from odoo.addons.pb_payroll_ai_insights.tests.common import payai_group_ids

REQUEST = 'biz.approval.request'


def manager_step(key='boss', kind='approve', **who):
    return {'key': key, 'kind': kind, 'title': 'The manager',
            'who': dict({'mode': 'manager'}, **who), 'min_amount': 0, 'condition': None}


class FakeProvider:
    """Answers from a list; keeps every call it was given."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def is_available(self):
        return True

    def generate_json(self, messages, model=None, max_tokens=400):
        self.calls.append({'messages': messages, 'model': model, 'max_tokens': max_tokens})
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return {'text': answer if isinstance(answer, str) else json.dumps(answer),
                'tokens_in': 100, 'tokens_out': 20}

    @property
    def sent(self):
        return json.dumps([c['messages'] for c in self.calls], ensure_ascii=False)


class FakeConfig:
    """The connection that is on. The Desk's own settings are on the row."""
    provider_type = 'openai'
    model_name = 'gpt-6-luna'

    def __init__(self, provider):
        self.provider = provider

    def __bool__(self):
        return True

    def get_provider(self):
        return self.provider


def strings(value):
    """Every piece of text in an answer or a note, however deep."""
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, dict):
        return [t for v in value.values() for t in strings(v)]
    return [t for v in value for t in strings(v)] if isinstance(value, (list, tuple)) else []


class DeskHelp:
    """What both fixtures (approvals and leave) need."""

    def no_provider(self):
        """No test talks to a real provider, whatever the database holds."""
        self.registry_enter_test_mode()         # the count uses its own cursor
        Config = self.env['payroll.ai.config'].with_company(self.company)
        Config.search([('company_id', '=', self.company.id)]).unlink()
        self.settings = Config.create({'provider_type': 'openai', 'purpose': 'insights',
                                       'company_id': self.company.id, 'is_active': False})

    def ai(self, provider, **values):
        """A connection that answers, with these `desk_…` settings."""
        self.settings.write(dict({'desk_enabled': True, 'desk_model': 'gpt-6-luna',
                                  'desk_hard_model': False, 'desk_monthly_limit': 100}, **values))
        return patch.object(self.registry['payroll.ai.config'], '_desk_connection',
                            lambda model: FakeConfig(provider))

    def note(self, user, case_id):
        return self.desk(user)._support_note(case_id, user.id)

    def assertNothingOf(self, note, *answers):
        """No piece of the support note is anywhere in what a person gets."""
        self.assertTrue(note.get('reason') and note.get('fix_steps') and note.get('where'), note)
        for answer in answers:
            for text in strings(answer):
                for secret in strings(note):
                    self.assertNotIn(secret, text)


class DeskCase(DeskHelp, ApprovalCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        payai = payai_group_ids(cls.env)
        for user in (cls.preparer, cls.alice, cls.bob, cls.carol, cls.dave, cls.outsider,
                     cls.admin_user):
            user.group_ids = [(4, gid) for gid in payai]
        cls.hr = cls._user('desk_hr', 'Hanna Manager',
                           groups=['base.group_user', 'hr.group_hr_manager'])
        cls.hr.group_ids = [(4, gid) for gid in payai]
        # an ordinary employee officer: sees staff records, may not run approvals
        cls.officer = cls._user('desk_officer', 'Olga Officer',
                                groups=['base.group_user', 'hr.group_hr_user'])
        cls.portal = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Porter Portal', 'login': 'desk_portal', 'company_id': cls.company.id,
            'company_ids': [(6, 0, cls.company.ids)],
            'group_ids': [(6, 0, [cls.env.ref('base.group_portal').id])]})
        Employee = cls.env['hr.employee']
        cls.e_boss = Employee.create({'name': 'Marta Lindqvist', 'company_id': cls.company.id})
        cls.e_staff = Employee.create({
            'name': 'Preparer Pat', 'company_id': cls.company.id,
            'user_id': cls.preparer.id})

    def setUp(self):
        super().setUp()
        self.no_provider()

    # -------------------------------------------------------------- helpers
    def desk(self, user):
        return self.env['payai.desk'].with_user(user).with_company(user.company_id)

    def as_user(self, user):
        return self.desk(user).env

    def route(self, steps, **safeguards):
        flow, version = self.workflow(build(steps, safeguards=safeguards or None))
        self.bind(flow)
        return flow, version

    def sent(self, user=None, **kw):
        """A submitted request, as a record in the test's own environment."""
        return self.reload(self.submit(self.ask(user=user, **kw), user=user)['id'])

    def waiting(self, holder=None):
        """The plain case: one step, waiting for `holder`."""
        self.hold(self.role_approver, holder or self.bob)
        self.route([role_step('ok', 'approver', scope='company')])
        return self.sent()

    def skipped_manager(self):
        """The manager could not be asked, so the next step was."""
        self.hold(self.role_approver, self.bob)
        self.route([manager_step(kind='review', missing_manager='next'),
                    role_step('ok', 'approver', scope='company')])
        return self.sent()

    def age(self, request, days):
        """The active step started `days` days ago (the engine writes it)."""
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE biz_approval_request_step SET activated_at = %s "
            "WHERE request_id = %s AND status = 'active'",
            (fields.Datetime.now() - timedelta(days=days), request.id))
        self.env.invalidate_all()

    def look(self, user, record, model=None):
        return self.desk(user).rpc_look(model or record._name, record.id)

    def ask_desk(self, user, record, question='Why?'):
        look = self.look(user, record)
        self.assertTrue(look['ok'], look)
        return self.desk(user).rpc_ask(look['case_id'], question)

    def findings(self, user, record):
        """{code: finding} as this person gets them."""
        from ..desk import registry as R
        state, ctx = R.open_subject(self.as_user(user), user.id, record._name, record.id)
        self.assertEqual(state, 'ok')
        return {f['verdict']['code']: f for f in R.run_checks(ctx) if f['verdict']}
