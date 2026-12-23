"""Ticket data stays with the customer. Only private methods can access it.

No generic model ACLs or ir.attachment download tokens. Both clients and
platform agents go through the same explicit operation and file checks.
"""
import base64
import html
import io
import logging
import re
import time
from contextlib import contextmanager
from uuid import uuid4

from PIL import Image
from odoo import api, fields, models, SUPERUSER_ID
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

DEFAULT = {'raise': [True, True, False], 'company': [True, True, False]}
STATES = ['New', 'In progress', 'Waiting on client', 'Resolved']
PRIORITIES = ['Urgent', 'High', 'Normal', 'Low']
MINUTES = [60, 240, 480, 1440]
MASTER = 'payobook'


def require(ok):
    if not ok:
        raise AccessError('You do not have access to this ticket or action.')


def number(value, limit=2147483647):
    if type(value) is not int or not 0 <= value < limit:
        raise UserError('Please check your selection.')
    return value


def text(value, limit=8000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or '\x00' in value:
        raise UserError('Enter text up to %d characters.' % limit)
    return value.strip()


def plain(value, limit=600):
    """One line of plain text. Cuts what is too long and never raises."""
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str):
        return ''
    # Cut first so a very long value cannot make the patterns below slow.
    value = html.unescape(value[:limit * 10])
    # The database refuses null characters and half characters in JSON. They go
    # first: taken out later, they could leave a whole tag behind.
    value = re.sub(r'[\x00-\x08\x0e-\x1f\x7f\ud800-\udfff]', '', value)
    before = None
    while before != value:
        before = value
        # Nothing after the last > can be a closed tag. Skipping it keeps this fast.
        head, end, tail = value.rpartition('>')
        value = re.sub(r'<[/!?a-z][^>]*>', ' ', head + end, flags=re.I) + tail
    # What is left has no closing mark. A space stops it from being a tag.
    value = re.sub(r'<(?=[/!?a-z])', '< ', value, flags=re.I)
    return ' '.join(value.split())[:limit].strip()


def lines(value, limit):
    """The newest lines of a list, as plain text. A chat line may name its speaker."""
    result = []
    for item in value[-limit:] if isinstance(value, list) else []:
        if isinstance(item, dict):
            who, said = plain(item.get('who'), 80), plain(item.get('text'))
            item = f'{who}: {said}' if who and said else said
        item = plain(item)
        if item:
            result.append(item)
    return result


def payai_notes(value):
    """What PayAI Desk found, for the ticket. Anything unexpected is dropped."""
    if not isinstance(value, dict):
        return {}
    notes = {key: plain(value.get(key)) for key in ('record', 'found')}
    notes.update(tried=lines(value.get('tried'), 20), conversation=lines(value.get('conversation'), 30))
    notes = {key: item for key, item in notes.items() if item}
    case = plain(value.get('case_id'), 40)
    return dict(notes, case_id=case) if notes and case else notes


def support_note(value):
    """The fix PayAI Desk worked out, for the support team only. Same cleaning rules."""
    if not isinstance(value, dict):
        return {}

    def first(key, limit):
        return value[key][:limit] if isinstance(value.get(key), (list, tuple)) else []
    facts = [{part: plain(fact.get(part), 300) for part in ('label', 'value')}
             for fact in first('facts', 12) if isinstance(fact, dict)]
    note = dict(reason=plain(value.get('reason')), facts=[fact for fact in facts if any(fact.values())],
                fix_steps=[step for step in (plain(item, 300) for item in first('fix_steps', 12)) if step],
                where=[place for place in (plain(item, 300) for item in first('where', 6)) if place])
    return {key: item for key, item in note.items() if item}


class Policy(models.Model):
    _name = 'pb.desk.policy'
    _description = 'Company ticket permissions'
    company_id = fields.Many2one('res.company', required=True, ondelete='cascade')
    rules = fields.Json(required=True)
    revision = fields.Integer(default=1)
    _one = models.Constraint('unique(company_id)', 'This company already has ticket settings.')


