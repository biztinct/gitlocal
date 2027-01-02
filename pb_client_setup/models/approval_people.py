"""Approval Matrix owns the people, their appointments and the hand-over trail."""
from datetime import date
from hashlib import sha256
import json

from odoo import _, fields
from odoo.exceptions import UserError
from odoo.tools.misc import format_date

from ..released import numbered, role_key
from .approval_page import short_name
from .packs import Pack, _keys, _step, _text
from .setting_adapters import Approval, approval_box, approval_name, approval_person, support_account


class ApprovalPeople(Pack):
    model = 'pb.approval.matrix'
    action = Approval.action
    ref = Approval.ref
    fields = ('rows',)
    confirmations = ()
    administrator = False

    @property
    def label(self):
        return _('Approval Matrix')

    def can_open(self, company, payload=None):
        return company == self.env.company and self.model in self.env and self.env[self.model]._can_config()

    def review_access(self, company):
        if not self.can_open(company):
            return _('Ask someone who can set up approvals to check this.')

    def save_access(self, company, payload, undo=False):
        return self.review_access(company) or False

    def steps(self, payload):
        return [_step('rows', self.question.name, self.name, self.choices(self.env.company))]

    def client_steps(self, payload):
        steps = self.steps(payload)
        choices = steps[0]['choices']
        if self.name == 'approval_holders':
            questions = self.env['pb.cs.question'].sudo().search([
                ('process_key', '!=', False), ('retired_into', '=', False), ('hidden_from_client', '=', False)])
            labels = {q.name: short_name(q) for q in questions}
            if 'biz.approval.process' in self.env:
                by_key = {q.process_key: short_name(q) for q in questions}
                for process in self.env['biz.approval.process'].sudo().search([('key', 'in', list(by_key))]):
                    labels[process.name] = by_key[process.key]
            choices['roles'] = {key: role for key, role in choices['roles'].items() if role['needed_for']}
            for role in choices['roles'].values():
                needed = sorted({labels.get(name, name) for name in role['needed_for']})
                role.update(needed_for=needed, note=_('Needed for: %(requests)s', requests=', '.join(needed)))
        # Keep a selected account's id when two people have the same name.
        # Only send labels for this answer, never a list of staff.
        names = {}
        for row in payload.get('rows') or []:
            if isinstance(row, dict):
                people = row.get('people') or []
                for uid in [row.get(k) for k in ('holder', 'backup', 'principal', 'delegate')] + (
                        people if isinstance(people, list) else []):
                    if type(uid) is int and 0 < uid <= 2147483647:
                        names[uid] = self._name(self.env.company, uid)
        choices['names'] = names
        return steps

    def _rows(self, payload):
        _keys(payload, self.fields)
        rows = payload.get('rows')
        if not isinstance(rows, list) or not rows:
            raise UserError(_('Add at least one row.'))
        if self.model not in self.env:
            raise UserError(self.blocked(self.env.company))
        return rows

    def client_example(self, payload, company):
        return ''

    @staticmethod
    def display_lines(lines):
        return [('', '%s: %s' % (label, text) if label else text) for label, text in lines]

    def client_lines(self, payload, company, added=None):
        return self.display_lines(self.lines(payload, company))

    def _name(self, company, uid):
        return approval_name(self.env, company, uid, administrator=self.administrator) if uid else _('Nobody yet')

    def _roles(self, keys=None):
        from odoo.addons.pb_approval_config.models import setup_rails
        domain = [('key', 'not in', list(setup_rails.PLATFORM_HELD_ROLES))]
        if keys is not None:
            domain.append(('key', 'in', list(keys)))
        return self.env['biz.approval.role'].sudo().search(domain)

    def saved_payload(self, company, value, reviewed):
        return reviewed or self.from_answer(value)

    def compare(self, company, payload):
        info = super().compare(company, payload)
        # Distinguish two accounts with the same name without returning
        # appointment notes or other snapshot metadata to the browser.
        state = [self.target_ids(company, payload), self.hidden(company, payload), info['before']]
        info['revision_key'] = sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
        return info

    def read_answer(self, value):
        return {} if numbered(value) else super().read_answer(value)

    def from_answer(self, value):
        if numbered(value) and self.name == 'approval_cover':
            # The old sheet reversed the two people and had no reason.
            raise UserError(_('Check the answer and try again.'))
        return self.from_sheet(value, released=True)

    def from_sheet(self, value, *, released=False):
        # The workbook uses numbered columns and translated labels. Never
        # treat a blank or unknown label as permission to use a wider scope.
        if self.no_change(value):
            return self.clean(value)
        rows = self._rows(value)
        if not isinstance(rows[0], dict) or '0' not in rows[0]:
            return self.clean(value)
        options = self.choices(self.env.company)
        converted = []
        for row in rows:
            _keys(row, ('0', '1', '2', '3') if self.name == 'approval_holders'
                  else ('0', '1', '2', '3', '4', '5'))
            if any(not isinstance(v, str) for v in row.values()):
                raise UserError(_('Check the answer and try again.'))
            item = self._sheet_row({k: v.strip() for k, v in row.items()}, options)
            if released and len(item.get('people', [])) > 1:
                # A backup must never become a permanent group member.
                raise UserError(_('Check the answer and try again.'))
            converted.append(item)
        return self.clean(dict(rows=converted))

    def _by_label(self, options, label, *, role=False):
        if role:
            match = role_key(self.env, options, label)
            matches = [match] if match else []
        else:
            matches = [key for key, value in options.items() if value == label]
        if len(matches) != 1:
            raise UserError(_('Choose a responsibility and an area from the list.'))
        return matches[0]

    def read_parts(self, raw, quote, existing=None):
        # A name in a document is not permission to assign an account.
        return {}

    def example(self, payload, company, inputs):
        return _text(self.lines(self.clean(payload), company))

    def client_extra_lines(self, company, payload, snapshot=None):
        return []


