import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { ChatChart } from "@pb_payroll_ai_insights/components/chart_renderer/chart_renderer";
import { trackChatAnswer } from "@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat";
import { groupInsights } from "./report_page";

function chartExplainFailure(messages) {
    return messages?.join("\n") || _t("I could not explain this chart this time. Please try again.");
}

export function requestChartExplanation(env, message, question, context) {
    const previous = message.explaining;
    const args = question === undefined ? [message.id] : [message.id, question];
    const request = trackChatAnswer(message.chatSessionId, async () => {
        // If a button request is already running, keep waiting and then ask
        // the typed question with its own wording.
        if (previous) {
            await previous;
        }
        message.explainNote = "";
        try {
            // This updates a chat message that can outlive its component.
            // A component-bound service would discard a reply after closing.
            const result = await env.services.orm.silent.call("pb.payai.report", "rpc_explain_chart", args, context);
            if (result.ok) {
                message.explained = result.insights;
            } else {
                message.explainNote = chartExplainFailure(result.messages);
            }
        } catch {
            message.explainNote = chartExplainFailure();
        }
        return message.explainNote;
    }).finally(() => {
        if (message.explaining === request) {
            message.explaining = false;
        }
    });
    message.explaining = request;
    return request;
}

patch(ChatChart.prototype, {
    setup() {
        super.setup(...arguments);
        this.chartExplanationLabels = {
            explain: _t("Explain this chart"),
            explaining: _t("Explaining…"),
            again: _t("Explain again"),
            title: _t("What this chart shows"),
            ai: _t("AI"),
            source: _t("Written by AI from the figures in this chart. Every number comes from the chart itself."),
        };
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
        if (this.props.message.explaining) {
            return labels.explaining;
        }
        return this.chartInsightGroups.length ? labels.again : labels.explain;
    },

    explainChatChart(ev) {
        if (this.canExplainChart && !this.props.message.explaining) {
            const holder = ev?.currentTarget?.closest?.(".par-chart-explanation");
            // bring the new panel into view once it is drawn; it often opens below the fold
            return requestChartExplanation(this.env, this.props.message).then((note) => {
                if (holder?.isConnected) {
                    setTimeout(() => holder.isConnected
                        && holder.scrollIntoView({ block: "nearest", behavior: "smooth" }), 60);
                }
                return note;
            });
        }
    },
});
