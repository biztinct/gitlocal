# -*- coding: utf-8 -*-
"""SETTINGSFLOW P6 — settings changed right on the Settings page ("in place").

Ledger SF-R18: every setting is changed in the middle of the Settings page.
Most steps reuse a seam that already exists (`pb_save_section`, the company
page's `pb.company.profile`, the Kinds of leave and Jobs screens' own server
halves). Two steps need a small server answer of their own, and they live here:

  * Outgoing email — `email_sender()` / `email_sender_save(changes)`: the
    company's own sender, read and saved THROUGH the existing pop-up's wizard
    (`pb.company.mail.settings`), so its checks, its rights pair
    (`may_manage_email`) and its "new senders start switched off" rule are the
    same. The password is write-only: it is never read, never returned, never
    logged; a blank password keeps the saved one.
  * Overtime ceilings — `ot_ceiling()` / `ot_ceiling_save(changes)`: the caps
    of the CURRENT company (`pb.ot.ceiling`, owned by pb_hr_workforce, probed at
    run time so this module needs no dependency on it). Read and written under
    the reader's own rights (ledger SF-R8): an attendance officer reads, an
    attendance manager writes, anybody else gets nothing.
  * P7a: Companies — `company_list_save(company_id, changes)`: a company's name
    or country, under the reader's own rights (see the method for why a
    server half at all).
  * P7b: How claims are paid — `claims_pay()` / `claims_pay_save(changes)`:
    the current company's choice, read and saved THROUGH the existing pop-up's
    transient (`pb.expense.pay.setup`, owned by pb_expense_payroll, probed at run
    time), so its gate (`_pb_can_setup` + the reader's own companies, checked in
    its `action_save`) is the gate here too.
"""
import base64

from odoo import api, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .outgoing_email import may_manage_email
from .business_mail import excluded_addresses, set_excluded_addresses

#: browser key -> the wizard's field. Anything else is refused.
SENDER_FIELDS = {
    'host': 'smtp_host',
    'port': 'smtp_port',
    'security': 'smtp_encryption',
    'user': 'smtp_user',
    'password': 'smtp_pass',
    'from': 'from_filter',
    'on': 'enabled',
}

#: The overtime caps this page shows, in order (field names of `pb.ot.ceiling`).
OT_FIELDS = ('daily_cap', 'weekly_cap', 'biweekly_cap', 'monthly_cap', 'annual_cap', 'annual_cap_special')
#: Hours a cap can physically hold (a day has 24 hours, a week 168, a fortnight 336).
OT_MAX = {'daily_cap': 24.0, 'weekly_cap': 168.0, 'biweekly_cap': 336.0}

#: SETTINGSFLOW P7a — what the Companies list may change on a company.
COMPANY_LIST_FIELDS = ('name', 'country_id')

#: SETTINGSFLOW P7b — what "How claims are paid" may change (fields of `pb.expense.pay.setup`).
CLAIMS_PAY_FIELDS = ('paid_by', 'allow_over')


