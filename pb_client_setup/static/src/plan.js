/** @odoo-module **/
import { LazyComponent } from "@web/core/assets";
import { Component, xml, onWillStart, useEffect, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { gsIcon } from "@pb_guided_studio/js/icons";

export async function payaiSubmit(panel, thread) {
    if (this.state.busy) return;
    this.state.busy = true;
    this.state.error = "";
    try {
        if (thread) {
            panel.threads = await this.orm.call("pb.cs.plan", "answer_payai_message", [thread.id, thread.reply]);
            this.notify.add(_t("Reply sent."), {type: "success"});
        } else {
            panel.saved = false;
            const values = {...panel.values, setup: Number(panel.values.setup), live: Number(panel.values.live)};
            const updated = await this.orm.call("pb.cs.plan", "save_payai_settings", [values]);
            Object.assign(panel, {values: updated.values, usage: updated.usage, history: updated.history});
            panel.saved = true;
            setTimeout(() => {
                if (panel.values.version === updated.values.version) panel.saved = false;
            }, 2500);
        }
    } catch (error) {
        this.state.error = error.data?.message || _t("The plan changed. Reload it and try again.");
    } finally {
        this.state.busy = false;
    }
}

export class SetupPlan extends Component {
    payaiSubmit = payaiSubmit;
    static template = "pb_client_setup.Plan";
    static props = ["*"];

    openPay(item) {
        return this.action.doAction("pb_client_setup.action_pay_review", {additionalContext: {pay_upload: item}});
    }

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notify = useService("notification");
        this.setInput = useRef("setInput");
        this.setAction = useRef("setAction");
        this.file = useRef("file");
        this.example = useRef("examples");
        this.detail = useRef("details");
        this.state = useState({ plan: null, setEdit: null, setNotice: "", topicId: null, allTopics: false, page: 0, preview: false, busy: false, error: "",
            filter: "", sheet: null, name: "", email: "", login: "", adding: false, example: {}, detail: {} });
        onWillStart(() => this.load());
        useEffect(() => {
            (this.setInput.el || this.setAction.el)?.focus();
        }, () => [this.state.setEdit]);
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
    applyModes = [
        { key: "team", label: _t("Our team checks all") },
        { key: "everyday", label: _t("Client's administrator, everyday questions") },
        { key: "all", label: _t("Client's administrator, all questions") },
    ];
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
        this.state.setNotice = "";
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
            this.state.setNotice = "";
            this.state.plan = await this.orm.call("pb.cs.plan", method, args);
            this.state.mode = this.state.plan.apply_mode;
            this.state.person = String(this.state.plan.apply_person || "");
            this.state.page = Math.max(0, Math.min(this.state.page, this.pageCount - 1));
            return true;
        } catch (error) {
            this.state.error = error.data?.name?.match(/\.(UserError|ValidationError|AccessError)$/)
                ? error.data.message : _t("We could not open the plan. Please try again.");
            return false;
        } finally { this.state.busy = false; }
    }
    change(action, key = false, value = false) { return this.load("change_plan", [action, key, value]); }
    get applicationChanged() {
        const plan = this.state.plan;
        return this.state.mode !== plan.apply_mode
            || this.state.person !== String(plan.apply_person || "");
    }
    async changeApplication(stop = false) {
        if (this.state.busy) return;
        const action = stop && !this.state.plan.can_change_apply_mode ? "stop_apply" : "apply_mode";
        const mode = stop ? "team" : this.state.mode;
        if (!await this.change(action, mode === "team" ? false : Number(this.state.person), mode)) {
            const message = this.state.error;
            if (await this.load()) this.state.error = message;
        }
    }
    get setStatus() {
        const plan = this.state.plan;
        const applied = plan.sets.find(item => item.id === plan.set_id);
        if (!applied) return _t("Custom mix");
        return plan.set_matches ? applied.name : _t("Custom mix, started from %s", applied.name);
    }
    setCount(item) {
        const topics = item.topics === 1 ? _t("1 topic") : _t("%s topics", item.topics);
        const questions = item.questions === 1 ? _t("about 1 question") : _t("about %s questions", item.questions);
        return topics + " · " + questions;
    }
    renameSetLabel(item) { return _t("Rename the set %s", item.name); }
    deleteSetLabel(item) { return _t("Delete the set %s", item.name); }
    get setPrompt() {
        const edit = this.state.setEdit;
        if (edit.action === "delete_set") return _t("Delete %s? Each plan will keep its questions.", edit.name);
        if (edit.action === "apply_set") {
            return edit.hidden === 1 ? _t("1 answered question will be hidden. Its answer is kept.")
                : _t("%s answered questions will be hidden. Their answers are kept.", edit.hidden);
        }
        return edit.action === "save_set" ? _t("Name for the new set") : _t("New name for %s", edit.original);
    }
    editSet(action, item = {}) {
        this.state.setNotice = "";
        this.state.setEdit = { action, id: item.id || false, name: item.name || "", original: item.name,
            hidden: item.hidden, naming: ["save_set", "rename_set"].includes(action) };
    }
    async chooseSet(item) {
        if (item.hidden) this.editSet("apply_set", item);
        else await this.saveSet({ action: "apply_set", id: item.id });
    }
    async saveSet(edit) {
        if (!await this.change(edit.action, edit.id, edit.naming ? edit.name : edit.hidden || false)) {
            if (edit.naming && this.state.setEdit === edit && this.state.error) {
                this.state.setEdit = { ...edit, error: this.state.error };
                this.state.error = "";
            }
            return;
        }
        const pending = this.state.plan.confirm_set;
        if (pending) {
            this.editSet("apply_set", this.state.plan.sets.find(item => item.id === pending.id));
            return;
        }
        this.state.setEdit = null;
        if (edit.action === "apply_set") {
            const item = this.state.plan.sets.find(entry => entry.id === edit.id);
            const count = item.questions === 1 ? _t("1 question") : _t("%s questions", item.questions);
            const topics = item.topics === 1 ? _t("1 topic") : _t("%s topics", item.topics);
            this.showTopic(this.current?.id);
            this.state.setNotice = _t("%s is in use: %s in %s.", item.name, count, topics);
            this.state.sheet = null;
        }
    }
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
            this.notify.add(this.state.plan.already_sent
                ? _t("Everyone here is already invited. To invite someone again, press New sign-in link next to their name.")
                : _t("Invitations are ready to send by email."), { type: this.state.plan.already_sent ? "info" : "success" });
        }
    }
    linkLabel(person) { return _t("New sign-in link for %s", person.name); }
    async newLink(person) { await this.load("new_sign_in_link", [person.id]); }
    async copyLink() {
        try {
            await navigator.clipboard.writeText(this.state.plan.new_link.url);
            this.notify.add(_t("Link copied."), { type: "success" });
        } catch {
            this.notify.add(_t("We could not copy the link. Select it and copy it yourself."), { type: "warning" });
        }
    }
    setAll(key, event) {
        this.state[key] = Object.fromEntries(this.questions.map(q => [q.id, event.target.checked]));
    }
    toggle(key, id) { this.state[key][id] = !this.state[key][id]; }
}
registry.category("actions").add("pb_client_setup.plan", SetupPlan);

class PayReviewAction extends Component {
    static props = ["*"];
    static components = { LazyComponent };
    static template = xml`<LazyComponent Component="'pb_client_setup.pay_review'"
        bundle="'pb_client_setup.assets_pay_review'" props="props"/>`;
}
registry.category("actions").add("pb_client_setup.pay_review", PayReviewAction);
