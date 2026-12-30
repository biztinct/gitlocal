/** @odoo-module **/

import { Component, useState, onWillStart, markup } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";

const IC = {
    upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    alert: '<path d="m21.7 18-8-14a2 2 0 0 0-3.4 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3Z"/><path d="M12 9v4M12 17h.01"/>',
    arrow: '<path d="M5 12h14M12 5l7 7-7 7"/>',
    back: '<path d="M19 12H5M12 19l-7-7 7-7"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/>',
    receipt: '<path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1Z"/><path d="M12 17.5v-11"/>',
    file: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    // PSCHEME P2b — the "other pay scheme of their own" line (Lucide layers)
    layers: '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>',
};
const STEPS = [_t("Source & file"), _t("Review & match"), _t("Validate"), _t("Commit")];
const LINE_CLS = { matched: "ok", validated: "ok", processed: "ok", new: "new", unmatched: "warn", error: "err", draft: "muted" };
const LINE_LABEL = { matched: _t("Matched"), validated: _t("Validated"), processed: _t("Processed"), unmatched: _t("Unmatched"), error: _t("Error"), draft: _t("Pending") };

export class ImportWizard extends Component {
    static template = "pb_import_wizard.ImportWizard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notif = useService("notification");
        this.state = useState({
            step: 1, loading: false, busyMsg: "", loadDenied: false,
            defaults: null,
            form: { name: "", source_type: "excel", formula_config_id: "", connector_id: "",
                    date_from: "", date_to: "", std_days: "", file_b64: "", file_name: "", period: "" },
            summary: null, commitFailed: false,
            match: { lineId: null, term: "", results: [] },
        });
        // RUNSRC B3 — flipped the moment the user types their own standard
        // working days, and never flipped back. Not in `state`: it changes
        // nothing on screen, it only stops us overwriting them.
        this.stdDaysTouched = false;
        // JOURNEY J2 — the doors that were already scoped stay scoped.
        //
        // Every legacy import door now lands here, and four of them knew
        // something when they were pressed: the scheme whose form you were on,
        // the connection whose cockpit you were in, whether a file or a pull is
        // meant. Landing on "the first scheme alphabetically" would have made
        // consolidation a downgrade for exactly the users who had a shortcut.
        // Read once from the arrival context and never written back — the
        // arrival protocol every cockpit in this product follows. Anything the
        // context names that this user cannot have is simply not applied, and
        // the picker below shows what they did get.
        const ctx = (this.props.action && this.props.action.context) || {};
        this.arrival = {
            config: Number(ctx.default_formula_config_id) || 0,
            connector: Number(ctx.default_connector_id) || 0,
            source: ["excel", "connector", "api_data_store", "manual"]
                .includes(ctx.default_source_type) ? ctx.default_source_type : "",
        };
        onWillStart(async () => {
            const d = await this.orm.call("pb.import.wizard", "get_defaults", []);
            this.state.defaults = d;
            this.state.form.name = d.name;
            const pick = (list, asked) =>
                (asked && (list || []).some((x) => x.id === asked) ? asked
                    : ((list || []).length ? list[0].id : 0));
            const cfg = pick(d.configs, this.arrival.config);
            const con = pick(d.connectors, this.arrival.connector);
            if (cfg) this.state.form.formula_config_id = String(cfg);
            if (con) this.state.form.connector_id = String(con);
            if (this.arrival.source) this.state.form.source_type = this.arrival.source;
            // RUNSRC B3 — the box arrives showing this month's Mon-Fri count
            // rather than empty, so the default is visible and adjustable
            // instead of being a thing you have to know about. The DATES are
            // deliberately left exactly as they were: seeding those would
            // change what a load resolves, and this box alone never can.
            const cur = (d.periods || []).find((p) => p.id === "current");
            if (cur && cur.std_days !== "" && cur.std_days !== undefined) {
                this.state.form.std_days = String(cur.std_days);
            }
        });
    }

    ic(n, s = 16) { return markup(`<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${IC[n] || IC.check}</svg>`); }
    get steps() { return STEPS; }

    // Review / validate figures as one quiet line: grey at zero, rose only
    // for rows that need attention.
    get reviewGlance() {
        const m = this.state.summary || {};
        return [
            { key: "rows", n: m.total_lines || 0, label: _t("Rows loaded"), tone: "" },
            { key: "matched", n: m.matched || 0, label: _t("Matched"), tone: "" },
            { key: "new", n: m.new || 0, label: _t("New employees"), tone: "" },
            { key: "errors", n: m.errors || 0, label: _t("Need attention"), tone: m.errors ? "rose" : "" },
        ];
    }
    get validateGlance() {
        const m = this.state.summary || {};
        return [
            { key: "valid", n: m.matched || 0, label: _t("Valid"), tone: m.matched ? "green" : "" },
            { key: "errors", n: m.errors || 0, label: _t("Errors"), tone: m.errors ? "rose" : "" },
        ];
    }
    lineCls(s) { return LINE_CLS[s] || "muted"; }
    lineLabel(l) { return l.is_new ? "New employee" : (LINE_LABEL[l.state] || l.state); }

    onField(f, ev) {
        this.state.form[f] = ev.target.value;
        // RUNSRC B3 — once somebody has typed their own standard working days,
        // nothing may quietly put it back. A holiday month set to 20 that
        // snapped back to 22 because a date was nudged would be the exact bug
        // this feature exists to remove.
        if (f === "std_days") { this.stdDaysTouched = true; }
        if (f === "date_from" || f === "date_to") { this._suggestStdDays(); }
    }
    setSource(id) { this.state.form.source_type = id; }

    // The Mon-Fri count of the typed period, offered only while the user has
    // not said otherwise. The authoritative definition lives in pay_period.py;
    // this is the same arithmetic for the box the user is looking at, and the
    // backend recomputes it anyway when the box is left blank.
    _suggestStdDays() {
        if (this.stdDaysTouched) { return; }
        const a = this.state.form.date_from, b = this.state.form.date_to;
        if (!a || !b) { return; }
        const start = new Date(a + "T00:00:00"), end = new Date(b + "T00:00:00");
        if (isNaN(start) || isNaN(end) || end < start) { return; }
        const total = Math.round((end - start) / 86400000) + 1;
        const weeks = Math.floor(total / 7), rest = total % 7;
        // JS Sunday is 0; shift so Monday is 0, matching Python's weekday().
        const first = (start.getDay() + 6) % 7;
        let days = weeks * 5;
        for (let i = 0; i < rest; i++) { if ((first + i) % 7 < 5) { days += 1; } }
        this.state.form.std_days = String(days);
    }

    // period preset chips — fill the date inputs (mirrors the native form)
    applyPeriod(p) {
        this.state.form.period = p.id;
        if (p.id !== "custom") {
            this.state.form.date_from = p.date_from;
            this.state.form.date_to = p.date_to;
            if (!this.stdDaysTouched) {
                this.state.form.std_days = p.std_days === "" ? "" : String(p.std_days);
            }
        }
    }

    // ---- inline manual match (validate step) ----
    openMatch(lineId) {
        const m = this.state.match;
        m.lineId = m.lineId === lineId ? null : lineId;
        m.term = ""; m.results = [];
        if (m.lineId) this._searchEmp("");
    }
    async onMatchSearch(ev) {
        this.state.match.term = ev.target.value;
        await this._searchEmp(ev.target.value);
    }
    async _searchEmp(term) {
        try {
            this.state.match.results = await this.orm.call(
                "pb.import.wizard", "search_employees", [term, 12]);
        } catch (e) {
            this.state.match.results = [];
        }
    }
    async pickEmployee(empId) {
        const lineId = this.state.match.lineId;
        if (!lineId) return;
        this.state.summary = await this.orm.call(
            "pb.import.wizard", "match_line", [lineId, empId, false]);
        this.state.match.lineId = null; this.state.match.results = [];
    }
    async markNewEmployee(lineId) {
        this.state.summary = await this.orm.call(
            "pb.import.wizard", "match_line", [lineId, false, true]);
        this.state.match.lineId = null; this.state.match.results = [];
    }
    onFile(ev) {
        const f = ev.target.files && ev.target.files[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = () => {
            this.state.form.file_b64 = String(reader.result).split(",")[1] || "";
            this.state.form.file_name = f.name;
        };
        reader.readAsDataURL(f);
    }

    get canLoad() {
        const f = this.state.form;
        if (!f.formula_config_id) return false;
        if (f.source_type === "excel") return !!f.file_b64;
        if (f.source_type === "connector" || f.source_type === "api_data_store") return !!f.connector_id;
        return false;
    }

    async _run(method, args, msg, nextStep) {
        this.state.loadDenied = false;
        this.state.loading = true; this.state.busyMsg = msg;
        try {
            const res = await this.orm.call("pb.import.wizard", method, args);
            this.state.summary = res;
            if (res && res.error) this.notif.add(res.error, { type: "warning" });
            // A refused submission must not show "Import complete". Earlier
            // review steps still need to show the rows that failed validation.
            if (nextStep && !(nextStep === 4 && res?.error)) this.state.step = nextStep;
        } catch (e) {
            if (method === "create_and_load" && /(^|\.)(AccessError|AccessDenied)$/.test(e?.data?.name)) {
                this.state.loadDenied = true;
                return;
            }
            if (nextStep === 4) {
                // The response may have been lost after the server saved it.
                this.state.commitFailed = true;
                return;
            }
            this.notif.add((e && e.message && e.message.toString()) || _t("Step failed."), { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }

    toReview() {
        if (!this.canLoad) return;
        return this._run("create_and_load", [this.state.form], "Loading file and matching employees…", 2);
    }
    toValidate() {
        return this._run("do_validate", [this.state.summary.batch_id], "Validating rows…", 3);
    }
    /** What the commit button says, so a press never surprises anybody. */
    get commitLabel() {
        return this.state.summary?.commit_label || "Commit import";
    }
    startAgain() {
        if (this.state.loading) return;
        this.state.step = 1;
        this.state.summary = null;
        this.state.commitFailed = false;
        this.state.match = { lineId: null, term: "", results: [] };
        this.state.form.file_b64 = "";
        this.state.form.file_name = "";
    }
    commit() {
        if (this.state.loading || this.state.commitFailed) return;
        return this._run("do_process", [this.state.summary.batch_id], _t("Saving pay data…"), 4);
    }
    async fixLine(id, op) {
        const res = await this.orm.call("pb.import.wizard", "fix_line", [id, op]);
        this.state.summary = res;
    }

    // derived line buckets for step 3
    get errorLines() { return (this.state.summary?.lines || []).filter(l => l.state === "error" || l.state === "unmatched"); }

    back() { if (this.state.step > 1) this.state.step -= 1; }
    openRun() {
        const id = this.state.summary?.payslip_run_id;
        if (id) this.action.doAction({ type: "ir.actions.act_window", res_model: "hr.payslip.run", res_id: id, views: [[false, "form"]], target: "current" });
    }
    openBatch() {
        const id = this.state.summary?.batch_id;
        if (id) this.action.doAction({ type: "ir.actions.act_window", res_model: "hr.payroll.import.batch", res_id: id, views: [[false, "form"]], target: "current" });
    }
    close() { this.action.doAction("pb_import.action_pb_import", { clearBreadcrumbs: true }); }
}

registry.category("actions").add("pb_import_wizard", ImportWizard);
