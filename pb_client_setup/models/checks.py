"""Client checks use a new decision set whenever the underlying answers or results change."""
import hashlib
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date


def check_digest(state, canonical):
    return hashlib.sha256(json.dumps([state, canonical], sort_keys=True).encode()).hexdigest()


def comparison_digest(state, canonical):
    # Exclude only the list of assigned questions. The contact, revisions,
    # decisions, file, mapping, review round and results still have to match.
    return check_digest(state[:3] + state[4:], canonical)


class AreaCheck(models.Model):
    _name = 'pb.cs.check'
    _description = 'Client decisions for an area'

    plan_id = fields.Many2one('pb.cs.plan', required=True, ondelete='cascade', index=True)
    area = fields.Char(required=True)
    mode = fields.Char(default='cases', required=True)
    snapshot = fields.Char(required=True)
    comparison_snapshot = fields.Char(copy=False)
    extra = fields.Integer()
    choices = fields.Json()
    signer_id = fields.Many2one('res.users', ondelete='restrict')
    signed_at = fields.Datetime()
    revision = fields.Integer(default=1)


class CheckService(models.Model):
    _inherit = 'pb.cs.plan'

    @api.model
    def _check_actor(self, *, change=False, area=None):
        plan, contact = self._document_actor()
        if change:
            plan._lock_for_change()
            if plan._is_live() and not plan._live_round(area):
                raise UserError(self.env._('Ask an administrator to open this topic for review.'))
        if contact and contact != plan.main_contact_id:
            raise AccessError(self.env._('Only the main contact can check the whole plan.'))
        if change and not contact:
            raise AccessError(self.env._('Only the main contact can decide and sign.'))
        return plan.with_company(plan.company_id), contact

    def _live_round(self, key):
        areas = self._check_areas()
        if key not in areas:
            return 0
        return self.area_ids.filtered(lambda line: line.area_id == areas[key][0]).review_round

    def _leave_check_later(self):
        # Only defer a whole sign-off if every assigned question in this
        # area is waiting. An omitted area or an empty plan is not a pass.
        area = self.env.ref('pb_client_setup.area_leave')
        if area not in self.area_ids.filtered('enabled').area_id:
            return False
        questions = self._assigned_questions(False).filtered(lambda q: q.area_id == area)
        return bool(questions and all(q._pack() for q in questions)
                    and len(self._later_questions(questions)) == len(questions))

    def _check_areas(self):
        active = self.area_ids.filtered('enabled').area_id
        areas = [('attendance', 'time', self.env._('Attendance')), ('roster', 'time', self.env._('Roster')),
                 ('payroll', 'pay', self.env._('Payroll')), ('leave', 'leave', self.env._('Time off')),
                 ('expenses', 'claims', self.env._('Expenses')), ('approvals', 'approvals', self.env._('Approvals'))]
        # Payroll currently checks pay dates only. A deferred payday must
        # neither create an empty sign-off nor block the remaining checks.
        return {key: (self.env.ref('pb_client_setup.area_' + code), name) for key, code, name in areas
                if self.env.ref('pb_client_setup.area_' + code) in active
                and (key != 'payroll' or not self._payday_later())
                and (key != 'leave' or not self._leave_check_later())}

    def _check_inputs(self, area, *, scope=None):
        # An upgrade must verify the signed questions, including answers
        # whose questions have since been retired or hidden.
        questions = (self.env['pb.cs.question'].browse(scope) if scope is not None else
                     self._question_scope(False).filtered(lambda q: q.area_id == area))
        answers = self.env['pb.cs.answer'].search([('plan_id', '=', self.id),
            ('question_id', 'in', questions.ids)], order='id')
        decisions = self.env['pb.cs.requirement'].search([('answer_id', 'in', answers.ids)], order='id')
        saved = {r.answer_id.question_id.bank_key: r for r in decisions if
                 r.decision == 'updated' and r.revision == r.answer_id.revision and r.answer_id.state == 'answered'}
        state = [self.id, self.main_contact_id.id, self.main_contact_id.user_id.id, sorted(questions.ids),
                 [(a.id, a.revision, a.state) for a in answers],
                 [(d.id, d.revision, d.decision, d.fingerprint) for d in decisions]]
        if self._is_live():
            cycle = self.area_ids.filtered(lambda row: row.area_id == area).review_round
            if cycle:
                followups = self.env['pb.cs.followup'].sudo().search([
                    ('plan_id', '=', self.id), ('question_id', 'in', questions.ids)])
                state.extend([cycle, followups.ids])
        return questions, saved, state

    def _generated(self, key, saved, extra):
        return getattr(self, '_cases_' + key)(saved, extra)

    def _check_page(self, key, mode='cases'):
        areas = self._check_areas()
        if key not in areas or mode not in ('cases', 'past'):
            raise UserError(self.env._('Choose an area in the plan.'))
        area, name = areas[key]
        questions, saved, state = self._check_inputs(area)
        history = self.env['pb.cs.check'].search([('plan_id', '=', self.id), ('area', '=', key),
                                                  ('mode', '=', mode)], order='id desc', limit=1)
        past = {}
        if mode == 'past':
            source = self._past_file(key)
            state += [source.id, source.mapping]
            past = dict(columns=self._past_columns(key), headings=[], same=0, total=0, sample=None)
            if source.mapping:
                try:
                    past.update(self.with_context(lang=source.mapping)._past_results(key, saved, source.cells))
                except UserError as exc:
                    past['error'] = str(exc)
            elif source:
                past['headings'] = source.cells[0]
            rows = past.pop('rows', [])
            canonical = [rows, past.get('total'), past.get('sample')]
        else:
            canonical = self.with_context(lang='en_US')._generated(key, saved, history.extra)
            rows = self._generated(key, saved, history.extra) if self.env.lang != 'en_US' else canonical
        digest = check_digest(state, canonical)
        comparison = False
        if mode == 'past' and key == 'approvals' and source.mapping and not past.get('error'):
            comparison = comparison_digest(state, canonical)
            if history.signed_at and history.snapshot != digest and history.comparison_snapshot == comparison:
                past['notice'] = self.env._('The questions changed in an update. Please check and sign again.')
        if mode == 'past' and source.mapping:
            for row in rows + [past.get('sample')]:
                self._past_display(key, row, source.mapping)
        current = history if history.snapshot == digest else self.env['pb.cs.check']
        choices = current.choices or {}
        by_key = {q.bank_key: q.id for q in questions}
        for pos, row in enumerate(rows):
            row.update(index=pos, decision=choices.get(str(pos)), question=by_key.get(row['topic'], questions[:1].id))
        left = sum(row['decision'] != 'ok' for row in rows)
        signable = bool(past.get('total') if mode == 'past' else rows)
        status = ''
        if signable and current.signed_at and not left:
            status = self.env._('%(area)s signed by %(person)s %(date)s', area=name,
                person=current.signer_id.name, date=format_date(self.env, current.signed_at.date()))
        return {'area': key, 'name': name, 'mode': mode, 'rows': rows, 'left': left,
                'past': past, 'signable': signable, 'can_more': bool(mode == 'cases' and not status and history.extra < 20 and
                    len(self.with_context(lang='en_US')._generated(key, saved, history.extra + 5)) > len(rows)),
                'status': status, 'signed': bool(status), 'extra': history.extra or 0,
                'redo': bool((history and not current) or 'no' in choices.values()),
                'snapshot': digest, 'comparison_snapshot': comparison,
                'token': '%s-%s-%s' % (digest, history.id or 0, history.revision or 0)}

    def _check_summary(self):
        results = []
        for key in self._check_areas():
            page = self._check_page(key)
            if not page['signed'] and self._past_file(key):
                compared = self._check_page(key, 'past')
                if compared['signed'] or compared['redo']:
                    page = compared
            results.append({k: page[k] for k in ('area', 'name', 'signed', 'redo')})
        return results

    def _all_signed(self, states=None):
        if states is None:
            states = self._check_summary()
        # A plan whose only check is deferred has nothing due. Preserve
        # the existing launch guard for plans with no checkable areas.
        return all(s['signed'] for s in states) if states else bool(self._payday_later() or self._leave_check_later())

    @api.model
    def _decide_case(self, key, token, action, pos=None, mode='cases'):
        plan, contact = self._check_actor(change=True, area=key)
        page = plan._check_page(key, mode)
        if page['token'] != token:
            raise UserError(self.env._('These results changed. Open the checks again.'))
        rows = page['rows']
        choices = {str(r['index']): r['decision'] for r in rows if r['decision']}
        values = dict(plan_id=plan.id, area=key, mode=mode, snapshot=page['snapshot'],
                      choices=choices, extra=page['extra'])
        question = False
        if action == 'sign':
            if page['signed'] or not page['signable'] or page['left']:
                raise UserError(self.env._('Check every result before signing this area.'))
            values.update(signer_id=self.env.uid, signed_at=fields.Datetime.now(),
                          comparison_snapshot=page['comparison_snapshot'])
        elif action == 'more':
            if not page['can_more']:
                raise UserError(self.env._('Check the cases already made for this area.'))
            values.update(extra=page['extra'] + 5, choices={})
        elif action in ('ok', 'no') and type(pos) is int and 0 <= pos < len(rows):
            if page['signed'] and action != 'no':
                raise UserError(self.env._('This area has already been signed.'))
            choices[str(pos)] = action
            if action == 'no':
                question = rows[pos]['question']
        else:
            raise UserError(self.env._('Choose a result to check.'))
        if action in ('no', 'more'):
            other = plan.env['pb.cs.check'].search([('plan_id', '=', plan.id), ('area', '=', key),
                ('mode', '!=', mode)], order='id desc', limit=1)
            if other.signed_at:
                plan.env['pb.cs.check'].create(dict(plan_id=plan.id, area=key, mode=other.mode,
                                                      snapshot='recheck', extra=other.extra))
        plan.env['pb.cs.check'].create(values)
        return question
