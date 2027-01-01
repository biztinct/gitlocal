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
        this.action = useService("action");
        this.notify = useService("notification");
        this.file = useRef("file");
        this.example = useRef("examples");
        this.detail = useRef("details");
        this.state = useState({ plan: null, topicId: null, allTopics: false, page: 0, preview: false, busy: false, error: "",
            filter: "", sheet: null, name: "", email: "", login: "", adding: false, example: {}, detail: {} });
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
    bandLabels = {
        files: _t("From your files"),
        usual: _t("Usual choice ready"),
        own: _t("Your answer"),
        later: _t("Can wait"),
    };
    get enabled() { return this.state.plan.topics.filter(t => t.enabled); }
    get current() { return this.enabled.find(t => t.id === this.state.topicId) || this.enabled[0]; }
    get questions() { return this.enabled.flatMap(t => t.questions); }
    get listed() {
        const items = this.state.allTopics ? this.questions : (this.current?.questions || []);
        return items.filter(q => this.matches(q, this.state.filter));
    }
    matches(q, key) {
        if (key === "hidden") return q.removed;
        if (!key) return true;
        if (q.removed) return false;
        if (key === "new") return q.new;
        if (key === "pending") return ["pending", "due", "changed"].includes(q.status);
        return q.status === key;
    }
    get filters() {
        return [["", _t("All questions")], ["open", _t("Unanswered")], ["answered", _t("Answered")],
            ["configured", _t("Check current value")], ["pending", _t("Needs review")],
            ["changed", _t("Setting changed")], ["due", _t("Review due")], ["new", _t("New questions")],
            ["done", _t("Completed")], ["skipped", _t("Not relevant")]].map(([key, name]) => ({
                key, name, count: this.questions.filter(q => !q.removed && this.matches(q, key)).length,
            }));
    }
    filterBy(key) {
        this.showTopic(false);
        this.state.filter = key;
    }
    async openSetting(q) {
        if (q.link.denied) {
            this.notify.add(_t("You don't have access to this yet"), {type: "warning"});
            return;
        }
        try {
            const target = await this.action.loadAction(q.link.action, q.link.context);
            await this.action.doAction(target, { newWindow: true, clearBreadcrumbs: target.tag === "pb_statutory" });
        } catch {
            this.state.error = _t("We could not open that page. Check your access in Settings.");
        }
    }
    async remind() {
        if (await this.change("remind")) this.notify.add(_t("Reminders queued."), {type: "success"});
    }
    get pageCount() { return Math.ceil(this.listed.length / 40); }
    get pageQuestions() { return this.listed.slice(this.state.page * 40, (this.state.page + 1) * 40); }
    showTopic(id) {
        this.state.filter = "";
        this.state.topicId = id;
        this.state.allTopics = !id;
        this.state.page = 0;
    }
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
    async sheet(file = null) {
        if (this.state.busy || (file && this.state.plan.live)) return;
        this.state.busy = true;
        this.state.sheet = null;
        this.state.error = "";
        try {
            if (file) {
                if (!file.size || file.size > 10 * 1024 * 1024) {
                    this.state.error = _t("Choose a file with some content, up to 10 MB.");
                    return;
                }
                const data = await new Promise((resolve, reject) => {
                    const reader = new FileReader();
                    reader.onload = () => resolve(reader.result.split(",")[1]);
                    reader.onerror = reject;
                    reader.readAsDataURL(file);
                });
                this.state.sheet = await this.orm.call("pb.cs.plan", "import_questions", [data, file.name]);
            } else {
                const res = await this.orm.call("pb.cs.plan", "download_questions", []);
                const bytes = Uint8Array.from(atob(res.file_b64), c => c.charCodeAt(0));
                const url = URL.createObjectURL(new Blob([bytes], { type: res.mimetype }));
                const link = document.createElement("a");
                link.href = url;
                link.download = res.filename;
                document.body.appendChild(link);
                link.click();
                link.remove();
                setTimeout(() => URL.revokeObjectURL(url), 1000);
                this.state.sheet = { filename: res.filename, questions: res.questions, sheets: res.sheets };
            }
        } catch (error) {
            this.state.error = error.data?.name?.match(/\.(UserError|ValidationError|AccessError)$/)
                ? error.data.message : _t("We could not open the spreadsheet. Try a fresh download.");
        } finally {
            this.state.busy = false;
            if (this.file.el) this.file.el.value = "";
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