class Ticket(models.Model):
    _name = 'pb.desk.ticket'
    _description = 'Help desk request'
    _order = 'id desc'

    company_id = fields.Many2one('res.company', required=True, index=True, ondelete='restrict')
    requester_id = fields.Many2one('res.users', required=True, index=True, ondelete='restrict')
    subject = fields.Char(required=True)
    # The ticket and its append-only conversation change together under one revision.
    details = fields.Json(required=True)
    # The fix PayAI Desk worked out. It never belongs in `details`, which people
    # on the client side can read. NO_ACCESS refuses every user, whatever access
    # rules somebody adds later: only this service reads it, for the support inbox.
    payai_support = fields.Json(string='Support note', groups=fields.NO_ACCESS)
    revision = fields.Integer(default=1)
    receipt = fields.Char(required=True, index=True, default=lambda self: uuid4().hex)
    _once = models.Constraint('unique(receipt)', 'This ticket was already received.')


class File(models.Model):
    _name = 'pb.desk.file'
    _description = 'Private help desk file'

    ticket_id = fields.Many2one('pb.desk.ticket', required=True, index=True, ondelete='cascade')
    internal = fields.Boolean()
    name = fields.Char(required=True)
    mime = fields.Char(required=True)
    content = fields.Binary(required=True, attachment=False)

    @api.model
    def _attach(self, ticket, files, internal, limit=2):
        require(isinstance(files, list) and len(files) <= limit)
        result = []
        for item in files:
            name = re.sub(r'[/\\\x00-\x1f]', '_', text(item['name'], 200))
            ext = name.rsplit('.', 1)[-1].lower()
            image = ext in ('png', 'jpg', 'jpeg', 'webp')
            encoded = item['url'].split(',', 1)[-1]
            try:
                raw = base64.b64decode(encoded, validate=True)
                if not raw or len(raw) > (2000000 if image else 500000):
                    raise ValueError()
                if image:
                    with Image.open(io.BytesIO(raw), formats=['PNG', 'JPEG', 'WEBP']) as img:
                        if img.width * img.height > 16000000 or img.format.lower() != ('jpeg' if ext == 'jpg' else ext):
                            raise ValueError()
                        mime = 'image/' + img.format.lower()
                        img.verify()
                elif ext == 'pdf' and raw.startswith(b'%PDF-'):
                    mime = 'application/pdf'
                elif ext in ('txt', 'csv') and '\x00' not in raw.decode('utf-8'):
                    mime = 'text/plain'
                else:
                    raise ValueError()
            except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
                raise UserError('Check the file type and size. Images can be up to 2 MB and other files 500 KB.') from exc
            record = self.create(dict(ticket_id=ticket.id, internal=internal, name=name,
                                      mime=mime, content=encoded))
            result.append(dict(id=record.id, name=name, image=image))
        return result