class ApprovalHolders(ApprovalPeople):
    name = 'approval_holders'
    sensitivity = 'approvals'

    def no_change(self, payload):
        # An explicit submission of the all-keep table. An absent answer
        # and a blank row in an assignment are still incomplete.
        return payload == {'rows': []}

    def client_steps(self, payload):
        steps = super().client_steps(payload)
        choices = steps[0]['choices']
        if not choices['roles']:
            return steps
        company = self.env.company
        today = fields.Date.context_today(self.env['biz.approval.responsibility'])
        current = []
        for (role, scope), seats in self._seats(company, None).items():
            if role in choices['roles'] and scope in choices['scopes']:
                current.extend(self._row((role, scope), seat) for seat in seats if seat._covers(today))
        for row, (label, text) in zip(current, self.lines(dict(rows=current), company)):
            by_area = choices['roles'][row['role']].setdefault('today', {})
            by_area.setdefault(row['scope'], []).append(text)
        return steps

    def _needed(self, company):
        # Unlike the Matrix's capped decision list, include tell-only steps too.
        versions = self.env['biz.approval.workflow.version'].sudo().search([
            ('company_id', '=', company.id), ('status', 'in', ('draft', 'published'))])
        needed = {}
        for version in versions:
            for step in (version.definition or {}).get('steps', []):
                who = step.get('who') or {}
                if who.get('mode') == 'role' and who.get('role'):
                    needed.setdefault(who['role'], set()).add(version.workflow_id.process_id.name)
        answers = self.env['pb.cs.answer'].sudo().search([
            ('plan_id.company_id', '=', company.id), ('question_id.adapter_key', '=', 'approval_path'),
            ('question_id.retired_into', '=', False), ('question_id.hidden_from_client', '=', False),
            ('state', '!=', 'skipped')])
        decisions = answers._requirements_by_answer()
        edits = self.env['pb.cs.answer.edit'].sudo().search([('answer_id', 'in', answers.ids)])
        values = []
        for answer in answers:
            decision = decisions[answer.id]
            if decision.decision not in ('updated', 'rejected'):
                values.append((answer, answer._guided_value(decision)))
        values.extend((e.answer_id, e.value) for e in edits if e.base_revision == e.answer_id.revision)
        for answer, value in values:
            if not value or value.get('mode') != 'steps':
                continue
            steps = value.get('steps')
            steps = list(steps) if isinstance(steps, list) else []
            if isinstance(value.get('limit'), dict):
                steps.append(value['limit'].get('step'))
            for step in steps:
                if isinstance(step, dict) and step.get('who') == 'role' and isinstance(step.get('role'), str):
                    needed.setdefault(step['role'], set()).add(answer.question_id.name)
        return needed

    def _scopes(self, company):
        from odoo.addons.pb_group.models.pb_grouping import groupings_on
        scopes = {'': company.name}
        if 'pb.division' in self.env:
            divisions = self.env['pb.division.link'].sudo().search([('company_id', '=', company.id)]).division_id
            scopes.update(('division:%s' % d.id, d.name) for d in divisions if d.active)
        if groupings_on(self.env):
            # scope_options() is group-wide. A unit is selectable here only
            # when an employee of this company maps to one of its values.
            employees = self.env['hr.employee'].sudo()
            for group in self.env['pb.grouping'].sudo().search([('state', '=', 'live'), ('kind', '=', 'field')]):
                field = group._employee_field()
                if not field:
                    continue
                values = employees._read_group([('company_id', '=', company.id), ('active', '=', True)],
                                               [group.field_name], [])
                keys = {group._value_key(field, raw) for (raw,) in values if raw}
                for unit in group.unit_ids:
                    if unit.active and keys.intersection(unit.value_ids.mapped('key')):
                        scopes['unit:%d' % unit.id] = '%s · %s' % (group.name, unit.name)
        return scopes

    def choices(self, company):
        if self.model not in self.env:
            return dict(roles={}, scopes={})
        needed = self._needed(company)
        roles = {}
        for role in sorted(self._roles(), key=lambda r: (r.key not in needed, r.name, r.key)):
            labels = sorted(needed.get(role.key, ()))
            roles[role.key] = dict(label=role.name, pool=role.is_pool, needed_for=labels,
                                   note=_('Needed for %(requests)s', requests=', '.join(labels)) if labels else '')
        return dict(roles=roles, scopes=self._scopes(company))

    @staticmethod
    def _key(row):
        return row['role'], row.get('scope', '')

    def _sheet_row(self, row, options):
        self.company_matches(row.get('0'))
        scope = self._by_label(options['scopes'], row['1']) if row.get('1') else ''
        role = self._by_label(options['roles'], row.get('2'), role=True)
        people = [name.strip() for name in row.get('3', '').split(',')]
        if options['roles'][role]['pool']:
            return dict(role=role, scope=scope, people=people)
        if len(people) > 2:
            raise UserError(_('Choose one holder and at most one backup.'))
        return dict(role=role, scope=scope, holder=people[0], backup=people[1] if len(people) == 2 else False)

    def clean(self, payload):
        return self._clean_rows(payload, restoring=False)

    def _clean_rows(self, payload, *, restoring):
        if self.no_change(payload):
            return dict(rows=[])
        rows = self._rows(payload)
        roles = {r.key: r for r in self._roles()}
        scopes = self._scopes(self.env.company)
        result = {}
        for index, row in enumerate(rows):
            _keys(row, ('role', 'scope', 'holder', 'backup', 'people', 'clear'))
            key, scope = row.get('role'), row.get('scope', '')
            if (not isinstance(key, str) or key not in roles
                    or not isinstance(scope, str) or scope not in scopes):
                raise UserError(_('Choose a responsibility and an area from the list.'))

            def box(field, label):
                return approval_box(self.env, roles[key].name, label, field, row=index)

            def person(value):
                return approval_person(self.env, self.env.company, value, restoring=restoring)

            with box('scope', _('Part of the business')):
                if (key, scope) in result:
                    raise UserError(_('Use one row for each responsibility in the same area.'))
            item = dict(role=key, scope=scope)
            if row.get('clear') is True:
                _keys(row, ('role', 'scope', 'clear'))
                item['clear'] = True
            elif roles[key].is_pool:
                _keys(row, ('role', 'scope', 'people'))
                people = row.get('people')
                with box('people', _('Group member')):
                    if not isinstance(people, list) or not people:
                        raise UserError(_('Choose at least one person for this group.'))
                ids = []
                for position, uid in enumerate(people):
                    with box('member-%s' % position, _('Group member %s', position + 1)):
                        matched = person(uid)
                        if matched in ids:
                            raise UserError(_('List each person only once.'))
                        ids.append(matched)
                # The Matrix retains the first named member separately.
                item['people'] = [ids[0], *sorted(ids[1:])]
            else:
                _keys(row, ('role', 'scope', 'holder', 'backup'))
                with box('holder', _('Who approves?')):
                    item['holder'] = person(row.get('holder'))
                with box('backup', _('Backup (optional)')):
                    backup = row.get('backup')
                    item['backup'] = False if backup is None or backup is False else person(backup)
                    if item['holder'] == item['backup']:
                        raise UserError(_('Choose someone else as the backup.'))
            result[key, scope] = item
        return dict(rows=[result[key] for key in sorted(result)])

    def _seats(self, company, payload):
        keys = {self._key(row) for row in payload['rows']} if payload else None
        seats = self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True)])
        result = {}
        for seat in seats:
            key = seat.role_key, seat.scope_key or ''
            if keys is None or key in keys:
                result.setdefault(key, []).append(seat)
        return result

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason or not payload:
            return reason
        from odoo.addons.pb_approval_config.models.matrix_facade import MAX_TEXT
        seats = self._seats(company, payload)
        for row in payload['rows']:
            matches = seats.get(self._key(row), [])
            if not matches:
                continue
            seat = matches[0]
            # The service edits one active row by role and scope, never by
            # appointment id. Do not pick a period or discard a dated ending.
            if (len(matches) != 1 or not seat._covers(fields.Date.context_today(seat))
                    or not seat._members()
                    or (row.get('clear') and seat.date_to)
                    or len(seat.note or '') > MAX_TEXT):
                return self._blocked_at(_('Check the dates and notes for this responsibility.'))
        return False

    def _row(self, key, seat):
        row = dict(role=key[0], scope=key[1])
        if not seat:
            return dict(row, clear=True)
        if seat.role_id.is_pool:
            ids = seat._members().ids
            first = seat._first_member().id
            return dict(row, people=[first, *sorted(set(ids) - {first})]) if ids else dict(row, clear=True)
        return dict(row, holder=seat.user_id.id, backup=seat.backup_user_id.id)

    def current(self, company, payload=None):
        seats = self._seats(company, payload)
        if payload:
            keys = [self._key(row) for row in payload['rows']]
        else:
            roles = set(self._roles().mapped('key'))
            scopes = self._scopes(company)
            keys = sorted({(role, '') for role in roles}
                          | {key for key in seats if key[0] in roles and key[1] in scopes})
        return dict(rows=[self._row(key, seats.get(key, [None])[0]) for key in keys])

    def hidden(self, company, payload):
        # Include the id and members in the post-save guard, even for
        # replacements whose dates and visible names happen to be the same.
        return dict(appointments=[dict(id=s.id, people=sorted(s._members().ids), holder=s.user_id.id,
                                       role=s.role_key, scope=s.scope_key or '', start=str(s.date_from or ''),
                                       end=str(s.date_to or ''), note=s.note or '',
                                       backup=s.backup_user_id.id, pool=s.role_id.is_pool)
                                  for seats in self._seats(company, payload).values() for s in seats])

    def target_ids(self, company, payload):
        return [s.id for seats in self._seats(company, payload).values() for s in seats]

    def same_target(self, company, saved, records):
        # A clear leaves no active ids. An empty fields.Json list reads
        # back as False after invalidation. No nonempty target can match it.
        return self.target_ids(company, saved) == (records or [])

    def _pool_warning(self, before, remaining):
        # The Matrix keeps a historic backup on an existing group but
        # cannot put it back when creating a replacement after a clear.
        if any(row['pool'] and row['backup'] and self._key(row) not in remaining
               for row in before['appointments']):
            return _('You cannot undo this change here because Approval Matrix cannot restore the group’s old backup.')
        return False

    def undo_issue(self, company, snapshot):
        old = snapshot.get('value')
        if old:
            if self.hidden(company, old) != snapshot.get('saved_hidden'):
                return _('Someone changed this responsibility after you saved it. Check it in Approval Matrix.')
            remaining = {self._key(row) for row in snapshot['saved_hidden']['appointments']}
            warning = self._pool_warning(snapshot['hidden'], remaining)
            if warning:
                return warning
            try:
                self._clean_rows(old, restoring=True)
            except UserError:
                return _('The previous holder or backup is no longer available. Choose someone in Approval Matrix.')
        return False

    def extra_lines(self, company, payload, snapshot=None):
        if not snapshot:
            if any(row.get('clear') for row in payload['rows']):
                remaining = {self._key(row) for row in payload['rows'] if not row.get('clear')}
                warning = self._pool_warning(self.hidden(company, payload), remaining)
                if warning:
                    return [('', warning)]
            try:
                self._clean_rows(self.current(company, payload), restoring=True)
            except UserError:
                return [('', _('You cannot undo this change here because a previous holder or backup is unavailable.'))]
        return []

    def review_notes(self, payload, after_lines):
        return after_lines[len(payload['rows']):]

    def lines(self, payload, company):
        if self.no_change(payload):
            return [('', _('Keep what is set now'))]
        roles = {role.key: role.name for role in self._roles()}
        scopes = self._scopes(company)
        lines = []
        for row in payload['rows']:
            label = roles.get(row['role'], _('Responsibility'))
            if row['scope']:
                label += ' · ' + scopes.get(row['scope'], _('Part of the business'))
            if row.get('clear'):
                text = _('Nobody yet')
            elif 'people' in row:
                members = self.env['res.users'].sudo().browse(row['people']).exists()
                visible = members.filtered(lambda u: not u.share and not support_account(self.env, u))
                text = ', '.join(self._name(company, uid) for uid in (visible.ids or row['people'][:1]))
            else:
                text = self._name(company, row['holder'])
                pair = [row['holder'], row['backup']] if row.get('backup') else []
                if pair and not any(user.share or support_account(self.env, user)
                                    for user in self.env['res.users'].sudo().browse(pair).exists()):
                    text = _('%(holder)s, with %(backup)s as backup', holder=text,
                             backup=self._name(company, row['backup']))
            lines.append((label, text))
        return lines

    def confirmation(self, payload, company):
        return [dict(code='waiting', message=_('Requests already waiting can move to these people straight away.'))]

    def restore_snapshot(self, company, saved, records, snapshot):
        before = self._clean_rows(snapshot['value'], restoring=True)
        issue = self.blocked(company, before)
        if issue:
            raise UserError(issue)
        appointments = snapshot['hidden']['appointments']
        self._write_rows(before, {self._key(item): item for item in appointments})
        self.verify(company, before, saved)
        # A cleared appointment is archived by the Matrix. Its replacement
        # has a fresh id, but must have exactly the old dates, note and people.
        actual = self.hidden(company, before)['appointments']

        def comparable(rows):
            return {self._key(r): {k: v for k, v in r.items() if k != 'id'} for r in rows}

        if comparable(actual) != comparable(appointments):
            raise UserError(_('The earlier value could not be restored. Nothing was changed.'))

    def _save_reviewed(self, value, snapshot):
        return self._write_rows(value, {})

    def _write_rows(self, value, restoring):
        company = self.env.company
        warning = self.confirmation(value, company)[0]
        if warning['code'] not in self.confirmations:
            raise UserError(warning['message'])
        matrix = self.env[self.model]
        seats = self._seats(company, value)
        for row in value['rows']:
            key = self._key(row)
            seat = seats.get(key, [None])[0]
            if row == self._row(key, seat):
                continue
            if row.get('clear'):
                matrix.clear_responsibility(company.id, *key)
            else:
                people = row.get('people')
                prior = restoring.get(key)
                start = (fields.Date.to_date(prior['start']) if prior and prior['start']
                         else seat.date_from if seat else False)
                dates = (start, seat.date_to if seat else False, prior['note'] if prior else '')
                setter = matrix.set_responsibility
                restore = {}
                if prior and any(support_account(self.env, user) and not user._can_hold_approval_seat(company)
                                 for user in self.env['res.users'].sudo().browse(prior['people']).exists()):
                    setter = matrix._set_responsibility
                    restore = dict(previous_members=prior['people'])
                result = setter(company.id, *key, people[0] if people else row['holder'],
                                backup_user_id=row.get('backup'), pool_user_ids=people,
                                date_from=start, note=dates[2], **restore)
                saved = self._seats(company, dict(rows=[row])).get(key, [])
                if (len(saved) != 1 or saved[0].id != result['id'] or (seat and saved[0] != seat)
                        or (saved[0].date_from, saved[0].date_to, saved[0].note or '') != dates):
                    raise UserError(_('The appointment could not be checked. Nothing was changed.'))
        return self.target_ids(company, value)


