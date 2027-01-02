/** @odoo-module **/

import { Component, onMounted, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const purposes = [
    { id: "insights", label: _t("AI Insights"), icon: "sparkles",
      sub: _t("PayAI uses this connection to answer payroll questions.") },
    { id: "doc_ocr", label: _t("Document OCR"), icon: "fileText",
      sub: _t("Read text from uploaded documents.") },
];

const openAIModels = [
    ["gpt-6-luna", _t("GPT-6 Luna · Lower cost")],
    ["gpt-6-sol", _t("GPT-6 Sol · General work")],
    ["gpt-6-astra", _t("GPT-6 Astra · Complex work")],
    ["gpt-6.2-sol", _t("GPT-6.2 Sol")],
    ["gpt-6.3-astra", _t("GPT-6.3 Astra")],
    ["gpt-5.4", _t("GPT-5.4")],
    ["gpt-5.4-mini", _t("GPT-5.4 mini")],
    ["gpt-4o-mini", _t("GPT-4o mini · Legacy")],
];

// Shared by premium Settings and the standalone connection dialog.
export class ProviderConnections extends Component {
    static template = "pb_payroll_ai_insights.ProviderConnections";
    static props = { purpose: String, "*": true };

    setup() {
        this.orm = useService("orm");
        this.models = openAIModels;
        this.state = useState({
            rows: [], available: [], company: "", loading: true, error: "",
            busy: null, feedback: {}, edit: null, saveError: "", desk: null,
        });
        onMounted(() => this.load());
    }

    async load() {
        this.state.error = "";
        this.state.loading = true;
        try {
            const panel = await this.orm.call("payroll.ai.config", "settings_provider_panel", [this.props.purpose]);
            Object.assign(this.state, panel);
        } catch {
            this.state.error = _t("The connections could not be loaded. Check your access and try again.");
        } finally {
            this.state.loading = false;
        }
    }

    providerName(provider) {
        return provider === "openai" ? _t("OpenAI") : _t("Anthropic");
    }

    edit(row) {
        this.state.edit = row;
        const choice = value => !value || this.models.some(([id]) => id === value)
            ? (value || "") : "custom";
        this.state.general = choice(row?.model);
        this.state.onboarding = choice(row?.onboarding_model);
        const desk = row?.desk || { enabled: true, model: "", hard_model: "", limit: 100 };
        this.state.desk = { ...desk, limit: String(desk.limit) };
        this.state.saveError = "";
        if (row) this.state.feedback[row.id] = "";
    }

    // A saved model that is not on the list stays on offer, so saving never changes it.
    deskModels(value) {
        return !value || this.models.some(([id]) => id === value)
            ? this.models : [...this.models, [value, value]];
    }

    add(provider) {
        // On/off and the limit are one choice for the company: start from what is saved.
        const saved = this.state.rows.find(row => row.desk)?.desk;
        this.edit({
            id: 0, provider, name: this.providerName(provider), company: this.state.company,
            model: provider === "openai"
                ? (this.props.purpose === "insights" ? "gpt-6-luna" : "gpt-4o-mini") : "",
            timeout: 120, max_tokens: 2000, temperature: 0.7,
            desk: { enabled: saved?.enabled ?? true, limit: saved?.limit ?? 100,
                    model: provider === "openai" ? "gpt-6-luna" : "", hard_model: "" },
        });
    }

    async save(ev) {
        if (this.state.busy !== null) return;
        const row = this.state.edit;
        const data = new FormData(ev.currentTarget);
        const key = (data.get("key") || "").trim();
        this.state.busy = row.id;
        this.state.saveError = "";
        try {
            const id = await this.orm.call("payroll.ai.config", "settings_save_provider", [
                this.props.purpose, row.id, row.revision || "", row.provider,
                data.get("custom_general") ?? data.get("model"),
                Number(data.get("timeout")), Number(data.get("tokens")), Number(data.get("temperature")),
                key, data.get("custom_model") ?? data.get("onboarding_model"),
                this.props.purpose === "insights" ? {
                    enabled: this.state.desk.enabled, model: this.state.desk.model.trim(),
                    hard_model: this.state.desk.hard_model.trim(),
                    limit: Number(this.state.desk.limit),
                    ...this.extraDeskSettings?.(),
                } : null,
            ]);
            this.edit(null);
            this.state.feedback[id] = !row.ready && !key
                ? _t("Saved. PayAI Desk works without AI until you add an API key.")
                : row.enabled ? _t("Settings saved.") : _t("Saved. Enable this connection when you are ready.");
            await this.load();
        } catch (error) {
            this.state.saveError = error.data?.name === "odoo.exceptions.UserError"
                ? error.data.message : _t("Could not save. Check your access and try again.");
        } finally {
            this.state.busy = null;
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
                await this.orm.call("payroll.ai.config", "settings_change_connection", [...args, !row.enabled]);
                await this.load();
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
    blurb: _t("Manage the API key, model and limits for PayAI."),
    groups: ["base.group_system", "pb_payroll_ai_insights.group_payai_admin"],
    cards: purposes.map(p => ({ ...p, tag: "payai_settings_" + p.id })),
}, { sequence: 5 });

// SETTINGSFLOW P7b: the Settings page shows the connections in place (no dialog), one block per purpose.
registry.category("pb_settings_embed").add("payai_providers", { Component: ProviderConnections, purposes });