class PbSettingsInPlace(models.AbstractModel):
    _inherit = 'pb.settings'

    # The employee website is optional. Keep its settings separate from the
    # company editor's whitelist: only workspace administrators may save them.
    def _phone_site(self):
        if 'website' not in self.env or 'pbme_app_name' not in self.env['res.company']._fields:
            return False
        # Match the employee site's domain. Never accept website_id or the
        # selected company from the caller's RPC context.
        site = self.env['website'].with_context({}, allowed_company_ids=[]).get_current_website().sudo()
        return site.with_company(site.company_id)

    def _phone_app(self):
        if not self._is_workspace_admin(self.env.user):
            return False
        site = self._phone_site()
        if not site:
            return False
        company = site.company_id
        multiple = company.with_context(active_test=False).search_count([], limit=2) > 1
        return {
            'name': company.pbme_app_name or '',
            'preview': site._pbme_app_brand()['touch'],
            'custom_icon': bool(company.pbme_app_icon),
            'note': self.env._("This is used for %s, the company of your employee website.", company.name)
                    if multiple else '',
        }

    @api.model
    def save_phone_app(self, field, value):
        self._require_system()  # Tenant administrator or system administrator.
        site = self._phone_site()
        if not site:
            raise UserError(self.env._("The employee website is not available."))
        if field == 'name' and isinstance(value, str):
            changes = {'pbme_app_name': value.strip() or False}
        elif field == 'icon':
            picture = self.env['pb.company.profile']._image('logo', value)
            if picture and not base64.b64decode(picture).startswith((b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff')):
                raise UserError(self.env._("Choose a PNG or JPG picture."))
            changes = {'pbme_app_icon': picture}
        else:
            raise UserError(self.env._("Check the name and picture and try again."))
        site.company_id.sudo().write(changes)
        return self._phone_app()

    # ------------------------------------------------------------ Outgoing email
    def _email_guard(self):
        if not may_manage_email(self.env):
            raise AccessError(self.env._('Only a Tenant Administrator or Platform Administrator can configure outgoing email.'))

    @api.model
    def email_sender(self):
        """This company's own sender, as the Settings step draws it.

        `{exists, on, host, port, security, user, from, password_set, company}` —
        never the password itself.
        """
        self._email_guard()
        Wizard = self.env['pb.company.mail.settings']
        values = Wizard.default_get(list(Wizard._fields))
        company = self.env.user.company_id.sudo()
        return {
            'excluded': ', '.join(sorted(excluded_addresses(company))),
            'exists': bool(company.pb_outgoing_mail_server_id),
            'on': bool(values.get('enabled')),
            'host': values.get('smtp_host') or '',
            'port': values.get('smtp_port') or 465,
            'security': values.get('smtp_encryption') or 'ssl',
            'user': values.get('smtp_user') or '',
            'from': values.get('from_filter') or '',
            'password_set': bool(values.get('password_saved')),
            'company': company.name or '',
        }

    @api.model
    def email_sender_save(self, changes):
        """Save some of the sender's fields (a new sender: all of them at once).

        Goes through the pop-up's own wizard (`action_save`), so every check it
        makes is made here too. Returns `email_sender()` after the save.
        """
        self._email_guard()
        if isinstance(changes, dict) and set(changes) == {'excluded'}:
            set_excluded_addresses(self.env.user.company_id.sudo(), changes['excluded'])
            return self.email_sender()
        if not isinstance(changes, dict) or not changes or not set(changes) <= set(SENDER_FIELDS):
            raise ValidationError(self.env._("This field does not belong to the outgoing email settings."))
        Wizard = self.env['pb.company.mail.settings']
        values = Wizard.default_get(list(Wizard._fields))
        values.pop('smtp_pass', None)
        for key, value in changes.items():
            field = SENDER_FIELDS[key]
            if key == 'password':
                # write-only: a blank password keeps the saved one
                if isinstance(value, str) and value.strip():
                    values[field] = value.strip()
                continue
            if key == 'port':
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    raise ValidationError(self.env._("Type the port as a number, for example 465."))
            elif key == 'on':
                value = bool(value)
            elif isinstance(value, str):
                value = value.strip()
            values[field] = value
        wizard = Wizard.create(values)
        try:
            wizard.action_save()
        finally:
            # the password never stays on a record, even a transient one
            wizard.smtp_pass = False
        return self.email_sender()

    # ------------------------------------------------------------ Overtime ceilings
    def _ot_model(self):
        if 'pb.ot.ceiling' not in self.env:
            raise UserError(self.env._("Overtime ceilings are not installed here."))
        return self.env['pb.ot.ceiling']

    def _ot_rows(self, Ceiling, company):
        base = [('active', '=', True)]
        own = Ceiling.search(base + [('company_id', '=', company.id)], limit=1)
        shared = Ceiling.search(base + [('company_id', '=', False)], limit=1)
        return own, shared

    @api.model
    def ot_ceiling(self):
        """The overtime caps that apply to the current company.

        `{company, own, can_write, caps: {field: hours}, defaults: {field: hours}}`.
        `own` = this company has caps of its own; otherwise the shared caps
        apply. `defaults` are the shared caps, shown beside each field. Read
        under the reader's own rights: no right to read = AccessError.
        """
        Ceiling = self._ot_model()
        Ceiling.check_access('read')
        company = self.env.company
        own, shared = self._ot_rows(Ceiling, company)
        current = own or shared
        try:
            Ceiling.check_access('write')
            can_write = True
        except AccessError:
            can_write = False

        def caps(row):
            return {name: (row[name] if row else 0.0) or 0.0 for name in OT_FIELDS}
        return {
            'company': company.name or '',
            'own': bool(own),
            'can_write': can_write,
            'plans': company.sudo().pb_ot_plans or {},
            'teams': self.env['hr.department'].sudo().search_read(
                [('company_id', '=', company.id)], ['name'], order='name'),
            'caps': caps(current) if current else caps(Ceiling.new({})),
            'defaults': caps(shared) if shared else caps(Ceiling.new({})),
        }

    @api.model
    def save_ot_checks(self, team, checks):
        self._ot_model().check_access('write')
        self.env['pb.ot.desk']._require_manager()
        company = self.env.company
        if team != 'all' and not self.env['hr.department'].sudo().search_count([
                ('company_id', '=', company.id), ('id', '=', int(team))]):
            raise ValidationError(self.env._('Choose a team in this company.'))
        keys = {'consent', 'manager', 'reference', 'timesheet'}
        if checks is not False and (not isinstance(checks, dict) or set(checks) != keys or
                                    not all(type(v) is bool for v in checks.values())):
            raise ValidationError(self.env._('Check each choice and try again.'))
        self.env.cr.execute('SELECT id FROM res_company WHERE id=%s FOR UPDATE', [company.id])
        company = company.sudo()
        company.invalidate_recordset(['pb_ot_plans'])
        plans = dict(company.pb_ot_plans or {})
        if checks is False:
            plans.pop(team, None)
        else:
            plans[team] = checks
        company.pb_ot_plans = plans
        return self.ot_ceiling()

    @api.model
    def ot_ceiling_save(self, changes):
        """Save caps for the CURRENT company only.

        The first change makes this company a row of its own, copied from the
        shared caps, so no other company moves. Hours: 0 or more (0 = not
        limited), and no more than the period holds.
        """
        Ceiling = self._ot_model()
        if not isinstance(changes, dict) or not changes or not set(changes) <= set(OT_FIELDS):
            raise ValidationError(self.env._("This field does not belong to the overtime ceilings."))
        clean = {}
        for name, value in changes.items():
            try:
                hours = float(value)
            except (TypeError, ValueError):
                raise ValidationError(self.env._("Type a number of hours, 0 or more."))
            if hours < 0:
                raise ValidationError(self.env._("Type a number of hours, 0 or more."))
            if name in OT_MAX and hours > OT_MAX[name]:
                raise ValidationError(self.env._("That is more hours than the period has (%s at most).",
                                                 '{:g}'.format(OT_MAX[name])))
            clean[name] = hours
        company = self.env.company
        own, shared = self._ot_rows(Ceiling, company)
        if own:
            own.write(clean)
        else:
            defaults = Ceiling.default_get(list(OT_FIELDS))
            start = {name: (shared[name] if shared else defaults.get(name)) or 0.0 for name in OT_FIELDS}
            start.update(clean)
            Ceiling.create(dict(start, company_id=company.id,
                                name=self.env._("Overtime ceilings · %s", company.name)))
        return self.ot_ceiling()

    # ------------------------------------------------------------ P7a: Companies & Tenants › Companies
    @api.model
    def company_list_save(self, company_id, changes):
        """One company's name or country, from the Companies list (platform only).

        The list READS `res.company` through the ORM; its writes come through
        here only because the web client reloads the whole page after any
        `res.company` write it sees itself (`reload_company_service`, ledger
        SF53), which would swallow the "Saved" mark and the Undo toast. Written
        under the reader's OWN rights — no sudo: the access list decides.
        Returns the fresh row `{id, name, country_id, currency}`.
        """
        if not isinstance(changes, dict) or not changes or not set(changes) <= set(COMPANY_LIST_FIELDS):
            raise ValidationError(self.env._("Only a company's name and country are changed here."))
        values = {}
        if 'name' in changes:
            name = str(changes['name'] or '').strip()
            if not name:
                raise ValidationError(self.env._("A company needs a name."))
            values['name'] = name
        if 'country_id' in changes:
            values['country_id'] = int(changes['country_id'] or 0) or False
        company = self.env['res.company'].browse(int(company_id or 0)).exists()
        if not company:
            raise UserError(self.env._("That company is not there any more."))
        company.write(values)
        return {'id': company.id, 'name': company.name or '', 'country_id': company.country_id.id or 0,
                'currency': company.currency_id.name or ''}

    # ------------------------------------------------------------ P7b: Expenses › How claims are paid
    def _claims_setup(self):
        if 'pb.expense.pay.setup' not in self.env:
            raise UserError(self.env._("Expense claims are not installed here."))
        return self.env['pb.expense.pay.setup']

    @api.model
    def claims_pay(self):
        """The current company's "How claims are paid", as the Settings step draws it.

        `{company, can_write, paid_by, routes: [{value, label}], has_allow_over, allow_over,
        changed_words, waiting_words}`. The values are the pop-up's own defaults (the
        company's fields); `can_write` is the pop-up's own gate (`_pb_can_setup`).

        A caller the pop-up's own access list refuses (a portal or public user:
        the list grants internal users only) gets an AccessError before
        anything is worked out — the step then goes back to facts + Open. The
        answer names the claims waiting for the pay run and who last changed
        the choice, so it is never given to somebody who could not open the
        pop-up.
        """
        Setup = self._claims_setup()
        Setup.check_access('create')
        values = Setup.default_get(list(Setup._fields))
        # the pop-up's own words ("Last changed by …", "2 approved claims … stay that way")
        draft = Setup.new({'paid_by': values.get('paid_by') or 'finance'})
        routes = Setup._fields['paid_by']._description_selection(self.env)
        has_over = 'allow_over' in Setup._fields
        return {
            'company': self.env.company.name or '',
            'can_write': bool(Setup._pb_can_setup()),
            'paid_by': values.get('paid_by') or 'finance',
            'routes': [{'value': value, 'label': label} for value, label in routes],
            'has_allow_over': has_over,
            'allow_over': bool(values.get('allow_over')) if has_over else False,
            'changed_words': draft.changed_words or '',
            'waiting_words': draft.waiting_words or '',
        }

    @api.model
    def claims_pay_save(self, changes):
        """Save the current company's choice through the pop-up's own `action_save`.

        Only `paid_by` and `allow_over`; the other one keeps its current value. The
        pop-up's gate refuses anybody who may not choose (an AccessError, in its own
        words). Returns `claims_pay()` after the save.
        """
        Setup = self._claims_setup()
        allowed = set(CLAIMS_PAY_FIELDS) if 'allow_over' in Setup._fields else {'paid_by'}
        if not isinstance(changes, dict) or not changes or not set(changes) <= allowed:
            raise ValidationError(self.env._("This field does not belong to how claims are paid."))
        values = {key: value for key, value in Setup.default_get(list(Setup._fields)).items() if key in allowed}
        if 'paid_by' in changes:
            routes = dict(Setup._fields['paid_by']._description_selection(self.env))
            if changes['paid_by'] not in routes:
                raise ValidationError(self.env._("Choose how approved claims are paid."))
            values['paid_by'] = changes['paid_by']
        if 'allow_over' in changes:
            values['allow_over'] = bool(changes['allow_over'])
        Setup.create(values).action_save()
        return self.claims_pay()
