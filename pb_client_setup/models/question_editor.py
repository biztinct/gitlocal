from odoo import models
from odoo.exceptions import UserError


# Stored values are stable. Labels come from the same translation system as the questions.
CHOICES = {
    'TA-06': [('complete', 'When the review is complete'), ('release', 'When it is shared'), ('date', 'On a chosen date')],
    'WS-08': [('work', 'Use a work sign-in'), ('local', 'Use a Payobook password')],
    'WS-16': [('read', 'Look things up'), ('prepare', 'Prepare a change for a person to check')],
    'WF-24': [('clock', 'Clock in'), ('project', 'Record project time'), ('both', 'Both'), ('neither', 'Neither')],
    'AT-02': [('absence', 'Flag an absence'), ('check', 'Ask a supervisor to check')],
    'AT-05': [('approved', 'Approved weeks only'), ('recorded', 'Recorded hours')],
    'PY-05': [('monthly', 'Once a month'), ('advance', 'An advance and a final payment each month')],
    'NS-04': [('badge', 'A badge'), ('pin', 'A personal number'), ('both', 'A badge and a personal number')],
    'NS-25': [('leave', 'Include the leave on the timesheet'), ('exclude', 'Keep leave off the timesheet')],
}
LATE = [('none', 'Nothing is taken off'), ('minutes', 'The minutes late are not paid'),
        ('half_hour', '30 minutes are not paid'), ('hour', '1 hour is not paid'),
        ('four_hours', '4 hours are not paid')]
APPROVERS = [('manager', 'Their manager'), ('manager2', 'Manager’s manager'), ('role', 'A role'),
             ('person', 'A named person'), ('amount', 'Only above an amount')]


