"""Private comparisons. Source cells stay with the signed-in main contact."""
import csv
import io
import math
from datetime import date, datetime
from zipfile import ZipFile

from openpyxl import load_workbook
from odoo import fields, models
from odoo.exceptions import UserError

from ..question_wording import stock_wording
from .approval_currency import MONEY_FACTS
from .money import parse_money


class PastAmountError(UserError):
    """Only a plain amount message may be quoted beside a file row."""


class PastFile(models.Model):
    _name = 'pb.cs.past'
    _description = 'Past examples for one area'

    plan_id = fields.Many2one('pb.cs.plan', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one('res.users', required=True, ondelete='cascade')
    area = fields.Char(required=True)
    cells = fields.Json()
    mapping = fields.Json()


class PastExamples(models.Model):
    _inherit = 'pb.cs.plan'

    def _past_columns(self, key):
        example = self.env._('Example')
        day = self.env._('Date')
        return [example] + {
            'attendance': [self.env._('Shift'), self.env._('Worker or manager'),
                           self.env._('Minutes late'), self.env._('Paid hours before')],
            'roster': [self.env._('Week pattern'), day, self.env._('Shift before')],
            'leave': [self.env._('Type of time off'), self.env._('Allowed with no balance before')],
            'expenses': [self.env._('Allowed above the yearly limit before')],
            'approvals': [self.env._('Approval question'), self.env._('Value to check'), self.env._('Approval steps before')],
            'payroll': [self.env._('Month'), self.env._('Pay date before')],
        }[key]

    def _past_cells(self, raw, *, approvals=False):
        bad = UserError(self.env._('Choose a plain Excel or CSV file with headings and up to 500 examples.'))
        if not raw or len(raw) > 2*1024*1024:
            raise bad
        try:
            if raw.startswith(b'PK'):
                with ZipFile(io.BytesIO(raw)) as archive:
                    parts = archive.infolist()
                    if len(parts) > 120 or sum(p.file_size for p in parts) > 8000000 or any(
                            p.filename.lower().endswith('.bin') for p in parts):
                        raise bad
                book = load_workbook(io.BytesIO(raw), read_only=True, keep_links=False)
                if len(book.worksheets) != 1:
                    raise bad
                sheet = book.worksheets[0]
                if not sheet.max_row or sheet.max_row > 501 or not sheet.max_column or sheet.max_column > 30:
                    raise bad
                rows = []
                for row in sheet.iter_rows():
                    if any(cell.data_type in ('e', 'f') for cell in row):
                        raise bad
                    rows.append([cell.value for cell in row])
            else:
                rows = []
                for row in csv.reader(io.StringIO(raw.decode('utf-8-sig')), strict=True):
                    if len(rows) > 500 or len(row) > 30:
                        raise bad
                    rows.append(row)

            def cell(value, heading):
                # Preserve typed punctuation, padding and numeric Excel cells until
                # the mapped approval column and its actual currency are known.
                if approvals and not heading and type(value) in (int, float):
                    if not math.isfinite(value):
                        raise bad
                    return value
                text = str(value.date() if isinstance(value, datetime) else value if value is not None else '')
                return text if approvals and not heading else text.strip()

            rows = [[cell(v, index == 0) for v in row] for index, row in enumerate(rows)]
            rows = [r for r in rows if any(str(v).strip() for v in r)]
            if (len(rows) < 2 or not all(rows[0]) or len(set(rows[0])) != len(rows[0]) or
                    any(len(r) != len(rows[0]) for r in rows) or
                    any(len(str(v)) > 250 or '\x00' in str(v) for r in rows for v in r)):
                raise bad
            return rows
        except Exception:
            raise bad from None

    def _past_file(self, key):
        return self.env['pb.cs.past'].search([('plan_id', '=', self.id), ('area', '=', key),
            ('user_id', '=', self.main_contact_id.user_id.id)], order='id desc', limit=1)

    def _past_day(self, value):
        return date.fromisoformat(value)

    def _past_approval_value(self, raw, fact, spec):
        if fact in MONEY_FACTS:
            try:
                return parse_money(self.env, raw, spec['digits'], history=True)
            except UserError as exc:
                raise PastAmountError(str(exc)) from None
        # Hours, percentages and counts do not use currency separators.
        value = float(raw)
        if not math.isfinite(value) or value < 0:
            raise ValueError()
        return value

    def _past_compare(self, key, saved, row):
        example, *inputs, old = row
        if any(value in (None, '') for value in row):
            raise ValueError()
        if key == 'expenses':
            if 'pb_expense_allow_over' not in self.company_id._fields:
                raise ValueError()
            allowed = self.company_id.pb_expense_allow_over
            return self._past_yes(old, allowed, 'EX-03', self.env._('Yearly limit'))
        if key == 'leave':
            ids = [i for k in ('LV-01', 'LV-02') if k in saved for i in saved[k].records or []]
            kind = self.env['hr.leave.type'].search([('id', 'in', ids), ('company_id', '=', self.company_id.id),
                                                      ('name', '=', inputs[0])])
            kind.ensure_one()
            allowed = kind.requires_allocation in (False, 'no') or kind.pb_ls_take_ahead
            return self._past_yes(old, allowed, 'LV-02', self.env._('When time off may be taken'))
        if key == 'roster':
            week = self.env['pb.shift.pattern'].search([('id', 'in', saved['WF-02'].records or []),
                ('company_id', '=', self.company_id.id), ('name', '=', inputs[0])])
            week.ensure_one()
            slot = week._pb_slot_map().get(week._pb_cycle_index(self._past_day(inputs[1])))
            return (slot.name if slot else self.env._('No shift')), 'WF-02', week.name
        if key == 'attendance':
            policy = self._active_policy()
            if not policy:
                raise ValueError()
            shift = policy.shift_ids.filtered(lambda s: s.template_id.name == inputs[0])
            shift.ensure_one()
            role = {'worker': 'worker', 'manager': 'manager', 'nhân viên': 'worker',
                    'quản lý': 'manager', 'karyawan': 'worker', 'manajer': 'manager'}[inputs[1].casefold()]
            minutes = int(inputs[2])
            if not 0 <= minutes < shift.normal_end_offset * 60 or not 0 <= float(old) <= 24:
                raise ValueError()
            result = self._arrival(shift, self._bands(policy), role, minutes)
            paid = round(result['normal_hours'] + result['overtime_hours'], 2)
            return '%g' % paid, 'WF-07', shift.template_id.name + ' · ' + inputs[1] + ' · ' + self.env._(
                'Arrives %(minutes)s minutes late', minutes=minutes)
        if key == 'approvals':
            # Keep the file's original wording in the signed comparison.
            # Only the lookup uses catalogue aliases, keyed by stable topic.
            candidates = []
            for topic, item in saved.items():
                question = item.answer_id.question_id
                if not question.process_key:
                    continue
                key_name = 'q_' + topic.lower().replace('-', '_')
                names = stock_wording().get(key_name, {}).get('name', {})
                if (inputs[0] == question.name or inputs[0] in names.get(self.env.lang, ())
                        or inputs[0] in names.get('en_US', ())):
                    candidates.append((topic, item))
            (topic, item), = candidates
            result = self._cases_approvals({topic: item}, 0, values_override=[inputs[1]])
            if len(result) != 1 or result[0]['rule'] == self.env._('No matching rule'):
                raise ValueError()
            return result[0]['outcome'], topic, inputs[0]
        if key == 'payroll':
            proof = saved.get('PY-02') or saved['PY-03']
            scheme = self.env['pb.formula.blueprint'].search([
                ('company_id', '=', self.company_id.id), ('config_id.parent_branch_id', '=', False),
                ('id', 'in', proof.records or [])])
            scheme.ensure_one()
            if len(inputs[0]) not in (7, 10):
                raise ValueError()
            if len(inputs[0]) == 10:
                self._past_day(inputs[0])
            period = self._past_day(inputs[0][:7] + '-01')
            self._past_day(old)
            studio = self.env['pb.blueprint.studio']
            prefs = studio._calendar_prefs(scheme)[0]
            result = studio._payday_preview(scheme.config_id, scheme, prefs, period.strftime('%Y-%m'))
            if not result or not result.get('date'):
                raise ValueError()
            return result['date'], 'PY-02', self.env._('Pay day') + ' · ' + inputs[0][:7]
        raise ValueError()

    def _past_yes(self, old, allowed, key, rule):
        if old.casefold() not in ('yes', 'no', 'có', 'không', 'ya', 'tidak'):
            raise ValueError()
        return self.env._('Yes') if allowed else self.env._('No'), key, rule

    def _past_results(self, key, saved, data):
        grouped = {}
        errors = []
        same = 0
        sample = None
        for number, row in enumerate(data, 2):
            try:
                new, topic, reason = self._past_compare(key, saved, row)
                old = row[-1]
                if key in ('expenses', 'leave'):
                    old = self.env._('Yes') if old.casefold() in ('yes', 'có', 'ya') else self.env._('No')
                if key == 'attendance':
                    old = '%g' % float(old)
            except PastAmountError as exc:
                errors.append(self.env._('Check row %(line)s: %(reason)s', line=number, reason=str(exc)))
                continue
            except (ValueError, KeyError, IndexError, TypeError, OverflowError):
                message = self.env._('Check row %(line)s. Make sure the values match the saved rules.', line=number)
                if key != 'approvals':
                    raise UserError(message) from None
                errors.append(message)
                continue
            # Signed comparisons keep the original cell text in the detail.
            # The released rule contains only the question, with no amount suffix.
            detail = ' · '.join(str(value).strip() for value in row[1:-1])
            case = self._case(topic, row[0], detail, new, reason)
            case.update(before=old, count=0)
            if new.casefold() == old.casefold():
                same += 1
                sample = sample or case
            else:
                grouped.setdefault((topic, reason, new), case)['count'] += 1
        if errors:
            raise UserError('\n'.join(errors))
        return dict(rows=list(grouped.values()), same=same, sample=sample, total=len(data))

    def _past_display(self, key, row, language):
        # Only translate product labels. Keep people's words and the signed snapshot intact.
        if not row or language == self.env.lang:
            return
        original = self.with_context(lang=language)
        if key in ('expenses', 'leave'):
            for field in ('before', 'outcome'):
                row[field] = self.env._('Yes') if row[field] == original.env._('Yes') else self.env._('No')
            row['rule'] = self.env._('Yearly limit') if key == 'expenses' else self.env._('When time off may be taken')
        elif key == 'roster' and row['outcome'] == original.env._('No shift'):
            row['outcome'] = self.env._('No shift')
        elif key == 'payroll':
            row['rule'] = self.env._('Pay day') + ' · ' + row['rule'][-7:]
        elif key == 'attendance':
            minutes = int(row['detail'].rsplit(' · ', 1)[-1])
            row['rule'] = row['rule'].rsplit(' · ', 1)[0] + ' · ' + self.env._(
                'Arrives %(minutes)s minutes late', minutes=minutes)

    def _past_import(self, area, token, raw=None, mapping=None):
        plan, contact = self._check_actor(change=True, area=area)
        page = plan._check_page(area, 'past')
        if page['token'] != token:
            raise UserError(self.env._('These results changed. Open the checks again.'))
        previous = plan._past_file(area)
        if raw is not None:
            cells = plan._past_cells(raw, approvals=area == 'approvals')
            # A new file replaces the evidence used for this area, including generated cases.
            checks = plan.env['pb.cs.check']
            prior = checks.search([('plan_id', '=', plan.id), ('area', '=', area),
                                   ('mode', '=', 'cases')], order='id desc', limit=1)
            if prior:
                checks.create(dict(plan_id=plan.id, area=area, mode='cases', snapshot='recheck', extra=prior.extra))
            previous.unlink()
            plan.env['pb.cs.past'].create(dict(plan_id=plan.id, user_id=contact.user_id.id,
                                              area=area, cells=cells))
            return
        if not previous or previous.mapping:
            raise UserError(self.env._('Choose a file first.'))
        headings = previous.cells[0]
        if (len(mapping) != len(plan._past_columns(area)) or len(set(mapping)) != len(mapping)
                or any(i not in range(len(headings)) for i in mapping)):
            raise UserError(self.env._('Choose a different column for each heading.'))
        cells = [[r[i] for i in mapping] for r in previous.cells[1:]]
        if area == 'approvals':
            cells = [[str(example).strip(), str(question).strip(), amount, str(previous_result).strip()]
                     for example, question, amount, previous_result in cells]
        _questions, saved, _state = plan._check_inputs(plan._check_areas()[area][0])
        plan._past_results(area, saved, cells)
        previous.write({'mapping': self.env.lang or 'en_US', 'cells': cells})
