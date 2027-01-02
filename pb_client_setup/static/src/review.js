/** @odoo-module **/
import { Component, onMounted, onWillStart, useEffect, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { gsIcon } from "@pb_guided_studio/js/icons";

import { payaiSubmit } from "./plan";

export class SetupReview extends Component {
    payaiSubmit = payaiSubmit;
    static template = "pb_client_setup.Review";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.notify = useService("notification");
        this.action = useService("action");
        this.title = useService("title");
        onMounted(() => queueMicrotask(() => this.title.setParts({ action: _t("Settings from the set-up") })));
        this.state = useState({ data: null, clientOnly: false, checked: [], count: 40, todos: 40, busy: false, error: "", selected: null, edit: null, asIs: false, returnReason: "", acknowledged: [], shared: {}, people: {}, matches: {}, queries: {}, checkError: "", errorArea: "", example: {}, result: "", employees: [], search: "", searched: false });
        this.pageBar = useRef("pageBar");
        this.password = useRef("password");
        this.progress = useRef("progress");
        const result = useRef("resultStatus");
        useEffect(() => {
            if (!this.state.focusResult || !result.el) return;
            this.focusInReview(result.el);
            this.state.focusResult = false;
        }, () => [this.state.focusResult]);
        useEffect(() => {
            const header = this.pageBar.el;
            const measure = () => header.parentElement.style.setProperty("--cs-answer-top",
                getComputedStyle(header).position === "sticky" ? header.getBoundingClientRect().height + "px" : "0px");
            const observer = new ResizeObserver(measure);
            observer.observe(header);
            measure();
            return () => observer.disconnect();
        }, () => []);
        const reviewError = useRef("reviewError");
        useEffect(() => {
            if (this.state.error) this.focusInReview(reviewError.el);
        }, () => [this.state.error]);
        this.exampleError = useRef("exampleError");
        this.searchError = useRef("searchError");
        this.actionError = useRef("actionError");
        useEffect(() => {
            if (this.state.checkError) {
                const target = {example: this.exampleError, search: this.searchError, action: this.actionError}[this.state.errorArea];
                if (target?.el) this.focusInReview(target.el);
                else {
                    this.state.error = this.state.checkError;
                    this.state.checkError = "";
                }
            }
        }, () => [this.state.checkError, this.state.errorArea]);
        onWillStart(() => this.load());
    }

    // Keep the app shell still. Reveal only the part hidden by the sticky
    // header or the bottom of the review, with room for the focus outline.
    focusInReview(target) {
        const review = this.pageBar.el?.parentElement;
        if (!target || !review?.contains(target)) return;
        target.focus({preventScroll: true});
        if (target.getAttribute("role") === "alert") {
            target.scrollIntoView({block: "nearest", inline: "nearest"});
        }
        const headerHeight = parseFloat(getComputedStyle(review).getPropertyValue("--cs-answer-top")) || 0;
        const start = review.getBoundingClientRect().top + review.clientTop;
        const top = start + headerHeight + 8;
        const bottom = start + review.clientHeight - 8;
        const rect = target.getBoundingClientRect();
        if (rect.top < top || rect.height > bottom - top) {
            review.scrollTop += rect.top - top;
        } else if (rect.bottom > bottom) {
            review.scrollTop += rect.bottom - bottom;
        }
    }

    icon = gsIcon;
    get progressLabel() {
        return _t("%s of %s questions are in use", this.state.data.in_use ?? this.rows("updated").length, this.state.data.total);
    }
    get readOnly() {
        return !this.state.data.admin || this.state.data.live;
    }
    get locked() {
        return this.state.busy || this.readOnly;
    }
    rows(kind) {
        return this.state.data.rows.filter(row => row.kind === kind);
    }
    toggleClientFilter() {
        this.state.clientOnly = !this.state.clientOnly;
        this.state.count = 40;
    }
    get settings() {
        if (this.state.clientOnly) return this.state.data.rows.filter(row => row.client_application);
        return this.state.data.rows.filter(row => !["ask", "todo"].includes(row.kind) && !(row.pack && row.kind === "draft"));
    }
    get packDrafts() {
        return this.rows("draft").filter(row => row.pack);
    }
    get keptRoutes() {
        return (this.state.data.later || []).filter(item => item.kept_route);
    }
    get keptLabel() {
        return _t("%s requests: no change", this.keptRoutes.length);
    }
    get notices() {
        return (this.state.data.later || []).filter(item => !item.kept_route);
    }
    canSelect(row) {
        return !row.read_only && !row.individual_only &&
            !(row.setup_form && (row.blocked || row.confirmations?.length));
    }
    get selectable() {
        return [...this.rows("set"), ...this.packDrafts].filter(row => this.canSelect(row));
    }
    get canStartChecks() {
        const ready = this.rows("set").some(row => row.individual_only) || this.selectable.some(row => !row.blocked && !row.confirmations?.length);
        return !ready && this.rows("updated").length && !this.state.data.live;
    }
    get batchLabel() {
        const result = this.state.data.batch_summary;
        if (!result) return "";
        const messages = [_t("%s saved, %s not saved", result.saved, result.not_saved)];
        const ticks = this.packDrafts.filter(row => row.batch_reason && !row.blocked && row.confirmations?.length);
        if (ticks.length) {
            messages.push(ticks.length === 1 ? _t("1 needs your tick first.") : _t("%s need your tick first.", ticks.length));
        }
        const tickReasons = new Set(ticks.map(row => row.batch_reason));
        for (const item of this.state.data.batch_skipped || []) {
            if (!tickReasons.has(item.reason) && !messages.includes(item.reason)) messages.push(item.reason);
        }
        return messages.join(" · ");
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
    async openTarget(action, context, current = false) {
        try {
            if (current) {
                return await this.action.doAction(action, context ? {additionalContext: context} : {});
            }
            // A new tab needs the destination step before the action is serialized.
            const target = await this.action.loadAction(action, context);
            return await this.action.doAction(target, { newWindow: true });
        } catch {
            const message = _t("We could not open that page. Check your access in Settings.");
            if (this.state.data?.rows.some(row => row.id === this.state.selected && row.pack)) {
                this.showCheckError(message, "action");
            } else {
                this.state.error = message;
            }
        }
    }
    openRequest(id) {
        return this.openTarget("pb_approval_config.action_pb_approval_inbox", { pb_focus: "request:" + id });
    }
    hasWorkforceSettings() {
        return registry.category("actions").contains("pb_workforce") &&
            registry.category("pb_mission_lens").contains("workspace_settings");
    }
    open(row) {
        // Keep the destination and its menu together in the current window.
        const name = row.link.label;
        if (row.link.direct) return this.openTarget(row.link.direct, null, true);
        if (row.link.settings_step || row.link.expense_step) {
            // WorkspaceSettings checks the remembered step against the
            // cards this user can open. Its storage belongs to this tab.
            const menu = row.link.settings_menu || "expenses";
            try {
                window.sessionStorage.setItem(`pbst.ws.${menu}.step`, row.link.settings_step || row.link.expense_step);
            } catch { /* The button also names the item for private browsing. */ }
            return this.openTarget(row.link.action, row.link.context, true);
        }
        if (row.link.context?.config_id || row.link.context?.pb_config || row.pack === "pay_change_alert" || row.pack === "site_brand" || row.settings_note || this.companyAnswer(row)) {
            return this.openTarget(row.link.action, row.link.context, true);
        }
        if (row.pack === "overtime_rules") {
            return this.openTarget({type: "ir.actions.client", tag: "pb_work_rules", name}, null, true);
        }
        if (row.pack === "self_service_time") {
            // Without the Workforce settings menu this card stays in the main Settings hub.
            if (!this.hasWorkforceSettings()) {
                return this.openTarget("pb_settings.action_pb_settings_hub", {pb_lens: "employee_self_service"}, true);
            }
            return this.openTarget("pb_mission.action_pb_workforce", {
                pb_shell_lens: "workspace_settings", pb_settings_step: "employee_self_service/employee_self_service",
            }, true);
        }
        if (row.pack === "hours_for_pay") {
            return this.openTarget("pb_settings.action_pb_settings_hub", {pb_lens: "attendance_approvals"}, true);
        }
        if (row.pack === "workforce_menu") {
            return this.openTarget("pb_workforce_setup.action_setup_studio", {pb_wfs_menu: true}, true);
        }
        // A new tab can lose the requested section and show the last one used.
        return this.openTarget(row.link.action, row.link.context, Boolean(row.link.context?.pb_lens));
    }
    receiveReview(data) {
        if (data.error) {
            this.select(null);
            this.state.data = null;
            this.state.error = data.error;
            return false;
        }
        this.state.data = data;
        return true;
    }
    async checkDraft(row) {
        if (this.state.busy) return;
        this.select(row);
        this.state.busy = true;
        try {
            if (!this.receiveReview(await this.orm.call("pb.cs.plan", "review_settings", [row.id]))) return;
            this.state.checked = this.state.checked.filter(id => this.selectable.some(item => item.id === id));
            const refreshed = this.state.data.rows.find(item => item.id === row.id);
            this.state.example = this.exampleDefaults(refreshed);
            if (this.state.data.manager) {
                if (refreshed && !refreshed.team && !refreshed.waiting_confirmation && refreshed.kind === "draft") this.state.focusResult = true;
                else this.select(null);
            }
        } catch (error) {
            if (this.state.data.manager) {
                this.select(null);
                this.state.error = _t("The Payobook team needs to help with this one.");
            } else {
                this.showCheckError(this.errorText(error), "action");
            }
        } finally {
            this.state.busy = false;
        }
    }
    async useAnswer(row) {
        if (this.state.busy || !row.token || this.confirmationsIncomplete(row)) return;
        const input = this.password.el;
        if (input && !input.reportValidity()) return;
        this.state.busy = true;
        this.state.checkError = "";
        const ticks = row.confirmations.map(item => item.code);
        const password = input?.value || null;
        if (input) input.value = "";
        try {
            const result = await this.orm.call("pb.cs.plan", "use_answer",
                [row.id, row.revision, ticks, row.token], {password});
            if (!result.saved) {
                if (result.password) {
                    this.state.data.password = true;
                    this.showCheckError(result.error, "action");
                } else {
                    this.select(null);
                    this.state.error = result.error;
                    if (result.stopped) this.state.data = null;
                }
                return;
            }
            this.select(null);
            if (!this.receiveReview(await this.orm.call("pb.cs.plan", "review_settings", []))) return;
            requestAnimationFrame(() => this.focusInReview(this.progress.el));
        } catch {
            this.select(null);
            this.state.error = _t("Reload to check whether this was saved.");
        } finally {
            this.state.busy = false;
        }
    }
    companyAnswer(row) {
        return row.setup_form || ["company_details", "joiner_note", "job_levels", "cost_centres", "people_scope",
            "claim_payment", "claim_over_limit", "claim_year_limits", "trip_cost_types"].includes(row.pack);
    }
    timePack(row) {
        return this.companyAnswer(row) || ["rule_shifts", "rule_clock_window", "rule_night", "rule_rates", "overtime_rules", "ot_limits",
            "clock_extra_hours", "clock_handling", "self_service_time", "workforce_menu", "hours_for_pay",
            "work_weeks", "repeating_roster", "days_off", "shift_cover", "schedule_budget",
            "week_people", "late_groups", "tax_year_start", "normal_days", "pay_month_dates",
            "pay_change_alert", "other_name_account"].includes(row.pack);
    }
    readBackLines(row) {
        const saved = row.comparison_after_lines || row.read_back;
        const current = row.comparison_current_lines || row.current_lines;
        // Keep the timestamp and show only saved values that now differ from the table.
        if (!current || (row.pack !== "pay_month_dates" && !this.companyAnswer(row))) return saved;
        return saved.filter(([label, value], index) =>
            label !== current[index]?.[0] || value !== current[index]?.[1]);
    }
    comparison(row) {
        if (row.read_only && (this.companyAnswer(row) || ["payday", "pay_closing_day"].includes(row.pack)) && !row.before_lines?.length) {
            return [{label: row.name || row.question_name, before: _t("You need permission to see this setting."),
                after: row.summary || row.text, changed: true}];
        }
        const beforeValue = value => value == null || value === "" ? _t("Not set yet") : value;
        const before = row.comparison_before_lines || row.before_lines || [];
        const current = row.comparison_current_lines || row.current_lines;
        const after = (row.kind === "updated" ? current : null) || row.comparison_after_lines || row.after_lines || [];
        if (row.kind === "updated" && row.already) return after.map(([label, text]) => ({label, after: text}));
        if (this.state.asIs && row.kind !== "updated") return (current || before).map(([label, text]) => ({label, before: beforeValue(text)}));
        if (["week_people", "late_groups"].includes(row.pack) && row.comparison_before_lines) {
            return after.map(([label, text], i) => ({label, before: beforeValue(before[i]?.[1]), after: text,
                changed: before[i]?.[1] !== text}));
        }
        const remaining = before.map(([label, text]) => ({label, before: text}));
        const rows = after.map(([label, text], i) => {
            const index = remaining.findIndex(item => item.label === label && item.before === text);
            const match = index < 0 ? remaining.findIndex(item => item.label === label) : index;
            const prior = match < 0 ? {} : remaining.splice(match, 1)[0];
            return {label, before: beforeValue(prior.before), after: text,
                changed: !row.unchanged?.includes(i) && prior.before !== text};
        });
        return [...rows, ...remaining.map(item => ({...item, before: beforeValue(item.before), changed: true,
            after: row.pack === "joining_list" ? _t("Removed") : undefined}))];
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
    matchesFor(row, person) {
        const results = this.state.matches[person.index];
        if (results || !this.timePack(row)) return results || row.person_choices || [];
        const name = person.name.trim().toLocaleLowerCase();
        const exact = item => item.name.toLocaleLowerCase() === name;
        return [...(row.person_choices || [])].sort((a, b) => Number(exact(b)) - Number(exact(a)));
    }
    async findPerson(row, index) {
        if (this.locked) return;
        this.state.busy = true;
        this.state.checkError = "";
        try {
            const data = await this.orm.call("pb.cs.plan", "review_settings", [row.id, this.state.queries[index] || ""]);
            if (data.token !== this.state.data.token) {
                this.showCheckError(_t("These answers have changed. Open the review again."), "action");
                return;
            }
            this.state.matches[index] = data.rows.find(item => item.id === row.id)?.person_choices || [];
            this.state.people[index] = "";
        } catch (error) {
            this.showCheckError(this.errorText(error), "action");
        } finally {
            this.state.busy = false;
        }
    }
    resolvePeople(row) {
        const ids = row.people_to_choose.map(item => Number(this.state.people[item.index]));
        if (ids.every(Boolean)) return this.load("resolve_people", row.id, ids);
    }
    holderRow(row) {
        return this.state.data.rows.find(item => item.question === row.holders_question && item.pack === "approval_holders");
    }
    async openHolders(row) {
        const target = this.holderRow(row);
        this.state.count = Math.max(this.state.count, this.settings.indexOf(target) + 1);
        await this.checkDraft(target);
        requestAnimationFrame(() => {
            this.focusInReview(this.pageBar.el?.parentElement?.querySelector(".cs-draft-check button"));
        });
    }
    // Only the engine's single-person tick may travel. Bind it to the
    // reviewed version of each row, never to its position in the list.
    singleWarning(row) {
        if (row?.kind !== "draft" || row.pack !== "approval_route" || row.money || row.blocked) return;
        return row.confirmations?.find(w => w.code === "single_person");
    }
    sameWarningRows(row) {
        const warning = this.singleWarning(row);
        return warning?.message ? this.packDrafts.filter(item => this.singleWarning(item)?.message === warning.message) : [];
    }
    warningKey(row) {
        return JSON.stringify([row.revision, row.revision_key, row.before_lines, row.value, row.confirmations]);
    }
    acknowledged(row, index) {
        return (row.id === this.state.selected && this.state.acknowledged.includes(index)) ||
            (this.singleWarning(row) === row.confirmations[index] &&
            this.state.shared[row.id] === this.warningKey(row));
    }
    shareWarning(row) {
        if (this.locked) return;
        for (const item of this.sameWarningRows(row)) this.state.shared[item.id] = this.warningKey(item);
    }
    toggleAcknowledgement(index, checked) {
        const row = this.state.data.rows.find(item => item.id === this.state.selected);
        if (!checked && row && this.singleWarning(row) === row.confirmations[index]) delete this.state.shared[row.id];
        this.state.acknowledged = checked ? [...this.state.acknowledged, index] : this.state.acknowledged.filter(i => i !== index);
    }
    confirmationsIncomplete(row) {
        return (row.confirmations || []).some((_warning, index) => !this.acknowledged(row, index));
    }
    saveDraft(row, action) {
        if (this.confirmationsIncomplete(row)) return;
        const codes = (row.confirmations || []).map(warning => warning.code);
        return this.load(action, row.id, codes.length ? {confirm: codes} : null);
    }
    select(row) {
        if (this.password?.el) this.password.el.value = "";
        this.state.returnReason = "";
        this.state.focusResult = false;
        this.state.selected = row?.id || null;
        this.state.edit = null;
        this.state.asIs = false;
        this.state.acknowledged = [];
        this.state.people = {};
        this.state.matches = {};
        this.state.queries = {};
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
    async undoStartFile(file) {
        if (this.state.busy || !window.confirm(_t("Remove the records created by %s and restore the earlier details?", file.name))) return;
        this.state.busy = true;
        try {
            await this.orm.call("pb.cs.plan", "start_pack_action", [file.id, file.revision, "undo"], {
                context: { allowed_company_ids: [file.company_id] },
            });
        } catch (error) {
            this.state.error = this.errorText(error);
            return;
        } finally {
            this.state.busy = false;
        }
        await this.load();
    }
    async load(action, id = false, value = null) {
        if (this.state.busy) return;
        this.state.busy = true;
        this.state.error = "";
        this.state.checkError = "";
        const checkAction = this.state.selected === id && ["apply", "undo", "send_back", "resolve_people", "rematch_people"].includes(action);
        try {
            const args = action ? [this.state.data.token, action, id, value] : [];
            if (!this.receiveReview(await this.orm.call("pb.cs.plan", action ? "change_review" : "review_settings", args))) return;
            this.state.checked = [];
            for (const key of Object.keys(this.state.shared)) {
                const draft = this.packDrafts.find(item => item.id === Number(key));
                if (!draft || this.warningKey(draft) !== this.state.shared[key]) delete this.state.shared[key];
            }
            const row = this.state.data.rows.find(item => item.id === id);
            this.select(row?.pack && ["apply", "undo", "resolve_people", "rematch_people"].includes(action) ? row : null);
            if (row?.pack && !row.save_failed && ((action === "apply" && row.kind === "updated") ||
                (action === "undo" && row.undone))) {
                this.state.focusResult = true;
            }
            if (["rematch_people", "undo"].includes(action) && row?.people_to_choose) {
                for (const person of row.people_to_choose) {
                    if (person.selected) this.state.people[person.index] = String(person.selected);
                }
            }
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
