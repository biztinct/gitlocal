/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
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
        this.state = useState({ data: null, checked: [], count: 40, todos: 40, busy: false, error: "", selected: null, edit: null });
        onWillStart(() => this.load());
    }

    icon = gsIcon;
    get locked() {
        return this.state.busy || !this.state.data.admin || this.state.data.live;
    }
    rows(kind) {
        return this.state.data.rows.filter(row => row.kind === kind);
    }
    get settings() {
        return this.state.data.rows.filter(row => !["ask", "todo"].includes(row.kind));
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
    select(row) {
        this.state.selected = row?.id || null;
        this.state.edit = null;
        this.state.error = "";
    }
    edit(row) {
        this.state.edit = JSON.parse(JSON.stringify(row.value));
    }
    async load(action, id = false, value = null) {
        if (this.state.busy) return;
        this.state.busy = true;
        this.state.error = "";
        try {
            const args = action ? [this.state.data.token, action, id, value] : [];
            this.state.data = await this.orm.call("pb.cs.plan", action ? "change_review" : "review_settings", args);
            this.state.checked = [];
            this.select(null);
        } catch (error) {
            this.state.error = error.data?.name?.match(/\.(UserError|ValidationError|AccessError)$/)
                ? error.data.message : _t("We could not open the review. Please try again.");
        } finally {
            this.state.busy = false;
        }
    }
}
registry.category("actions").add("pb_client_setup.review", SetupReview);
