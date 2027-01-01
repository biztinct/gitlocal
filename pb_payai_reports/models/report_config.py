# -*- coding: utf-8 -*-
"""The company's switch for "Explain this report".  Written by the orchestrator.

Off: the outside AI sees totals only (the short commentary). On: it is shown the tables of the
report the person is looking at, with employees and companies under stand-in names; see
`reports/insights.py`. The switch sits on the AI connection because that is the record an
administrator already opens to decide what the AI may be used for.
"""
from odoo import fields, models


class PayrollAiConfigReports(models.Model):
    _inherit = 'payroll.ai.config'

    report_insights = fields.Boolean(
        string='Explain reports with AI', default=False,
        help='When this is on, PayAI can explain a report: what stands out, what is unusual and what to '
             'check. The figures of the report are sent to the AI service. Names of employees and of your '
             'companies are replaced by made-up names before they are sent, and put back on your screen. '
             'Record numbers, email addresses and bank accounts are never sent.')
