"""PayAI on the private pay review. The only write on send is a normal read reservation."""
import json
from time import time

from odoo import api, fields, models, tools
from odoo.exceptions import AccessError, UserError

from . import pay_package, pay_scheme
from .pay_draft import _digest
from .reader import ReadingRequest


def _fitted_inputs(items):
    """Resolve the terms of a fitted total in this file's own columns."""
    sources = {i['key']: k for k, i in items.items()}
    result = set()
    for item in items.values():
        rule = item.get('suggestion') or {}
        if (item['state'] not in ('waiting', 'accepted') or not (item.get('total') or item.get('is_sum'))
                or rule.get('kind') != 'sum' or rule.get('matched_people', 0) < pay_scheme.MIN_PEOPLE):
            continue
        terms, signs = rule['columns'], rule['signs']
        if (len(terms) == len(signs) and all(s in (-1, 1) for s in signs)
                and all(k in sources and k != item['key'] for k in terms)):
            result.update(sources[k] for k in terms)
    return result


class PayReading(models.Model):
    _inherit = 'pb.cs.read'

    # Keep the local file reference even after removal. Never retain the request or reply.
    pay_file = fields.Integer(index=True)
    pay_mode = fields.Char()
    pay_bytes = fields.Integer()
    pay_digest = fields.Char()


