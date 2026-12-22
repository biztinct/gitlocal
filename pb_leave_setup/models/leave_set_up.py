# -*- coding: utf-8 -*-
"""LEAVESETUP P2 — the Leave set-up page's server half.
(P3: steps 3–5 in full, the shared-kind confirm, a new company on its paths.)

One page, five steps (Kinds of leave · Who approves · Allowance and pay ·
Holidays · Check and finish). Everything here is for `self.env.company`: a
company id from the client is never trusted. Every public method passes the
screen's own gate first (`_require_read` / `_require_write`, the same gates
as the Kinds of leave screen; switching a company onto its approval paths
also needs a Time off administrator or a settings administrator), then reads
and writes under sudo. Errors are `UserError` sentences a person can act on.

ONE EDITOR (LS2). Who approves a kind of leave is written here as the kind's
approval path (`pb.leave.path.use`); `leave_validation_type` follows through
P1's mirror and is never written from this screen.

The example ("Try an example") is a read: it builds an UNSAVED leave
(`hr.leave.new`) and asks it the same questions the route asks a real one
(`_lp_effective_path`, `_lp_step_status`, `_lp_facts`, `_approval_slot_uids`,
`_leave_over_cutoff`). Nothing is created, nothing is sent.
"""
import logging
import math
from datetime import date, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain
from odoo.tools.misc import format_date

from odoo.addons.biz_approval_workflow.models import definition as D

from .leave_path import (
    MAX_STEPS, READY_KEYS, READY_NAMES, RELATIVE_KINDS, ROLE_KINDS,
    VALIDATION_TO_READY, unit_live, unit_name,
)

_logger = logging.getLogger(__name__)

#: Switching a company onto its approval paths (and back) needs one of these,
#: on top of the right to change kinds of leave.
ADOPT_GROUPS = ('hr_holidays.group_hr_holidays_manager', 'base.group_system')
#: The four company switches of the "Extra checks" card, and nothing else.
EXTRAS = {
    'long_on': 'pb_lp_long_on',
    'long_days': 'pb_lp_long_days',
    'unpaid_on': 'pb_lp_unpaid_on',
    'payrun_on': 'pb_lp_payrun_on',
}
STEP_KINDS = ('manager', 'manager2', 'head', 'hr', 'payroll', 'person',
              'role', 'people')
#: The two teams a path may ask, as People & backups names them.
TEAM_ROLES = {'hr': 'hr_lead', 'payroll': 'payroll_mgr'}
READY_ORDER = {key: index for index, (key, _label) in enumerate(READY_KEYS)}
#: The values a kind's old "who approves it" can hold.
VALIDATION_VALUES = ('hr', 'manager', 'both', 'no_validation')
MAX_EXAMPLE_DAYS = 366


