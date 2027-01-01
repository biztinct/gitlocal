"""Contact questions and unchecked Start pack answers. No client model grants."""
from collections import defaultdict
from datetime import date
import re

from odoo import fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from . import pay_scheme
from .pay_draft import _digest
from .start_fill import _store_fill
from .plan import START_FILL


class PayQuestion(models.Model):
    _name = 'pb.cs.pay.ask'
    _description = 'Question about a pay file'
    _rec_name = 'text'

    draft_id = fields.Many2one('pb.cs.pay.draft', required=True, index=True, ondelete='cascade')
    identity = fields.Char(required=True)
    component = fields.Char(required=True)
    kind = fields.Char(required=True)
    month = fields.Char()
    text = fields.Char(required=True)
    choices = fields.Json(required=True)
    answer = fields.Char()
    answered_by = fields.Many2one('pb.cs.contact', ondelete='set null')
    answered_at = fields.Datetime()
    change = fields.Json()
    _one = models.Constraint('UNIQUE(draft_id, identity)', 'This question is already on the page.')


class ClientPay(models.Model):
    _inherit = 'pb.cs.plan'

    def _pay_follow_up(self):
        self._pay_questions()
        self._fill_pay()

    def _pay_questions(self, display=False, settled=None):
        draft = self.pay_draft_id
        if not draft:
            return
        model = self.env['pb.cs.pay.ask']
        existing = {q.identity:q for q in model.search([('draft_id', '=', draft.id)])}
        translated = []
        letters = {k:i['letter'] for k,i in draft.account.items() if 'letter' in i}

        def ask(kind, text, choices, month=False, evidence=None):
            identity = _digest([kind, key, label, month, draft.sources, evidence])
            question = existing.pop(identity, None)
            if display:
                if question and not question.answer:
                    translated.append(dict(id=question.id, text=text, choices=choices,
                        settled=kind == 'typed' and all((month, row, item['sources'][month]) in (settled or ())
                                                       for row in evidence)))
            elif not question:
                model.create(dict(draft_id=draft.id, identity=identity, component=key, kind=kind,
                                  month=month, text=text, choices=choices))

        for key, item in draft.account.items():
            if key not in letters or item['kind'] == 'fixed':
                continue
            label = item['label']
            if item.get('review_role'):
                ask('role', self.env._('Is “%s” added to pay or taken from pay?', label),
                    dict(earning=self.env._('Adds to pay'), deduction=self.env._('Taken from pay'),
                         employer_cost=self.env._('Paid by the employer'), info=self.env._('Information only')))
            if item['state'] in ('waiting', 'needs'):
                proposal = item.get('suggestion')
                choices = {}
                if proposal and (proposal['kind'] != 'constant' or (
                        proposal.get('people', 0) >= pay_scheme.MIN_PEOPLE
                        and proposal.get('matched_people') == proposal['people']
                        and proposal.get('matched') == proposal.get('total') and proposal.get('unmatched') == 0)):
                    expr = pay_scheme.suggestion_formula(proposal, letters)
                    words = draft._words(dict(item, formula=expr), draft.account)
                    choices['accept'] = self.env._('%s — yes, that is right', words)
                if not item.get('total'):
                    choices['input'] = self.env._('We type it each month')
                choices['discuss'] = self.env._('Please check this with us')
                ask('rule', self.env._('How is “%s” worked out?', label), choices, evidence=proposal)
            for month, rows in item.get('typed_rows', {}).items():
                if rows:
                    when = format_date(self.env, date.fromisoformat(month+'-01'), date_format='MMMM y')
                    text = (self.env._('1 person has a typed amount for “%(label)s” in %(month)s. Is that on purpose?',
                                       label=label, month=when) if len(rows) == 1 else
                            self.env._('%(count)s people have typed amounts for “%(label)s” in %(month)s. Is that on purpose?',
                                       label=label, month=when, count=len(rows)))
                    ask('typed', text,
                        dict(yes=self.env._('Yes, we meant to do this'), no=self.env._('No, please check it')),
                        month, rows)
        if display:
            return translated
        for q in existing.values():
            if not q.answer:
                q.unlink()

    def _pay_contact(self, contact, people=False, question=None, answer=None):
        """Only the authenticated contact on this company can open this projection."""
        self.ensure_one()
        if (not contact or contact.plan_id != self or contact.user_id != self.env.user
                or self.company_id != self.env.user.company_id or self._is_live()):
            raise AccessError(self.env._('This page is not available.'))
        owner = self.area_ids.filtered(lambda a: a.enabled and a.area_id == self.env.ref('pb_client_setup.area_pay'))
        if question and self.mode != 'client':
            raise AccessError(self.env._('Your analyst is filling in this plan.'))
        allowed = contact == self.main_contact_id or (self.mode == 'client' and contact in owner.owner_id)
        if people and not allowed:
            raise AccessError(self.env._('Only the main contact and the payroll contact can see these amounts.'))
        draft = self.pay_draft_id
        if question:
            self._lock_for_change()
            if draft:
                draft._lock_pay()
        page = self._draft_page()
        if not draft or not page.get('items'):
            if question:
                raise UserError(self.env._('The draft changed. Check it again.'))
            remaining = self._pay_sources()
            if not remaining and not self.env['pb.cs.upload'].search_count([
                    ('plan_id', '=', self.id), ('kind', '=', 'pay'), ('current', '=', True), ('state', '=', 'kept')]):
                return None
            return dict(allowed=False, people=[], opened=False, differs=False, questions=[], settled=[], signed=False,
                        reading=True, counts=[format_date(self.env, r.upload_id.pay_month, date_format='MMMM y')
                                              for r in remaining])
        review = self._replay_page(page)
        signed = bool(page['signed'] and not page['signed']['changed'])
        settled = set()
        if review and review.get('done'):
            run = self.env['pb.cs.pay.replay'].browse(review['id'])
            settled = {(l.month, l.row, ref) for l in run.line_ids.filtered('note') for ref in (l.notes or {})}
        asks = self._pay_questions(display=True, settled=settled) if self.mode == 'client' else []
        questions = [q for q in asks if not q['settled'] and not signed]
        if question:
            selected = next((q for q in questions if q['id'] == question), None)
            if not selected or not isinstance(answer, str) or answer not in selected['choices']:
                raise AccessError(self.env._('This question is not available.'))
            ask = self.env['pb.cs.pay.ask'].browse(question)
            change = {}
            # An answer that changes nothing must not undo a finished check.
            same = ask.kind == 'role' and draft.account[ask.component]['role'] == answer
            if ask.kind != 'typed' and answer != 'discuss' and not same:
                action = 'role' if ask.kind == 'role' else answer
                before = draft.account[ask.component]
                self._draft_page(action, page['token'], ask.component, answer)
                after = draft.account[ask.component]
                change = dict(column=before['label'], old=draft._choice(before, action),
                              new=draft._choice(after, action))
            ask.write(dict(answer=ask.choices[answer], answered_by=contact.id,
                           answered_at=fields.Datetime.now(), change=change))
            self._pay_follow_up()
            return dict(self._pay_contact(contact), saved=True)
        counts, details = [], []
        if review and review.get('done'):
            for m in review['months']:
                if not m.get('excluded'):
                    values = dict(matches=m['matched'] + m['notes'], total=m['total'], month=format_date(
                        self.env, date.fromisoformat(m['month']+'-01'), date_format='MMMM y'))
                    if m['total'] == 1:
                        month = values['month']
                        counts.append(self.env._('1 person has a note for %s.', month) if m['notes'] else
                                      self.env._('1 person matches for %s.', month) if m['matched'] else
                                      self.env._('1 person still needs a check for %s.', month))
                        continue
                    counts.append(self.env._('%(matches)s of %(total)s people match or have a note for %(month)s.',
                                            **values) if m['notes'] else
                                  self.env._('%(matches)s of %(total)s people match for %(month)s.', **values))
            if people:
                run = self.env['pb.cs.pay.replay'].browse(review['id'])
                for cause in run.cause_ids:
                    for line in self.env['pb.cs.pay.replay.line'].browse(cause.members).exists():
                        if (line.replay_id != run or line.state != 'differs'
                                or line.employee_id.company_id != self.company_id):
                            continue
                        item = draft.account.get(cause.component, {})
                        if item.get('sources', {}).get(line.month, cause.component) in (line.notes or {}):
                            continue
                        nums = line.numbers
                        pair = nums.get('isolated', {}).get(cause.component, nums['pairs'][cause.component])
                        details.append(dict(name=line.employee_id.name, month=line.month,
                            column=item.get('label') or dict(gross=self.env._('Gross pay'),
                                deductions=self.env._('Total deductions'), net=self.env._('Net pay'))[cause.component],
                            file=pair[0], rebuilt=pair[1]))
        differs = bool(review and review.get('done') and any(
            m['matched'] + m['notes'] < m['total'] for m in review['months'] if not m.get('excluded')))
        return dict(counts=counts, reading=not (review and review.get('done')), allowed=allowed, people=details, opened=people, differs=differs,
                    questions=questions, signed=signed, settled=[q['text'] for q in asks if q['settled']])

    def _fill_pay(self):
        """Use checked headings and shared rules only. Respect Start empty and edits."""
        readings = self._pay_sources().filtered('matched_count')
        rows = defaultdict(list)
        upload = readings[:1].upload_id
        if upload:
            current = self.pay_draft_id and self._draft_page().get('items')
            if current:
                items = self.pay_draft_id.account
            else:
                items, _ = pay_scheme.align([dict(month=r.upload_id.pay_month.isoformat()[:7],
                    columns=r.columns, review=r.review['columns'], totals=r.totals or {}, rows=[])
                    for r in readings])
            days = set()
            for i in sorted(items.values(), key=lambda item: item.get("position", 0)):
                if i['state'] in ('left','detail') or i.get('total') or i.get('is_sum'):
                    continue
                label = i['label']
                words = self.pay_draft_id._words(i, items)
                if re.search(r'\b(?:working days|standard days|ngày công chuẩn|hari kerja)\b', label, re.I):
                    if i['kind'] == 'fixed':
                        days.update(i.get('monthly', {}).values())
                    elif i.get('suggestion', {}).get('kind') == 'constant':
                        days.add(i['suggestion']['value'])
                    elif i['kind'] in ('typed', 'same'):
                        for reading in readings:
                            col = i['sources'].get(reading.upload_id.pay_month.isoformat()[:7])
                            if col and reading.matched_count >= pay_scheme.MIN_PEOPLE:
                                days.update(p['values'].get(col) for p in reading._rows()
                                            if str(p['row']) in reading.matches)
                if i['kind'] == 'fixed':
                    continue
                if i.get('column_type', 'input') == 'input' and i['kind'] in ('typed', 'same'):
                    words = self.env._('Typed each month')
                    rows['PY-13'].append({'0':label, '1':self.env._('Pay file'), '2':label})
                    rows['NS-12'].append({'0':label})
                if i['role'] in ('earning', 'deduction'):
                    rows['PY-06'].append({'0':label,'1':words})
                if i['role'] == 'earning' and re.search(r'allowance|phụ cấp|tunjangan', label, re.I):
                    rows['PY-07'].append({'0':label, '3':words})
                if i['role'] == 'deduction':
                    order = len(rows['PY-08']) + 1
                    column = self.env._('Column %s', i['sources'][i['month']])
                    rows['PY-08'].append({'0':label, '1':words, '4':f'{order} · {column}'})
            fixed_days = next(iter(days)) if len(days) == 1 else None
            if fixed_days and 0 < fixed_days <= 31:
                # The normal-days editor requires one row per eligible scheme.
                # Never assign one file's days to several unrelated schemes.
                configs = self.env['hr.formula.config'].search([('company_id','=',self.company_id.id),
                    ('parent_branch_id','=',False), ('application_data_enabled','=',True), ('state','!=','archived')])
                if len(configs) == 1:
                    rows['AT-06'] = [dict(scheme_id=configs.id, standard_day_basis='fixed',
                                          fixed_standard_days=fixed_days)]
        questions = self._plan_questions().filtered(lambda q: q.fill_source == 'pay' and q.bank_key in START_FILL['pay'])
        answers = self.env['pb.cs.answer']
        for q in questions:
            old = answers.search([('plan_id','=',self.id), ('question_id','=',q.id)], limit=1)
            if old and not (old._start_unchecked() and old._start_unchanged() and old.fill_upload_id.kind == 'pay'):
                continue
            if not rows[q.bank_key]:
                if old:
                    old.unlink()
                continue
            try:
                value = q._clean_answer(dict(rows=rows[q.bank_key]))
            except UserError:
                if old:
                    old.unlink()
                continue
            if value and (not old or old.value != value or old.fill_upload_id != upload):
                _store_fill(self, upload, q, old, value, self.env.uid)
