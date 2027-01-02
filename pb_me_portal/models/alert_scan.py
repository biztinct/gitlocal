"""Read existing employee events without writing to any source module."""
import logging
from datetime import timedelta
from uuid import uuid4

from odoo import api, fields, models
from odoo.tools import SQL
from odoo.tools.sql import create_index

_logger = logging.getLogger(__name__)
SINCE = 'pb_me_portal.alerts_since'
BASELINE = 'pb_me_portal.alerts_baseline.'
BATCH = 200


class AlertSnapshot(models.Model):
    """Only source state, never employee details. Also seeds pre-release decisions."""
    _name = 'pb.me.alert.snapshot'
    _description = 'Last employee alert status'
    _log_access = False

    source = fields.Char(required=True)
    row_id = fields.Integer(required=True)
    signature = fields.Char(required=True)
    _once = models.Constraint('UNIQUE(source, row_id)', 'This status already exists.')


class AlertScan(models.Model):
    _inherit = 'pb.me.alert'

    @api.model
    def _sources(self):
        yield 'payslip', 'hr.payslip', 'write_date', None
        yield 'leave', 'hr.leave', 'write_date', None
        yield 'shift', 'hr.shift.planning', 'write_date', None
        yield 'outbox', 'biz.approval.outbox', 'create_date', None
        yield 'notice', 'pb.hr.comm.delivery', 'sent_on', None
        home = self.env['pb.me.home']
        for src in home.optional('pb.me.home', lambda m: m._my_requests_sources()) or []:
            if src['model'] != 'hr.leave':
                yield 'request.' + src['key'], src['model'], 'write_date', src

    def _register_hook(self):
        super()._register_hook()
        # The data file runs before dependent modules contribute their sources.
        # This hook also runs when another request module is installed later.
        if self.env['ir.config_parameter'].sudo().get_param(SINCE):
            for _, model, stamp, _ in self._sources():
                if model in self.env:
                    try:
                        with self.env.cr.savepoint():
                            self._ensure_scan_index(self.env[model]._table, stamp)
                    except Exception:
                        _logger.warning('Employee alerts: index unavailable for %s', model)
            self._start_alerts()

    @api.model
    def _ensure_scan_index(self, table, stamp):
        # Registry setup only. Reuse any valid, full btree starting with the clock.
        self.env.cr.execute("""
            SELECT 1 FROM pg_index i
              JOIN pg_attribute a ON a.attrelid=i.indrelid AND a.attnum=i.indkey[0]
              JOIN pg_class c ON c.oid=i.indexrelid JOIN pg_am m ON m.oid=c.relam
             WHERE i.indrelid=to_regclass(%s) AND a.attname=%s AND m.amname='btree'
               AND i.indisvalid AND i.indpred IS NULL LIMIT 1
        """, (table, stamp))
        if not self.env.cr.fetchone():
            create_index(self.env.cr, f'{table}_pbme_{stamp}_idx', table, [stamp, 'id'])

    @api.model
    def _decision_sql(self, source, model, src):
        """Use the same eligibility and signature at upgrade and during scans."""
        def col(field):
            return SQL.identifier(model._table, field)

        field = src['state_field'] if src else 'state'
        state = col(field)
        if src and model._fields[field].type == 'boolean':
            # A derived decision is resolved through My requests in Python.
            return state, None
        if src:
            values = [key for key, (_, tone) in src['states'].items() if tone in ('ok', 'no')]
            return (SQL('%s IN %s', state, tuple(values)) if values else SQL('FALSE')), state
        if source == 'shift':
            return (SQL("%s IN ('published', 'cancelled')", state),
                    SQL("concat_ws('|', %s, %s, %s)", col('start_datetime'), col('end_datetime'), state))
        if source == 'leave':
            decided = SQL("%s IN ('validate', 'refuse')", state)
            if 'pb_sent_back' not in model._fields:
                return decided, state
            # A new approval attempt can finish between two scans. An officer
            # can also put the same leave back in waiting without an attempt.
            waiting = SQL("""%s IN ('confirm', 'validate1') AND EXISTS (
                SELECT FROM pb_me_alert_snapshot prev WHERE prev.source='leave'
                AND prev.row_id=%s AND split_part(prev.signature, ':', 1)='sent_back')""", state, col('id'))
            signature = SQL("""CASE WHEN %s = 'refuse' AND %s THEN
                concat_ws(':', 'sent_back', (SELECT max(r.id) FROM biz_approval_request r
                WHERE r.res_model='hr.leave' AND r.res_id=%s AND r.state='returned'))
                ELSE %s END""", state, col('pb_sent_back'), col('id'), state)
            return SQL('(%s OR (%s))', decided, waiting), signature
        visible = SQL("%s = 'done'", state)
        if 'pb_pay_hold' in model._fields:
            visible = SQL('%s AND NOT COALESCE(%s, false)', visible, col('pb_pay_hold'))
        return visible, state

    @api.model
    def _set_alert_start(self):
        # During data loading even the core models may lack optional fields
        # such as the pay hold or the sent-back marker. Only set the clock.
        params = self.env['ir.config_parameter'].sudo()
        if not params.get_param(SINCE):
            params.set_param(SINCE, fields.Datetime.to_string(fields.Datetime.now()))
            return True
        return False

    @api.model
    def _start_alerts(self):
        params = self.env['ir.config_parameter'].sudo()
        first = self._set_alert_start()
        for source, model, stamp, src in self._sources():
            if model not in self.env:
                continue
            if not first and params.get_param(BASELINE + source):
                continue
            try:
                with self.env.cr.savepoint():
                    Model = self.env[model]
                    if source == 'outbox':
                        eligible, signature = SQL("kind IN ('your_turn', 'covering', 'reminder')"), SQL("'sent'")
                    elif source == 'notice':
                        eligible = SQL("""sent_on IS NOT NULL AND EXISTS (
                            SELECT FROM pb_hr_comm_post p WHERE p.id=post_id AND p.state='sent')""")
                        signature = SQL("'sent'")
                    else:
                        eligible, signature = self._decision_sql(source, Model, src)
                    if signature is None:
                        self._seed_derived_requests(source, Model, src)
                    else:
                        if source == 'shift':
                            eligible = SQL("state = 'published'")
                        self.env.cr.execute(SQL("""
                            INSERT INTO pb_me_alert_snapshot (source, row_id, signature)
                            SELECT %s, id, %s FROM %s WHERE %s
                            ON CONFLICT DO NOTHING
                        """, source, signature, SQL.identifier(Model._table), eligible))
                    params.set_param(BASELINE + source, '1')
            except Exception:
                _logger.warning('Employee alerts: baseline unavailable for %s', source)

    @api.model
    def _seed_derived_requests(self, source, model, src):
        home = self.env['pb.me.home']
        records = model.sudo().with_context(active_test=False).search([(src['state_field'], '=', True)])
        for emp in records.mapped(src['employee_field']):
            rows = home._my_requests_rows(src, emp)
            values = [SQL('(%s, %s, %s)', source, row['id'], 'request_' + row['tone'])
                      for row in rows if row['tone'] in ('ok', 'no')]
            if values:
                self.env.cr.execute(SQL('''INSERT INTO pb_me_alert_snapshot (source, row_id, signature)
                                            VALUES %s ON CONFLICT DO NOTHING''', SQL(', ').join(values)))

    @api.model
    def _event(self, source, rec, src, employee):
        """Only allowlisted labels leave the source. Never copy a request title."""
        if source == 'payslip':
            if rec.state != 'done' or not rec._ess_visible():
                return
            return dict(kind='payslip', key=f'payslip:{rec.id}', url=f'/my/payslips/{rec.id}',
                        date_from=rec.date_to, label=rec.date_to.strftime('%Y-%m'))
        if source == 'leave':
            kind = {'validate': 'leave_ok', 'refuse': 'leave_no'}.get(rec.state)
            if kind:
                if rec.state == 'refuse' and getattr(rec, 'pb_sent_back', False):
                    kind = 'leave_back'
                decision = 'sent_back' if kind == 'leave_back' else rec.state
                return dict(kind=kind, key=f'leave:{rec.id}:{decision}', url='/my/work/leave',
                            date_from=rec.request_date_from or rec.date_from.date(),
                            date_to=rec.request_date_to or rec.date_to.date())
            return
        if source == 'notice':
            if rec.post_id.active and rec.post_id.state == 'sent':
                return dict(kind='notice', key=f'notice:{rec.id}', url=f'/my/notices/{rec.post_id.id}',
                            label=(rec.post_id.subject or '').strip())
            return
        if source == 'outbox':
            req = rec.request_id
            if not req or rec.kind not in ('your_turn', 'covering', 'reminder'):
                return
            author = req.submitter_uid or req.maker_user_ids[:1]
            # Use the translated request category, never a subject or a free-form process name.
            label = (author.name or '')[:80]
            if any(char.isdigit() for char in label):
                label = ''
            return dict(kind='approval', key=f'outbox:{rec.id}', url=f'/my/team/approvals/{req.id}',
                        label=label, request_model=req.res_model)
        if source == 'shift':
            if rec.state not in ('published', 'cancelled'):
                return
            signature = f'{rec.start_datetime}|{rec.end_datetime}|{rec.state}'
            return dict(kind='shift', key=f'shift:{rec.id}:{signature}', date_from=rec.date,
                        url='/my/work/schedule', new_shift=rec.state == 'published')
        home = self.env['pb.me.home']
        rows = home.with_context(pbme_alert_row=rec.id)._my_requests_rows(src, employee)
        row = next((item for item in rows if item['id'] == rec.id), None)
        if row and row['tone'] in ('ok', 'no'):
            tone = row['tone']
            return dict(kind='request_' + tone, key=f'{source}:{rec.id}:{tone}',
                        label=src['label'], url=row['url'] or '/my/requests')

    @api.model
    def _prepare_alert(self, source, rec, stamp, src, since, previous, approvers, returns):
        """Return a snapshot and, only for a new deliverable decision, inbox values."""
        when = rec[stamp]
        if not when or when < since:
            return
        if source == 'leave' and rec.state in ('confirm', 'validate1'):
            if previous and previous.startswith('sent_back'):
                return rec.id, 'waiting:' + uuid4().hex, None
            return
        if source == 'outbox':
            employees = approvers.get(rec.user_id.id)
            if not employees:
                return rec.id, 'sent', None
            # Match the approver's own bell, independent of the request's company.
            company = rec.user_id.company_id
            if 'website' in self.env:
                # The employee pages use the website's company where the person has it.
                site = self.env['website'].sudo().get_current_website().company_id
                company = site if site in rec.user_id.company_ids else company
            employee = (employees.filtered(lambda e: e.company_id == company) or employees)[:1]
        else:
            employee = rec[src['employee_field'] if src else 'employee_id']
        user = employee.user_id
        company = employee.company_id
        lang = user.lang or employee.work_contact_id.lang or company.partner_id.lang or 'en_US'
        event = self.with_context(lang=lang)._event(source, rec.with_context(lang=lang), src, employee)
        if not event:
            return
        if source == 'shift':
            if not previous and rec.state == 'cancelled':
                return
            event['new_shift'] = not previous
            signature = event['key'].split(':', 2)[2]
        elif source == 'leave':
            signature = event['key'].rsplit(':', 1)[1]
            if signature == 'sent_back':
                if rec.id in returns:
                    signature += ':' + str(returns[rec.id])
                    event['key'] += ':' + str(returns[rec.id])
                if previous and previous.startswith('waiting:'):
                    event['key'] += ':' + previous
        elif src and rec._fields[src['state_field']].type == 'boolean':
            signature = event['kind']
        elif stamp == 'write_date':
            signature = str(rec[src['state_field'] if src else 'state'])
        else:
            signature = 'sent'
        if previous == signature:
            return
        # Keep the signature even when no inbox exists. A later edit must
        # not turn a silent decision into a new alert.
        if (not employee.active or not user or not user.active or not company.pbme_alerts_on
                or (company.pbme_alerts_since and when <= company.pbme_alerts_since)
                or (user.create_date and when <= user.create_date)):
            return rec.id, signature, None
        return rec.id, signature, dict(event, user_id=user.id, company_id=company.id,
                                       res_model=rec._name, res_id=rec.id, happened_at=when)

    @api.model
    def _scan_one(self, source, rec, stamp, src, since):
        self._record_batch(source, [rec], stamp, src, since)

    @api.model
    def _record_batch(self, source, records, stamp, src, since):
        if not records:
            return
        ids = [rec.id for rec in records]
        snapshots = self.env['pb.me.alert.snapshot'].sudo().search([
            ('source', '=', source), ('row_id', 'in', ids)])
        previous = {row.row_id: row.signature for row in snapshots}
        returns = {}
        if source == 'leave':
            returned = [r.id for r in records if r.state == 'refuse' and getattr(r, 'pb_sent_back', False)]
            if returned:
                returns = dict(self.env['biz.approval.request'].sudo()._read_group([
                    ('res_model', '=', 'hr.leave'), ('res_id', 'in', returned), ('state', '=', 'returned'),
                ], ['res_id'], ['id:max']))
        approvers = {}
        if source == 'outbox':
            employees = self.env['hr.employee'].sudo().search([('user_id', 'in', [r.user_id.id for r in records])])
            approvers = employees.grouped(lambda emp: emp.user_id.id)

        def prepare(group):
            try:
                with self.env.cr.savepoint(flush=False):
                    return [item for rec in group if (item := self._prepare_alert(
                        source, rec, stamp, src, since, previous.get(rec.id), approvers, returns))]
            except Exception:
                if len(group) == 1:
                    _logger.warning('Employee alerts: skipped %s row %s', source, group[0].id)
                    return []
                middle = len(group) // 2
                return prepare(group[:middle]) + prepare(group[middle:])

        pending = prepare(records)
        if not pending:
            return
        self._queue_alerts(source, pending)

    @api.model
    def _queue_alerts(self, source, pending):
        alerts = [vals for _, _, vals in pending if vals]
        if alerts:
            devices = self.env['pb.me.push.device'].sudo().search([
                ('user_id', 'in', [vals['user_id'] for vals in alerts])])
            phones = {(d.user_id.id, d.company_id.id) for d in devices}
            for vals in alerts:
                vals['push_state'] = 'queued' if (vals['user_id'], vals['company_id']) in phones else 'none'
        self._save_alerts(source, pending)

    @api.model
    def _save_alerts(self, source, pending):
        # Batch the common case. Isolate a bad item without losing its neighbours.
        try:
            with self.env.cr.savepoint():
                alerts = [v for _, _, v in pending if v]
                if alerts:
                    existing = self.sudo().search([('key', 'in', [v['key'] for v in alerts]),
                                                   ('user_id', 'in', [v['user_id'] for v in alerts])])
                    keys = {(row.user_id.id, row.key) for row in existing}
                    new = [v for v in alerts if (v['user_id'], v['key']) not in keys]
                    if new:
                        self.sudo().create(new)
                values = SQL(', ').join(SQL('(%s, %s, %s)', source, rid, sig) for rid, sig, _ in pending)
                self.env.cr.execute(SQL("""
                    INSERT INTO pb_me_alert_snapshot (source, row_id, signature) VALUES %s
                    ON CONFLICT (source, row_id) DO UPDATE SET signature = excluded.signature
                """, values))
                self.env['pb.me.alert.snapshot'].invalidate_model(['signature'])
        except Exception:
            if len(pending) == 1:
                _logger.warning('Employee alerts: could not record %s row %s', source, pending[0][0])
                return
            middle = len(pending) // 2
            self._save_alerts(source, pending[:middle])
            self._save_alerts(source, pending[middle:])

    @api.model
    def _published_deliveries(self, since, last, row_id, limit):
        # Large notices are sent in bursts. A delivery is visible only once
        # the final burst publishes the post, possibly after a newer notice.
        self.env.cr.execute('''
            SELECT d.id, greatest(d.sent_on, p.sent_at) AS published
              FROM pb_hr_comm_delivery d
              JOIN pb_hr_comm_post p ON p.id = d.post_id
             WHERE d.sent_on >= %s AND p.active AND p.state = 'sent'
               AND NOT EXISTS (SELECT FROM pb_me_alert_snapshot s WHERE s.source='notice' AND s.row_id=d.id)
               AND (greatest(d.sent_on, p.sent_at), d.id) > (%s, %s)
             ORDER BY published, d.id LIMIT %s
        ''', (since, last, row_id, limit))
        rows = self.env.cr.fetchall()
        return self.env['pb.hr.comm.delivery'].sudo().browse([r[0] for r in rows]), rows[-1][1] if rows else None

    @api.model
    def _scan_source(self, source, model, stamp, src, since, limit, position=None):
        # A timestamp is transaction start, not commit order. Only seek forward
        # WITHIN a pass. Each new pass finds every still-unseen eligible state.
        Model = self.env[model].sudo().with_context(active_test=False)
        if not position:
            Model.flush_model([stamp])
            self.env.cr.execute(SQL("SELECT 1 FROM %s WHERE %s >= %s LIMIT 1",
                                    SQL.identifier(Model._table), SQL.identifier(stamp), since))
            if not self.env.cr.fetchone():
                return 0, None
        last, row_id = position or (since, 0)
        if source == 'notice':
            records, instant = self._published_deliveries(since, last, row_id, limit)
        else:
            domain = [(stamp, '>=', since)]
            if source == 'outbox':
                domain.append(('kind', 'in', ['your_turn', 'covering', 'reminder']))
                eligible, signature = SQL('TRUE'), SQL("'sent'")
            else:
                eligible, signature = self._decision_sql(source, Model, src)
            query = Model._search(domain, order=stamp + ', id', limit=limit)
            rid = SQL.identifier(Model._table, 'id')
            query.add_where(eligible)
            query.add_where(SQL('(%s, %s) > (%s, %s)', SQL.identifier(Model._table, stamp), rid, last, row_id))
            if signature is not None:
                query.add_where(SQL("""NOT EXISTS (
                    SELECT FROM pb_me_alert_snapshot s
                     WHERE s.source=%s AND s.row_id=%s AND s.signature=%s
                )""", source, rid, signature))
            records = Model.browse(query)
            instant = records[-1][stamp] if records else None
        if not records:
            return 0, None
        self._record_batch(source, records, stamp, src, since)
        position = instant, records[-1].id
        return len(records), position

    @api.model
    def _cleanup_alerts(self):
        now = fields.Datetime.now()
        params = self.env['ir.config_parameter'].sudo()
        key = 'pb_me_portal.alerts_cleaned'
        if params.get_param(key) == str(now.date()):
            return
        self.sudo().search([('happened_at', '<', now - timedelta(days=90))]).unlink()
        stale = now - timedelta(days=60)
        self.env['pb.me.push.device'].sudo().search([
            '|', ('last_ok_at', '<', stale), '&', ('last_ok_at', '=', False), ('create_date', '<', stale)]).unlink()
        params.set_param(key, str(now.date()))
        return True

    @api.model
    def _cron_scan(self, limit=BATCH):
        try:
            with self.env.cr.savepoint():
                self._start_alerts()
                # Cover late commits and downtime with a daily recovery pass.
                window = timedelta(days=90) if self._cleanup_alerts() else timedelta(hours=1)
                since = fields.Datetime.to_datetime(self.env['ir.config_parameter'].sudo().get_param(SINCE))
                since = max(since, fields.Datetime.now() - window)
                params = self.env['ir.config_parameter'].sudo()
                waiting = [(item, None) for item in self._sources() if item[1] in self.env
                           and params.get_param(BASELINE + item[0])]
            while waiting:
                item, position = waiting.pop(0)
                try:
                    with self.env.cr.savepoint():
                        count, position = self._scan_source(*item, since, limit, position)
                except Exception:
                    _logger.warning('Employee alerts: skipped source %s', item[0])
                    continue
                if count == limit and position:
                    waiting.append((item, position))
                if self.env.context.get('ir_cron_progress_id') and (count or not waiting):
                    if not self.env['ir.cron']._commit_progress(count, remaining=len(waiting)):
                        break
        except Exception:
            _logger.warning('Employee alert scan could not finish')