class Desk(models.AbstractModel):
    _name = 'pb.desk'
    _description = 'Help desk service'

    def _team(self):
        # Installing this addon or becoming a customer administrator can never
        # grant cross-database access. Only the platform runs Mission Control.
        return (self.env.cr.dbname == MASTER and 'pb.tenants' in self.env
                and self.env.user.has_group('base.group_system'))

    def _desk_support_note(self, case_id, uid):
        """What the support team should know about a PayAI Desk case.

        Extension point. Return {reason, facts: [{label, value}], fix_steps: [text],
        where: [text]}, and only when the case belongs to `uid`. The case number
        comes from the browser, so it proves nothing by itself.
        """
        return {}

    def _support_note_for(self, row):
        """Fetch the note here on the server. Nothing the browser sends can be one."""
        context = row.get('context')
        notes = context.get('payai') if isinstance(context, dict) else None
        case = str(notes.get('case_id', '')) if isinstance(notes, dict) else ''
        if not re.fullmatch('[0-9]{1,9}', case) or not int(case):
            return {}
        try:
            with self.env.cr.savepoint():
                return support_note(self._desk_support_note(int(case), self.env.uid))
        except Exception:  # The person still needs their ticket.
            _logger.exception('No support note for PayAI Desk case %s', case)
            return {}

    def _role(self, user, company):
        if not user.active or company not in user.sudo().company_ids:
            return -1
        if user.share:
            return 2 if self.env['hr.employee'].sudo().search_count([
                ('user_id', '=', user.id), ('company_id', '=', company.id)], limit=1) else -1
        # Match workspace settings. The Access team ability alone is not
        # tenant administration. Administrators may also hold the HR role.
        groups = user.sudo().all_group_ids
        role = self.env.ref('pb_vendor_access.role_tenant_administrator', raise_if_not_found=False)
        admin_group = role and role.sudo().active and role.sudo().membership_group_id
        if self.env.ref('base.group_system') in groups or (admin_group and admin_group in groups):
            return 1
        return 0 if self.env.ref('hr.group_hr_manager') in groups else 2

    def _policy(self, company):
        return self.env['pb.desk.policy'].sudo().search([('company_id', '=', company.id)], limit=1)

    def _rights(self, user=None, company=None, rules=None):
        user = user or self.env.user
        company = company or self.env.company
        role = self._role(user, company)
        rules = rules or self._policy(company).rules or DEFAULT
        flags = rules.get('people', {}).get(str(user.id))
        enabled = role >= 0 and not user._is_public()
        def has(key):
            return bool(enabled and (flags[key] if flags else rules[key][role]))
        return dict(raiseTicket=has('raise'), browse=has('company'), configure=role == 1,
                    role=role, company=company.id, team=self._team())

    def _save_rules(self, payload):
        require(self._rights()['configure'])
        company = self.env.company
        policy = self._policy(company)
        if payload['revision'] != (policy.revision or 0):
            raise UserError('Someone changed these settings. Refresh to see them.')
        rules = {}
        for key in DEFAULT:
            vals = payload['rules'][key]
            require(isinstance(vals, list) and len(vals) == 3 and all(type(v) is bool for v in vals))
            rules[key] = vals
        people = dict((policy.rules or {}).get('people', {}))
        for uid, flags in payload.get('changes', {}).items():
            person = self.env['res.users'].sudo().browse(number(int(uid))).exists()
            require(person and self._role(person, company) >= 0 and not person._is_public())
            if flags is None:
                people.pop(uid, None)
            else:
                require(all(type(flags[k]) is bool for k in DEFAULT))
                people[str(person.id)] = {k: flags[k] for k in DEFAULT}
        rules['people'] = people
        if policy:
            policy.write(dict(rules=rules, revision=policy.revision + 1))
        else:
            self.env['pb.desk.policy'].sudo().create(dict(company_id=company.id, rules=rules))

    def _sources(self):
        require(self._team())
        self.env['pb.tenants']._require_admin()
        tenants = self.env['pb.tenant'].sudo().search([('state', 'in', ['live', 'trial'])])
        return {t.id: t.slug for t in tenants if re.fullmatch('[a-z][a-z0-9-]*', t.slug)
                and t.slug not in ('abm', MASTER, 'postgres', 'template0', 'template1')}

    @contextmanager
    def _source(self, team, source):
        if team:
            sources = self._sources()
            if source:
                require(source in sources)
                # The target comes exclusively from the live tenant registry.
                with self.env['pb.tenants']._tenant_env(sources[source]) as env:
                    require('pb.desk.ticket' in env)
                    yield env
                return
        require(source == 0)
        yield self.env

    def _agents(self):
        require(self._team())
        users = self.env.ref('base.group_system').sudo().all_user_ids
        return {u.id: u.name for u in users if u.active and not u.share and u.id != SUPERUSER_ID}

    def _company(self, env, company, team):
        if not team:
            require(company == self.env.company.id)
        record = env['res.company'].sudo().browse(company).exists()
        require(record and record.active)
        return record

    def _domain(self, company, team):
        domain = [('company_id', '=', company.id)]
        if not team:
            rights = self._rights()
            require(rights['browse'] or rights['raiseTicket'])
            if not rights['browse']:
                domain.append(('requester_id', '=', self.env.uid))
        return domain

    def _people(self, env, company, rules, team):
        result = []
        users = env['res.users'].sudo().search([('company_ids', 'in', [company.id]), ('id', '!=', SUPERUSER_ID)])
        for user in users:
            if user._is_public():
                continue
            rights = env['pb.desk']._rights(user, company, rules)
            if rights['role'] >= 0 and (not team or rights['raiseTicket']):
                result.append(dict(id=user.id, name=user.name, role=rights['role']))
        return result

    def _snapshot(self, team):
        rights = self._rights()
        inbox = team and self._team()
        result = dict(rights=rights, uid=self.env.uid, name=self.env.user.name, clients=[], tickets=[],
                      agents=self._agents() if team else {})
        for source in ([0, *self._sources()] if team else [0]):
            with self._source(team, source) as env:
                companies = env['res.company'].sudo().search([]) if team else self.env.company
                for company in companies:
                    policy = env['pb.desk']._policy(company)
                    rules = policy.rules or DEFAULT
                    people = []
                    if team or rights['configure']:
                        people = self._people(env, company, rules, team)
                    if not team:
                        if rights['configure']:
                            result.update(rules=rules, revision=policy.revision or 0, people=people)
                        people = [dict(name=self.env.user.name, id=self.env.uid)]
                    result['clients'].append(dict(name=company.name, company=company.id, source=source, people=people))
                    if not team and not (rights['browse'] or rights['raiseTicket']):
                        require(rights['configure'])
                        continue
                    records = env['pb.desk.ticket'].sudo().search(self._domain(company, team))
                    for record in records:
                        info = dict(record.details)
                        if not team:
                            info['msgs'] = [dict(m) for m in info['msgs'] if not (m.get('note') or m.get('private'))]
                            info['updated'] = info['msgs'][-1]['at']
                            info.pop('stars', None)
                            info.pop('a', None)
                            for m in info['msgs']:
                                m.pop('actor', None)
                        else:
                            info['star'] = self.env.uid in info.pop('stars', [])
                        if inbox and record.payai_support:
                            info['payai_support'] = record.payai_support
                        result['tickets'].append(dict(info, ref=record.id, rev=record.revision,
                            c=len(result['clients']) - 1, user=record.requester_id.id,
                            reporter=record.requester_id.name, title=record.subject))
        return result

    def _download(self, team, source, company, file_id):
        with self._source(team, source) as env:
            company = self._company(env, company, team)
            item = env['pb.desk.file'].sudo().browse(file_id).exists()
            require(item and (team or not item.internal))
            require(env['pb.desk.ticket'].sudo().search_count(
                self._domain(company, team) + [('id', '=', item.ticket_id.id)]))
            return item.name, item.mime, base64.b64decode(item.content)


    def _perform(self, team, payload):
        require(type(team) is bool)
        op = payload['op']
        if op == 'snapshot':
            return self._snapshot(team)
        if op == 'policy':
            require(not team)
            self._save_rules(payload)
            return {}
        source = number(payload['source'])
        with self._source(team, source) as env:
            company = self._company(env, number(payload['company']), team)
            domain = self._domain(company, team)
            tickets = env['pb.desk.ticket'].sudo()
            if op == 'create':
                rows = payload['rows']
                require(isinstance(rows, list) and 1 <= len(rows) <= (100 if team else 1))
                person = self._reporter(env, company, team, payload)
                receipt = text(payload['receipt'], 36)
                require(re.fullmatch('[a-f0-9-]{32,36}', receipt))
                ids = []
                for i, row in enumerate(rows):
                    key = f'{source}:{self.env.uid}:{company.id}:{person.id}:{receipt}:{i}'
                    existing = tickets.search([('receipt', '=', key)], limit=1)
                    if existing:
                        ids.append(existing.id)
                        continue
                    now = int(time.time() * 1000)
                    p = number(row['p'], 4)
                    info = dict(s=0, a=0, p=p, topic=number(row['topic'], 6), msgs=[],
                                ch=number(row['ch'], 5) if team else 1, created=now, updated=now,
                                due=now + MINUTES[p] * 60000, score=0)
                    ticket = tickets.create(dict(company_id=company.id, requester_id=person.id,
                        subject=text(row['title'], 120), receipt=key, details=dict(info, msgs=[])))
                    message = self._message(env, ticket, row, now, False, team, 4)
                    if 'context' in message:
                        info['context'] = message.pop('context')
                    info['msgs'].append(message)
                    ticket.details = info
                    note = {} if team else self._support_note_for(row)
                    if note:
                        ticket.payai_support = note
                    ids.append(ticket.id)
                return dict(ids=ids)
            items = payload['items']
            require(isinstance(items, list) and 1 <= len(items) <= (100 if team else 1))
            for item in items:
                ticket = tickets.search(domain + [('id', '=', number(item['ref']))], limit=1)
                require(ticket)
                if number(item['rev']) != ticket.revision:
                    raise UserError('This ticket has changed. Refresh the page before saving.')
                if not team:
                    require(self._rights()['raiseTicket'] and ticket.requester_id.id == self.env.uid)
                self._update(env, company, ticket, team, payload)
            return {}

    def _reporter(self, env, company, team, payload):
        person = (env['res.users'].sudo().browse(number(payload['user'])).exists()
                  if team else self.env.user)
        require(person and person.id != SUPERUSER_ID and env['pb.desk']._rights(person, company)['raiseTicket'])
        return person

    def _message(self, env, ticket, payload, now, staff, team, limit=2):
        internal = staff and payload.get('note') is True
        message = dict(at=now, text=text(payload['body']), by=int(staff), note=internal,
                       files=env['pb.desk.file'].sudo()._attach(ticket, payload.get('files', []), internal, limit))
        if team:
            message['actor'] = self.env.uid
        if staff:
            message['author'] = self.env.user.name
        if not team and payload.get('context'):
            ctx = payload['context']
            message['context'] = dict(module=text(ctx['module'], 100), screen=text(ctx['screen'], 120),
                reporter=self.env.user.name, company=ticket.company_id.name, at=now)
            if ctx.get('navigation'):
                message['context']['navigation'] = text(ctx['navigation'], 500)
            notes = payai_notes(ctx.get('payai'))
            if notes:
                message['context']['payai'] = notes
        return message

    def _update(self, env, company, ticket, team, payload):
        info = dict(ticket.details)
        messages = list(info['msgs'])
        now = int(time.time() * 1000)
        op = payload['op']
        actor = self.env.uid

        def event(label, private=True, **extra):
            messages.append(dict(at=now, text=label, event=True, private=private, actor=actor, **extra))

        def owner(uid):
            if uid == info['a']:
                return
            agents = self._agents()
            require(uid == 0 or uid in agents)
            info.update(a=uid, owner=agents.get(uid, ''))
            event('Assigned to ' + agents[uid] if uid else 'Removed assignment')

        def state(value):
            if value == info['s']:
                return
            if value < 2 and info['s'] >= 2:
                info['due'] = now + MINUTES[info['p']] * 60000
            info.update(s=value, score=0)
            event('Status changed to ' + STATES[value], False, state=value)

        def reply(staff):
            message = self._message(env, ticket, payload, now, staff, team)
            messages.append(message)
            if message['note']:
                return
            if staff and not info['a']:
                owner(actor)
            if (not staff and info['s'] >= 2) or (staff and info['s'] == 0):
                state(1)
            info['due'] = now + MINUTES[info['p']] * 60000
            if op == 'append':
                message['source'] = number(payload['ch'], 5) if team else 1

        if op == 'reply':
            reply(team)
        elif op == 'append':
            require(info['s'] != 3 and self._reporter(env, company, team, payload).id == ticket.requester_id.id)
            reply(False)
        elif op == 'rate':
            require(not team and info['s'] == 3 and not info['score'] and payload['score'] in (-1, 1))
            info['score'] = payload['score']
        elif op == 'star':
            require(team)
            info['stars'] = sorted(set(info.get('stars', [])) ^ {actor})
        elif op == 'change':
            require(team)
            if 'p' in payload:
                level = number(payload['p'], 4)
                last = next(m['at'] for m in reversed(messages) if not m.get('event') and not m.get('note'))
                info.update(p=level, due=last + MINUTES[level] * 60000)
                event('Priority changed to ' + PRIORITIES[level])
            if 's' in payload:
                value = number(payload['s'], 4)
                if value >= 2:
                    require(not payload.get('note'))
                    reply(True)
                state(value)
            if 'a' in payload:
                owner(number(payload['a']))
        else:
            raise UserError('Choose an available ticket action.')
        info['msgs'] = messages
        if op not in ('rate', 'star'):
            info['updated'] = now
        ticket.write(dict(details=info, revision=ticket.revision + 1))
