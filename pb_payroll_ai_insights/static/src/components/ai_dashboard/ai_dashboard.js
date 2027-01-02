/** @odoo-module **/

import { Component, useState, useRef, onMounted, onWillUnmount, useEffect } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { rpc } from "@web/core/network/rpc";
import { _t } from "@web/core/l10n/translation";
import { ChartRenderer } from "../chart_renderer/chart_renderer";

/**
 * AiDashboard — AI-configurable dashboard with Gridstack-powered drag & resize.
 */
export class AiDashboard extends Component {
    static template = "pb_payroll_ai_insights.AiDashboard";
    static components = { ChartRenderer };

    setup() {
        this.notification = useService("notification");
        this.action = useService("action");
        this.gridRef = useRef("gridContainer");
        this.grid = null;
        this._saveTimeout = null;

        this.state = useState({
            dashboardId: null,
            dashboardName: "",
            widgets: [],
            gridRevision: 0,
            loadError: false,
            isLoading: true,
            copilotText: "",
            isCopilotLoading: false,
        });

        useBus(this.env.bus, "payai:chart-pinned", () => this._loadDashboard());
        onMounted(() => this._loadDashboard());
        useEffect((container) => {
            if (container) {
                this._initGridstack();
                return () => this._destroyGrid();
            }
        }, () => [this.gridRef.el]);

        onWillUnmount(() => {
            this._destroyGrid();
            if (this._saveTimeout) {
                clearTimeout(this._saveTimeout);
            }
        });
    }

    // --- Gridstack ---

    _destroyGrid() {
        if (this.grid) {
            this.grid.destroy(false);
            this.grid = null;
        }
    }

    _initGridstack() {
        // Initialize Gridstack
        this.grid = GridStack.init({
            column: 12,
            columnOpts: { breakpoints: [{ w: 640, c: 1 }] },
            cellHeight: 80,
            margin: 10,
            animate: true,
            float: false,
            resizable: {
                handles: "se,sw",
            },
            draggable: {
                handle: ".payai-widget-header",
            },
            minRow: 1,
        }, this.gridRef.el);

        // Listen for changes (drag end, resize end)
        this.grid.on("change", (event, items) => {
            this._onGridChange(items);
        });

        // On resize, re-render charts inside resized widgets
        this.grid.on("resizestop", (event, el) => {
            // Trigger chart re-render by dispatching a resize event
            setTimeout(() => {
                window.dispatchEvent(new Event("resize"));
            }, 100);
        });
    }

    _onGridChange(items) {
        // Debounce save — don't fire on every pixel
        if (this._saveTimeout) clearTimeout(this._saveTimeout);
        this._saveTimeout = setTimeout(() => {
            this._savePositions();
        }, 800);
    }

    async _savePositions() {
        // Narrow screens stack charts for reading. Keep the desktop layout on the server.
        if (!this.grid || this.grid.getColumn() === 1) return;

        const items = this.grid.getGridItems();
        const positions = [];

        for (const el of items) {
            const node = el.gridstackNode;
            const widgetId = parseInt(el.getAttribute("data-widget-id"));
            if (node && widgetId) {
                positions.push({
                    id: widgetId,
                    x: node.x,
                    y: node.y,
                    w: node.w,
                    h: node.h,
                });
            }
        }

        if (positions.length === 0) return;

        try {
            await rpc("/web/dataset/call_kw", {
                model: "payroll.ai.dashboard",
                method: "rpc_save_widget_positions",
                args: [positions],
                kwargs: { context: { ...(user.context || {}) } },
            });
        } catch (error) {
            console.error("Save positions error:", error);
        }
    }

    // --- Dashboard Actions ---

    async _loadDashboard() {
        this.state.isLoading = true;
        this.state.loadError = false;
        try {
            const result = await rpc("/web/dataset/call_kw", {
                model: "payroll.ai.dashboard",
                method: "rpc_get_dashboard",
                args: [],
                kwargs: { context: { ...(user.context || {}) } },
            });
            this.state.dashboardId = result.dashboard_id;
            this.state.dashboardName = result.name;
            this.state.widgets = result.widgets || [];
        } catch (error) {
            this.state.loadError = true;
            console.error("Dashboard load error:", error);
        }
        this.state.isLoading = false;
    }

    async removeWidget(widgetId) {
        try {
            // Remove from Gridstack if present
            if (this.grid) {
                const el = this.gridRef.el?.querySelector(`[data-widget-id="${widgetId}"]`);
                if (el) {
                    this.grid.removeWidget(el, false);
                }
            }

            await rpc("/web/dataset/call_kw", {
                model: "payroll.ai.dashboard",
                method: "rpc_remove_widget",
                args: [widgetId],
                kwargs: { context: { ...(user.context || {}) } },
            });
            this.state.widgets = this.state.widgets.filter(w => w.id !== widgetId);
            this.notification.add(_t("Widget removed"), { type: "info" });
        } catch (error) {
            console.error("Remove widget error:", error);
        }
    }

    // --- Copilot Bar ---

    onCopilotInput(ev) {
        this.state.copilotText = ev.target.value;
    }

    onCopilotKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.generateFromCopilot();
        }
    }

    async generateFromCopilot() {
        const text = this.state.copilotText.trim();
        if (!text || this.state.isCopilotLoading) return;

        this.state.isCopilotLoading = true;
        try {
            const result = await rpc("/web/dataset/call_kw", {
                model: "payroll.ai.dashboard",
                method: "rpc_generate_dashboard",
                args: [text],
                kwargs: { context: { ...(user.context || {}) } },
            });
            this.state.widgets = result.widgets || [];
            this.state.copilotText = "";
            this.notification.add(_t("Dashboard updated!"), { type: "success" });

            this.state.gridRevision++;
        } catch (error) {
            console.error("Copilot error:", error);
            this.notification.add(_t("Failed to generate. Check AI configuration."), { type: "danger" });
        }
        this.state.isCopilotLoading = false;
    }

    openChat() {
        this.action.doAction("pb_payroll_ai_insights.action_payai_chat_full");
    }

    async refreshDashboard() {
        await this._loadDashboard();

        if (!this.state.loadError) this.notification.add(_t("Dashboard refreshed"), { type: "info" });
    }
}

registry.category("actions").add("payai_dashboard", AiDashboard);


// Register with the premium Insights menu when that hub is installed.
const dashboardGate = ["pb_payroll_ai_insights.group_payai_user"];
registry.category("pb_insights_hub_lens").add("payai_dashboard", {
    key: "payai_dashboard", icon: "barChart", label: _t("PayAI Dashboard"),
    short: _t("PayAI Dashboard"), Component: AiDashboard, groups: dashboardGate,
});
registry.category("pb_hub_palette").add("payai_dashboard", {
    id: "payai_dashboard", label: _t("PayAI Dashboard"), sublabel: _t("Pinned charts"),
    icon: "barChart", group: _t("Insights"), groups: dashboardGate, requires: "payai_dashboard",
    action: { xmlid: "pb_payroll_ai_insights.action_payai_dashboard" },
    keywords: ["chart", "saved", "pinned", "dashboard"],
});
