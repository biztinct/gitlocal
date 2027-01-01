# -*- coding: utf-8 -*-
"""The company's switch for "Explain this report".  Written by the orchestrator.

Off: the outside AI sees totals only (the short commentary). On: it is shown the tables of the
report the person is looking at, with employees and companies under stand-in names; see
`reports/insights.py`. The switch sits on the AI connection because that is the record an
administrator already opens to decide what the AI may be used for.
"""
from odoo import api, fields, models


class PayrollAiConfigReports(models.Model):
    _inherit = 'payroll.ai.config'

    report_insights = fields.Boolean(
        string='Explain reports with AI', default=False,
        help='When this is on, PayAI can explain a report: what stands out, what is unusual and what to '
             'check. The figures of the report are sent to the AI service. Names of employees and of your '
             'companies are replaced by made-up names before they are sent, and put back on your screen. '
             'Record numbers, email addresses and bank accounts are never sent.')


class PayrollAiMessageExplained(models.Model):
    _inherit = 'payroll.ai.message'

    explained_json = fields.Text(help='What the chart of this answer means, as last explained to the '
                                      'owner of the chat: a list of {kind, text}.')

    chart_companies_json = fields.Text(help='The companies the person was working in when the chart of '
                                            'this answer was made: a list of ids.')

    @api.model_create_multi
    def create(self, vals_list):
        import json
        for vals in vals_list:
            if vals.get('chart_config'):
                vals['chart_companies_json'] = json.dumps(self.env.companies.ids)
        return super().create(vals_list)

    def _history_extras(self):
        import json
        extras = super()._history_extras()
        try:
            items = json.loads(self.explained_json) if self.explained_json else []
        except (TypeError, ValueError):
            items = []
        extras['explained'] = [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []
        return extras