class PbLeaveSetUp(models.AbstractModel):
    _inherit = 'pb.leave.setup'

    # ================================================================ gates
    @api.model
    def _ls_can_adopt(self):
        user = self.env.user
        return bool(self.env.su or user._is_admin() or self._holds(ADOPT_GROUPS))

    @api.model
    def _ls_require_adopt(self):
        self._require_write()
        if not self._ls_can_adopt():
            raise AccessError(_(
                "Only a Time off administrator can switch leave to approval "
                "paths."))

    @api.model
    def _ls_company(self):
        return self.env.company.sudo()

    @api.model
    def _ls_kind_domain(self, company):
        """The kinds this page lists: the company's own and the shared ones,
        for the countries the customer works in (the Kinds of leave list's
        own rule, LV1)."""
        return Domain.AND([
            ['|', ('company_id', '=', False), ('company_id', '=', company.id)],
            self._home_domain()])

    @api.model
    def _ls_kind(self, kind_id, company):
        try:
            kind_id = int(kind_id or 0)
        except (TypeError, ValueError):
            kind_id = 0
        kind = self._Kind().search([
            ('id', '=', kind_id), '|', ('company_id', '=', False),
            ('company_id', '=', company.id)], limit=1)
        if not kind:
            raise UserError(_('This kind of leave could not be found.'))
        return kind

    @api.model
    def _ls_path(self, path_id, company):
        try:
            path_id = int(path_id or 0)
        except (TypeError, ValueError):
            path_id = 0
        path = self.env['pb.leave.path'].sudo().search([
            ('id', '=', path_id), ('company_id', '=', company.id)], limit=1)
        if not path:
            raise UserError(_("That path is no longer in use."))
        return path

    @api.model
    def _ls_uses(self, company):
        return self.env['pb.leave.path.use'].sudo().search([
            ('company_id', '=', company.id)])

    @api.model
    def _ls_main(self, kind, company):
        return self.env['pb.leave.path.use'].sudo().search([
            ('company_id', '=', company.id), ('leave_type_id', '=', kind.id),
            ('unit_key', '=', False)], limit=1)

    @staticmethod
    def _ls_words(exc):
        return (exc.args and exc.args[0]) or str(exc)

    # ================================================================ words
    @api.model
    def _ls_step_labels(self):
        return dict(self.env['pb.leave.path.step']._fields['kind']
                    ._description_selection(self.env))

    @api.model
    def _ls_division_word(self):
        """What the Group screen calls a division (the built-in grouping's
        name, in the reader's language while nobody has renamed it)."""
        Grouping = self.env.get('pb.grouping')
        if Grouping is not None:
            builtin = Grouping.sudo().with_context(active_test=False).search(
                [('kind', '=', 'division')], limit=1)
            if builtin:
                return builtin._display_name_for_screen()
        return _('Part of the business')

    @api.model
    def _ls_user(self, user):
        return {'id': user.id, 'name': user.name or ''} if user else False

    @api.model
    def _ls_unit(self, key, grouping):
        """LEAVEPICK — a unit of any grouping, as the screen shows it. `id`
        is the division's id for the built-in grouping (older readers)."""
        if not key:
            return False
        kind, _sep, ident = key.partition(':')
        return {'key': key, 'name': unit_name(self.env, key),
                'id': int(ident) if kind == 'division' and ident.isdigit()
                else 0,
                'grouping_id': grouping.id or 0,
                'grouping': grouping._display_name_for_screen()
                if grouping else '',
                'live': unit_live(self.env, key)}

    @api.model
    def _ls_step_dict(self, step, labels):
        lang = self.env.lang or 'en_US'
        if step.kind == 'person' and step.user_id:
            label = step.user_id.name
        elif step.kind in ROLE_KINDS or step.kind == 'people':
            label = step._lp_title(lang=lang)
        else:
            label = labels.get(step.kind, '')
        return {
            'id': step.id,
            'kind': step.kind,
            'label': label,
            'user': self._ls_user(step.user_id),
            'standin': self._ls_user(step.standin_user_id),
            'role_id': step.role_id.id or 0,
            'grouping_id': step.grouping_id.id or 0,
            'users': [self._ls_user(u) for u in step.user_ids.sorted('name')],
            'all_must': bool(step.all_must),
            'tell_only': bool(step.tell_only),
        }

    @api.model
    def _ls_path_dict(self, path, labels):
        steps = [self._ls_step_dict(step, labels) for step in
                 path.step_ids.sorted(lambda s: (s.sequence, s.id))]
        return {
            'id': path.id,
            'name': path.name or '',
            'ready_key': path.ready_key or False,
            'own': not path.ready_key,
            'division': self._ls_unit(path.unit_key, path.grouping_id),
            'steps': steps,
        }

    @api.model
    def _ls_groupings(self):
        """LEAVEPICK — every grouping in use (Settings › Group), with its
        units, for "For which part of the business" and for "for the
        person's …" on a team or responsibility step. While groupings are
        switched off only the built-in one is offered for a path, and none for
        a step (the Approvals picker's own rule)."""
        Grouping = self.env.get('pb.grouping')
        if Grouping is None:
            return []
        from odoo.addons.pb_group.models.pb_grouping import groupings_on
        on = groupings_on(self.env)
        out = []
        for grouping in Grouping.sudo().search(
                [('state', '=', 'live')], order='sequence, id'):
            if not on and grouping.kind != 'division':
                continue
            out.append({
                'id': grouping.id,
                'name': grouping._display_name_for_screen(),
                'phrase': grouping._route_phrase() or '',
                'builtin': grouping.kind == 'division',
                'for_steps': on,
                'units': [{'key': u['key'], 'name': u['label'],
                           'people': u.get('people', 0)}
                          for u in grouping.scope_options()],
            })
        return out

    @api.model
    def _ls_roles(self):
        """The responsibilities "Somebody's responsibility" may name — every
        one People & backups lists, except the two teams that have their own
        step."""
        Role = self.env.get('biz.approval.role')
        if Role is None:
            return []
        return [{'id': role.id, 'key': role.key, 'name': role.name or '',
                 'pool': bool(role.is_pool)}
                for role in Role.sudo().search([], order='sequence, id')
                if role.key not in ('hr_lead', 'payroll_mgr')]

    # ================================================================ seats
    @api.model
    def _ls_seats(self, company):
        """Who the HR team and the payroll team are today (`hr_lead`,
        `payroll_mgr`, company-wide): active internal logins only."""
        out = {'hr': self.env['res.users'], 'payroll': self.env['res.users']}
        Resp = self.env.get('biz.approval.responsibility')
        if Resp is None:
            return out
        # what `resolve(company, role, [''])` answers, for both roles in one
        # read: the company-wide row that covers today
        today = fields.Date.context_today(self)
        rows = Resp.sudo().search([
            ('company_id', '=', company.id), ('scope_key', '=', ''),
            ('role_key', 'in', ('hr_lead', 'payroll_mgr')),
            ('active', '=', True)]).filtered(lambda r: r._covers(today))
        for key, team in (('hr_lead', 'hr'), ('payroll_mgr', 'payroll')):
            row = rows.filtered(lambda r: r.role_key == key)[:1]
            if row:
                out[team] = row._members().filtered(
                    lambda u: u.active and not u.share)
        return out

    @api.model
    def _ls_people_door(self):
        """May this reader open People & backups (the Matrix's own gate)?"""
        Matrix = self.env.get('pb.approval.matrix')
        return bool(Matrix is not None and Matrix._can_config())

    @api.model
    def get_people_action(self, role_key='hr_lead'):
        """People & backups on the Approvals page, on one team (`hr_lead` or
        `payroll_mgr`), for a reader who may open it; else False. Read when
        the link is pressed."""
        self._require_read()
        if not self._ls_people_door():
            return False
        try:
            action = self.env['ir.actions.actions']._for_xml_id(
                'pb_approval_config.action_pb_approval_matrix')
        except ValueError:
            return False
        Role = self.env.get('biz.approval.role')
        if role_key not in TEAM_ROLES.values() and not (
                Role is not None and Role.sudo().search_count(
                    [('key', '=', role_key or '')], limit=1)):
            role_key = 'hr_lead'
        action['params'] = {'tab': 'people', 'role_key': role_key}
        return action

    # =========================================================== the old route
    @api.model
    def _ls_never(self, condition):
        """Can a condition on the kind's old "who approves it" never be true?
        (The builder defect, FACTS §1.3 / LS-G11: `validation_type eq ''`.)"""
        if not condition or condition.get('fact') != 'validation_type':
            return False
        op, value = condition.get('op'), condition.get('value')
        values = set(value if isinstance(value, (list, tuple)) else [value])
        valid = set(VALIDATION_VALUES)
        if op in ('eq', 'in'):
            return not (values & valid)
        if op in ('ne', 'not_in'):
            return valid <= values
        return False

    @api.model
    def _ls_condition_words(self, condition, labels):
        if not condition:
            return ''
        if condition.get('fact') == 'validation_type':
            value = condition.get('value')
            values = value if isinstance(value, (list, tuple)) else [value]
            names = [labels.get(v, v) for v in values if v in labels]
            if condition.get('op') in ('eq', 'in') and names:
                return _('when the kind says "%s"', '", "'.join(names))
            return _('when the kind says so')
        return _('only sometimes')

    @api.model
    def _ls_legacy(self, company):
        """What decides who approves leave today, in sentences (the
        company's own leave route, not the paths)."""
        workflow = company._lp_legacy_workflow()
        if not workflow or not company._lp_engine_managed():
            return {'state': 'none', 'lines': [_(
                "Nothing is set up under Approvals for leave: each kind's "
                "own \"who approves it\" decides.")]}
        version = workflow.published_version_id
        steps = D.normalise(version.definition)['steps'] if version else []
        if any(step.get('kind') == 'fast' for step in steps) or not steps:
            return {'state': 'off', 'lines': [_(
                "Leave is approved at once: nobody is asked.")]}
        state = 'default' if company._lp_legacy_is_default() else 'custom'
        # the kind's old answer, named as its ready-made path ("Manager only")
        lang = self.env.lang or 'en_US'
        sel = {value: READY_NAMES[ready]._translate(lang)
               for value, ready in VALIDATION_TO_READY.items()}
        lines, live = [], 0
        for number, step in enumerate(
                [s for s in steps if s.get('kind') != 'notify'], start=1):
            who = step.get('title') or _('A step')
            if self._ls_never(step.get('condition')):
                lines.append(_(
                    "%(n)s. %(who)s: nobody is asked: the step's rule can "
                    "never be true.", n=number, who=who))
                continue
            live += 1
            when = self._ls_condition_words(step.get('condition'), sel)
            lines.append(_('%(n)s. %(who)s, %(when)s', n=number, who=who,
                           when=when) if when
                         else _('%(n)s. %(who)s', n=number, who=who))
        if not live:
            lines.append(_("So every request is approved at once today."))
        return {'state': state, 'lines': lines}

    # ================================================================ board
    @api.model
    def get_set_up(self):
        """Everything the page draws, in one call."""
        self._require_read()
        company = self._ls_company()
        labels = self._ls_step_labels()
        Path = self.env['pb.leave.path'].sudo()
        kinds = self._Kind().search(self._ls_kind_domain(company),
                                    order='name, id')
        kind_ids = set(kinds.ids)
        paths = Path.search([('company_id', '=', company.id)])
        uses = self._ls_uses(company)
        if len(paths.filtered('ready_key')) < len(READY_KEYS) or kind_ids - set(
                uses.filtered(lambda u: not u.unit_key).leave_type_id.ids):
            # a new company or kind with no path yet (P1 seeds it; idempotent)
            company._lp_ensure_company()
            paths = Path.search([('company_id', '=', company.id)])
            uses = self._ls_uses(company)
        paths = paths.sorted(
            lambda p: (0 if p.ready_key else 1,
                       READY_ORDER.get(p.ready_key, 0), p.sequence, p.id))
        uses = uses.filtered(lambda u: u.leave_type_id.id in kind_ids)
        main, exceptions = {}, {}
        for use in uses:
            if use.unit_key:
                exceptions.setdefault(use.leave_type_id.id, []).append(use)
            else:
                main[use.leave_type_id.id] = use.path_id.id
        shared = self.env['res.company'].sudo().search_count([]) > 1
        seats = self._ls_seats(company)
        path_rows = []
        for path in paths:
            row = self._ls_path_dict(path, labels)
            row['kinds'] = [k for k, p in main.items() if p == path.id]
            row['exceptions'] = [
                {'use_id': u.id, 'kind_id': u.leave_type_id.id}
                for rows in exceptions.values() for u in rows
                if u.path_id == path]
            row['warn'] = self._ls_path_warnings(path, seats, company)
            path_rows.append(row)
        TO = self.env['pb.timeoff'].sudo()
        kind_rows = [{
            'id': kind.id,
            'name': kind.name or '',
            'active': bool(kind.active),
            'country': TO._type_country(kind),
            'main_path_id': main.get(kind.id, False),
            'exceptions': [{'use_id': u.id,
                            'division': self._ls_unit(u.unit_key,
                                                      u.grouping_id),
                            'path_id': u.path_id.id}
                           for u in exceptions.get(kind.id, [])],
            'shared': bool(shared and not kind.company_id),
            'pay_open': bool(kind.active and not kind.pb_policy_category and (
                kind.pb_pay_treatment == 'unconfigured'
                or kind.pb_pay_funding == 'unconfigured')),
        } for kind in kinds]
        divisions = self.env['pb.division'].sudo().search([])
        adopted = bool(company.pb_lp_adopted)
        out = {
            'company': {'id': company.id, 'name': company.name or ''},
            'adopted': adopted,
            'can_write': self._can_write(),
            'can_adopt': self._can_write() and self._ls_can_adopt(),
            'paths': path_rows,
            'kinds': kind_rows,
            'divisions': [{'id': d.id, 'name': d.name or ''}
                          for d in divisions],
            'division_word': self._ls_division_word(),
            # LEAVEPICK: every grouping and every responsibility
            'groupings': self._ls_groupings(),
            'roles': self._ls_roles(),
            'step_kinds': [{'key': key, 'label': labels.get(key, '')}
                           for key in STEP_KINDS],
            'extras': {'long_on': bool(company.pb_lp_long_on),
                       'long_days': company.pb_lp_long_days or 10,
                       'unpaid_on': bool(company.pb_lp_unpaid_on),
                       'payrun_on': bool(company.pb_lp_payrun_on)},
            'seats': {key: users.mapped('name')
                      for key, users in seats.items()},
            'people_door': self._ls_people_door(),
            # P3 (C4): what decides today, while it still does (an adopted
            # company's old route decides nothing; ~10 queries saved)
            'legacy': (self._ls_legacy(company) if not adopted
                       else {'state': 'adopted', 'lines': []}),
            'allowance': self._ls_allowance(company, kind_rows),
            'holidays': self._ls_holidays(company),
        }
        out['in_use'] = self._ls_in_use(kind_rows)
        # LEAVEUNIFY: how people ask (per policy) and requests that need HR
        out['rules'] = self._ls_rules_summary(company)
        out['checks'] = self._ls_checks(company, out, paths, seats, divisions)
        out['steps'] = self._ls_steps(out)
        # P3 §A3: finished = nothing left to fix; the counts of its one line
        out['finished'] = not any(c['level'] == 'fix' for c in out['checks'])
        out['summary'] = {
            'kinds_on': sum(1 for k in kind_rows if k['active']),
            'paths_in_use': len(out['in_use']),
            'countries': sum(1 for c in out['holidays']['countries']
                             if c['count']),
        }
        return out

    @staticmethod
    def _ls_in_use(kind_rows):
        """The paths a switched-on kind follows (main path or exception)."""
        in_use = {k['main_path_id'] for k in kind_rows if k['active']}
        in_use |= {e['path_id'] for k in kind_rows if k['active']
                   for e in k['exceptions']}
        in_use.discard(False)
        return sorted(in_use)

    @api.model
    def _ls_path_warnings(self, path, seats, company):
        """Sentences a lane shows: a team nobody holds, a named person or a
        stand-in who can no longer approve."""
        out = []
        for step in path.step_ids.filtered(lambda s: s.kind in ('hr',
                                                                'payroll')):
            if not seats[step.kind] and not step.grouping_id:
                out.append(self._ls_empty_team_line(step.kind))
        for step in path.step_ids.filtered(
                lambda s: s.kind in ('person', 'people')):
            for user in step.user_id | step.standin_user_id | step.user_ids:
                if not (user.active and not user.share
                        and company in user.company_ids):
                    out.append(_("%s has left or cannot sign in.",
                                 user.name or ''))
        for step in path.step_ids.filtered(
                lambda s: s.kind in ROLE_KINDS and not s.tell_only):
            gap = self._ls_role_gap(step, company)
            if gap:
                out.append(gap)
        return out

    @api.model
    def _ls_empty_team_line(self, team):
        return (_("Nobody is in the HR team yet.") if team == 'hr'
                else _("Nobody is in the payroll team yet."))

    @api.model
    def _ls_role_gap(self, step, company):
        """LEAVEPICK — a responsibility step that would stop for somebody:
        nobody holds it for the whole company, or (for a step by grouping)
        some unit with people has nobody and there is no whole-company cover.
        The same answer the Approvals picker's per-unit table gives."""
        if step.kind in ('hr', 'payroll') and not step.grouping_id:
            return ''      # said by the team line above
        role_key = step._lp_role_key()
        Engine = self.env.get('biz.approval.engine')
        if Engine is None or not role_key:
            return ''
        who = {'mode': 'role', 'role': role_key, 'scope': 'company'}
        if step.grouping_id:
            who.update(scope='grouping', grouping=step.grouping_id.id)
            try:
                rows = Engine.sudo()._grouping_step_rows(
                    {'who': who}, company)
            except Exception:       # noqa: BLE001 — a warning, never a crash
                _logger.exception('pb_leave_setup: unit rows for step %s',
                                  step.id)
                return ''
            gaps = [r.get('unit') or '' for r in rows
                    if r.get('via') == 'gap']
            if gaps:
                shown = ', '.join(gaps[:3])
                if len(gaps) > 3:
                    shown = _('%(names)s and %(more)s more', names=shown,
                              more=len(gaps) - 3)
                return _('Nobody is named as %(role)s for %(units)s.',
                         role=step._lp_title(lang=self.env.lang or 'en_US'),
                         units=shown)
            return ''
        row, _via = self.env['biz.approval.responsibility'].sudo().resolve(
            company, step.role_id.sudo(), [''], fields.Date.context_today(self))
        if not row:
            return _('Nobody holds "%s" yet.', step.role_id.name or '')
        return ''

    @api.model
    def _ls_allowance(self, company, kind_rows):
        """Step 3's summary: kinds with no pay answer, the leave policies in
        use."""
        Edition = self.env.get('pb.leave.policy.edition')
        policies = []
        if Edition is not None:
            editions = Edition.sudo().search([
                ('state', '=', 'published'),
                ('company_id', 'in', (company.id, False))],
                order='name', limit=20)
            people = {}
            if editions:
                people = {edition.id: n for edition, n in
                          self.env['hr.employee'].sudo()._read_group(
                              [('company_id', '=', company.id),
                               ('pb_leave_policy_id', 'in', editions.ids)],
                              ['pb_leave_policy_id'], ['__count'])}
            for edition in editions:
                policies.append({'id': edition.id, 'name': edition.name or '',
                                 'country': edition.country_id.name or '',
                                 'people': people.get(edition.id, 0)})
        return {'pay_open': sum(1 for k in kind_rows if k['pay_open']),
                'policies': policies}

    @api.model
    def _ls_holidays(self, company):
        """Step 4: one row per country of work that has people in this
        company — its holiday calendar, how many holidays this year and the
        next three, read through the Holiday calendar's own helpers for this
        company only. Nothing is edited here."""
        TO = self.env['pb.timeoff'].sudo().with_context(
            allowed_company_ids=[company.id])
        today = self.env['pb.holidays']._today()
        year = str(today.year)
        labels = self._safe(TO._hol_kind_labels, default={})
        rows = []
        for country in self._safe(TO._hol_people_countries, default=[]):
            found = self._safe(
                lambda c=country: TO._hol_country_rows(
                    c, date(today.year, 1, 1), date(today.year + 1, 12, 31),
                    today), default=[])
            calendar = self._safe(lambda c=country: TO._hol_main_calendar(c),
                                  default=None)
            count = sum(1 for r in found if r['date'][:4] == year)
            rows.append({
                'code': country.code or '', 'name': country.name or '',
                'calendar': calendar.name if calendar else '',
                'count': count,
                'next': [{'name': entry['name'], 'label': entry['label'] or '',
                          'days': entry['days']}
                         for entry in (TO._hol_entry(r, today, labels, set())
                                       for r in found
                                       if r['date_to'] >= today.isoformat())
                         ][:3],
            })
        return {'year': today.year, 'countries': rows}

    @api.model
    def _ls_steps(self, data):
        """The rail: one live line per step (GUIDED_STUDIO_STANDARD §2.2)."""
        on = sum(1 for k in data['kinds'] if k['active'])
        in_use = data['in_use']
        fixes = sum(1 for c in data['checks'] if c['level'] == 'fix')
        countries = data['holidays']['countries']
        bare = sum(1 for c in countries if not c['count'])
        policies = len(data['allowance']['policies'])
        pay_open = data['allowance']['pay_open']
        return {
            'kinds': {'state': 'done' if on else 'todo',
                      'line': _('1 switched on') if on == 1
                      else _('%s switched on', on)},
            'approve': {
                'state': 'done' if data['adopted'] else 'warn',
                'line': (_('1 path in use') if len(in_use) == 1
                         else _('%s paths in use', len(in_use)))
                if data['adopted'] else _('Not on approval paths yet')},
            # LEAVEUNIFY: requests that need HR come first in the line
            'rules': {
                'state': 'warn' if data['rules']['stuck'] else 'done',
                'count': data['rules']['stuck'],
                'line': (_('1 request needs attention')
                         if data['rules']['stuck'] == 1
                         else _('%s requests need attention',
                                data['rules']['stuck'])
                         if data['rules']['stuck']
                         else _('Everyone asks online')
                         if data['rules']['policies']
                         and not data['rules']['paper']
                         else _('%s policies use email and form',
                                data['rules']['paper'])
                         if data['rules']['paper'] > 1
                         else _('1 policy uses email and form')
                         if data['rules']['paper']
                         else _('Nothing is stuck'))},
            'allowance': {
                'state': 'warn' if pay_open else 'done',
                'line': (_('%s with pay to decide', pay_open) if pay_open
                         else _('1 leave policy') if policies == 1
                         else _('%s leave policies', policies) if policies
                         else _('Set on each kind'))},
            # done when every country with people has a holiday this year
            'holidays': {
                'state': 'warn' if bare else 'done',
                'line': (_('1 country has no holidays') if bare == 1
                         else _('%s countries have no holidays', bare) if bare
                         else _('1 country') if len(countries) == 1
                         else _('%s countries', len(countries)) if countries
                         else _('Nobody to plan for yet'))},
            'check': {'state': 'warn' if fixes else 'done',
                      'line': (_('1 to fix') if fixes == 1
                               else _('%s to fix', fixes) if fixes
                               else _('All clear'))},
        }

    # ================================================================ checks
    @api.model
    def _ls_checks(self, company, data, paths, seats, divisions):
        """Step 5: `{key, level: fix|look, line, fix, go}` — every one worked
        out from what is saved."""
        out = []
        active = {k['id'] for k in data['kinds'] if k['active']}
        used = {}
        for kind in data['kinds']:
            if kind['id'] not in active:
                continue
            used.setdefault(kind['main_path_id'], set()).add(kind['id'])
            for exc in kind['exceptions']:
                used.setdefault(exc['path_id'], set()).add(kind['id'])
        if not active:
            out.append({'key': 'kinds', 'level': 'fix',
                        'line': _("No kind of leave is switched on."),
                        'fix': None, 'go': {'step': 'kinds'}})
        if not data['adopted']:
            out.append({'key': 'adopt', 'level': 'fix',
                        'line': _("Leave approvals do not follow approval "
                                  "paths yet."),
                        'fix': None, 'go': {'step': 'approve',
                                            'focus': 'adopt'}})
        door = data.get('people_door')
        # LEAVEPICK: how many people each unit of each grouping has
        people_in = {unit['key']: unit['people']
                     for grouping in data.get('groupings') or []
                     for unit in grouping['units']}
        for path in paths:
            in_use = bool(used.get(path.id))
            kinds = set(path.step_ids.filtered(
                lambda s: not s.grouping_id).mapped('kind'))
            for team, words in (
                    ('hr', _('"%s" asks the HR team, and nobody is in it.')),
                    ('payroll', _('"%s" asks the payroll team, and nobody '
                                  'is in it.'))):
                if in_use and team in kinds and not seats[team]:
                    out.append({'key': 'team:%s:%d' % (team, path.id),
                                'level': 'fix', 'line': words % path.name,
                                'fix': None,
                                # P3: "Choose who" opens People & backups
                                # on that team (for a reader who may)
                                'people': TEAM_ROLES[team] if door else False,
                                'go': {'step': 'approve',
                                       'focus': 'path:%d' % path.id}})
            for step in path.step_ids.filtered(
                    lambda s: s.kind in ('person', 'people')):
                for user in step.user_id | step.standin_user_id \
                        | step.user_ids:
                    if not (user.active and not user.share
                            and company in user.company_ids):
                        out.append({
                            'key': 'person:%d:%d' % (step.id, user.id),
                            'level': 'fix',
                            'line': _('"%(path)s" names %(who)s, who has '
                                      'left or cannot sign in.',
                                      path=path.name, who=user.name or ''),
                            'fix': None,
                            'go': {'step': 'approve',
                                   'focus': 'path:%d' % path.id}})
            if in_use:
                for step in path.step_ids.filtered(
                        lambda s: s.kind in ROLE_KINDS and not s.tell_only):
                    gap = self._ls_role_gap(step, company)
                    if gap:
                        out.append({
                            'key': 'role:%d' % step.id, 'level': 'fix',
                            'line': _('"%(path)s": %(gap)s', path=path.name,
                                      gap=gap),
                            'fix': None,
                            'people': step._lp_role_key() if door else False,
                            'go': {'step': 'approve',
                                   'focus': 'path:%d' % path.id}})
            if path.unit_key and in_use \
                    and not unit_live(self.env, path.unit_key):
                out.append({
                    'key': 'gone:%d' % path.id, 'level': 'fix',
                    'line': _('"%s" is for a part of the business that no '
                              'longer exists, so nobody follows it.',
                              path.name),
                    'fix': None,
                    'go': {'step': 'approve', 'focus': 'path:%d' % path.id}})
            elif path.unit_key and in_use \
                    and not people_in.get(path.unit_key):
                out.append({
                    'key': 'empty:%d' % path.id, 'level': 'look',
                    'line': _('"%(path)s" is for %(part)s, which has nobody '
                              'in it yet.', path=path.name,
                              part=unit_name(self.env, path.unit_key)),
                    'fix': None,
                    'go': {'step': 'approve', 'focus': 'path:%d' % path.id}})
            if not path.ready_key and not path.use_ids:
                out.append({
                    'key': 'unused:%d' % path.id, 'level': 'look',
                    'line': _('"%s" is used by no kind of leave.', path.name),
                    'fix': {'label': _('Remove it'), 'call': 'delete_path',
                            'args': [path.id]},
                    'go': {'step': 'approve', 'focus': 'path:%d' % path.id}})
        ready = {p['id']: p['ready_key'] for p in data['paths']}
        for kind in data['kinds']:
            if ready.get(kind['main_path_id']) == 'none':
                for exc in kind['exceptions']:
                    out.append({
                        'key': 'none:%d' % exc['use_id'], 'level': 'look',
                        'line': _('%(kind)s is approved at once, so its path '
                                  'for %(part)s never applies.',
                                  kind=kind['name'],
                                  part=exc['division']['name']),
                        'fix': {'label': _('Remove the exception'),
                                'call': 'remove_exception',
                                'args': [exc['use_id']]},
                        'go': {'step': 'approve',
                               'focus': 'kind:%d' % kind['id']}})
        # P3 §A3: a country with people and no holiday this year
        year = data['holidays']['year']
        for country in data['holidays']['countries']:
            if not country['count']:
                out.append({
                    'key': 'holidays:%s' % country['code'], 'level': 'fix',
                    'line': _('%(country)s has people but no holidays in '
                              '%(year)s.', country=country['name'],
                              year=year),
                    'fix': None, 'go': {'step': 'holidays'}})
        # a switched-on kind for a country nobody works in: nobody can ask
        # for it (the request form offers a kind by country of work)
        where = {c['code'] for c in data['holidays']['countries']}
        for kind in data['kinds']:
            if kind['active'] and kind['country'] and where \
                    and kind['country'] not in where:
                out.append({
                    'key': 'reach:%d' % kind['id'], 'level': 'look',
                    'line': _('Nobody can ask for %s: nobody works in its '
                              'country.', kind['name']),
                    'fix': None, 'go': {'step': 'kinds'}})
        # LEAVEUNIFY: approved leave that was never recorded is a fix
        stuck = data.get('rules', {}).get('stuck', 0)
        if stuck:
            out.append({
                'key': 'stuck', 'level': 'fix',
                'line': (_('1 leave request needs attention.') if stuck == 1
                         else _('%s leave requests need attention.', stuck)),
                'fix': None, 'go': {'step': 'rules'}})
        open_pay = [k for k in data['kinds'] if k['pay_open']]
        if open_pay:
            out.append({
                'key': 'pay', 'level': 'fix',
                'line': (_('%s has no pay answer yet.', open_pay[0]['name'])
                         if len(open_pay) == 1 else
                         _('%s kinds of leave have no pay answer yet.',
                           len(open_pay))),
                'fix': None, 'go': {'step': 'kinds', 'focus': 'pay'}})
        return out

    # ================================================================ writes
    @api.model
    def _ls_ls5(self):
        return UserError(_(
            "Other companies use this kind of leave too. \"No approval\" "
            "would apply to them as well, so it cannot be set from here. Make "
            "a kind of leave for this company only instead."))

    @api.model
    def _ls_confirm(self, companies):
        """P3 (C1): the question the screen asks before a shared kind's
        change reaches other companies' main paths."""
        names = sorted(companies.mapped('name'), key=lambda n: (n or '').lower())
        line = (_("This kind is shared with 1 other company. It changes for "
                  "them too.") if len(names) == 1 else
                _("This kind is shared with %s other companies. It changes "
                  "for them too.", len(names)))
        return {'confirm': {'line': line, 'companies': names}}

    @api.model
    def _ls_assign(self, kind, path, company, confirmed=False):
        """Put a kind on a path in this company: its main path, or — for a
        path for one part of the business — an exception on top of it
        (LS4). LS5 and the "approved at once" rule are said here, in words,
        before anything is written.

        P3 (C1): a kind several companies share moves on or off "No
        approval" for all of them (LS5, P1's mirror). That is never silent:
        without `confirmed` nothing is written and the answer is
        `{confirm: {line, companies}}` naming the other companies. Putting it
        ON "No approval" is offered only to a person who works in every one
        of them; anybody else keeps the P2 refusal."""
        Use = self.env['pb.leave.path.use'].sudo()
        main = self._ls_main(kind, company)
        if not main:
            company._lp_ensure_company()
            main = self._ls_main(kind, company)
        if path.unit_key:
            if main.path_id.ready_key == 'none':
                raise UserError(_(
                    "This kind of leave is approved at once for everyone, so "
                    "a path for one part of the business would never apply. "
                    "Choose its main path first."))
            row = Use.search([('company_id', '=', company.id),
                              ('leave_type_id', '=', kind.id),
                              ('unit_key', '=', path.unit_key)],
                             limit=1)
            if row:
                if row.path_id != path:
                    row.write({'path_id': path.id})
            else:
                Use.create({'company_id': company.id,
                            'leave_type_id': kind.id,
                            'unit_key': path.unit_key,
                            'path_id': path.id})
            return True
        others = Use.browse()
        if not kind.company_id and main.path_id != path:
            others = Use.search([('leave_type_id', '=', kind.id),
                                 ('unit_key', '=', False),
                                 ('company_id', '!=', company.id)])
        if path.ready_key == 'none' and main.path_id != path:
            moving = others.filtered(lambda u: u.path_id.ready_key != 'none')
            # LS5: stock approves a "No approval" kind at once in EVERY
            # company that uses it
            if moving and not (self.env.su or moving.company_id
                               <= self.env.user.company_ids):
                raise self._ls_ls5()
            if Use.search_count([('company_id', 'in',
                                  (company | moving.company_id).ids),
                                 ('leave_type_id', '=', kind.id),
                                 ('unit_key', '!=', False)]):
                raise UserError(_(
                    "Remove this kind's paths for parts of the business "
                    "first: leave that is approved at once never follows "
                    "them."))
            if moving and not confirmed:
                return self._ls_confirm(moving.company_id)
        elif main.path_id.ready_key == 'none' and path.ready_key != 'none':
            moving = others.filtered(lambda u: u.path_id.ready_key == 'none')
            if moving and not confirmed:
                return self._ls_confirm(moving.company_id)
        if main.path_id != path:
            main.write({'path_id': path.id})
        return True

    @api.model
    def set_kind_path(self, kind_id, path_id, division_id=False,
                      confirmed=False):
        """Put a kind of leave on a path (main row, or the exception of the
        path's part of the business). A shared kind's move that would change
        other companies too answers `{confirm: {line, companies}}` and writes
        nothing until it is repeated with `confirmed=True` (C1)."""
        self._require_write()
        company = self._ls_company()
        kind = self._ls_kind(kind_id, company)
        path = self._ls_path(path_id, company)
        if division_id and str(division_id) not in (
                path.unit_key or '', str(path.division_id.id or '')):
            raise UserError(_("Choose a path made for this part of the "
                              "business."))
        try:
            with self.env.cr.savepoint():
                done = self._ls_assign(kind, path, company,
                                       confirmed=bool(confirmed))
        except ValidationError as exc:
            raise UserError(self._ls_words(exc))
        if isinstance(done, dict):
            return done
        main = self._ls_main(kind, company)
        return {'kind_id': kind.id, 'main_path_id': main.path_id.id,
                'exceptions': self.env['pb.leave.path.use'].sudo().search_count([
                    ('company_id', '=', company.id),
                    ('leave_type_id', '=', kind.id),
                    ('unit_key', '!=', False)])}

    @api.model
    def remove_exception(self, use_id):
        """Stop using a path for one part of the business on one kind."""
        self._require_write()
        company = self._ls_company()
        use = self.env['pb.leave.path.use'].sudo().search([
            ('id', '=', int(use_id or 0)), ('company_id', '=', company.id),
            ('unit_key', '!=', False)], limit=1)
        if not use:
            raise UserError(_("That path is no longer in use."))
        use.unlink()
        return True

    @api.model
    def _ls_bad(self, field, message):
        return {'ok': False, 'field': field, 'message': message}

    @api.model
    def _ls_field_for(self, message, steps):
        """Which field a model's refusal is about, so the screen can say it
        at that field."""
        if message == _("Another path already has this name."):
            return 'name'
        if message in (_("Kinds are using this path. Move them off it first."),
                       _("Choose a part of the business."),
                       _("That part of the business is no longer in use. "
                         "Choose another.")):
            return 'unit_key'
        if message == _("The same person cannot be asked twice."):
            seen = set()
            for index, step in enumerate(steps):
                if step['kind'] == 'person':
                    if step['user_id'] in seen:
                        return 'step:%d:user_id' % index
                    seen.add(step['user_id'])
        if message == _("The stand-in must be someone else."):
            for index, step in enumerate(steps):
                if step['kind'] == 'person':
                    return 'step:%d:standin_user_id' % index
        return 'steps'

    @staticmethod
    def _ls_int(value):
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0

    @api.model
    def _ls_unit_ok(self, key):
        """Is this a unit of a grouping in use that a path may be for?"""
        return any(unit['key'] == key for grouping in self._ls_groupings()
                   for unit in grouping['units'])

    @api.model
    def _ls_usable(self, user, company):
        return bool(user and user.active and not user.share
                    and company in user.company_ids)

    @api.model
    def save_path(self, path_id, vals):
        """Make (`path_id` 0) or change a path of your own. Returns
        `{ok: True, path}` or `{ok: False, field, message}` — the field the
        sentence is about, so the screen shows it there."""
        self._require_write()
        company = self._ls_company()
        vals = vals if isinstance(vals, dict) else {}
        Path = self.env['pb.leave.path'].sudo()
        path = self._ls_path(path_id, company) if path_id else Path
        if path.ready_key:
            raise UserError(_("Ready-made paths cannot be changed. Copy it to "
                              "make your own."))
        name = (vals.get('name') or '').strip()
        if not name:
            return self._ls_bad('name', _("Give the path a name."))
        # LEAVEPICK: a unit of any grouping (`unit_key`); `division_id` is
        # still understood (a unit of the built-in grouping)
        unit_key = (vals.get('unit_key') or '').strip() or False
        if not unit_key and vals.get('division_id'):
            try:
                unit_key = 'division:%d' % int(vals['division_id'])
            except (TypeError, ValueError):
                unit_key = 'bad'
        if unit_key and not self._ls_unit_ok(unit_key):
            return self._ls_bad('unit_key', _(
                "Choose a part of the business."))
        given = vals.get('steps') if isinstance(vals.get('steps'), list) else []
        if not given:
            return self._ls_bad('steps', _(
                "Add at least one step. For leave nobody approves, use the "
                "ready-made \"No approval\" path."))
        if len(given) > MAX_STEPS:
            return self._ls_bad('steps', _("A path can have at most six "
                                           "steps."))
        Users = self.env['res.users'].sudo()
        groupings = {g['id']: g for g in self._ls_groupings()
                     if g['for_steps']}
        roles = {r['id'] for r in self._ls_roles()}
        steps = []
        for index, raw in enumerate(given):
            raw = raw if isinstance(raw, dict) else {}
            kind = raw.get('kind')
            if kind not in STEP_KINDS:
                return self._ls_bad('steps', _("Choose who is asked at each "
                                               "step."))
            row = {'kind': kind, 'sequence': index, 'user_id': False,
                   'standin_user_id': False, 'role_id': False,
                   'grouping_id': False, 'user_ids': [(6, 0, [])],
                   'all_must': False, 'tell_only': bool(raw.get('tell_only'))}
            if kind in ROLE_KINDS:
                gid = self._ls_int(raw.get('grouping_id'))
                if gid and gid not in groupings:
                    return self._ls_bad('step:%d:grouping_id' % index, _(
                        "That grouping is no longer in use. Choose "
                        "another."))
                row['grouping_id'] = gid or False
            if kind == 'role':
                rid = self._ls_int(raw.get('role_id'))
                if rid not in roles:
                    return self._ls_bad('step:%d:role_id' % index, _(
                        "Choose the responsibility."))
                row['role_id'] = rid
            if kind == 'people':
                uids = []
                for value in raw.get('user_ids') or []:
                    uid = self._ls_int(value)
                    if uid and uid not in uids:
                        uids.append(uid)
                if len(uids) < 2:
                    return self._ls_bad('step:%d:user_ids' % index, _(
                        "Choose at least two people. For one person, use "
                        "\"A named person\"."))
                for uid in uids:
                    if not self._ls_usable(Users.browse(uid).exists(),
                                           company):
                        return self._ls_bad('step:%d:user_ids' % index, _(
                            "Choose people who work in this company and can "
                            "sign in."))
                row.update(user_ids=[(6, 0, uids)],
                           all_must=bool(raw.get('all_must')))
            if kind == 'person':
                uid = int(raw.get('user_id') or 0)
                sid = int(raw.get('standin_user_id') or 0)
                for field, user_id in (('user_id', uid),
                                       ('standin_user_id', sid)):
                    where = 'step:%d:%s' % (index, field)
                    if not user_id:
                        return self._ls_bad(where, _(
                            "Choose the person and a stand-in."))
                    if not self._ls_usable(Users.browse(user_id).exists(),
                                           company):
                        return self._ls_bad(where, _(
                            "Choose people who work in this company and can "
                            "sign in."))
                if uid == sid:
                    return self._ls_bad('step:%d:standin_user_id' % index, _(
                        "The stand-in must be someone else."))
                row.update(user_id=uid, standin_user_id=sid)
            try:
                row_id = int(raw.get('id') or 0)
            except (TypeError, ValueError):
                row_id = 0
            steps.append(dict(row, id=row_id))
        try:
            with self.env.cr.savepoint():
                commands = []
                keep = {s['id'] for s in steps} & set(path.step_ids.ids)
                commands += [(2, sid) for sid in path.step_ids.ids
                             if sid not in keep]
                for step in steps:
                    values = {k: v for k, v in step.items() if k != 'id'}
                    commands.append((1, step['id'], values)
                                    if step['id'] in keep else (0, 0, values))
                if path:
                    path.write({'name': name,
                                'unit_key': unit_key,
                                'step_ids': commands})
                else:
                    path = Path.create({'name': name,
                                        'company_id': company.id,
                                        'unit_key': unit_key,
                                        'step_ids': commands})
        except (ValidationError, UserError) as exc:
            message = self._ls_words(exc)
            return self._ls_bad(self._ls_field_for(message, steps), message)
        return {'ok': True,
                'path': self._ls_path_dict(path, self._ls_step_labels())}

    @api.model
    def copy_path(self, path_id):
        """A new path of your own to start from: the same steps, unsaved.
        (Saving an exact copy would ask the same people as the original,
        which a path may not — P1 C5 — so the editor opens it as a draft.)"""
        self._require_write()
        company = self._ls_company()
        path = self._ls_path(path_id, company)
        names = {(p.name or '').strip().lower() for p in
                 self.env['pb.leave.path'].sudo().search(
                     [('company_id', '=', company.id)])}
        base = _('Copy of %s', path.name or '')
        name, n = base, 2
        while name.strip().lower() in names:
            name, n = '%s %d' % (base, n), n + 1
        draft = self._ls_path_dict(path, self._ls_step_labels())
        draft.update(id=0, name=name, ready_key=False, own=True)
        for step in draft['steps']:
            step['id'] = 0
        return draft

    @api.model
    def delete_path(self, path_id, move_to=False):
        """Remove a path of your own. One that kinds use is refused unless
        `move_to` names where they go: another path (for the same part of the
        business), or `'main'` — the kinds go back to their main path."""
        self._require_write()
        company = self._ls_company()
        path = self._ls_path(path_id, company)
        if path.ready_key:
            raise UserError(_("The ready-made paths cannot be changed or "
                              "removed."))
        uses = path.use_ids
        try:
            with self.env.cr.savepoint():
                if uses:
                    if not move_to:
                        raise UserError(_("Kinds are using this path. Move "
                                          "them off it first."))
                    if move_to == 'main':
                        if not path.unit_key:
                            raise UserError(_("Choose where its kinds go."))
                        uses.unlink()
                    else:
                        target = self._ls_path(move_to, company)
                        if target == path or (target.unit_key or False) \
                                != (path.unit_key or False):
                            raise UserError(_(
                                "Choose a path for the same part of the "
                                "business."))
                        for use in uses:
                            if isinstance(self._ls_assign(
                                    use.leave_type_id, target, company), dict):
                                # a shared kind would change other companies
                                # too: that is asked kind by kind, on the board
                                raise self._ls_ls5()
                path.unlink()
        except ValidationError as exc:
            raise UserError(self._ls_words(exc))
        return True

    @api.model
    def set_extras(self, vals):
        """The four switches of the "Extra checks" card; any other key is
        ignored."""
        self._require_write()
        company = self._ls_company()
        vals = vals if isinstance(vals, dict) else {}
        out = {}
        for key, field in EXTRAS.items():
            if key not in vals:
                continue
            if key == 'long_days':
                try:
                    days = int(vals[key])
                except (TypeError, ValueError):
                    raise UserError(_("The number of days must be at least "
                                      "1."))
                out[field] = days
            else:
                out[field] = bool(vals[key])
        if out:
            try:
                with self.env.cr.savepoint():
                    company.write(out)
            except ValidationError as exc:
                raise UserError(self._ls_words(exc))
        return {'long_on': bool(company.pb_lp_long_on),
                'long_days': company.pb_lp_long_days,
                'unpaid_on': bool(company.pb_lp_unpaid_on),
                'payrun_on': bool(company.pb_lp_payrun_on)}

    # ================================================================ people
    @api.model
    def search_people(self, term='', limit=8):
        """Internal, active logins of this company, for a named person or a
        stand-in."""
        self._require_read()
        company = self._ls_company()
        limit = max(1, min(int(limit or 8), 20))
        domain = [('share', '=', False), ('company_ids', 'in', company.id)]
        if term:
            domain.append(('name', 'ilike', term))
        users = self.env['res.users'].sudo().search(domain, order='name',
                                                    limit=limit)
        jobs = {e.user_id.id: e.job_title or e.job_id.name or ''
                for e in self.env['hr.employee'].sudo().search([
                    ('user_id', 'in', users.ids),
                    ('company_id', '=', company.id)])}
        return [{'id': u.id, 'name': u.name or '', 'job': jobs.get(u.id, '')}
                for u in users]

    @api.model
    def search_employees(self, term='', limit=8):
        """People of this company, for the example."""
        self._require_read()
        company = self._ls_company()
        limit = max(1, min(int(limit or 8), 20))
        domain = [('company_id', '=', company.id)]
        if term:
            domain.append(('name', 'ilike', term))
        return [{'id': e.id, 'name': e.name or '',
                 'job': e.job_title or e.job_id.name or ''}
                for e in self.env['hr.employee'].sudo().search(
                    domain, order='name', limit=limit)]

    # ================================================================ example
    @api.model
    def _ls_example_start(self, company):
        """The reader's own employee record in this company, else the first."""
        Emp = self.env['hr.employee'].sudo()
        return Emp.search([('user_id', '=', self.env.uid),
                           ('company_id', '=', company.id)], limit=1) \
            or Emp.search([('company_id', '=', company.id)], order='name',
                          limit=1)

    @api.model
    def try_example(self, kind_id, employee_id=False, days=1, date_from=False, draft=None):
        """Who would be asked, in order and by name, and why — for one kind,
        one person, a number of days and a first day. A READ: the leave is
        built in memory (`hr.leave.new`) and never saved."""
        self._require_read()
        company = self._ls_company()
        kind = self._ls_kind(kind_id, company)
        Emp = self.env['hr.employee'].sudo()
        employee = Emp.search([('id', '=', int(employee_id or 0)),
                               ('company_id', '=', company.id)], limit=1) \
            if employee_id else self._ls_example_start(company)
        if not employee:
            raise UserError(_("Choose who is asking."))
        try:
            days = float(days or 1)
        except (TypeError, ValueError):
            days = 1.0
        days = max(0.5, min(days, MAX_EXAMPLE_DAYS))
        start = fields.Date.to_date(date_from) if date_from else \
            fields.Date.context_today(self)
        leave = self.env['hr.leave'].sudo().with_company(company).new({
            'holiday_status_id': kind.id,
            'employee_id': employee.id,
            'request_date_from': start,
            'request_date_to': start + timedelta(days=max(0, math.ceil(days) - 1)),
        })
        leave.number_of_days = days
        path = leave._lp_effective_path(company)
        long_days = company.pb_lp_long_days if company.pb_lp_long_on else False
        if draft is not None:
            steps = draft.get('steps') if isinstance(draft, dict) else None
            if (not isinstance(steps, list) or len(steps) > MAX_STEPS
                    or any(not isinstance(k, str) or k not in (*RELATIVE_KINDS, *TEAM_ROLES) for k in steps)
                    or len(set(steps)) != len(steps)):
                raise UserError(_("Choose who is asked at each step."))
            long_days = draft.get('long_days', long_days)
            if long_days is not False and (type(long_days) is not int or long_days < 1):
                raise UserError(_("The number of days must be at least 1."))
            # A draft replaces the main path only. Keep an applicable unit exception.
            if not path.unit_key or not company.pb_lp_adopted:
                path = self.env['pb.leave.path'].sudo().new({
                    'company_id': company.id, 'ready_key': False if steps else 'none',
                    'step_ids': [(0, 0, {'sequence': i, 'kind': k}) for i, k in enumerate(steps)],
                })
        month = format_date(self.env, start, date_format='MMMM y')
        over = bool(leave._leave_over_cutoff())
        notes = []
        if path.unit_key:
            part = unit_name(self.env, path.unit_key)
            notes.append(_('Works in %(part)s, so the %(part)s path "%(path)s" '
                           'is used.', part=part, path=path.name or ''))
        out = {'path': {'id': path.id or False, 'name': path.name or '',
                        'exception': bool(path.unit_key)},
               'who': employee.name or '', 'employee_id': employee.id,
               'kind': kind.name or '',
               'asked': [], 'notes': notes, 'at_once': False,
               'tell_payroll': False}
        if not company.pb_lp_adopted:
            notes.append(_("This starts working when you switch to approval "
                           "paths."))
        if not path or path.ready_key == 'none':
            out['at_once'] = True
            if over:
                out['tell_payroll'] = True
                notes.append(_('Approved at once. Payroll is told because %s '
                               'pay is being worked out.', month))
            else:
                notes.append(_("Approved at once. Nobody is asked."))
            return out
        seats = self._ls_seats(company)
        labels = self._ls_step_labels()
        status = leave._lp_step_status(path, company)
        facts = leave._lp_facts(path, company, long_days=long_days)
        blocked = leave._lp_conflict_uids()
        asked = out['asked']
        missing_reason = ''
        lang = self.env.lang or 'en_US'
        for step in path.step_ids.sorted(lambda s: (s.sequence, s.id)):
            label = labels.get(step.kind, '')
            if step.tell_only:
                # LEAVEPICK: told, never asked
                asked.append(self._ls_told(leave, step, labels, company))
                continue
            if step.kind in ROLE_KINDS and (step.kind == 'role'
                                            or step.grouping_id):
                asked.append(self._ls_role_asked(leave, step, company, lang))
                continue
            if step.kind == 'people':
                asked.append(self._ls_people_asked(leave, step, lang))
                continue
            if step.kind in RELATIVE_KINDS:
                user = leave._lp_relative_user(step.kind)
                state = status.get(step.id)
                if state == 'ok':
                    asked.append({'who': label, 'names': [user.name],
                                  'why': '', 'state': 'asked'})
                    continue
                why = self._ls_dropped_why(step.kind, user, state, blocked)
                if state == 'missing' and not missing_reason:
                    missing_reason = why
                asked.append({'who': label, 'names': [], 'why': why,
                              'state': 'dropped'})
            elif step.kind in ('hr', 'payroll'):
                people = seats[step.kind]
                asked.append({
                    'who': label, 'names': people.mapped('name'),
                    'why': '' if people else self._ls_empty_team(step.kind),
                    'state': 'asked'})
            else:
                uids = leave._approval_slot_uids('person:%d' % step.id)
                person, standin = step.user_id, step.standin_user_id
                names = self.env['res.users'].sudo().browse(uids).mapped('name')
                why = ''
                if not uids:
                    why = _("Neither %(person)s nor their stand-in %(standin)s "
                            "can approve now: the request would wait.",
                            person=person.name or '',
                            standin=standin.name or '')
                elif standin.id in uids:
                    if person.id in blocked:
                        why = _("%(person)s is the one asking, so their "
                                "stand-in %(standin)s decides.",
                                person=person.name or '',
                                standin=standin.name or '')
                    elif not person._can_hold_approval_seat(company):
                        why = _("%(person)s has left or cannot sign in, so "
                                "their stand-in %(standin)s is asked.",
                                person=person.name or '',
                                standin=standin.name or '')
                    else:
                        why = _("%(person)s is away today, so their stand-in "
                                "%(standin)s is asked.",
                                person=person.name or '',
                                standin=standin.name or '')
                asked.append({'who': person.name or label, 'names': names,
                              'why': why, 'state': 'asked'})
        if not path._lp_asks('hr_lead') and facts['lp_extra_hr']['value']:
            if missing_reason:
                why = _("Added because a step above has nobody to ask.")
            elif long_days and leave._leave_days() > long_days:
                why = _("Over %s days, so HR is also asked.", long_days)
            else:
                why = _("Unpaid leave, so HR is also asked.")
            asked.append({'who': labels.get('hr', ''),
                          'names': seats['hr'].mapped('name'),
                          'why': why, 'state': 'added'})
        if not path._lp_asks('payroll_mgr') \
                and facts['lp_extra_payroll']['value']:
            asked.append({'who': labels.get('payroll', ''),
                          'names': seats['payroll'].mapped('name'),
                          'why': _("%s pay is being worked out, so payroll "
                                   "is also asked.", month),
                          'state': 'added'})
        return out

    @api.model
    def _ls_role_asked(self, leave, step, company, lang):
        """LEAVEPICK — who a responsibility step reaches for this person,
        the way the route will (the unit's own holder, else the whole
        company's)."""
        title = step._lp_title(lang=lang)
        Engine = self.env['biz.approval.engine'].sudo()
        who = {'mode': 'role', 'role': step._lp_role_key(),
               'scope': 'company'}
        ctx = {'facts': {}}
        if step.grouping_id:
            who.update(scope='grouping', grouping=step.grouping_id.id)
            ctx['facts'] = Engine._grouping_unit_facts(
                {'steps': [{'key': 'x', 'who': who}]},
                leave.employee_id.sudo(), leave.request_date_from)
        people, issue = Engine._resolve_step_people(
            {'key': 'x', 'kind': 'approve', 'who': who}, ctx, company,
            fields.Date.context_today(self))
        blocked = leave._lp_conflict_uids()
        names = [p['name'] for p in people if p['user_id'] not in blocked]
        why = ''
        if issue and issue.get('level') == 'block':
            why = _('%s The request would wait.', issue.get('msg') or '')
        elif people and not names:
            why = _("The only person who holds it is the one asking: the "
                    "request would wait.")
        elif people:
            why = people[0].get('via') or ''
        return {'who': title, 'names': names, 'why': why, 'state': 'asked'}

    @api.model
    def _ls_people_asked(self, leave, step, lang):
        title = step._lp_title(lang=lang)
        if step.all_must:
            names = step.user_ids.sorted('name').mapped('name')
            blocked = leave._lp_conflict_uids()
            mine = step.user_ids.filtered(lambda u: u.id in blocked)
            why = (_("%s is the one asking, and everyone must approve: the "
                     "request would wait.", mine[0].name) if mine
                   else _("Everyone must approve."))
            return {'who': title, 'names': names, 'why': why,
                    'state': 'asked'}
        uids = leave._approval_slot_uids('people:%d' % step.id)
        names = self.env['res.users'].sudo().browse(uids).mapped('name')
        why = _("Any one of them decides.") if uids else \
            leave._approval_slot_missing_reason('people:%d' % step.id)
        return {'who': title, 'names': names, 'why': why, 'state': 'asked'}

    @api.model
    def _ls_told(self, leave, step, labels, company):
        """A "just tell them" step: who would be told."""
        lang = self.env.lang or 'en_US'
        if step.kind in RELATIVE_KINDS:
            user = leave._lp_relative_user(step.kind)
            names = [user.name] if user else []
            title = labels.get(step.kind, '')
        elif step.kind == 'person':
            names = [step.user_id.name]
            title = step.user_id.name or labels.get('person', '')
        elif step.kind == 'people':
            names = step.user_ids.sorted('name').mapped('name')
            title = labels.get('people', '')
        else:
            row = self._ls_role_asked(leave, step, company, lang)
            names, title = row['names'], row['who']
        return {'who': title, 'names': names,
                'why': _("Told about it. Not asked to approve."),
                'state': 'told'}

    @api.model
    def _ls_empty_team(self, team):
        return (_("Nobody is in the HR team yet: the request would wait.")
                if team == 'hr' else
                _("Nobody is in the payroll team yet: the request would "
                  "wait."))

    @api.model
    def _ls_dropped_why(self, kind, user, state, blocked):
        """Why a manager, a manager's manager or a department head is not
        asked, in words."""
        if state == 'duplicate':
            return _("%s is already asked at an earlier step.",
                     user.name or '')
        if not user:
            return {
                'manager': _("No manager on the employee record, so HR is "
                             "asked."),
                'manager2': _("Nobody above their manager on record, so HR "
                              "is asked."),
                'head': _("No department head on record, so HR is asked."),
            }[kind]
        if user.id in blocked:
            return _("%s is the one asking, so they are not asked; HR is "
                     "asked instead.", user.name or '')
        return _("%s cannot approve (no active login here), so HR is asked.",
                 user.name or '')

    # =============================================================== adoption
    @api.model
    def adoption_preview(self):
        """What switching to approval paths changes, in sentences."""
        self._require_read()
        company = self._ls_company()
        company._lp_ensure_company()
        legacy = self._ls_legacy(company)
        data = self.get_set_up()
        by_path = {}
        for kind in data['kinds']:
            if kind['active']:
                by_path.setdefault(kind['main_path_id'], []).append(
                    kind['name'])
        after = []
        for path in data['paths']:
            names = by_path.get(path['id'])
            if not names:
                continue
            shown = ', '.join(names[:4])
            if len(names) > 4:
                shown = _('%(names)s and %(more)s more', names=shown,
                          more=len(names) - 4)
            after.append(_('%(path)s: %(count)s (%(names)s)',
                           path=path['name'], count=(
                               _('1 kind') if len(names) == 1
                               else _('%s kinds', len(names))),
                           names=shown))
        changes = {
            'default': [_("Nobody notices a difference: each kind follows "
                          "the path its own setting already named.")],
            'custom': [_("What is set under Approvals stops deciding "
                         "leave. It is kept in its history.")],
            'off': [_("Leave that was approved at once is now asked of the "
                      "people on each kind's path.")],
            'none': [_("Leave starts going through approvals, on each "
                       "kind's path.")],
        }[legacy['state']]
        changes.append(_("A person with no manager on record goes to the HR "
                         "team instead of waiting."))
        pending = self.env['hr.leave'].sudo().search_count([
            ('employee_id.company_id', '=', company.id),
            ('state', 'in', ('confirm', 'validate1'))])
        if pending:
            changes.append(_('1 request already waiting finishes the old '
                             'way.') if pending == 1 else
                           _('%s requests already waiting finish the old '
                             'way.', pending))
        warnings = sorted({w for p in data['paths'] if by_path.get(p['id'])
                           for w in p['warn']})
        return {'state': legacy['state'], 'today': legacy['lines'],
                'after': after, 'changes': changes, 'pending': pending,
                'warnings': warnings, 'adopted': data['adopted']}

    @api.model
    def adopt_paths(self):
        """Switch this company's leave onto its approval paths."""
        self._ls_require_adopt()
        company = self._ls_company()
        try:
            with self.env.cr.savepoint():
                company._lp_adopt()
        except ValidationError as exc:
            raise UserError(self._ls_words(exc))
        return self.get_set_up()

    @api.model
    def unadopt(self):
        """Back to the company's own leave route (the rollback door; no
        button in P2)."""
        self._ls_require_adopt()
        self._ls_company()._lp_unadopt()
        return self.get_set_up()

    # ===================================================== the Kinds of leave list
    @api.model
    def _ls_path_options(self, company):
        labels = self._ls_step_labels()
        paths = self.env['pb.leave.path'].sudo().search([
            ('company_id', '=', company.id), ('unit_key', '=', False)])
        paths = paths.sorted(lambda p: (0 if p.ready_key else 1,
                                        READY_ORDER.get(p.ready_key, 0),
                                        p.sequence, p.id))
        return [{'id': p.id, 'name': p.name or '', 'own': not p.ready_key,
                 'ready_key': p.ready_key or False,
                 'steps': [s['label'] for s in
                           self._ls_path_dict(p, labels)['steps']]}
                for p in paths]

    @api.model
    def get_board(self, other=False):
        out = super().get_board(other=other)
        if out.get('allowed'):
            company = self._ls_company()
            company._lp_ensure_company()
            out['paths'] = self._ls_path_options(company)
        return out

    @api.model
    def get_kinds_page(self, filters=None, search=None, sort=None, offset=0,
                       limit=60):
        out = super().get_kinds_page(filters=filters, search=search,
                                     sort=sort, offset=offset, limit=limit)
        rows = out.get('rows') or []
        if rows:
            company = self._ls_company()
            uses = self.env['pb.leave.path.use'].sudo().search([
                ('company_id', '=', company.id),
                ('leave_type_id', 'in', [r['id'] for r in rows])])
            main, extra = {}, {}
            for use in uses:
                if use.unit_key:
                    extra[use.leave_type_id.id] = \
                        extra.get(use.leave_type_id.id, 0) + 1
                else:
                    main[use.leave_type_id.id] = use.path_id.id
            for row in rows:
                row['path_id'] = main.get(row['id'], False)
                row['exceptions'] = extra.get(row['id'], 0)
        return out

    @api.model
    def get_kind(self, kind_id):
        out = super().get_kind(kind_id)
        company = self._ls_company()
        kind = self._Kind().browse(out['id'])
        main = self._ls_main(kind, company)
        out['path_id'] = main.path_id.id or False
        out['exceptions'] = self.env['pb.leave.path.use'].sudo().search_count([
            ('company_id', '=', company.id), ('leave_type_id', '=', kind.id),
            ('unit_key', '!=', False)])
        return out

    @api.model
    def save_kind(self, kind_id, vals, switch_on=False):
        """The drawer saves the kind, then its main approval path (LS2: never
        `leave_validation_type`)."""
        vals = dict(vals or {})
        path_id = vals.pop('path_id', False)
        confirmed = bool(vals.pop('path_confirmed', False))
        vals.pop('approval', None)
        out = super().save_kind(kind_id, vals, switch_on=switch_on)
        if path_id:
            company = self._ls_company()
            kind = self._ls_kind(out['id'], company)
            path = self._ls_path(path_id, company)
            if path.unit_key:
                raise UserError(_("A path for one part of the business cannot "
                                  "be a kind's main path."))
            try:
                with self.env.cr.savepoint():
                    done = self._ls_assign(kind, path, company,
                                           confirmed=confirmed)
            except ValidationError as exc:
                raise UserError(self._ls_words(exc))
            out = self.get_kind(kind.id)
            if isinstance(done, dict):
                # the rest is saved; the path waits for the person's yes (C1)
                out.update(done, confirm_path_id=path.id)
        return out


