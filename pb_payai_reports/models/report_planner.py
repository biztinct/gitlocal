# -*- coding: utf-8 -*-
"""PAYAI REPORTS — from a question to a plan, and the wording.  Written by the orchestrator.

WHAT THE OUTSIDE AI IS ALLOWED TO DO HERE, AND NOTHING ELSE

1. PLAN. It reads the question (scrubbed of contact details and amounts), the list of things
   PayAI can measure, and the plan on screen. It answers with a PLAN: which measures, grouped
   how, for which period, shown as what. A plan is a choice from a closed list. It is validated
   (`validate_plan`), nothing in it is executed, and no text from it reaches the report.
2. WORDS. After Payobook has computed every figure, the AI is shown the figures' labels and
   values and writes up to four sentences. Wherever a number belongs it must write the figure's
   token (`{{fig:…}}`); Payobook puts the number in. A sentence with a typed digit, a number
   written as a word, an unknown token or a stray brace is thrown away. One retry, then the
   report keeps only the sentences Payobook wrote itself.

WHAT IS NEVER SENT: rows about one named person (any figure or table grouped by employee), record
ids (the filters of the plan on screen are left out of the prompt), logins, the company's
settings, and — for pay — the figure of one single group ("highest value", "share of total"),
because a group can be one person. Names of employees and of the person's companies found in the
question are replaced before it leaves. The wording step sees totals and changes only, under
generic captions.

No AI connection, or the AI fails: `rules_plan` makes the plan and the wording step is skipped.
The report is complete either way.
"""
import json
import logging
import re
import unicodedata

from odoo import api, models
from odoo.addons.pb_payroll_ai_insights.models.ai_redaction import generic_scrub

from ..reports.catalogue import MEASURES
from ..reports.insights import (
    CHART_WORDS_OK, _TIME_WORDS as TIME_WORDS, check_items, fact_sheet, fill, prompt as insights_prompt,
    strict_cleaner)
from ..reports.plan import PlanError, validate_plan
from ..reports.rules_planner import fold, rules_plan
from ..reports.wording import (
    MAX_FIGURES_SENT, MAX_QUESTION, MAX_SENTENCES, extract_json, sentence_is_clean)

_logger = logging.getLogger(__name__)


