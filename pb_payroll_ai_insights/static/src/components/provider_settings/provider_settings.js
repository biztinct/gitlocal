/** @odoo-module **/

import { Component, onMounted, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const purposes = [
    { id: "insights", label: _t("AI Insights"), icon: "sparkles",
      sub: _t("Manage the AI connection for PayAI chat and payroll questions.") },
    { id: "doc_ocr", label: _t("Document OCR"), icon: "fileText",
      sub: _t("Manage the providers that read text from uploaded documents.") },
];

/**
 * The connections of one purpose: enable / disable / test. SETTINGSFLOW P7b split it out of the dialog so the
 * Settings page can show it in place (registered below as `pb_settings_embed` "payai_providers"); the dialog
 * keeps drawing exactly the same body. Never reads a provider key into the browser (`settings_connections`).
 */
export class ProviderConnections extends Component {
    static template = "pb_payroll_ai_insights.ProviderConnections";
    static props = { purpose: String, "*": true };

    setup() {
        this.orm = useService("orm");
        this.state = useState({ rows: [], loading: true, error: "", busy: null, feedback: {} });
        onMounted(() => this.load());
    }

    async load() {
        this.state.error = "";
        this.state.loading = true;
        try {
            this.state.rows = await this.orm.call("payroll.ai.config", "settings_connections", [this.props.purpose]);
        } catch {
            this.state.error = _t("The connections could not be loaded. Check your access and try again.");
        } finally {
            this.state.loading = false;
        }
    }

    async update(row, test) {
        if (this.state.busy !== null) return;
        this.state.busy = row.id;
        this.state.feedback[row.id] = "";
        try {
            const args = [this.props.purpose, row.id];
            if (test) {
                const ok = await this.orm.call("payroll.ai.config", "settings_test_connection", args);
                this.state.feedback[row.id] = ok ? _t("Connection successful.")
                    : _t("Connection failed. Check the provider credentials and availability.");
            } else {
                this.state.rows = await this.orm.call("payroll.ai.config", "settings_change_connection", [...args, !row.enabled]);
                this.state.feedback[row.id] = _t("Change saved.");
            }
        } catch {
            this.state.feedback[row.id] = _t("The request could not be completed. Reopen the settings and try again.");
        } finally {
            this.state.busy = null;
        }
    }
}

class ProviderSettings extends Component {
    static template = "pb_payroll_ai_insights.ProviderSettings";
    static components = { Dialog, ProviderConnections };
    static props = { purpose: String, title: String, close: Function };
}

for (const purpose of purposes) {
    registry.category("actions").add("payai_settings_" + purpose.id, (env) => {
        env.services.dialog.add(ProviderSettings, { purpose: purpose.id, title: String(purpose.label) });
    });
}

registry.category("pb_settings_category").add("payai_providers", {
    key: "payai_providers", group: "company", label: _t("AI providers"), icon: "sparkles",
    blurb: _t("Enable, pause and test the saved connections used across this workspace."),
    groups: ["base.group_system", "pb_payroll_ai_insights.group_payai_admin"],
    cards: purposes.map(p => ({ ...p, tag: "payai_settings_" + p.id })),
}, { sequence: 5 });

// SETTINGSFLOW P7b: the Settings page shows the connections in place (no dialog), one block per purpose.
registry.category("pb_settings_embed").add("payai_providers", { Component: ProviderConnections, purposes });
