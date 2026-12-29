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

WHAT IS NEVER SENT: rows about one named person (any figure or table grouped by employee), ids,
logins, the company's settings. Department, job, country and scheme names ARE sent as labels of
the totals — the same as PayAI's chat does today.

No AI connection, or the AI fails: `rules_plan` makes the plan and the wording step is skipped.
The report is complete either way.
"""
import json
import logging

from odoo import api, models
from odoo.addons.pb_payroll_ai_insights.models.ai_redaction import generic_scrub

from ..reports.plan import PlanError, validate_plan
from ..reports.rules_planner import rules_plan
from ..reports.wording import (
    MAX_FIGURES_SENT, MAX_QUESTION, MAX_SENTENCES, extract_json, sentence_is_clean)

_logger = logging.getLogger(__name__)


class PayaiReportPlanner(models.AbstractModel):
    _name = 'pb.payai.report.planner'
    _description = 'PayAI reports: plan and wording'

    # ------------------------------------------------------------- provider
    @api.private
    @api.model
    def _provider(self):
        """The company's AI connection, or None. Never raises."""
        try:
            config = self.env['payroll.ai.config'].get_active_config()
            if not config or (config.company_id and config.company_id != self.env.company):
                # another company's connection never answers for this one
                return None
            return config.get_provider()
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
            parts.append("PLAN ON SCREEN (change only what the person asks): "
                         + json.dumps({k: current[k] for k in ('kind', 'period', 'filters', 'items')
                                       if k in current}, ensure_ascii=False, default=str))
        if problems:
            parts.append("YOUR LAST PLAN WAS REFUSED: " + ' '.join(problems))
        parts.append("QUESTION: " + question)
        return "\n".join(parts)

    @api.private
    @api.model
    def plan_for(self, question, catalogue, today, current=None):
        """`(plan, how, messages)` — `how` is 'ai' or 'rules'; plan None when nothing fits.

        The returned plan has passed `validate_plan`. `messages` are plain sentences for the
        person when no plan could be made."""
        question = generic_scrub((question or '').strip())[:MAX_QUESTION]
        fallback = rules_plan(question, catalogue, current)
        provider = self._provider()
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
            if 'employee' in (source.get('group_by') or []):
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
            "HARD RULES: never type a digit or a number word. Where a number belongs, write its token "
            "exactly as given, like {{fig:f_total}}. Use only tokens from the list. Do not use the "
            "percent sign. Say what stands out and what to look at next; do not invent causes.",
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
