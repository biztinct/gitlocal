/** @odoo-module **/

import { Component, useRef, useState, onMounted, onWillUnmount, onPatched, onWillUpdateProps } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { rpc } from "@web/core/network/rpc";
import { _t } from "@web/core/l10n/translation";
import { barFacts, compactConfig, shortLabel } from "./chart_facts";

// CHARTFIX (owner, 28 Dec 2026): one colour per bar. The same list, in the
// same order, as PAYAI_COLORS in models/payroll_chart_schema.py.
export const PAYAI_COLORS = [
    "#6366f1", "#22c55e", "#f59e0b", "#ef4444", "#06b6d4", "#8b5cf6",
    "#ec4899", "#f97316", "#14b8a6", "#64748b", "#a78bfa", "#4ade80",
];
const PER_LABEL_TYPES = ["bar", "pie", "doughnut", "polarArea"];

function chartTitle(chart) {
    const text = chart?.options?.plugins?.title?.text;
    return String(Array.isArray(text) ? text.join(" ") : text || "").replace(/\bodoo\b/gi, "Payobook");
}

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
        facts: { type: Boolean, optional: true },
        compact: { type: Boolean, optional: true },
        large: { type: Boolean, optional: true },
        drillKind: { type: String, optional: true },
        drillKeys: { type: Object, optional: true },
        beforeNavigate: { type: Function, optional: true },
    };

    setup() {
        this.canvasRef = useRef("chartCanvas");
        this.plotRef = useRef("plot");
        this.chartInstance = null;

        // Action service — always available in Odoo OWL components
        this.actionService = useService("action");

        this.state = useState({
            currentType: this.props.chartConfig?.type || "bar",
            selection: null,
            people: null,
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
            if (!this.props.facts) this._setupResizeObserver();
        });

        onPatched(() => {
            if (!this.props.facts || this.renderedConfig !== this.props.chartConfig ||
                    this.renderedSize !== this.props.large || this.renderedType !== this.state.currentType) {
                this.renderChart();
            }
        });

        onWillUpdateProps((next) => {
            if (this.props.facts && (next.chartConfig?.data !== this.props.chartConfig?.data ||
                next.chartConfig?.type !== this.props.chartConfig?.type ||
                next.drillKind !== this.props.drillKind || next.drillKeys !== this.props.drillKeys)) {
                this.clearSelection(false);
                this.state.currentType = next.chartConfig?.type || "bar";
            } else if (next.large !== this.props.large) {
                this.clearSelection(false);
            }
        });

        onWillUnmount(() => {
            this.peopleRequest = null;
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

    get title() {
        return chartTitle(this.props.chartConfig) || _t("Chart details");
    }

    get showTitle() {
        const title = this.props.chartConfig?.options?.plugins?.title;
        return Boolean(title?.text && title.display !== false);
    }

    get caption() {
        if (!this.props.compact) return "";
        const { shown, total } = compactConfig({ ...this.props.chartConfig, type: this.state.currentType });
        return shown < total
            ? _t("Top %(shown)s of %(total)s. Open the full chart to see all.", { shown, total })
            : "";
    }

    get factsHint() {
        const type = this.state.currentType;
        if (type === "bar") return _t("Click a bar to see more");
        if (type === "pie" || type === "doughnut") return _t("Click a slice to see more");
        return "";
    }

    get factsLine() {
        const info = this.state.selection?.info;
        if (!info || info.rank === null) return "";
        const percent = (info.share * 100).toLocaleString(undefined, { maximumFractionDigits: 1 });
        return [
            _t("%s% of the total", percent),
            _t("Number %(rank)s of %(of)s", { rank: info.rank, of: info.of }),
        ].join(" · ");
    }

    get peopleLabel() {
        return _t("See the people (%s)", this.state.people.count);
    }

    get closeLabel() {
        return _t("Close");
    }

    get plotStyle() {
        const chart = { ...this.props.chartConfig, type: this.state.currentType };
        const compacted = this.props.compact ? compactConfig(chart) : null;
        const plot = compacted?.config || chart;
        const styles = [];
        if (plot?.type === "bar" && plot.options?.indexAxis === "y") {
            const labels = Array.isArray(plot.data?.labels) ? plot.data.labels.length : 0;
            styles.push(`min-height: ${(compacted?.shown ?? labels) * 24 + 56}px`);
        }
        if (this.plotWidth) styles.push(`min-width: ${this.plotWidth}px`);
        return styles.join("; ");
    }

    get plotWidth() {
        const chart = this.props.chartConfig;
        if (this.props.large && chart?.options?.indexAxis !== "y" && ["bar", "line"].includes(this.state.currentType)) {
            return Math.min((chart?.data?.labels?.length || 0) * 54, 12000);
        }
        return 0;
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
        if (this.props.facts && newType !== this.state.currentType) this.clearSelection(false);
        this.state.currentType = newType;
        this.props.onTypeChange?.(newType);
        if (!this.props.facts) this.renderChart();
    }

    renderChart() {
        if (!this.props.chartConfig || !this.canvasRef.el) {
            return;
        }

        // Destroy previous instance
        this.destroyChart();

        try {
            const ctx = this.canvasRef.el.getContext("2d");
            let config = JSON.parse(JSON.stringify(this.props.chartConfig));

            if (this.props.facts && (!Array.isArray(config.data?.datasets) ||
                config.data.datasets.some((dataset) => !Array.isArray(dataset?.data)))) {
                return;
            }

            // Apply selected chart type if toolbar is showing
            if ((this.showToolbar || this.props.facts) && this.state.currentType) {
                config.type = this.state.currentType;
            }

            if (["pie", "doughnut", "polarArea", "radar"].includes(config.type)) {
                // A set's own "bar" or "line" does not fit a round chart.
                for (const set of config.data?.datasets || []) delete set.type;
                // Nor do x/y axes; only a spoke chart has a scale of its own.
                const radial = config.options?.scales?.r;
                if (config.options) delete config.options.scales;
                if (radial && ["polarArea", "radar"].includes(config.type)) config.options.scales = { r: radial };
            }
            colourByLabel(config);

            // Ensure responsive options
            if (!config.options) config.options = {};
            config.options.responsive = true;
            config.options.maintainAspectRatio = false;

            // Add drill-down click handler
            const drillModel = this.drillDownModel;
            if (this.props.facts) {
                config = this._configureFacts(config);
            } else if (drillModel) {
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
            this.renderedConfig = this.props.chartConfig;
            this.renderedSize = this.props.large;
            this.renderedType = this.state.currentType;
        } catch (error) {
            console.error("ChartRenderer: Failed to render chart:", error);
        }
    }

    _configureFacts(source) {
        const { config, shown, total } = this.props.compact
            ? compactConfig(source) : { config: source };
        const options = config.options;
        if (this.props.large !== undefined) options.animation = false;
        if (options.plugins?.title) {
            options.plugins = { ...options.plugins, title: { ...options.plugins.title, display: false } };
        }
        if (["bar", "line"].includes(config.type)) {
            const axis = options.indexAxis === "y" ? "y" : "x";
            const scales = options.scales || {};
            const category = scales[axis] || {};
            options.scales = { ...scales, [axis]: { ...category, ticks: {
                ...category.ticks,
                callback(value) {
                    // Room for the name grows with the chart: about 18 letters in the
                    // narrow drawer, up to 60 in the large chart.
                    return shortLabel(this.getLabelForValue(value),
                        Math.max(18, Math.min(60, Math.floor(this.chart.width / 12))));
                },
            } } };
        }
        config.data.datasets.forEach((dataset, datasetIndex) => {
            const type = dataset.type || config.type;
            const point = ["line", "radar"].includes(type);
            const whiteSeparator = ["pie", "doughnut", "polarArea"].includes(type);
            const keys = point
                ? ["pointBackgroundColor", "pointBorderColor", "pointHoverBackgroundColor", "pointHoverBorderColor"]
                : ["backgroundColor", "borderColor", "hoverBackgroundColor", "hoverBorderColor"];
            const colors = { ...dataset };
            for (const [index, key] of keys.entries()) {
                const base = keys[index % 2];
                const fallback = index % 2 ? "borderColor" : "backgroundColor";
                dataset[key] = ({ dataIndex }) => {
                    const ownColor = colors[key] ?? colors[base] ?? colors[fallback];
                    if (ownColor == null && whiteSeparator && fallback === "borderColor") return "#fff";
                    const setting = ownColor ?? Chart.defaults[fallback];
                    const color = Array.isArray(setting) ? setting[dataIndex % setting.length] : setting;
                    const selected = this.state.selection;
                    if (!selected || (selected.index === dataIndex && selected.datasetIndex === datasetIndex)) {
                        return color;
                    }
                    if (typeof color !== "string") return color;
                    try {
                        const parsed = Chart.helpers.color(color);
                        return parsed?.valid ? parsed.clearer(.65).rgbString() ?? color : color;
                    } catch {
                        return color;
                    }
                };
            }
        });
        this.factsSource = source;
        this.trimmed = shown < total;
        options.onClick = (event, elements, chart) => {
            if (!elements.length) return;
            const [hit] = elements.length > 1
                ? chart.getElementsAtEventForMode(event, "nearest", { axis: "xy", intersect: true }, false)
                : elements;
            const element = hit || elements[0];
            if (element) this.selectElement(element, true);
        };
        options.onHover = (event, elements) => {
            if (event.native?.target) {
                event.native.target.style.cursor = elements.length ? "pointer" : "default";
            }
        };
        return config;
    }

    async selectElement({ index, datasetIndex }, toggle = false) {
        const selected = this.state.selection;
        if (selected?.index === index && selected.datasetIndex === datasetIndex) {
            if (toggle) this.clearSelection();
            return;
        }
        const chart = this.chartInstance;
        const source = this.factsSource;
        const fullIndex = !this.trimmed ? index : source.data.labels.findIndex(
            (label, i) => label === chart.data.labels[index] &&
                source.data.datasets[datasetIndex].data[i] === chart.data.datasets[datasetIndex].data[index]
        );
        const info = barFacts(source, fullIndex, datasetIndex);
        const { label, value } = chart.getDatasetMeta(datasetIndex).controller.getLabelAndValue(index);
        const datasetLabel = chart.data.datasets.length > 1 ? chart.data.datasets[datasetIndex].label : "";
        this.state.selection = { index, datasetIndex, info, label, datasetLabel, value };
        this.state.people = null;
        this.peopleRequest = null;
        chart.update("none");

        const { drillKind, drillKeys } = this.props;
        if (chart.config.type !== "bar" || !drillKind || !drillKeys ||
            info.label == null || !Object.hasOwn(drillKeys, info.label)) return;
        const request = {};
        this.peopleRequest = request;
        try {
            const result = await rpc("/web/dataset/call_kw", {
                model: "payroll.ai.conversation", method: "rpc_chart_bar",
                args: [drillKind, drillKeys[info.label]], kwargs: { context: { ...(user.context || {}) } },
            }, { silent: true });
            if (this.peopleRequest === request && result?.action && result.count > 0) {
                this.state.people = result;
            }
        } catch {
            // The chart values are still available when the people list is unavailable.
        }
    }

    clearSelection(redraw = true) {
        this.peopleRequest = null;
        this.state.selection = null;
        this.state.people = null;
        if (redraw) this.chartInstance?.update("none");
    }

    closeFacts() {
        this.clearSelection();
        this.plotRef.el?.focus({ preventScroll: true });
    }

    openPeople() {
        if (this.state.people) {
            this.props.beforeNavigate?.();
            this.actionService.doAction(this.state.people.action);
        }
    }

    onFactsKeydown(event) {
        if (event.altKey || event.ctrlKey || event.metaKey) return;
        if (event.key === "Escape" && this.state.selection) {
            event.preventDefault();
            event.stopPropagation();
            this.closeFacts();
        }
    }

    onPlotKeydown(event) {
        if (event.altKey || event.ctrlKey || event.metaKey) return;
        if (event.key === "Escape") {
            this.onFactsKeydown(event);
            return;
        }
        const chart = this.chartInstance;
        if (!chart) return;
        const direction = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
        const activate = event.key === "Enter" || event.key === " ";
        if (!direction && !activate) return;
        event.preventDefault();
        const selected = this.state.selection;
        if (activate && selected) return;
        const items = chart.getSortedVisibleDatasetMetas().flatMap((meta) =>
            meta.data.flatMap((element, index) => chart.getDataVisibility(index) && !element.skip &&
                !element.hidden ? [{ index, datasetIndex: meta.index }] : [])
        );
        if (!items.length) return;
        const current = selected ? items.findIndex(
            (item) => item.index === selected.index && item.datasetIndex === selected.datasetIndex
        ) : -1;
        const next = current < 0 ? 0 : (current + direction + items.length) % items.length;
        this.selectElement(items[next]);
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


export class ChatChart extends Component {
    static template = "pb_payroll_ai_insights.ChatChart";
    static components = { ChartRenderer };
    static props = {
        message: Object,
        big: { type: Boolean, optional: true },
        resizeWindow: { type: Function, optional: true },
        beforeNavigate: { type: Function, optional: true },
    };

    setup() {
        this.chartRef = useRef("chart");
        this.view = useState({ large: false, type: this.props.message.chart.type || "bar",
            pinned: false, pinning: false, error: "" });
        onPatched(() => {
            if (this._scrollChart) {
                this._scrollChart = false;
                this.chartRef.el?.scrollIntoView({ block: "start", inline: "nearest" });
            }
        });
    }

    get large() {
        return this.props.resizeWindow ? Boolean(this.props.big) : this.view.large;
    }

    expand() {
        if (this.props.resizeWindow) {
            this.props.resizeWindow(this.chartRef.el);
        } else {
            this._scrollChart = true;
            this.view.large = !this.view.large;
        }
    }

    changeType(type) {
        this.view.type = type;
    }

    async pin() {
        if (this.view.pinning || this.view.pinned) return;
        this.view.pinning = true;
        this.view.error = "";
        try {
            const config = { ...this.props.message.chart, type: this.view.type };
            const title = chartTitle(config) || _t("Chart details");
            await rpc("/web/dataset/call_kw", { model: "payroll.ai.dashboard",
                method: "rpc_add_widget", args: [config, title], kwargs: { context: { ...(user.context || {}) } } }, { silent: true });
            this.view.pinned = true;
            this.env.bus.trigger("payai:chart-pinned");
        } catch {
            this.view.error = _t("Could not pin this chart. Try again.");
        } finally {
            this.view.pinning = false;
        }
    }
}