class QuestionEditor(models.Model):
    _inherit = 'pb.cs.question'

    def _pack(self):
        from .packs import pack_for
        self.ensure_one()
        return pack_for(self.env, self)

    def _choices(self):
        self.ensure_one()
        pack = self._pack()
        if pack:
            return pack.sheet_choices()
        options = CHOICES.get(self.bank_key, [('yes', 'Yes'), ('no', 'No')])
        return [{'key': key, 'label': self.env._(label), 'usual': False}
                for key, label in options]

    def _columns(self):
        self.ensure_one()
        if self.editor == 'shifts':
            return [{'key': key, 'label': self.env._(label), 'type': kind} for key, label, kind in
                    [('name', 'Shift name', 'text'), ('start', 'Start', 'time'), ('end', 'End', 'time'),
                     ('break', 'Unpaid break in minutes', 'number')]]
        # Each translated label retains the stable position of its English field.
        hint = self.answer_hint or self.env._('Your answer')
        return [{'key': str(i), 'label': part.strip()[:1].upper() + part.strip()[1:], 'type': 'text'}
                for i, part in enumerate(hint.splitlines()) if part.strip()]

    def _clean_answer(self, value):
        pack = self._pack()
        if pack:
            return pack.clean(value)
        return self._legacy_answer(value)

    def _legacy_answer(self, value):
        self.ensure_one()
        bad = UserError(self.env._('Check the answer and try again.'))
        if not isinstance(value, dict):
            raise bad

        def text(value, limit=12000):
            if not isinstance(value, str) or len(value) > limit:
                raise bad
            return value

        if self.shape == 'choice':
            key = value.get('choice', '')
            if not key:
                return {}
            if key not in {'other', *(item['key'] for item in self._choices())}:
                raise bad
            return {'choice': key, 'words': text(value.get('words', ''))}
        if self.shape == 'words':
            words = text(value.get('words', ''))
            result = {'words': words} if words else {}
            if value.get('confirmed'):
                statement = text(value.get('statement', ''))
                if not words.strip() or not statement.strip():
                    raise bad
                result.update(confirmed=True, statement=statement, quote=words, edited=statement != words)
            return result
        if self.shape == 'file':
            return {}
        rows = value.get('rows', [])
        if not isinstance(rows, list) or len(rows) > 600:
            raise bad
        if self.shape == 'path':
            keys = {'kind', 'name', 'amount', 'currency'}
        elif self.editor == 'late':
            keys = {'from', 'to', 'outcome', 'who'}
        else:
            keys = {col['key'] for col in self.with_context(lang='en_US')._columns()}
        clean = []
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise bad
            if set(row) - keys:
                self._check_retired_columns(row, index)
                raise bad
            item = {key: text(val, 1500) for key, val in row.items()}
            self._check_account_nickname(item.get('0', ''), index)
            if any(val.strip() for val in item.values()):
                clean.append(item)
        if self.shape == 'path' and any(row.get('kind') not in dict(APPROVERS) for row in clean):
            raise bad
        if self.editor == 'late':
            if any(row.get('outcome') not in dict(LATE) or row.get('who') not in self._audiences() for row in clean):
                raise bad
        return {'rows': clean} if clean else {}

    def _check_retired_columns(self, row, index):
        from ..question_wording import stock_wording
        from .time_packs import _row_error
        key = 'q_' + self.bank_key.lower().replace('-', '_')
        hints = stock_wording().get(key, {}).get('answer_hint', {})
        if not hints:
            return
        current = len(self.with_context(lang='en_US')._columns())
        for hint in hints.get(self.env.lang, hints.get('en_US', []))[:-1]:
            for pos, label in enumerate(hint.splitlines()):
                if pos >= current and str(pos) in row:
                    raise _row_error(index, str(pos), self.env._(
                        'The column “%(column)s” is no longer used. Reopen this question and check the row.',
                        column=label))

    def _check_account_nickname(self, text, index=0):
        if self.bank_key == 'PY-16' and any(ch.isdigit() for ch in text):
            from .time_packs import _box_error, _row_error
            message = self.env._('Account nickname — use words only. Leave out all numbers.')
            if index is None:
                raise _box_error('clarification', message)
            raise _row_error(index, '0', message)

    def _audiences(self):
        result = {'all': self.env._('Everyone')}
        if 'hr.employee' in self.env and 'pb_attendance_category' in self.env['hr.employee']._fields:
            field = self.env['hr.employee']._fields['pb_attendance_category']
            result.update(dict(field._description_selection(self.env)))
        return result

    def _row_summary(self, value):
        # A per-scheme table needs its other rows and the selected scheme.
        if self.adapter_key in ('tax_year_start', 'normal_days', 'pay_month_dates'):
            return self._summary(value)
        return '\n'.join(self._summary({'rows': [row]}) for row in value.get('rows', [])) or self._summary(value)

    def _summary(self, value):
        if not value:
            return ''
        pack = self._pack()
        if pack:
            return pack.preview(value)
        return self._legacy_summary(value)

    def _legacy_summary(self, value):
        if self.bank_key == 'PY-05' and value.get('choice') == 'split':
            return self.env._('More than one pay run')
        if self.shape == 'choice':
            choice = next((c['label'] for c in self._choices() if c['key'] == value.get('choice')), '')
            return value.get('words', '') if value.get('choice') == 'other' else choice
        if self.shape == 'words':
            return value.get('statement') or value.get('words', '')
        rows = value.get('rows', [])
        if self.shape == 'path':
            steps = []
            for row in rows:
                kind = row.get('kind')
                label = self.env._(dict(APPROVERS).get(kind, 'A role'))
                if kind in ('role', 'person') and row.get('name'):
                    label = row['name']
                if kind == 'amount' and row.get('amount'):
                    label = self.env._('Only above %(amount)s', amount=' '.join(
                        part for part in (row['amount'], row.get('currency')) if part))
                steps.append(label)
            return ' → '.join(steps)
        if self.editor == 'shifts':
            lines = []
            for row in rows[:3]:
                name = row.get('name') or self.env._('Shift')
                if row.get('start') and row.get('end'):
                    name = self.env._('%(shift)s, %(start)s to %(end)s', shift=name,
                                      start=row['start'], end=row['end'])
                lines.append(name)
        elif self.editor == 'late':
            labels = dict(LATE, bonus='The attendance bonus is lost for that day')
            lines = [self.env._(labels[r['outcome']]) for r in rows if r.get('outcome') in labels]
        else:
            # Earlier numbered answers may have more columns than the
            # current prompt, or different meanings at the same position.
            columns = self._columns()
            keys = {col['key'] for col in columns}
            if (self.bank_key in ('WF-03', 'WF-09', 'WF-11', 'WF-17', 'WF-26', 'NS-06', 'OP-13',
                                   'PY-03', 'PY-19', 'CO-02', 'CO-03', 'CO-05', 'CO-09', 'PE-02',
                                   'PE-03', 'PE-04', 'PE-10', 'PE-16', 'PE-24', 'NS-03',
                                   'EX-01', 'EX-02', 'EX-04', 'EX-05', 'NS-09', 'NS-10')
                    or any(k.isdecimal() and k not in keys for row in rows for k in row)):
                return ' · '.join(', '.join(str(row[k]) for k in sorted(row, key=lambda k: (len(k), k))
                                             if k.isdecimal() and row[k]) for row in rows)
            lines = [', '.join(self.env._('%(label)s: %(value)s', label=col['label'], value=row[col['key']])
                               for col in columns if row.get(col['key'])) for row in rows[:3]]
        if len(rows) > 3:
            lines.append(self.env._('%(count)s more lines', count=len(rows) - 3))
        return ' · '.join(line for line in lines if line)

    def _next_detail(self, payload):
        """Ask about one missing input at a time, using the setting's actual fields."""
        pack = self._pack()
        if pack:
            if payload and not pack.validate(payload):
                return {}
            step = pack.next_step(payload)
            return dict(field=step['id'], text=step['question'], row=step.get('row', 0)) if step else {}
        if payload.get('choice') == 'other' and not payload.get('words', '').strip():
            return dict(field='words', text=self.env._('What should happen instead?'), row=0)
        for index, row in enumerate(payload.get('rows', [])):
            def ask(key, text):
                return dict(field=key, text=text if not index else self.env._(
                    'Row %(number)s · %(text)s', number=index + 1, text=text), row=index)

            def field(key):
                return row.get(key, '').strip()

            if self.editor == 'shifts':
                if not field('name'):
                    return ask('name', self.env._('What do you call this shift?'))
                if not field('start'):
                    return ask('start', self.env._('What time does this shift start?'))
                if not field('end'):
                    return ask('end', self.env._('What time does this shift finish?'))
                if not field('break').isdigit():
                    return ask('break', self.env._('How many minutes are unpaid? Enter 0 for no unpaid break.'))
            if self.shape == 'path':
                if field('kind') in ('person', 'role') and not field('name'):
                    return ask('name', self.env._('Who should approve this step? Enter their name or role.'))
                if field('kind') == 'amount':
                    if not field('amount'):
                        return ask('amount', self.env._('Above what amount is this approval needed?'))
                    if not field('currency'):
                        return ask('currency', self.env._('Which currency is that amount in?'))
            if self.editor == 'late' and not field('from').isdigit():
                return ask('from', self.env._('How many minutes late does this rule start at?'))
            if self.bank_key == 'WF-11':
                if not field('0'):
                    return ask('0', self.env._('Is this for a workday, rest day or public holiday?'))
                if not field('1').removesuffix('%').isdigit():
                    return ask('1', self.env._('What percentage of normal pay applies? For example, enter 150% for time and a half.'))
        return {}
