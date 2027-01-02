"""Return only a blank questionnaire. Never export answers, contacts or file names."""
import base64
from collections import Counter
from io import BytesIO
import re
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from odoo import api, fields, models, tools
from odoo.exceptions import UserError

from ..credentials import check_credentials, looks_private
from ..released import value_key
from .question_editor import APPROVERS, LATE
from .reading import _LOCAL_SETUP


class SheetAnswer(models.Model):
    _inherit = 'pb.cs.answer'

    sheet_revision = fields.Integer()
    sheet_filename = fields.Char(copy=False)


def _cell(sheet, position, value, color, bold=False):
    cell = sheet.cell(*position, value=value)
    cell.data_type = 's'
    cell.alignment = Alignment(wrap_text=True, vertical='center')
    cell.fill = PatternFill('solid', fgColor=color)
    cell.font = Font(name='Calibri', size=11, color='FFFFFF' if bold else '211E38', bold=bold)
    return cell


def _plain(value):
    return '' if value is None else str(value).strip()


def _setup_columns(pack):
    """Use the same order and translated choices for the guide and the reader.
    Record names (people, goal years and countries) are looked up on import.
    Never put a company's records or internal keys in the blank workbook.
    """
    env = pack.env
    if pack.name in ('payai_actions', 'sheet_details'):
        # Use the exact translated labels offered by the Excel dropdown.
        key = 'action' if pack.name == 'payai_actions' else 'on'
        return {key: dict(type='one', choices={c['key']: c['label'] for c in pack.sheet_choices()})}
    specs = pack.choices(env.company)
    if pack.name == 'hiring_people':
        return dict(country=dict(label=env._('Country'), type='country',
                                 choices={**specs['countries'], False: specs['fallback']}),
                    **{key: dict(label=specs[key], type='person') for key in pack.people},
                    **{key: dict(label=specs[key], type='date') for key in ('start', 'end')})
    if pack.name == 'joining_list':
        return dict(title=dict(label=env._('Task name'), type='text'),
                    kind=dict(label=env._('Type of task'), type='one', choices=specs['kinds']),
                    owner=dict(label=env._('Who does it'), type='one', choices=specs['owners']),
                    days=dict(label=env._('Days from the start date'), type='number'))
    return specs


def _setup_hint(pack):
    columns = _setup_columns(pack)
    parts = []
    for key, spec in columns.items():
        label = spec.get('label', '')
        if spec['type'] == 'one' and key != 'cycle':
            options = ' / '.join(spec['choices'].values())
            if len(columns) == 1:
                return options
            label += ' (' + options + ')'
        elif spec['type'] == 'country':
            label += ' (' + spec['choices'][False] + ')'
        elif spec['type'] == 'date':
            label += ' (2031-03-15)'
        elif spec['type'] in ('person', 'people'):
            options = [pack.env._('Full name or work email'), spec.get('empty')]
            label += ' (' + ' / '.join(filter(None, options)) + ')'
        parts.append(label)
    return ' | '.join(parts)


def _translated_yes_no(env, text):
    # Someone filling in the sheet may use another installed language.
    # Keep distinct matches so an ambiguous translation stays unanswered.
    matches = set()
    languages = env['res.lang']
    for code, _name in languages.get_installed():
        translated = languages.with_context(lang=code).env
        for key, label in (('yes', translated._('Yes')), ('no', translated._('No'))):
            if label.strip().casefold() == text.casefold():
                matches.add(key)
    return list(matches)