class PayHelp(models.Model):
    _inherit = 'pb.cs.plan'

    # Prefetched with pay_draft_id. Opening pay review with help switched off
    # does not look up events, usage, connections or history.
    payai_events = fields.One2many('pb.cs.document.event', 'plan_id',
        domain=[('action', '=', 'payai_settings')], groups='base.group_system')
    payai_off = fields.Boolean(compute='_compute_payai_off', store=True, groups='base.group_system')

    @api.depends('payai_events.payai_settings', 'payai_events.action')
    def _compute_payai_off(self):
        for plan in self:
            latest = plan.payai_events.filtered('payai_settings').sorted('id')[-1:]
            plan.payai_off = bool(latest and not latest.payai_settings['enabled'])

    @api.model
    def _pay_help_admin(self):
        user = self.env.user
        return not user.share and user._has_group('base.group_system')

    def _pay_help_history(self):
        rows = self.env['pb.cs.read'].sudo().search([
            ('plan_id', '=', self.id), ('pay_file', '>', 0)], order='id desc', limit=5)
        files = {u.id: u.name for u in self.env['pb.cs.upload'].sudo().search([
            ('plan_id', '=', self.id), ('id', 'in', rows.mapped('pay_file')), ('kind', '=', 'pay')])} if rows else {}
        return [dict(id=r.id, who=r.requested_by.name, when=self._payai_when(r.create_date),
                     file=files.get(r.pay_file, self.env._('Removed file')), mode=r.pay_mode, size=r.pay_bytes)
                for r in rows]

    def _pay_help_panel(self):
        if not self or self.payai_off or not self._pay_help_admin():
            return None
        state = self._payai_state()
        if not state['enabled']:
            return None
        return dict(left=state['left'], history=self._pay_help_history())

    @api.model
    def _pay_help_actor(self):
        if not self._pay_help_admin() or self._is_live():
            raise AccessError(self.env._('You cannot open this review.'))
        company = self.env.company  # Check the allowed companies before elevating.
        if company not in self.env.user.company_ids:
            raise AccessError(self.env._('You cannot open this review.'))
        plan = self.sudo().search([('company_id', '=', company.id)], limit=1)
        if not plan:
            raise AccessError(self.env._('You cannot open this review.'))
        return plan

    @api.model
    def pay_file_help(self, item, revision, token, *, cause=None, run=None, approval=None):
        """Separate RPC so pay_review never takes a write lock around a network call."""
        if not self._pay_help_admin() or self._is_live():
            raise AccessError(self.env._('You cannot open this review.'))
        company = self.env.company
        if company not in self.env.user.company_ids:
            raise AccessError(self.env._('You cannot open this review.'))
        service = self.with_context({}, allowed_company_ids=[company.id], lang=self.env.lang)
        scope = (item, revision, token, cause, run)
        result = service._payai_transaction(lambda fresh: fresh._pay_help_request(*scope, approval))
        if result.get('refresh'):
            # A setting changed during preparation. Start over without the
            # old approval and without holding a lock during screening.
            return service._payai_transaction(lambda fresh: fresh._pay_help_request(*scope, '', retry=False))
        return result

    def _pay_help_scope(self, item, revision, token, cause, run):
        """Use the exact role choices and completed replay offered by this draft."""
        draft = self.pay_draft_id
        readings = self._pay_sources()
        versions = [[r.upload_id.id, r.upload_id.revision, r.matched_count] for r in readings]
        selected = readings.filtered(lambda r: r.upload_id.id == item)
        # The comparison covers the whole draft. The open tab can be an
        # unchecked upload, but it must still be current and belong here.
        upload = selected.upload_id
        if cause is not None and not selected and type(item) is int:
            upload = self.env['pb.cs.upload'].search([
                ('id', '=', item), ('plan_id', '=', self.id), ('kind', '=', 'pay'),
                ('current', '=', True), ('state', '=', 'kept')])
        if (type(item) is not int or type(revision) is not int or not upload
                or upload.revision != revision or not draft or draft.plan_id != self
                or draft.format_version != pay_scheme.DRAFT_FORMAT or versions != draft.sources or draft._changed()
                or token != _digest([versions, draft.id, draft.revision])):
            raise UserError(self.env._('The draft changed. Check it again.'))
        detail = None
        if cause is not None:
            replay = self.env['pb.cs.pay.replay'].search([('plan_id', '=', self.id)])
            if (type(cause) is not int or type(run) is not int or replay.id != run or not replay.done
                    or replay.draft_id != draft or replay.fingerprint != draft._replay_key() or draft._unsupported()):
                raise UserError(self.env._('The draft changed. Check it again.'))
            group = replay.cause_ids.filtered(lambda c: c.id == cause)
            if not group:
                raise UserError(self.env._('The draft changed. Check it again.'))
            relevant = readings.filtered(lambda r: r.upload_id.pay_month.isoformat()[:7] in group.months)
            if not relevant:
                raise UserError(self.env._('The draft changed. Check it again.'))
            if not selected or selected not in relevant:
                selected = relevant[:1]
            totals = dict(gross=self.env._('Gross pay'), deductions=self.env._('Total deductions'),
                          net=self.env._('Net pay'))
            detail = dict(kind=group.kind, people=group.people, months=group.months,
                          column=draft.account.get(group.component, {}).get('label') or totals.get(group.component),
                          reason=replay._cause_labels()[group.kind], fix=bool(group.fix))
        month = selected.upload_id.pay_month.isoformat()[:7]
        account = pay_scheme.for_month(draft.account, month)
        items = {i['sources'][month]: i for i in account.values()
                 if 'letter' in i and i['kind'] != 'fixed' and month in i['sources']}
        targets = {k: i['key'] for k, i in items.items() if i.get('review_role')}
        if detail:
            component = account.get(group.component, {})
            detail.update(draft=component.get('formula'), source=component.get('sources', {}).get(month),
                          letters={i['letter']: k for k, i in items.items()})
        elif not targets:
            raise UserError(self.env._('There are no columns left to choose.'))
        return selected, targets, _fitted_inputs(items), detail

    def _pay_help_request(self, item, revision, token, cause, run, approval, *, retry=True):
        plan = self._pay_help_actor()
        reason = plan._payai_reason()
        if reason:
            return dict(error=reason, left=0)
        scope = (item, revision, token, cause, run)
        reading, targets, fitted, detail = plan._pay_help_scope(*scope)
        upload = reading.upload_id
        settings = plan._payai_settings()
        rows = reading._rows()
        names = [p['details']['name'] for p in rows if p['details'].get('name')]
        names.extend(p['details']['staff'] for p in rows if p['details'].get('staff', '').isalpha())
        banks = plan.env['res.bank'].with_context(active_test=False).search([]).mapped('name')
        masker = plan._payai_masker([*names, *banks])
        seed = tools.hmac(plan.env, 'setup-pay-sample', str((plan.id, upload.id))).encode()
        messages = ReadingRequest.for_pay(
            dict(columns=reading.columns, review=reading.review, rows=rows, matches=reading.matches or {}),
            settings['mode'], plan._payai_language(), masker, seed, targets=targets, fitted=fitted, cause=detail)
        keys = {pay_package.column_alias(c, n): targets[c['column']]
                for n, c in enumerate(reading.columns, 1) if c['column'] in targets}
        instructions, content = (m['content'] for m in messages.messages())
        size = len(instructions.encode()) + len(content.encode())
        body = json.loads(content)
        if not detail and not body['targets']:
            return dict(error=self.env._('These columns may contain private details. Choose their roles yourself.'))
        digest = tools.hmac(plan.env, 'setup-pay-package', json.dumps([instructions, content]))
        # No workbook work under lock. Recheck the snapshot, reviewer and
        # setting before accepting a token or reserving a read.
        plan._payai_lock_fresh()
        if self._pay_help_actor() != plan:
            raise AccessError(self.env._('You cannot open this review.'))
        current = plan._payai_settings()
        if (current != settings or masker.identities != plan._payai_names()
                or banks != plan.env['res.bank'].with_context(active_test=False).search([]).mapped('name')):
            if retry:
                return dict(refresh=True)
            return dict(error=self.env._('The details changed. Ask PayAI again to see the new preview.'))
        latest, _, _, _ = plan._pay_help_scope(*scope)
        plan.pay_draft_id._lock_pay()
        if latest != reading:
            raise UserError(self.env._('The draft changed. Check it again.'))
        config = plan._connection()
        if not config or not plan._remaining_reads():
            return dict(error=plan._payai_reason(), left=0)
        last = plan.env['pb.cs.read'].search([('plan_id', '=', plan.id), ('pay_file', '=', upload.id),
            ('requested_by', '=', plan.env.uid)], order='id desc', limit=1)
        binding = [plan.env.uid, plan.company_id.id, plan.id, upload.id, upload.revision, settings['version'],
                   settings['mode'], digest, last.id, *scope]
        approved, key = pay_package.approval_token(
            lambda value: tools.hmac(plan.env, 'setup-pay-approval', value), binding, int(time()), approval)
        if not approved:
            return dict(preview=dict(file=upload.name, mode=settings['mode'], size=size, approval=key,
                                     changed=approval is not None, text=instructions + '\n' + content))
        action = 'pay_difference' if detail else 'pay_columns'
        audit, reply = plan._payai_call(None, action, config, messages, pay_file=upload.id,
            pay_mode=settings['mode'], pay_bytes=size, pay_digest=digest)
        try:
            if self._pay_help_actor() != plan or plan._pay_help_scope(*scope)[0] != reading:
                raise AccessError()
        except (AccessError, UserError):
            audit.write(dict(outcome='changed', ok=False))
            return dict(error=self.env._('The draft changed. Check it again.'))
        result = dict(left=plan._remaining_reads(), history=plan._pay_help_history())
        if audit.outcome == 'changed':
            return dict(result, error=self.env._('The details changed. Ask PayAI again to see the new preview.'))
        checked = pay_package.checked_reply(reply, body, masker)
        if not checked:
            return dict(result, error=plan._payai_error(audit))
        if detail:
            return dict(result, text=plan._pay_difference_words(checked))
        items = dict(basic=self.env._('Basic pay'), allowance=self.env._('Allowance'),
                     overtime=self.env._('Overtime pay'), bonus=self.env._('Bonus'),
                     commission=self.env._('Commission'), tax=self.env._('Income tax'),
                     insurance=self.env._('Insurance'), contribution=self.env._('Employer contribution'),
                     hours=self.env._('Hours'), unknown=self.env._('We cannot tell'))
        result['suggestions'] = {keys[k]: dict(v, item=items[v['item']]) for k, v in checked.items()
                                 if k in keys}
        return result

    def _pay_difference_words(self, answer):
        text = dict(
            typed=self.env._('Someone typed the amount in the file. The draft uses a rule instead.'),
            pasted=self.env._('The file has saved amounts for this month. The draft works them out using a shared rule.'),
            different=self.env._('The file uses a different formula for these rows. The draft uses the usual formula.'),
            partial=self.env._('These people worked only part of the month. The file and draft may count those days differently.'),
            round=self.env._('The file appears to round the result. The draft uses a different level of detail.'),
            limit=self.env._('The file appears to use a limit. The draft does not use the same limit.'),
            unknown=self.env._('The amounts differ, but the file does not show us why. Check the amounts against the draft.')
        )[answer['reason']]
        if answer['fix'] == 'round':
            text += ' ' + self.env._('Try the rounding shown below to see if the amounts match.')
        if answer['fix'] == 'limit':
            text += ' ' + self.env._('Try the limit shown below to see if the amounts match.')
        return text
