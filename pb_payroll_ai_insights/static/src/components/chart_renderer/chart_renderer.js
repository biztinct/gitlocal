/** @odoo-module **/

import { Component, reactive, useRef, useState, onMounted, onWillUnmount, onPatched } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";

// CHARTFIX (owner, 28 Dec 2026): one colour per bar. The same list, in the
// same order, as PAYAI_COLORS in models/payroll_chart_schema.py.
export const PAYAI_COLORS = [
    "#6366f1", "#22c55e", "#f59e0b", "#ef4444", "#06b6d4", "#8b5cf6",
    "#ec4899", "#f97316", "#14b8a6", "#64748b", "#a78bfa", "#4ade80",
];
const PER_LABEL_TYPES = ["bar", "pie", "doughnut", "polarArea"];

/** A chart with ONE set of figures gets a colour per label on the types that
 *  draw a shape per label (bar, pie, ring, polar) and one colour on the rest
 *  (line, radar) — also after the type is switched, where a bar chart's single
 *  colour used to make a one-colour pie. Charts comparing several sets keep
 *  a colour per set. Changes `config` in place. */
export function colourByLabel(config) {
    const sets = config?.data?.datasets;
    if (!Array.isArray(sets) || sets.length !== 1 || !sets[0] || typeof sets[0] !== "object") {
        return config;
    }
    const set = sets[0];
    // A set drawn as its own type (a line over a bar config) keeps its look.
    if (set.type && set.type !== config.type) return config;
    const count = (config.data.labels || []).length || (set.data || []).length;
    if (PER_LABEL_TYPES.includes(config.type)) {
        if (!count) return config;
        // Colours chosen bar by bar (red for a negative figure) are kept.
        const own = set.backgroundColor;
        if (Array.isArray(own) && own.length >= count && new Set(own).size > 1) {
            return config;
        }
        set.backgroundColor = Array.from({ length: count },
            (_, i) => PAYAI_COLORS[i % PAYAI_COLORS.length]);
        delete set.borderColor;
        if (config.type === "bar") {
            // The legend's one swatch would name a single colour for all bars.
            config.options = config.options || {};
            config.options.plugins = config.options.plugins || {};
            config.options.plugins.legend = { ...(config.options.plugins.legend || {}), display: false };
        }
    } else if (Array.isArray(set.backgroundColor) || Array.isArray(set.borderColor)) {
        set.borderColor = PAYAI_COLORS[0];
        set.backgroundColor = PAYAI_COLORS[0] + "33";
    }
    return config;
}

/**
 * ChartRenderer — Reusable OWL component that renders a Chart.js chart
 * from a JSON configuration object.
 *
 * Features:
 *   - Chart type switcher toolbar (bar, line, pie, doughnut, radar, polarArea)
 *   - Drill-down: click a chart element → open Odoo pivot view
 */
export class ChartRenderer extends Component {
    static template = "pb_payroll_ai_insights.ChartRenderer";
    static props = {
        chartConfig: { type: Object, optional: true },
        height: { type: String, optional: true },
        chartId: { type: String, optional: true },
        showToolbar: { type: Boolean, optional: true },
        drillDownModel: { type: String, optional: true },
        onTypeChange: { type: Function, optional: true },
    };

    setup() {
        this.canvasRef = useRef("chartCanvas");
        this.chartInstance = null;

        // Action service — always available in Odoo OWL components
        this.actionService = useService("action");

        this.state = useState({
            currentType: this.props.chartConfig?.type || "bar",
        });

        this.chartTypes = [
            { type: "bar", label: _t("Bar"), icon: "fa fa-bar-chart" },
            { type: "line", label: _t("Line"), icon: "fa fa-line-chart" },
            { type: "pie", label: _t("Pie"), icon: "fa fa-pie-chart" },
            { type: "doughnut", label: _t("Doughnut"), icon: "fa fa-circle-o-notch" },
            { type: "radar", label: _t("Radar"), icon: "fa fa-bullseye" },
            { type: "polarArea", label: _t("Polar"), icon: "fa fa-compass" },
        ];
        this._resizeObserver = null;

        onMounted(() => {
            this.renderChart();
            // Watch for container resize (e.g., from Gridstack drag/resize)
            this._setupResizeObserver();
        });

        onPatched(() => {
            this.renderChart();
        });

        onWillUnmount(() => {
            this.destroyChart();
            if (this._resizeObserver) {
                this._resizeObserver.disconnect();
                this._resizeObserver = null;
            }
        });
    }

    get canvasHeight() {
        return this.props.height || "280px";
    }

    get showToolbar() {
        return this.props.showToolbar || false;
    }

    get drillDownModel() {
        const model = this.props.drillDownModel;
        return model && model.length > 0 ? model : "";
    }

    _setupResizeObserver() {
        if (!this.canvasRef.el) return;
        const wrapper = this.canvasRef.el.parentElement;
        if (!wrapper) return;

        let resizeTimeout = null;
        this._resizeObserver = new ResizeObserver(() => {
            // Debounce resize events (Gridstack fires many during drag)
            if (resizeTimeout) clearTimeout(resizeTimeout);
            resizeTimeout = setTimeout(() => {
                if (this.chartInstance) {
                    this.chartInstance.resize();
                }
            }, 100);
        });
        this._resizeObserver.observe(wrapper);
    }