class ResCompanyLeaveSetUp(models.Model):
    _inherit = 'res.company'

    @api.model_create_multi
    def create(self, vals_list):
        """LEAVESETUP P3 (C2): a company made from now on starts on its
        approval paths. P1's `create` (below this one) gave it the four
        ready-made paths and a main path per kind; here its leave route is
        laid (idempotent: whichever of this and the Approvals page's own
        company seed runs second finds it there) and, being the seeded one,
        it is switched over. Never blocks the company: a failure is logged
        and the company stays on its route, with the banner on Leave set-up.
        `pb_lp_keep_legacy` in the context leaves it on its route (the older
        test suites that are about that route)."""
        companies = super().create(vals_list)
        if not self.env.context.get('pb_lp_keep_legacy'):
            for company in companies:
                company._lp_adopt_new()
        return companies

    def _lp_adopt_new(self):
        self.ensure_one()
        company = self.sudo()
        try:
            with self.env.cr.savepoint():
                if not company._lp_engine_managed():
                    self.env['hr.leave'].sudo()._approval_seed_default(company)
                if company._lp_legacy_is_default():
                    company._lp_adopt()
        except Exception:       # noqa: BLE001 — a company must still be created
            _logger.exception('pb_leave_setup LEAVESETUP P3: company %s (%s) '
                              'left on its leave route', company.id,
                              company.name)
            return False
        _logger.info('pb_leave_setup LEAVESETUP P3: new company %s (%s) %s',
                     company.id, company.name,
                     'on approval paths' if company.pb_lp_adopted
                     else 'left on its leave route')
        return bool(company.pb_lp_adopted)

    def _lp_auto_adopt(self):
        """LEAVESETUP P2 (LS3): adopt every company whose leave route still
        says what the seed laid. A customised route, no route or "no approval
        needed" is left as it is, with the reason. One company failing never
        stops the others. Returns `[(company, 'adopted'|'already'|'left',
        reason)]` and logs one line per company."""
        out = []
        for company in self.sudo():
            company._lp_ensure_company()
            if company.pb_lp_adopted:
                out.append((company, 'already', ''))
            elif not company._lp_legacy_is_default():
                state = self.env['pb.leave.setup']._ls_legacy(company)['state']
                out.append((company, 'left', {
                    'none': 'no leave route',
                    'off': 'set to no approval needed',
                }.get(state, 'customised leave route')))
            else:
                try:
                    with self.env.cr.savepoint():
                        company._lp_adopt()
                    out.append((company, 'adopted', ''))
                except Exception as exc:        # noqa: BLE001 — never fail the upgrade
                    out.append((company, 'left', 'failed: %s' % exc))
        for company, outcome, reason in out:
            _logger.info('pb_leave_setup LEAVESETUP P2: company %s (%s) %s%s',
                         company.id, company.name, outcome,
                         (': ' + reason) if reason else '')
        return out