def _setup_value(pack, text):
    """Parse labels only. The guided validators still own scope, bounds and permissions."""
    if not pack.available():
        return {}
    columns = _setup_columns(pack)
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split('|')]
        # The last boxes can be hidden or optional on the page. The pack
        # still checks required limits, dates and people for the chosen mode.
        if pack.name in ('policy_questions', 'review_date', 'hiring_people', 'course_reminders') and len(parts) < len(columns):
            parts.extend([''] * (len(columns) - len(parts)))
        if len(parts) != len(columns):
            return {}
        row = {}
        for (key, spec), part in zip(columns.items(), parts):
            if 'choices' in spec:
                matches = [k for k, label in spec['choices'].items() if label.strip().casefold() == part.casefold()]
                if not matches and set(spec['choices']) == {'yes', 'no'}:
                    matches = _translated_yes_no(pack.env, part)
                if len(matches) != 1:
                    return {}
                row[key] = matches[0]
            elif spec.get('empty') and part.casefold() == spec['empty'].casefold():
                row[key] = False
            elif pack.name == 'hiring_people' and part == 'remove':
                # The page uses this internal instruction for an explicit removal.
                return {}
            else:
                row[key] = part
        rows.append(row)
    if not rows:
        return {}
    if pack.name in ('joining_list', 'hiring_people'):
        return pack.clean(dict(rows=rows))
    if pack.name == 'budget_people':
        people = [row['people'] for row in rows]
        return pack.clean(dict(people=[] if people == [False] else people))
    if len(rows) != 1:
        return {}
    value = rows[0]
    if pack.name == 'payai_actions':
        # Preparing a change alone never grants permission to look things up.
        if value['action'] == 'read':
            return pack.clean(dict(look=True, prepare=False))
        if value['action'] == 'prepare':
            return pack.clean(dict(prepare=True))
        return {}
    if pack.name == 'policy_questions' and value['on'] == 'no':
        if value['person_day'] or value['company_day']:
            return {}
        value = dict(on='no')
    if pack.name == 'review_date' and value['reveal'] != 'date' and value['reveal_date']:
        return {}
    return pack.clean(value)