class ApprovalCover(ApprovalPeople):
    name = 'approval_cover'
    sensitivity = 'approvals'

    def save_access(self, company, payload, undo=False):
        reason = super().save_access(company, payload, undo)
        if reason:
            return reason
        if not self.env[self.model]._is_admin() and (
                undo or any(row['principal'] != self.env.uid for row in payload['rows'])):
            return _('Ask someone who can set up approvals to check this.')
        return False

    def choices(self, company):
        roles = {r.key: r.name for r in self._roles()} if self.model in self.env else {}
        return dict(roles=roles, all=_('All responsibilities'))

    def _sheet_row(self, row, options):
        roles = 'all' if row.get('2') == options['all'] else [
            self._by_label(options['roles'], label.strip(), role=True) for label in row.get('2', '').split(',')]
        return dict(principal=row.get('0'), delegate=row.get('1'), roles=roles,
                    date_from=row.get('3'), date_to=row.get('4'), reason=row.get('5'))

    @staticmethod
    def _cover_date(value):
        try:
            return date.fromisoformat(value)
        except (ValueError, TypeError):
            raise UserError(_('Enter the start and end dates.')) from None

    @staticmethod
    def _overlap(a, b):
        return a['date_from'] <= b['date_to'] and b['date_from'] <= a['date_to']

    @staticmethod
    def _chain(a, b):
        return a['principal'] == b['delegate'] or a['delegate'] == b['principal']

    @staticmethod
    def _same_work(a, b):
        return a['principal'] == b['principal'] and (
            a['roles'] == 'all' or b['roles'] == 'all' or set(a['roles']).intersection(b['roles']))

    @staticmethod
    def _order(row):
        return row['date_from'], row['principal'], tuple(row['roles']), row['delegate'], row['date_to'], row['reason']

    def clean(self, payload):
        return self._checked_cover(payload, historical=False)

    def confirmed_cover(self, payload):
        # Only for displaying a previously confirmed answer. The save and
        # review paths must still refuse a new period ending in the past.
        return self._checked_cover(payload, historical=True)

    def _checked_cover(self, payload, *, historical):
        rows = self._rows(payload)
        from odoo.addons.pb_approval_config.models.matrix_facade import MAX_TEXT
        allowed = self.choices(self.env.company)['roles']
        today = fields.Date.context_today(self.env['biz.approval.delegation'])
        result = []
        for index, row in enumerate(rows):
            _keys(row, ('principal', 'delegate', 'roles', 'date_from', 'date_to', 'reason'))

            def box(field, label):
                return approval_box(self.env, _('Cover %s', index + 1), label, field, row=index)

            # Check a supplied end date before looking up people. An incomplete
            # row without dates can still identify a problem in a person box.
            with box('date_to', _('Cover dates')):
                end = self._cover_date(row['date_to']) if row.get('date_to') else None
                expired = end is not None and end < today
                if expired and not historical:
                    raise UserError(_('Cover must end today or later.'))

            def person(uid):
                # A completed, confirmed period is history, even if someone has since left.
                if historical and expired and type(uid) is int and 0 < uid <= 2147483647:
                    return uid
                return approval_person(self.env, self.env.company, uid)

            with box('principal', _('Who will be away?')):
                principal = person(row.get('principal'))
            with box('delegate', _('Who will cover for them?')):
                delegate = person(row.get('delegate'))
                if principal == delegate:
                    raise UserError(_('A person cannot cover for themselves.'))
            with box('date_to' if row.get('date_from') else 'date_from', _('Cover dates')):
                start = self._cover_date(row.get('date_from'))
                if end is None:
                    raise UserError(_('Enter the start and end dates.'))
                if end < start:
                    raise UserError(_('The end date must be on or after the start date.'))
            with box('reason', _('Reason for cover')):
                reason = row.get('reason')
                if not isinstance(reason, str) or not reason.strip() or len(reason.strip()) > MAX_TEXT or '\x00' in reason:
                    raise UserError(_('Give a reason in up to %(count)s characters.', count=MAX_TEXT))
            with box('roles', _('Choose responsibilities')):
                roles = row.get('roles')
                if roles != 'all':
                    if (not isinstance(roles, list) or not roles or len(roles) > len(allowed)
                            or any(not isinstance(k, str) or k not in allowed for k in roles)
                            or len(set(roles)) != len(roles)):
                        raise UserError(_('Choose the responsibilities or select all of them.'))
                    roles = sorted(roles)
            item = dict(principal=principal, delegate=delegate, roles=roles, date_from=start.isoformat(),
                        date_to=end.isoformat(), reason=reason.strip())
            with box('date_to', _('Cover dates')):
                for other in result:
                    if self._overlap(item, other) and (self._chain(item, other) or self._same_work(item, other)):
                        raise UserError(_('Cover cannot be passed on or assigned twice for the same dates.'))
            result.append(item)
        return dict(rows=sorted(result, key=self._order))

    def _active(self, company):
        return self.env['biz.approval.delegation'].sudo().search([
            ('company_id', '=', company.id), ('state', 'in', ['active', 'draft'])])

    @staticmethod
    def _row(record):
        return dict(principal=record.principal_user_id.id, delegate=record.delegate_user_id.id,
                    date_from=str(record.date_from), date_to=str(record.date_to),
                    roles=sorted(record.role_ids.mapped('key')) or 'all', reason=record.reason)

    def _matching(self, company, payload):
        for record in self._active(company):
            row = self._row(record)
            if not payload or any(self._overlap(row, other) and self._same_work(row, other)
                                  for other in payload['rows']):
                yield record, row

    def current(self, company, payload=None):
        return dict(rows=sorted((row for record, row in self._matching(company, payload)), key=self._order))

    def hidden(self, company, payload):
        return dict(cover=[dict(id=r.id, state=r.state) for r, row in self._matching(company, payload)])

    def target_ids(self, company, payload):
        return [record.id for record, row in self._matching(company, payload)]

    def same_target(self, company, saved, records):
        return set(records) <= set(self.target_ids(company, saved))

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason or not payload:
            return reason
        existing = self.current(company, payload)['rows']
        for row in payload['rows']:
            if row in existing:
                continue
            # The engine forbids chains across companies too. Never reveal
            # another company's names, dates or reasons.
            if self.env['biz.approval.delegation'].sudo().search_count([
                    ('state', 'in', ['active', 'draft']), ('date_from', '<=', row['date_to']),
                    ('date_to', '>=', row['date_from']), '|', ('principal_user_id', '=', row['delegate']),
                    ('delegate_user_id', '=', row['principal'])], limit=1):
                return _('Someone providing cover cannot pass it on during the same dates.')
            if any(self._overlap(row, prior) and self._same_work(row, prior) for prior in existing):
                return self._blocked_at(_('Someone already covers this work on those dates.'))
        return False

    def lines(self, payload, company):
        options = self.choices(company)
        lines = []
        for row in payload['rows']:
            roles = (options['all'] if row['roles'] == 'all' else
                     ', '.join(options['roles'].get(key, _('Responsibility')) for key in row['roles']))
            label = _('%(delegate)s covers for %(principal)s', delegate=self._name(company, row['delegate']),
                      principal=self._name(company, row['principal']))
            dates = ' – '.join(format_date(self.env, fields.Date.to_date(row[key]), date_format='d MMM y')
                               for key in ('date_from', 'date_to'))
            lines.append((label, ' · '.join([roles or options['all'], dates, row['reason']])))
        return lines or [('', _('No cover arranged.'))]

    def extra_lines(self, company, payload, snapshot=None):
        return [] if snapshot else [('', _('Cover cannot be deleted, only ended early.'))]

    def review_notes(self, payload, after_lines):
        return after_lines[max(1, len(payload['rows'])):]

    def _save_reviewed(self, value, snapshot):
        company = self.env.company
        matrix = self.env[self.model]
        existing = self.current(company, value)['rows']
        records = []
        for item in value['rows']:
            if item in existing:
                continue
            roles = item['roles']
            role_ids = [] if roles == 'all' else self._roles(roles).ids
            if roles != 'all' and (not role_ids or len(role_ids) != len(roles)):
                raise UserError(_('Choose the responsibilities or select all of them.'))
            result = matrix.set_delegation(dict(
                company_id=company.id, principal_user_id=item['principal'], delegate_user_id=item['delegate'],
                role_ids=role_ids,
                date_from=item['date_from'], date_to=item['date_to'],
                reason=item['reason']))
            records.append(result['id'])
        if set(records) != {r.id for r, row in self._matching(company, value) if row not in existing}:
            raise UserError(_('Cover could not be checked. Nothing was changed.'))
        return records

    def restore_snapshot(self, company, saved, records, snapshot):
        # Already-matching hand-overs are part of Before. Never stop those.
        expected = {r.id for r, row in self._matching(company, saved) if row not in snapshot['value']['rows']}
        if not expected or expected != set(records):
            raise UserError(_('Check the current cover in Approval Matrix.'))
        for ident in expected:
            self.env[self.model].end_delegation(ident)
        stopped = self.env['biz.approval.delegation'].sudo().search_count([
            ('company_id', '=', company.id), ('id', 'in', list(expected)), ('state', '=', 'revoked')])
        if stopped != len(expected) or self.hidden(company, saved) != snapshot['hidden']:
            raise UserError(_('The earlier value could not be restored. Nothing was changed.'))
        self.verify(company, snapshot['value'], saved)