    switchChartType(newType) {
        this.state.currentType = newType;
        this.props.onTypeChange?.(newType);
        this.renderChart();
    }

    renderChart() {
        if (!this.props.chartConfig || !this.canvasRef.el) {
            return;
        }

        // Destroy previous instance
        this.destroyChart();

        try {
            const ctx = this.canvasRef.el.getContext("2d");
            const config = JSON.parse(JSON.stringify(this.props.chartConfig));

            // Apply selected chart type if toolbar is showing
            if (this.showToolbar && this.state.currentType) {
                config.type = this.state.currentType;
            }

            colourByLabel(config);

            // Ensure responsive options
            if (!config.options) config.options = {};
            config.options.responsive = true;
            config.options.maintainAspectRatio = false;

            // Add drill-down click handler
            const drillModel = this.drillDownModel;
            if (drillModel) {
                config.options.onClick = (event, elements) => {
                    this._handleChartClick(event, elements, config, drillModel);
                };
                config.options.onHover = (event, elements) => {
                    if (event.native && event.native.target) {
                        event.native.target.style.cursor = elements.length ? "pointer" : "default";
                    }
                };
            }

            // Create new Chart instance
            this.chartInstance = new Chart(ctx, config);
        } catch (error) {
            console.error("ChartRenderer: Failed to render chart:", error);
        }
    }

    _handleChartClick(event, elements, config, model) {
        if (!elements || !elements.length) return;

        const element = elements[0];
        const label = config.data.labels?.[element.index];
        if (!label) return;

        // Build domain + group_by context per model
        const drillConfig = {
            "hr.employee":           { domain: [["department_id.name", "=", label]],                     groupBy: "department_id" },
            "hr.contract":           { domain: [["department_id.name", "=", label]],                     groupBy: "department_id" },
            "hr.payslip":            { domain: [],                                                       groupBy: "date_from:month" },
            "hr.payslip.line":       { domain: [["slip_id.employee_id.department_id.name", "=", label]], groupBy: "salary_rule_id" },
            "hr.attendance":         { domain: [["employee_id.department_id.name", "=", label]],          groupBy: "employee_id" },
            "hr.leave":              { domain: [["holiday_status_id.name", "=", label]],                  groupBy: "holiday_status_id" },
            "hr.applicant":          { domain: [["stage_id.name", "=", label]],                           groupBy: "stage_id" },
            "account.analytic.line": { domain: [["project_id.name", "=", label]],                        groupBy: "project_id" },
        };

        const cfg = drillConfig[model] || { domain: [], groupBy: false };

        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: `${label} — Detail`,
            res_model: model,
            view_mode: "pivot,list,form",
            views: [[false, "pivot"], [false, "list"], [false, "form"]],
            domain: cfg.domain,
            context: cfg.groupBy ? { group_by: [cfg.groupBy] } : {},
            target: "current",
        });
    }

    destroyChart() {
        if (this.chartInstance) {
            this.chartInstance.destroy();
            this.chartInstance = null;
        }
    }
}


class ChartDetail extends Component {
    static template = "pb_payroll_ai_insights.ChartDetail";
    static components = { Dialog, ChartRenderer };
    static props = { message: Object, analysis: Array, view: Object, close: Function };

    setup() {
        this.view = useState(this.props.view);
    }

    get title() {
        const text = this.props.message.chart.options?.plugins?.title?.text;
        return (Array.isArray(text) ? text.join(" ") : text) || _t("Chart details");
    }

    get config() {
        return { ...this.props.message.chart, type: this.view.type };
    }

    get detailConfig() {
        const chart = this.config;
        const options = chart.options || {};
        const plugins = options.plugins || {};
        return { ...chart, options: { ...options, plugins: { ...plugins,
            title: { ...plugins.title, display: false } } } };
    }

    get plotWidth() {
        const chart = this.config;
        const labels = chart.data?.labels || [];
        // Let dense category charts scroll within the plot, keeping navigation
        // and the analysis within the viewport even on a phone.
        if (chart.options?.indexAxis !== "y" && ["bar", "line"].includes(chart.type)) {
            return Math.min(labels.length * 54, 12000);
        }
        return 0;
    }

    changeType(type) {
        this.view.type = type;
    }

    async pin() {
        if (this.view.pinning || this.view.pinned) return;
        this.view.pinning = true;
        this.view.error = "";
        try {
            await rpc("/web/dataset/call_kw", { model: "payroll.ai.dashboard",
                method: "rpc_add_widget", args: [this.config, this.title], kwargs: {} }, { silent: true });
            this.view.pinned = true;
            this.env.bus.trigger("payai:chart-pinned");
        } catch {
            this.view.error = _t("Could not pin this chart. Try again.");
        } finally {
            this.view.pinning = false;
        }
    }
}

export class ChatChart extends Component {
    static template = "pb_payroll_ai_insights.ChatChart";
    static components = { ChartRenderer };
    static props = { message: Object, analysis: Array };

    setup() {
        this.dialog = useService("dialog");
        this.expandRef = useRef("expand");
        this.view = reactive({ type: this.props.message.chart.type || "bar",
            pinned: false, pinning: false, error: "" });
    }

    expand() {
        this.dialog.add(ChartDetail, { message: this.props.message, analysis: this.props.analysis,
            view: this.view }, { onClose: () => this.expandRef.el?.focus({ preventScroll: true }) });
    }
}
