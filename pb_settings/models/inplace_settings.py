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
"""
from odoo import api, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .outgoing_email import may_manage_email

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


class PbSettingsInPlace(models.AbstractModel):
    _inherit = 'pb.settings'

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
            'caps': caps(current) if current else caps(Ceiling.new({})),
            'defaults': caps(shared) if shared else caps(Ceiling.new({})),
        }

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
