/** @odoo-module **/
import { Component, onMounted, onWillStart, useEffect, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { gsIcon } from "@pb_guided_studio/js/icons";

export class SetupReview extends Component {
    static template = "pb_client_setup.Review";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.title = useService("title");
        onMounted(() => queueMicrotask(() => this.title.setParts({ action: _t("Settings from the set-up") })));
        this.state = useState({ data: null, checked: [], count: 40, todos: 40, busy: false, error: "", selected: null, edit: null, asIs: false, acknowledged: [], checkError: "", errorArea: "", example: {}, result: "", employees: [], search: "", searched: false });
        this.exampleError = useRef("exampleError");
        this.searchError = useRef("searchError");
        this.actionError = useRef("actionError");
        useEffect(() => {
            if (this.state.checkError) {
                const target = {example: this.exampleError, search: this.searchError, action: this.actionError}[this.state.errorArea];
                target?.el?.focus();
            }
        }, () => [this.state.checkError, this.state.errorArea]);
        onWillStart(() => this.load());
    }

    icon = gsIcon;
    get readOnly() {
        return !this.state.data.admin || this.state.data.live;
    }
    get locked() {
        return this.state.busy || this.readOnly;
    }
    rows(kind) {
        return this.state.data.rows.filter(row => row.kind === kind);
    }
    get settings() {
        return this.state.data.rows.filter(row => !["ask", "todo"].includes(row.kind) && !(row.pack && row.kind === "draft"));
    }
    get packDrafts() {
        return this.rows("draft").filter(row => row.pack);
    }
    get selectable() {
        return [...this.rows("set"), ...this.packDrafts];
    }
    get canStartChecks() {
        const ready = this.selectable.some(row => !row.blocked && !row.confirmations?.length);
        return !ready && this.rows("updated").length && !this.state.data.live;
    }
    get batchLabel() {
        const result = this.state.data.batch_summary;
        return result ? _t("%s saved, %s not saved", result.saved, result.not_saved) : "";
    }
    get stats() {
        return [
            {name: _t("Settings to update"), count: this.rows("set").length},
            {name: _t("Drafts to check"), count: this.rows("draft").length},
            {name: _t("Waiting on the client"), count: this.rows("ask").length},
            {name: _t("We can't do yet"), count: this.rows("todo").length},
        ];
    }
    toggle(id, checked) {
        this.state.checked = checked ? [...this.state.checked, id] : this.state.checked.filter(i => i !== id);
    }
    get updateLabel() {
        if (this.packDrafts.length) return _t("Save the ones I ticked to settings");
        const count = this.state.checked.length;
        if (!count) return this.rows("set").length ? _t("Select settings to update") : _t("No settings selected");
        return count === 1 ? _t("Update 1 setting") : _t("Update %s settings", count);
    }
    addRow(row) {
        this.state.edit.rows.push(Object.fromEntries(row.fields.map(
            field => [field.key, field.options?.[0].key || ""])));
    }
    async openTarget(xmlid, context) {
        // The new tab restores the original action. Include the destination
        // step in that action before the action service serializes it.
        try {
            const target = await this.action.loadAction(xmlid, context);
            return await this.action.doAction(target, { newWindow: true });
        } catch {
            this.state.error = _t("We could not open that page. Check your access in Settings.");
        }
    }
    openRequest(id) {
        return this.openTarget("pb_approval_config.action_pb_approval_inbox", { pb_focus: "request:" + id });
    }
    open(row) {
        return this.openTarget(row.link.action, row.link.context);
    }
    async checkDraft(row) {
        if (this.state.busy) return;
        this.select(row);
        this.state.busy = true;
        try {
            this.state.data = await this.orm.call("pb.cs.plan", "review_settings", [row.id]);
            this.state.checked = this.state.checked.filter(id => this.selectable.some(item => item.id === id));
            const refreshed = this.state.data.rows.find(item => item.id === row.id);
            this.state.example = this.exampleDefaults(refreshed);
        } catch (error) {
            this.showCheckError(this.errorText(error), "action");
        } finally {
            this.state.busy = false;
        }
    }
    comparison(row) {
        const before = row.comparison_before_lines || row.before_lines || [];
        const current = row.comparison_current_lines || row.current_lines;
        const after = (row.kind === "updated" ? current : null) || row.comparison_after_lines || row.after_lines || [];
        if (row.kind === "updated" && row.already) return after.map(([label, text]) => ({label, after: text}));
        if (this.state.asIs && row.kind !== "updated") return (current || before).map(([label, text]) => ({label, before: text}));
        const remaining = before.map(([label, text]) => ({label, before: text}));
        const rows = after.map(([label, text]) => {
            const index = remaining.findIndex(item => item.label === label && item.before === text);
            const match = index < 0 ? remaining.findIndex(item => item.label === label) : index;
            const prior = match < 0 ? {} : remaining.splice(match, 1)[0];
            return {label, before: prior.before, after: text, changed: prior.before !== text};
        });
        return [...rows, ...remaining.map(item => ({...item, changed: true}))];
    }
    exampleDefaults(row) {
        return Object.fromEntries((row?.example_fields || []).map(field => [field.key, field.default ?? ""]));
    }
    exampleIncomplete(row) {
        return (row.example_fields || []).some(field => {
            const value = this.state.example[field.key];
            return field.required && (value == null || value === "" || Number.isNaN(value));
        });
    }
    async tryExample(row, searchField = false) {
        if (this.state.busy) return;
        this.state.busy = true;
        this.state.checkError = "";
        this.state.result = "";
        try {
            const inputs = searchField ? {search: this.state.search} : {...this.state.example};
            const result = await this.orm.call("pb.cs.plan", "review_example", [this.state.data.token, row.id, inputs]);
            if (searchField) {
                this.state.employees = result.employees;
                this.state.searched = true;
                this.state.example[searchField] = "";
            } else {
                this.state.result = result.text;
            }
        } catch (error) {
            this.showCheckError(this.errorText(error), searchField ? "search" : "example");
        } finally {
            this.state.busy = false;
        }
    }
    errorText(error) {
        const name = error.data?.name || "";
        const message = error.data?.message || "";
        if (name.endsWith(".AccessError")) return _t("Ask someone who can change this setting to check it.");
        if (/\.(UserError|ValidationError)$/.test(name) && !/odoo|traceback|\b\w+\.\w+\.\w+\b/i.test(message)) return message;
        return _t("We could not open the review. Please try again.");
    }
    showCheckError(message, area) {
        this.state.error = "";
        this.state.errorArea = area;
        this.state.checkError = message;
    }
    toggleAcknowledgement(index, checked) {
        this.state.acknowledged = checked ? [...this.state.acknowledged, index] : this.state.acknowledged.filter(i => i !== index);
    }
    confirmationsIncomplete(row) {
        return (row.confirmations || []).some((_warning, index) => !this.state.acknowledged.includes(index));
    }
    saveDraft(row, action) {
        if (this.confirmationsIncomplete(row)) return;
        const codes = (row.confirmations || []).map(warning => warning.code);
        return this.load(action, row.id, codes.length ? {confirm: codes} : null);
    }
    select(row) {
        this.state.selected = row?.id || null;
        this.state.edit = null;
        this.state.asIs = false;
        this.state.acknowledged = [];
        this.state.checkError = "";
        this.state.errorArea = "";
        this.state.example = this.exampleDefaults(row);
        this.state.result = "";
        this.state.search = "";
        this.state.employees = [];
        this.state.searched = false;
        this.state.error = "";
    }
    edit(row) {
        this.state.edit = JSON.parse(JSON.stringify(row.value));
    }
    async load(action, id = false, value = null) {
        if (this.state.busy) return;
        this.state.busy = true;
        this.state.error = "";
        this.state.checkError = "";
        const checkAction = this.state.selected === id && ["apply", "undo", "send_back"].includes(action);
        try {
            const args = action ? [this.state.data.token, action, id, value] : [];
            this.state.data = await this.orm.call("pb.cs.plan", action ? "change_review" : "review_settings", args);
            this.state.checked = [];
            const row = this.state.data.rows.find(item => item.id === id);
            this.select(row?.pack && ["apply", "undo"].includes(action) ? row : null);
            if (action === "apply" && row?.save_failed) {
                this.showCheckError(row.issue || row.blocked, "action");
            }
            if (action === "update") {
                this.settings.forEach((item, index) => {
                    if (item.save_failed) this.state.count = Math.max(this.state.count, index + 1);
                });
            }
            if (this.state.selected && row.kind === "updated") {
                this.state.count = Math.max(this.state.count, this.settings.findIndex(item => item.id === id) + 1);
            }
        } catch (error) {
            if (checkAction) this.showCheckError(this.errorText(error), "action");
            else this.state.error = this.errorText(error);
        } finally {
            this.state.busy = false;
        }
    }
}
registry.category("actions").add("pb_client_setup.review", SetupReview);
