import { patch } from "@web/core/utils/patch";
import { ProviderConnections } from "@pb_payroll_ai_insights/components/provider_settings/provider_settings";

patch(ProviderConnections.prototype, {
    edit(row) {
        super.edit(...arguments);
        this.state.reportInsights = Boolean(row?.report_insights);
    },

    add(provider) {
        super.add(provider);
        const saved = this.state.rows.find((row) => row.desk);
        this.state.reportInsights = Boolean(saved?.report_insights);
    },

    extraDeskSettings() {
        const extras = super.extraDeskSettings?.();
        if (this.state.report_insights_field) {
            return { ...extras, report_insights: this.state.reportInsights };
        }
        return extras;
    },
});