class Excel(models.Model):
    _inherit = 'pb.cs.plan'

    def _sheet_identity(self):
        self.ensure_one()
        return tools.hmac(self.env(su=True), 'client-setup-workbook', str((self.env.cr.dbname, self.company_id.id, self.id)))

    def _sheet_labels(self):
        return [self.env._('Question'), self.env._('Answer'), self.env._('Notes'),
                self.env._('How to answer'), self.env._('Example'), self.env._('Details')]

    def _sheet_questions(self, *, include_later=False):
        questions = self._assigned_questions(False) if include_later else self._question_scope(False)
        sheets = {}
        for area in self.area_ids.filtered('enabled').area_id.sorted('sequence'):
            title = re.sub(r'[\\/*?:\[\]]', ' ', area.name)[:31].strip(" '")
            if title in sheets:
                title = '%s %d' % (title[:27], area.sequence)
            sheets[title] = (area, questions.filtered(lambda q: q.area_id == area))
        return sheets

    def _sheet_columns(self, q):
        if q.shape == 'path':
            return [('kind', self.env._('Who checks it')), ('name', self.env._('Name')), ('amount', self.env._('Amount')), ('currency', self.env._('Currency'))]
        if q.editor == 'late':
            return [('from', self.env._('From minute')), ('to', self.env._('To minute')), ('outcome', self.env._('What happens')), ('who', self.env._('Who'))]
        return [(c['key'], c['label']) for c in q._columns()]

    def _sheet_options(self, q):
        if q.shape == 'path':
            return {'kind': {self.env._(v): k for k, v in APPROVERS}}
        if q.editor == 'late':
            return {'outcome': {self.env._(v): k for k, v in LATE}, 'who': {v: k for k, v in q._audiences().items()}}
        return {}

    def _sheet_hint(self, q):
        if q.adapter_key in _LOCAL_SETUP:
            pack = q._pack()
            return (_setup_hint(pack) if pack.available() else
                    self.env._('Answer this question in Answers. Leave this cell blank.'))
        if q.adapter_key in ('company_details', 'joiner_note', 'site_brand', 'people_scope', 'cost_centres', 'job_levels'):
            return self.env._('Answer this question in Answers. Leave this cell blank.')
        if q.adapter_key in ('claim_year_limits', 'trip_cost_types', 'work_weeks', 'repeating_roster', 'week_people', 'days_off',
                             'late_groups', 'shift_cover', 'schedule_budget',
                             'tax_year_start', 'normal_days', 'pay_month_dates'):
            return self.env._('Choose the rows in Answers. Leave this cell blank.')
        if q.adapter_key == 'overtime_rules':
            return self.env._('Use the overtime page in Answers. Leave this cell blank.')
        if q.shape == 'choice':
            return ' / '.join(opt['label'] for opt in q._choices())
        if q.shape == 'file':
            return self.env._('Attach the file in Answers. Leave this cell blank.')
        if q.shape == 'words':
            return self.env._('Write in your own words.')
        return '\n'.join([' | '.join(label for _, label in self._sheet_columns(q))] +
                         [' / '.join(opts) for opts in self._sheet_options(q).values()])

    @api.model
    def download_questions(self):
        plan = self.with_context({'allowed_company_ids': [self.env.company.id], 'lang': self.env.lang})._admin_plan()
        if not plan:
            raise UserError(self.env._('Open the set-up plan first.'))
        book = Workbook()
        book.properties.creator = 'Payobook'
        book.properties.identifier = plan._sheet_identity()
        guide = book.active
        guide.title = self.env._('How to fill in')
        guide.column_dimensions['A'].width = 97
        for i, line in enumerate([
            self.env._('Set-up questions for %(company)s', company=plan.company_id.name),
            self.env._('Open a tab for each area. Type in the coloured Answer and Notes columns. Leave the other columns as they are.'),
            self.env._('Use the words in How to answer for a choice. For a list, put a | between the parts. Start a new line for each item.'),
            self.env._('For example, enter a shift as Day | 07:30 | 16:30 | 60. The last number is the break in minutes.'),
            self.env._('Leave unknown answers blank. Add a note if you want to discuss something. Notes go in Requirements.'),
            self.env._('Never type a password or a key here.'),
            self.env._('Use plain text. Leave out passwords, personal bank details and formulas. Save as an Excel workbook.')
        ], 1):
            _cell(guide, (i, 1), line, '5346BC' if i == 1 else 'F3F2FC', i == 1)
            guide.row_dimensions[i].height = 42
        total = 0
        for title, (_area, questions) in plan._sheet_questions().items():
            sheet = book.create_sheet(title)
            sheet.freeze_panes = 'B2'
            sheet.sheet_view.showGridLines = False
            for j, label in enumerate(plan._sheet_labels(), 1):
                sheet.column_dimensions[get_column_letter(j)].width = [46, 33, 28, 41, 51, 54][j - 1]
                _cell(sheet, (1, j), label, '5346BC', True)
            sheet.row_dimensions[1].height = 28
            for i, q in enumerate(questions, 2):
                total += 1
                hint = plan._sheet_hint(q)
                for j, value in enumerate([q.name, '', '', hint, q.example, q.detail], 1):
                    color = ('E1F5F1' if i % 2 else 'EEF9F6') if j in (2, 3) else ('F3F2FC' if i % 2 else 'FAFAFE')
                    cell = _cell(sheet, (i, j), value, color)
                    if j in (2, 3):
                        cell.number_format = '@'
                sheet.row_dimensions[i].height = min(390, max(91, 18 * (len(hint) // 33 + hint.count('\n') + 2),
                                                            18 * (len(q.detail) // 46 + 2), 18 * (len(q.example) // 44 + 2)))
                # A review date also needs a goal year, so a mode alone is never an answer.
                if q.shape == 'choice' and q.adapter_key != 'review_date':
                    items = ','.join(c['label'] for c in q._choices())
                    if len(items) < 245 and '"' not in items and items.count(',') + 1 == len(q._choices()):
                        choices = DataValidation(type='list', formula1='"%s"' % items, allow_blank=True)
                        sheet.add_data_validation(choices)
                        choices.add(sheet.cell(i, 2))
        stream = BytesIO()
        book.save(stream)
        return {'file_b64': base64.b64encode(stream.getvalue()).decode('ascii'),
                'filename': 'Payobook - %s.xlsx' % self.env._('Set-up questions'),
                'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                'questions': total, 'sheets': len(book.worksheets)}

    def _sheet_value(self, q, text):
        if not text or q.shape == 'file':
            return {}
        pack = q._pack()
        if q.adapter_key in _LOCAL_SETUP:
            return _setup_value(pack, text)
        clean = getattr(pack, 'from_sheet', pack.from_answer) if pack else q._clean_answer
        if q.shape == 'choice':
            options = {item['label'].casefold(): item['key'] for item in q._choices()}
            key = options.get(text.casefold())
            return pack.sheet_choice(key) if pack else clean({'choice': key})
        if q.shape == 'words':
            return q._clean_answer({'words': text})
        columns = self._sheet_columns(q)
        options = self._sheet_options(q)
        rows = []
        for line in text.splitlines():
            parts = line.split('|')
            values = [v.strip() for v in parts]
            if not line.strip():
                continue
            if q.shape == 'path' and len(values) <= len(columns):
                values += [''] * (len(columns) - len(values))
            if len(values) != len(columns):
                return {}
            row = {}
            for (key, _label), value in zip(columns, values):
                if key in options:
                    value = {label.casefold(): k for label, k in options[key].items()}.get(value.casefold())
                    if not value:
                        return {}
                row[key] = value
            if q.shape == 'path' and ((row['kind'] in ('role', 'person') and not row['name'])
                                     or (row['kind'] == 'amount' and not row['amount'])):
                return {}
            if q.shape == 'path' and row['kind'] == 'amount':
                # Keep the untrimmed cell for the same checks as typed amounts.
                row['amount'] = parts[2]
            rows.append(row)
        return clean({'rows': rows})

    def _open_questions(self, data):
        bad = UserError(self.env._('Use the Excel file from this plan. Keep the headings and use plain text without formulas.'))
        if not isinstance(data, str) or len(data) > 13981016:
            raise UserError(self.env._('Choose a file with some content, up to 10 MB.'))
        try:
            raw = base64.b64decode(data, validate=True)
            try:
                self._file_type('questions.xlsx', raw, False)
            except UserError:
                raise bad from None
            with ZipFile(BytesIO(raw)) as package:
                members = package.infolist()
                if (len(members) > 200 or sum(m.file_size for m in members) > 16 * 1024 * 1024 or
                        any(m.filename.lower().endswith('.bin') for m in members)):
                    raise bad
            book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
            if not 2 <= len(book.worksheets) <= 25 or book.properties.identifier != self._sheet_identity():
                raise bad
            lang = next((code for code in ('en_US', 'vi_VN', 'id_ID')
                         if code in dict(self.env['res.lang'].get_installed()) and
                         self.with_context(lang=code)._sheet_labels() == list(next(book.worksheets[1].values))), None)
            if not lang:
                raise bad
            plan = self.with_context(lang=lang)
            # Match older workbooks against all still-assigned prompts. The
            # import rechecks readiness before accepting any answer.
            sheets = plan._sheet_questions(include_later=True)
            rows = []
            messages = []
            for sheet in book.worksheets[1:]:
                if sheet.title not in sheets or not sheet.max_row or sheet.max_row > 850 or sheet.max_column != 6:
                    raise bad
                area, questions = sheets[sheet.title]
                by_prompt = {}
                for q in questions:
                    hints = {plan._sheet_hint(q).strip()}
                    # Earlier downloads offered the WS-16 and IN-07 choices
                    # even though the accompanying hint said to leave them blank.
                    if q.adapter_key in _LOCAL_SETUP:
                        hints.add(plan.env._('Answer this question in Answers. Leave this cell blank.'))
                    for hint in hints:
                        prompt = (q.name.strip(), hint, q.example.strip(), q.detail.strip())
                        by_prompt[prompt] = None if prompt in by_prompt else q
                for index, cells in enumerate(sheet.iter_rows(), 1):
                    if any(c.data_type in ('f', 'e') for c in cells):
                        raise bad
                    values = [_plain(c.value) for c in cells]
                    if index == 1:
                        if values != plan._sheet_labels():
                            raise bad
                        continue
                    name, answer, note = values[:3]
                    if not answer and not note:
                        continue
                    if max(len(answer), len(note)) > 6000 or len(rows) >= 750:
                        raise bad
                    q = by_prompt.get((name, *values[3:]))
                    if not q and name:
                        raise UserError(self.env._('A question has changed or left the plan. Download a fresh copy and check the answers.'))
                    private = [looks_private(answer), looks_private(note)]
                    for column, blocked in zip('BC', private):
                        if blocked:
                            messages.append(self.env._(
                                'Skipped %(cell)s on %(sheet)s because it may contain a password or key.',
                                cell=column + str(index), sheet=sheet.title))
                    rows.append((area, q, '' if private[0] else answer, '' if private[1] else note))
            book.close()
            return rows, messages
        except UserError:
            raise
        except Exception:
            raise bad from None

    @api.model
    def import_questions(self, data, filename=None):
        filename = (re.split(r'[/\\]', filename)[-1].replace('\x00', '').strip()[:240]
                    if isinstance(filename, str) else '')
        plan = self.with_context({'allowed_company_ids': [self.env.company.id],
                                  'lang': self.env.lang})._admin_plan(edit=True)
        plan._lock_for_change()
        check_credentials(self.env, filename)
        rows, messages = plan._open_questions(data)
        counts = Counter(q.id for _, q, answer, _ in rows if q and answer)
        later = plan._later_questions(plan.env['pb.cs.question'].browse(list(counts)))
        answers = plan.env['pb.cs.answer']
        saved = {a.question_id.id: a for a in answers.search([('plan_id', '=', plan.id)])}
        lines = plan.env['pb.cs.line'].sudo()
        recorded = {(r.area_id.id, r.kind, r.quote) for r in lines.search([
            ('plan_id', '=', plan.id), ('source', '=', 'sheet')])}
        result = dict(read=0, matched=0, unclear=0, remarks=0, questions=[])

        def record(area, kind, statement):
            key = (area.id, kind, statement)
            if key not in recorded:
                lines.create({'plan_id': plan.id, 'area_id': area.id, 'author_id': self.env.uid,
                              'statement': statement, 'quote': statement, 'kind': kind, 'source': 'sheet'})
                recorded.add(key)

        if messages:
            result['messages'] = messages
        for area, q, answer, note in rows:
            if not answer and not note:
                continue
            if q and q.bank_key == 'PY-16':
                # Reject before an invalid cell can become a quoted review note.
                for index, line in enumerate((answer + '\n' + note).splitlines()):
                    q._check_account_nickname(line, index)
            prior = saved.get(q.id) if q else None
            if prior and (prior.delegated_to or prior.state == 'skipped'):
                raise UserError(self.env._('An answer is for a colleague or was marked as not relevant. Clear its cells and try again.'))
            if q and answer and q.id in later:
                # Skip just this answer. A separate note still belongs in Requirements.
                message = later[q.id]['workbook']
                if message not in result.setdefault('messages', []):
                    result['messages'].append(message)
                answer = ''
            if answer:
                result['read'] += 1
            if not q and answer:
                note = '\n'.join(filter(None, [answer, note]))
            if note:
                record(area, 'manual', (q.name + '\n' if q else '') + note)
                result['remarks'] += 1
            if not q or not answer:
                continue
            try:
                value = plan._sheet_value(q, answer) if counts[q.id] == 1 else {}
            except UserError:
                value = {}
            if not value or (prior and (prior.value != value or prior.state != 'answered')):
                record(area, 'ask', self.env._('Please check this answer. %(question)s %(answer)s',
                                             question=q.name, answer=answer))
                result['unclear'] += 1
                result['questions'].append(q.name)
                continue
            if not prior:
                answers.create(dict(plan_id=plan.id, question_id=q.id, answered_by=self.env.uid,
                                    state='answered', value=value, revision=1, current_value_key=value_key(value),
                                    sheet_revision=1, sheet_filename=filename))
            result['matched'] += 1
        return result
