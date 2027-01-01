import { onWillUnmount, onWillUpdateProps, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { ChatChart } from "@pb_payroll_ai_insights/components/chart_renderer/chart_renderer";
import { groupInsights } from "./report_page";

export function chartExplainFailure(messages) {
    return messages?.join("\n") || _t("I could not explain this chart this time. Please try again.");
}

patch(ChatChart.prototype, {
    setup() {
        super.setup(...arguments);
        this.chartExplainOrm = useService("orm").silent;
        this.chartExplanation = useState({ busy: false, error: "" });
        this.chartExplanationLabels = {
            explain: _t("Explain this chart"),
            explaining: _t("Explaining…"),
            again: _t("Explain again"),
            title: _t("What this chart shows"),
            ai: _t("AI"),
            source: _t("Written by AI from the figures in this chart. Every number comes from the chart itself."),
        };
        onWillUpdateProps((next) => {
            if (next.message.id !== this.props.message.id) {
                this.chartExplainRequest = null;
                Object.assign(this.chartExplanation, { busy: false, error: "" });
            }
        });
        onWillUnmount(() => {
            this.chartExplainRequest = null;
        });
    },

    get canExplainChart() {
        // Saved rows have numeric ids. The helper assigns local string ids.
        return Number.isInteger(this.props.message.id) && this.props.message.id > 0;
    },

    get chartInsightGroups() {
        return groupInsights(this.props.message.explained || []);
    },

    get chartExplainLabel() {
        const labels = this.chartExplanationLabels;
        if (this.chartExplanation.busy) {
            return labels.explaining;
        }
        return this.chartInsightGroups.length ? labels.again : labels.explain;
    },

    async explainChatChart() {
        if (!this.canExplainChart || this.chartExplanation.busy) {
            return;
        }
        const message = this.props.message;
        const request = {};
        this.chartExplainRequest = request;
        Object.assign(this.chartExplanation, { busy: true, error: "" });
        try {
            const result = await this.chartExplainOrm.call("pb.payai.report", "rpc_explain_chart", [message.id]);
            if (this.chartExplainRequest !== request) {
                return;
            }
            if (result.ok) {
                message.explained = result.insights;
            } else {
                this.chartExplanation.error = chartExplainFailure(result.messages);
            }
        } catch {
            if (this.chartExplainRequest === request) {
                this.chartExplanation.error = chartExplainFailure();
            }
        } finally {
            if (this.chartExplainRequest === request) {
                this.chartExplanation.busy = false;
                this.chartExplainRequest = null;
            }
        }
    },
});
