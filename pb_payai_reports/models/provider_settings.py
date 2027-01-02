from odoo import api, models
from odoo.exceptions import UserError


class PayrollAiConfig(models.Model):
    _inherit = 'payroll.ai.config'

    @api.model
    def settings_provider_panel(self, purpose):
        panel = super().settings_provider_panel(purpose)
        if purpose == 'insights' and self.env.user.has_group('pb_payroll_ai_insights.group_payai_admin'):
            # The parent includes Desk settings only on editable connections in the current company.
            editable = {row['id']: row for row in panel['rows'] if 'desk' in row}
            for connection in self.browse(list(editable)):
                editable[connection.id]['report_insights'] = connection.report_insights
            panel['report_insights_field'] = self.fields_get(
                ['report_insights'], ['string', 'help'])['report_insights']
        return panel

    @api.model
    def _desk_values(self, desk):
        values = super()._desk_values(desk)
        if 'report_insights' in desk:
            if type(desk['report_insights']) is not bool:
                raise UserError(self.env._("Choose whether PayAI can explain reports."))
            values['report_insights'] = desk['report_insights']
        return values

    @api.model
    def _share_desk_values(self, providers, vals):
        super()._share_desk_values(providers, vals)
        if 'report_insights' in vals:
            own = providers.filtered(lambda row: row.company_id == self.env.company)
            self._share_report_insights(own, vals['report_insights'])

    def _share_report_insights(self, providers, enabled):
        changed = providers.filtered(lambda row: row.report_insights != enabled)
        if changed:
            # Apply the normal write permissions without starting another round of sharing.
            super(PayrollAiConfig, self.browse(changed.ids)).write({'report_insights': enabled})

    def write(self, vals):
        result = super().write(vals)
        if 'report_insights' in vals:
            # The standard connection form saves directly on the record.
            companies = self.filtered(lambda row: row.purpose == 'insights').company_id
            for company in companies:
                peers = self.search([('company_id', '=', company.id), ('purpose', '=', 'insights')])
                self._share_report_insights(peers, bool(vals['report_insights']))
        return result

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        for row, vals in zip(rows, vals_list):
            if row.purpose != 'insights':
                continue
            peers = self.search([('company_id', '=', row.company_id.id), ('purpose', '=', 'insights')], order='id')
            if 'report_insights' in vals:
                self._share_report_insights(peers, bool(vals['report_insights']))
            elif peers:
                self._share_report_insights(row, peers[0].report_insights)
        return rows