class PayaiReportPlanner(models.AbstractModel):
    _name = 'pb.payai.report.planner'
    _description = 'PayAI reports: plan and wording'

    # ------------------------------------------------------------- provider
    @api.private
    @api.model
    def _config(self):
        """The AI connection PayAI uses for this company, or None. Never raises.

        The SAME connection the chat uses (`get_active_config`): the company's own, or else
        one shared by another company of the same database — the settings screen says so
        ("This company may be using a connection shared by another company"). Reports used
        to refuse a shared connection, so a company without its own got no AI plan, no
        commentary and "PayAI needs an AI connection" while its chat answered normally."""
        try:
            return self.env['payroll.ai.config'].get_active_config() or None
        except Exception:                                   # noqa: BLE001
            _logger.warning("PayAI reports: no usable AI connection", exc_info=True)
            return None

    @api.private
    @api.model
    def _provider(self):
        """The company's AI connection, or None. Never raises."""
        config = self._config()
        try:
            return config.get_provider() if config is not None else None
        except Exception:                                   # noqa: BLE001
            _logger.warning("PayAI reports: no usable AI connection", exc_info=True)
            return None

    def _ask(self, provider, prompt, max_tokens):
        try:
            return provider.generate_text(prompt, max_tokens=max_tokens, temperature=0.2)
        except Exception:                                   # noqa: BLE001
            # the provider's own error text (account, model, quota) is logged, never shown
            _logger.warning("PayAI reports: the AI call failed", exc_info=True)
            return None

    # ----------------------------------------------------------------- plan
    def _plan_prompt(self, question, catalogue, current, problems):
        measures = {key: {'label': spec['label'], 'group_by': spec['dimensions'],
                          'default_chart': spec.get('default_chart')}
                    for key, spec in catalogue.items()}
        from ..reports.plan import CHARTS
        from ..reports.periods import PRESETS
        parts = [
            "You plan a business report. Answer with ONE JSON object and nothing else.",
            "You choose ONLY from the lists below. You never write numbers, names of people or sentences.",
            "MEASURES (key: label, allowed group_by): " + json.dumps(measures, ensure_ascii=False),
            "CHART KINDS: " + json.dumps(list(CHARTS)),
            "PERIOD PRESETS: " + json.dumps(list(PRESETS)) + ' or {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD"}',
            'PLAN SHAPE: {"version": 1, "kind": "report|one_page|deck", "period": {"preset": "..."}, '
            '"filters": {}, "items": [{"type": "kpi", "measure": "...", "compare": "previous_period"}, '
            '{"type": "chart", "measure": "...", "group_by": ["..."], "chart": "...", "top": 10}, '
            '{"type": "table", "measure": "...", "group_by": ["..."]}, '
            '{"type": "pivot", "measure": "...", "rows": ["..."], "cols": ["..."]}, '
            '{"type": "findings", "about": [1]}]}',
            "RULES: at most 12 items; at most 2 group_by per item; start with the KPIs; a trend over time "
            "is a line chart grouped by month; put one findings item last, about the chart items "
            "(by position, starting at 0); do not use filters unless the plan on screen has them.",
        ]
        if current:
            # the filters hold record ids: they stay here and are put back after the answer
            parts.append("PLAN ON SCREEN (change only what the person asks): "
                         + json.dumps({k: current[k] for k in ('kind', 'period', 'items')
                                       if k in current}, ensure_ascii=False, default=str))
        if problems:
            parts.append("YOUR LAST PLAN WAS REFUSED: " + ' '.join(problems))
        parts.append("QUESTION: " + question)
        return "\n".join(parts)

    def _names(self, logins=False):
        """The names of the person's companies and of their employees, each as its folded words.
        With `logins`, sign-in names as well: for cleaning what is SENT only, because a sign-in
        name can be an ordinary word ("payroll", "admin") that a written sentence may well use.

        Read with full rights on purpose: a name the person may not see is still a name that
        must not leave. Nothing from the list is returned or shown."""
        companies = self.env.user.company_ids
        names = set(companies.sudo().mapped('name'))
        self.env.cr.execute("SELECT DISTINCT name FROM hr_employee WHERE company_id = ANY(%s)", (companies.ids,))
        names.update(row[0] for row in self.env.cr.fetchall())
        if logins:
            # whole and before the "@": "Advance - knguyen" is a person
            self.env.cr.execute(
                "SELECT DISTINCT u.login FROM res_users u JOIN res_company_users_rel r ON r.user_id = u.id "
                "WHERE r.cid = ANY(%s)", (companies.ids,))
            for (login,) in self.env.cr.fetchall():
                names.update({login or '', (login or '').split('@')[0]})
        out = []
        for name in names:
            parts = [fold(p) for p in re.findall(r'[^\W\d_]+', unicodedata.normalize('NFC', name or ''))]
            # one short word alone ("An", "Mai") is too often an ordinary word
            if parts and not (len(parts) == 1 and len(parts[0]) < 4):
                out.append(parts)
        return out

    def _without_names(self, question, names=None):
        """The question with the names of employees and of the person's companies replaced."""
        # one spelling of each accented letter; then runs of LETTERS only: "Lee_E12345" and
        # "Lee12345" are the word "Lee" and a staff number
        question = unicodedata.normalize('NFC', question)
        words = [(m.start(), m.end(), fold(m.group())) for m in re.finditer(r'[^\W\d_]+', question)]
        if not words:
            return question
        said = {w[2] for w in words}
        spans = []
        for parts in (self._names() if names is None else names):
            if not said.issuperset(parts):
                continue
            for at in range(len(words) - len(parts) + 1):
                if [w[2] for w in words[at:at + len(parts)]] == parts:
                    spans.append((words[at][0], words[at + len(parts) - 1][1]))
        for start, end in sorted(set(spans), reverse=True):
            question = question[:start] + '[name]' + question[end:]
        return re.sub(r'(?:\[name\]\W*)+\[name\]', '[name]', question)

    @api.private
    @api.model
    def plan_for(self, question, catalogue, today, current=None):
        """`(plan, how, messages)` — `how` is 'ai' or 'rules'; plan None when nothing fits.

        The returned plan has passed `validate_plan`. `messages` are plain sentences for the
        person when no plan could be made."""
        question = (question or '').strip()[:MAX_QUESTION * 2]
        fallback = rules_plan(question, catalogue, current)
        provider = self._provider()
        if provider is not None:
            try:
                question = generic_scrub(self._without_names(question))[:MAX_QUESTION]
            except Exception:                               # noqa: BLE001 — cannot clean it: it does not leave
                _logger.warning("PayAI reports: the question could not be cleaned; planned without AI",
                                exc_info=True)
                provider = None
        problems = []
        if provider is not None:
            for _attempt in range(2):
                answer = self._ask(provider, self._plan_prompt(question, catalogue, current, problems), 900)
                raw = extract_json(answer)
                if raw is None:
                    problems = ["Answer with one JSON object only."]
                    continue
                if current and 'filters' in current:
                    # filters come from the screen, never from the model
                    raw['filters'] = current.get('filters') or {}
                else:
                    raw['filters'] = {}
                raw.pop('title_hint', None)
                try:
                    return validate_plan(raw, catalogue, today, self.env._), 'ai', []
                except PlanError as exc:
                    problems = [str(m) for m in exc.messages][:6]
        if fallback is not None:
            try:
                return validate_plan(fallback, catalogue, today, self.env._), 'rules', []
            except PlanError as exc:
                problems = [str(m) for m in exc.messages]
        labels = sorted(spec['label'] for spec in catalogue.values())
        return None, 'none', [
            self.env._("I could not tell what to put in the report."),
            self.env._("I can report on: %(list)s.", list=', '.join(labels)),
            self.env._('Try: "Report on payroll cost by department for the last six months".'),
        ]

    # ---------------------------------------------------------------- words
    def _figures_for_words(self, doc):
        """`{id: 'label = shown value'}` for figures that are not about one named person."""
        from odoo.addons.biz_report_kit.kit.formats import figure_text
        out = {}
        for fid, figure in doc.get('figures', {}).items():
            source = figure.get('source') or {}
            groups = [g for g in (source.get('group_by') or []) if g not in ('month', 'quarter', 'year')]
            if 'employee' in groups:
                continue
            is_pay = (MEASURES.get(source.get('measure')) or {}).get('is_pay', True)
            if is_pay and groups and fid.endswith(('_highest', '_share')):
                # the figure of ONE group (highest, share): a group can be one person
                continue
            label = figure.get('label') or ''
            if not label:
                continue
            out[fid] = '%s = %s' % (label, figure_text(doc, fid))
            if len(out) >= MAX_FIGURES_SENT:
                break
        return out

    def _words_prompt(self, doc, figures, problems):
        lang = (doc.get('meta') or {}).get('lang') or 'en_US'
        language = {'vi': 'Vietnamese', 'id': 'Indonesian'}.get(lang[:2], 'English')
        parts = [
            "You write the short commentary of a business report in %s, in very easy words." % language,
            'Answer with ONE JSON object: {"sentences": ["...", "..."]} — at most %d sentences.' % MAX_SENTENCES,
            "HARD RULES: never type a digit, a number word (not even one, first, second, half, both, "
            "quarter or none), a Roman numeral or the percent sign. Where a number belongs, write its "
            "token exactly as given, like {{fig:f_total}}, with words between any two tokens. Use only "
            "tokens from the list. Name no person, company or software product. Say what stands out "
            "and what to look at next; do not invent causes.",
            "REPORT: " + ((doc.get('meta') or {}).get('title') or ''),
            "FIGURES (token: label = value shown to the reader):",
        ]
        parts += ["{{fig:%s}}: %s" % (fid, text) for fid, text in figures.items()]
        if problems:
            parts.append("YOUR LAST ANSWER WAS REFUSED: " + ' '.join(problems))
        return "\n".join(parts)

    @api.private
    @api.model
    def add_words(self, doc):
        """`(doc, state)` — the document with an AI commentary block, when one passes every check.

        state: 'written' | 'skipped' (no AI connection or nothing to say) | 'refused' (the AI's
        sentences did not pass). The document that comes back has passed the kit's own check."""
        kit = self.env['biz.report.kit']
        provider = self._provider()
        figures = self._figures_for_words(doc) if provider is not None else {}
        if not figures:
            return doc, 'skipped'
        problems, state = [], 'refused'
        for _attempt in range(2):
            raw = extract_json(self._ask(provider, self._words_prompt(doc, figures, problems), 500))
            sentences = (raw or {}).get('sentences')
            if not isinstance(sentences, list):
                problems = ["Answer with the JSON object only."]
                continue
            clean = [s.strip() for s in sentences[:MAX_SENTENCES] if sentence_is_clean(s, figures)]
            if not clean or len(clean) < len(sentences[:MAX_SENTENCES]):
                problems = ["A sentence had a typed number, a number word, a percent sign or an unknown token."]
                if not clean:
                    continue
            blocks = list(doc['blocks'])
            # after the title and the KPI row, before the first chart
            at = next((n for n, b in enumerate(blocks) if b.get('type') in ('chart', 'table', 'pivot')),
                      len(blocks))
            blocks.insert(at, {'type': 'text', 'role': 'commentary', 'text': ' '.join(clean)})
            candidate = dict(doc, blocks=blocks)
            try:
                return kit.validate(candidate), 'written'
            except Exception:                               # noqa: BLE001 — the kit said no: keep the plain report
                _logger.info("PayAI reports: AI wording refused by the report check")
                problems = ["The report check refused the wording."]
        return doc, state

    # ------------------------------------------------------------- insights
    def _chart_words(self):
        """`(known, words)` for `strict_cleaner`: the folded names of things that are not people
        (departments, jobs, leave types…), whole and as single words. A name or a word that is
        also part of an employee's name or of a sign-in name is left out: it goes under a stand-in.

        Read with full rights on purpose, like `_names`; nothing from it is returned or shown."""
        companies = self.env.user.company_ids
        names = set()
        for model in ('hr.department', 'hr.job', 'hr.work.location', 'hr.contract.type', 'hr.leave.type',
                      'hr.salary.rule.category', 'hr.payroll.structure', 'res.country'):
            if model not in self.env:
                continue
            Model = self.env[model].sudo()
            domain = [('company_id', 'in', companies.ids + [False])] if 'company_id' in Model._fields else []
            try:
                names.update(n for n in Model.search(domain, limit=3000).mapped('name') if isinstance(n, str))
            except Exception:                               # noqa: BLE001 — a list less is a label more under a stand-in
                _logger.warning("PayAI reports: could not read the names of %s", model, exc_info=True)
        people = set()          # words of employees' names; a company's whole name is hidden by the sheet itself
        self.env.cr.execute("SELECT DISTINCT name FROM hr_employee WHERE company_id = ANY(%s)", (companies.ids,))
        for (name,) in self.env.cr.fetchall():               # short names too: "Mai" is a person here
            people.update(fold(p) for p in re.findall(r'[^\W\d_]+', unicodedata.normalize('NFC', name or '')))
        # sign-in names whole, however short or oddly spelt ("t42", "js7")
        self.env.cr.execute(
            "SELECT DISTINCT u.login FROM res_users u JOIN res_company_users_rel r ON r.user_id = u.id "
            "WHERE r.cid = ANY(%s)", (companies.ids,))
        # — but not a sign-in that is an ordinary chart word ("pay", "staff", "sales" from
        # pay@…, staff@…): as a word in a title it names nobody, and hiding it would hide half
        # of every title
        for (login,) in self.env.cr.fetchall():
            people.update(c for c in (fold(c) for c in re.findall(
                r'[^\W_]+', unicodedata.normalize('NFC', (login or '').split('@')[0])))
                if c not in CHART_WORDS_OK and c not in TIME_WORDS)
        known, words = set(), set()
        for name in names:
            parts = [fold(p) for p in re.findall(r'[^\W\d_]+', unicodedata.normalize('NFC', name))]
            if parts and not people.intersection(parts):
                known.add(fold(name))
                words.update(parts)
        return known, words, people

    def _insights_on(self, company):
        """Has this company switched "explain reports" on? Its own connections decide, also one
        that is not in use right now; a company with none follows the connection it borrows."""
        own = self.env['payroll.ai.config'].sudo().search(
            [('company_id', '=', company.id), ('purpose', '=', 'insights')])
        if own:
            return all(own.mapped('report_insights'))
        config = self.with_company(company)._config()
        return bool(config is not None and config.report_insights)

    @api.private
    @api.model
    def explain(self, doc, question='', companies=(), chart=False):
        """`(items, state)` — what the report means, as `{'kind', 'text'}` entries for the person
        who asked. The rules of what leaves and what comes back are in `reports/insights.py`.

        state: 'written' | 'off' (the company has not switched this on) | 'no_ai' (no AI
        connection) | 'empty' (nothing in the report to explain) | 'refused' (the AI failed, or
        none of its sentences passed the check). `doc` must already be one the person may see:
        the caller checks that. `companies` are the ids of the companies whose figures are in the
        document: EVERY one of them must have switched this on, not only the one the person is
        working in. `chart=True` is for the table built from a chat chart by `chart_document`:
        it is not a stored report, so the report kit cannot validate it, and nobody vouches for
        its labels, so they pass the closed-by-default `strict_cleaner`. Real names are put back here, after the answer has been checked,
        and are never part of anything sent."""
        config = self._config()
        if config is None:
            return [], 'no_ai'
        for company in self.env.company | self.env['res.company'].browse(list(companies)):
            if not self._insights_on(company):
                return [], 'off'
        provider = self._provider()
        try:
            # the factory also hands back a connection it has just found unusable: nothing goes to it
            if provider is None or not provider.is_available():
                return [], 'no_ai'
        except Exception:                                   # noqa: BLE001
            return [], 'no_ai'
        from odoo.addons.biz_report_kit.kit.formats import figure_text, format_value
        try:
            names, sent_names = self._names(), self._names(logins=True)

            def clean(text):
                # names, sign-in names, email addresses, phone numbers, amounts
                text = generic_scrub(self._without_names(text, sent_names))
                # a long number, also one written in groups ("1234 5678 9012"): an account, a staff number
                return re.sub(r'\d(?:[ .\-]?\d){4,}', '[number]', text)

            typed = clean                                    # the person's own words: cleaned as for a report
            if chart:
                clean = strict_cleaner(clean, *self._chart_words())
            else:
                doc = self.env['biz.report.kit'].validate(doc)   # a damaged row is not sent in any part
            lang = (doc.get('meta') or {}).get('lang') or 'en_US'
            sheet = fact_sheet(doc, lambda value, spec: format_value(value, spec, lang), figure_text,
                               hide=self.env.user.company_ids.sudo().mapped('name'),
                               # a chart's "Other" is a label like any other: nobody vouches for it
                               plain=() if chart else (self.env._('Other'), self.env._('Total'), 'Other', 'Total'),
                               clean=clean)
            language = {'vi': 'Vietnamese', 'id': 'Indonesian'}.get(str(lang)[:2], 'English')
        except Exception:                                   # noqa: BLE001 — a damaged row: nothing leaves
            _logger.warning("PayAI reports: the report could not be read for insights", exc_info=True)
            return [], 'empty'
        if not sheet.facts:
            return [], 'empty'
        try:
            # a staff number or a phone number typed into the question stays here as well
            question = unicodedata.normalize('NFC', (question or '').strip()[:MAX_QUESTION * 2])
            if sheet._hide:
                question = sheet._hide.sub('[company]', question)
            question = re.sub(r'\d{3,}', ' ', typed(question) if question else '')[:MAX_QUESTION]
        except Exception:                                   # noqa: BLE001 — cannot clean it: it does not leave
            _logger.warning("PayAI reports: the question could not be cleaned; explained without it", exc_info=True)
            question = ''

        def typed_name(text):
            return self._without_names(text, names) != text

        problems = []
        for _attempt in range(2):
            raw = extract_json(self._ask(provider, insights_prompt(sheet, language, question, problems), 1600))
            items, refused = check_items(raw, sheet.facts, sheet.row_names, typed_name)
            if items:
                return [{'kind': item['kind'], 'text': fill(item['text'], sheet.facts)} for item in items], 'written'
            problems = (["Every entry broke a hard rule: a typed digit, a number word, the word percent, a typed "
                         "name instead of its token, a stated cause, a value without its own row token just "
                         "before it, or an unknown token. Write them again, following every rule."]
                        if refused else ["Answer with the JSON object only."])
        return [], 'refused'
