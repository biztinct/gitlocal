/** @odoo-module **/
import { Component, onWillStart, useEffect, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { gsIcon } from "@pb_guided_studio/js/icons";

export class SetupPlan extends Component {
    static template = "pb_client_setup.Plan";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.notify = useService("notification");
        this.example = useRef("examples");
        this.detail = useRef("details");
        this.state = useState({ plan: null, topicId: null, allTopics: false, page: 0, preview: false, busy: false, error: "",
            name: "", email: "", login: "", adding: false, example: {}, detail: {} });
        onWillStart(() => this.load());
        useEffect(() => {
            for (const key of ["example", "detail"]) {
                const input = this[key].el;
                if (input) {
                    const count = this.questions.filter(q => this.state[key][q.id]).length;
                    input.indeterminate = count > 0 && count < this.questions.length;
                    input.checked = count > 0 && count === this.questions.length;
                }
            }
        });
    }
    icon = gsIcon;
    get enabled() { return this.state.plan.topics.filter(t => t.enabled); }
    get current() { return this.enabled.find(t => t.id === this.state.topicId) || this.enabled[0]; }
    get questions() { return this.enabled.flatMap(t => t.questions); }
    get listed() { return this.state.allTopics ? this.questions : (this.current?.questions || []); }
    get pageCount() { return Math.ceil(this.listed.length / 40); }
    get pageQuestions() { return this.listed.slice(this.state.page * 40, (this.state.page + 1) * 40); }
    showTopic(id) {
        this.state.topicId = id;
        this.state.allTopics = !id;
        this.state.page = 0;
    }
    get total() { return this.enabled.reduce((sum, t) => sum + t.count, 0); }
    get paths() { return this.enabled.reduce((sum, t) => sum + t.paths, 0); }
    get counts() {
        const byOwner = new Map();
        for (const topic of this.enabled) {
            const key = this.state.plan.mode === "analyst" ? 0 : topic.owner_id;
            const row = byOwner.get(key) || { key, name: topic.owner || _t("Choose a person"), count: 0 };
            row.count += topic.count;
            byOwner.set(key, row);
        }
        return [...byOwner.values()];
    }
    async load(method = "read_plan", args = []) {
        if (this.state.busy) { return false; }
        this.state.busy = true;
        this.state.error = "";
        try {
            this.state.plan = await this.orm.call("pb.cs.plan", method, args);
            this.state.page = Math.max(0, Math.min(this.state.page, this.pageCount - 1));
            return true;
        } catch (error) {
            this.state.error = error.data?.name?.match(/\.(UserError|ValidationError|AccessError)$/)
                ? error.data.message : _t("We could not open the plan. Please try again.");
            return false;
        } finally { this.state.busy = false; }
    }
    change(action, key = false, value = false) { return this.load("change_plan", [action, key, value]); }
    async selectArea(topic) {
        if (await this.change("include_area", topic.id, !topic.enabled) && !topic.enabled) {
            this.showTopic(topic.id);
        }
    }
    async addContact() {
        if (await this.change("contact", this.state.name, this.state.email)) {
            Object.assign(this.state, { name: "", email: "", adding: false });
        }
    }
    async send() {
        if (await this.load("send_invitations")) {
            this.notify.add(_t("Invitations are ready to send by email."), { type: "success" });
        }
    }
    setAll(key, event) {
        this.state[key] = Object.fromEntries(this.questions.map(q => [q.id, event.target.checked]));
    }
    toggle(key, id) { this.state[key][id] = !this.state[key][id]; }
}
registry.category("actions").add("pb_client_setup.plan", SetupPlan);
