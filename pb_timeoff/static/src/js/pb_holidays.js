/** @odoo-module **/
/**
 * Public holidays — every company's year, side by side.
 *
 * The hero moment is the sentence at the top: **"Next: Tết on Tue 17 Feb —
 * 12 days away"**, over a year strip and one column per company. That is the
 * question a person actually arrives with; the list underneath is the answer
 * they check afterwards.
 *
 * READ BY EVERYBODY, WRITTEN BY THE HR TEAM. The lens carries no group gate at
 * all (the rail item it joins is Mission Control's), and `pb.holidays` decides
 * what the buttons may do: `can_edit` comes back from the server, so the Add
 * and Paste doors are absent for a reader rather than present and refused
 * (W29/W5).
 *
 * Icons come from the shared `ic()` registry in `pb_import_kit`, never from a
 * module-local map and never an emoji.
 */
import { Component, useState, onWillStart, onWillUpdateProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { PbtoHolidayFix, blockedPayload } from "@pb_timeoff/js/timeoff_fix";

const MODEL = "pb.holidays";

/** "1 day" / "2 days", never "1 day(s)" (R46/R219). */
function counted(n, one, many) {
    return `${n} ${n === 1 ? one : many}`;
}

export class PbHolidays extends Component {
    static template = "pb_timeoff.PbHolidays";
    static components = { PbtoHolidayFix };
    static props = {
        action: { type: Object, optional: true },
        // Mission Control owns the page identity, so `embedded` drops the
        // hero's eyebrow and title and nothing else — the year strip and the
        // two doors are this surface's own and must survive (W17).
        inSettings: { type: Boolean, optional: true },
        embedded: { type: Boolean, optional: true },
        // TIMEOFF2 P4: TIME OFF › Holiday calendar opens THESE dialogs (Add a
        // day, Paste a list, Import calendar) with the country preselected —
        // reused, not rebuilt. `dialogOnly` draws nothing but the dialog;
        // `open` = {mode: "one"|"many"|"import", companyId, country, nonce}.
        dialogOnly: { type: Boolean, optional: true },
        open: { type: Object, optional: true },
        onDone: { type: Function, optional: true },
        onClose: { type: Function, optional: true },
        "*": true,
    };
    static defaultProps = { embedded: false, dialogOnly: false };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");
        this.ic = ic;
        this.requiredLabels = { name: _t("Holiday name"), start: _t("Start date"), dates: _t("Holiday dates") };
        this.state = useState({
            loaded: false,
            view: "year", country: this.props.action?.context?.holiday_country || "", newCal: null, revision: 0, month: new Date().getMonth(), company: "all", workspace: {batches:[],policies:[]},
            importing: null, importBusy: false,
            busy: false,
            data: null,
            year: this.props.open?.year || false,
            // the dialog: null | {mode: "one"|"many", companyId, …}
            dialog: null,
            form: { name: "", date_from: "", date_to: "", lines: "" },
            // TIMEOFF2 P4: what the write will do to leave, counted first
            recount: { loading: false, lines: [], error: "" },
            confirmRemove: null,
            // TIMEOFF2 P7: the system refused a holiday because a request over
            // its days is over its balance — {message, payload, fixed}; and
            // the guided fix opened from it
            blocked: null,
            fix: null,
        });
        this._rcTimer = null;
        this._rcSeq = 0;
        this._openNonce = 0;
        onWillStart(async () => {
            await this.load();
            this._applyOpen(this.props.open);
        });
        onWillUpdateProps((next) => this._applyOpen(next.open));
    }

    /** TIMEOFF2 P4: open one of the dialogs on request (dialog-only mode). */
    _applyOpen(open) {
        if (!open || !open.nonce || open.nonce === this._openNonce) { return; }
        this._openNonce = open.nonce;
        if (open.year) this.state.year = open.year;
        const target = { company_id: open.companyId, country_code: open.country || "",
                         name: open.label || "" };
        if (open.mode === "import") { this.startImport(target); }
        else if (open.mode === "many") { this.openPaste(target); }
        else { this.openOne(target); }
    }
    _finished(changed) {
        if (this.props.dialogOnly) {
            if (changed && this.props.onDone) { this.props.onDone(); }
            else if (this.props.onClose) { this.props.onClose(); }
        }
    }

    async load() {
        this.state.busy = true;
        try {
            const revision = (this._loadRevision || 0) + 1;
            this._loadRevision = revision;
            const data = await this.orm.call(MODEL, "year", [this.state.year]);
            if (revision !== this._loadRevision) return;
            this.state.data = data;
            this.state.year = this.state.data.year;
            if (this.managing) {
                this.state.data.companies = this.state.data.companies.filter(c => this.d.allowed.includes(c.company_id || c.id));
            }
            this.state.revision++;
            if (!this.state.country) this.state.country = this.countries[0]?.country_code || "";
            if (this.canEdit) {
                const workspace = await this.orm.call(MODEL, "import_workspace", [this.state.year]);
                if (revision === this._loadRevision) this.state.workspace = workspace;
            }
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
            this.state.loaded = true;
        }
    }

    // ------------------------------------------------------------- getters
    get d() { return this.state.data || {}; }
    get columns() { return (this.d.companies || []).filter(c => this.state.company === "all" || String(c.company_id || c.id) === this.state.company); }
    /** One option per company (a company can have a column per country). */
    get companyOptions() {
        const seen = new Set();
        const out = [];
        for (const c of this.d.companies || []) {
            const id = c.company_id || c.id;
            if (!seen.has(id)) { seen.add(id); out.push({ id, name: c.company || c.name }); }
        }
        return out;
    }
    /** The countries an import may be for: the selected company's columns. */
    get importCountries() {
        const form = this.state.importing;
        const id = form && String(form.company_id || "");
        return (this.d.companies || []).filter(c => String(c.company_id || c.id) === id && c.country_code);
    }
    get years() { return this.d.years || []; }
    get managing() { return !!(this.props.inSettings || this.props.action?.context?.calendar_setup || this.props.dialogOnly); }
    get canEdit() { if (!this.managing) return false; return !!this.d.can_edit; }
    get countries() {
        return [...new Map((this.d.companies || []).filter(c => c.country_code)
            .map(c => [c.country_code, c])).values()];
    }
    get zones() { return ["UTC", ...Intl.supportedValuesOf("timeZone")]; }
    newCalendar() {
        this.state.newCal = { name: "", code: this.state.country, company: String(this.companyOptions[0]?.id || ""),
            zone: Intl.DateTimeFormat().resolvedOptions().timeZone };
    }
    async saveCalendar() {
        const f = this.state.newCal;
        if (this.state.busy) return;
        this.state.busy = true;
        try {
            await this.orm.call(MODEL, "create_country_calendar", [Number(f.company), f.code, f.name, f.zone]);
            this.state.country = f.code;
            this.state.newCal = null;
            this.state.company = "all";
            this.state.view = "year";
            await this.load();
        } catch (e) { this.notif.add(this._err(e), {type:"danger"}); }
        finally { this.state.busy = false; }
    }
    get standardDates() {
        return this.state.workspace.standards?.[this.state.importing.country] || {};
    }
    async fillDates(previous) {
        const f = this.state.importing;
        const col = this.importCountries.find(c => c.country_code === f.country);
        const taken = date => col?.rows.some(r => r.date <= date && (r.date_to || r.date) >= date);
        const lines = [];
        if (previous) {
            const last = await this.orm.call(MODEL, "year", [this.state.year - 1]);
            const before = last.companies.find(c => c.key === col?.key);
            const shift = d => luxon.DateTime.fromISO(d).plus({years:1}).toISODate();
            for (const r of before?.rows || []) {
                if (!taken(shift(r.date))) lines.push([r.name, shift(r.date), shift(r.date_to || r.date), r.kind || "public"].join(" | "));
            }
        } else {
            for (const [day, name] of Object.entries(this.standardDates)) {
                if (!taken(day)) lines.push([name, day, "", "public"].join(" | "));
            }
        }
        if (!lines.length) return this.notif.add(_t("No new dates to add."), {type:"info"});
        f.lines = lines.join("\n");
        f.source = (previous ? _t("Copied from last year") : _t("National suggestions")) + " · " + f.country + " " + this.state.year;
    }
    async importCsv(ev) {
        const file = ev.target.files[0];
        const f = this.state.importing;
        if (!file || !f || f.lines) return;
        ev.target.value = "";
        try {
            if (file.size > 200000) throw new Error(_t("Choose a CSV file smaller than 200 KB."));
            const lines = [];
            for (const raw of (await file.text()).split(/\r?\n/)) {
                if (!raw.trim()) continue;
                const cells = [];
                let value = "", quoted = false;
                for (let i = 0; i < raw.length; i++) {
                    const ch = raw[i];
                    if (quoted && ch === '"' && raw[i+1] === '"') { value += '"'; i++; }
                    else if (ch === '"') quoted = !quoted;
                    else if (!quoted && ch === ",") { cells.push(value.trim()); value = ""; }
                    else value += ch;
                }
                cells.push(value.trim());
                // A calendar may have been downloaded in another screen language.
                const header = cells.slice(0, 2).map(s => s.trim().toLowerCase()).join(",");
                if (!lines.length && ["name,start", "tên,bắt đầu", "nama,mulai"].includes(header)) continue;
                if (quoted || cells.length < 2 || cells.length > 4 || raw.includes("|")) {
                    throw new Error(_t("Use one row per holiday with name, start, end and type."));
                }
                lines.push(cells.join(" | "));
            }
            f.lines = lines.join("\n");
            f.source = file.name;
        } catch(e) { this.notif.add(this._err(e),{type:"danger"}); }
    }
    restoreBatch(batch) {
        this.startImport(batch);
        this.state.importing.source = _t("Copy of %s", batch.source);
        this.state.importing.lines = batch.rows.filter(r => r.decision === "include")
            .map(r => [r.name,r.date,r.date_to,r.kind].join(" | ")).join("\n");
    }
    downloadYear() {
        const csv = [[_t("Name"), _t("Start"), _t("End"), _t("Type")], ...this.d.companies
            .filter(c => c.country_code === this.state.country)
            .flatMap(c => c.rows.map(r => [r.name,r.date,r.date_to,r.kind]))];
        const quote = s => '"' + String(s || "").replace(/^[=+@\-\t\r]/,"'$&").replaceAll('"','""') + '"';
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([csv.map(r => r.map(quote).join(",")).join("\r\n")], {type:"text/csv"}));
        a.download = _t("Holidays") + "-" + this.state.country + "-" + this.state.year + ".csv";
        a.click();
        URL.revokeObjectURL(a.href);
    }
    /** The screen's views. TIMEOFF2 P4: words through `_t` (an inline list
     *  in the template is never offered for translation); "Compare
     *  calendars" because a column is now a company AND a country of work. */
    get viewTabs() {
        return [
            { key: "year", label: _t("Year view") },
            { key: "month", label: _t("Monthly calendar") },
            { key: "compare", label: _t("Edit calendars") },
            ...(this.canEdit ? [{ key: "imports", label: _t("Review & publish") }] : []),
            ...(this.canEdit ? [{ key: "policies", label: _t("Leave guide") }] : []),
        ];
    }

    get hasStandard() {
        return Object.keys(this.state.workspace.standards?.[this.state.country] || {}).length > 0;
    }
    async openStandard() {
        if (this.state.busy || !this.hasStandard) return;
        const matches = this.d.companies.filter(c => c.country_code === this.state.country);
        const target = matches.find(c => String(c.company_id || c.id) === this.state.company) || matches[0];
        if (!target) return;
        this.startImport(target);
        await this.fillDates(false);
        if (!this.state.importing.lines) this.state.importing = null;
    }

    columnNote(col) {
        if (!col.has_calendar) {
            return _t("This company has no working hours set up yet, so it cannot hold a holiday calendar.");
        }
        if (!col.count) {
            return _t("No days on this calendar for %s yet.", this.state.year);
        }
        return counted(col.count, _t("day off"), _t("days off"));
    }

    // TIMEOFF2 P5 (ruling A25): the month and the weekdays in the reader's
    // language (the web client sets luxon's locale to it)
    get monthLabel() { return luxon.DateTime.local(this.state.year, this.state.month + 1, 1).toFormat("LLLL yyyy"); }
    get weekdays() { return [_t("Mon"), _t("Tue"), _t("Wed"), _t("Thu"), _t("Fri"), _t("Sat"), _t("Sun")]; }
    batchBadge(batch) { return batch.state === "published" ? _t("Published") : _t("In review"); }
    policyBadge(policy) { return policy.reviewed ? _t("HR reviewed") : _t("HR review needed"); }
    get calendarDays() {
        const first = new Date(this.state.year, this.state.month, 1);
        const offset = (first.getDay() + 6) % 7;
        return Array.from({length:42}, (_,index) => {
            const day = new Date(this.state.year, this.state.month, index - offset + 1);
            const iso = `${day.getFullYear()}-${String(day.getMonth()+1).padStart(2,"0")}-${String(day.getDate()).padStart(2,"0")}`;
            const events = this.columns.flatMap(col => col.rows.filter(r => r.date <= iso && (r.date_to || r.date) >= iso).map(r => ({...r,ekey:`${col.key || col.id}-${r.id}`,company:col.name,country:col.country_code})));
            return {iso, day:day.getDate(), current:day.getMonth() === this.state.month, today:iso === this.d.today, events};
        });
    }
    changeMonth(delta) { const date = new Date(this.state.year, this.state.month + delta, 1); this.state.month = date.getMonth(); if (date.getFullYear() !== this.state.year) this.pickYear(date.getFullYear()); }
    startImport(target) {
        const col = target && typeof target === "object" ? target : null;
        const companyId = col ? col.company_id : target;
        const first = this.d.companies.find(c => c.country_code === this.state.country) || this.columns[0] || {};
        this.state.recount = { loading: false, lines: [], error: "" };
        this.state.importing = {company_id:String(companyId || first.company_id || first.id || ""),
                                country: (col && col.country_code) || first.country_code || "",
                                source:"",lines:"",batch:null,ack:false};
    }
    async prepareImport(useSource=false) {
        const form = this.state.importing; if (this.state.importBusy) return;
        this.state.importBusy = true;
        try {
            const source = useSource ? _t("Supplied 2026 workbook · country sheets") : form.source;
            form.batch = await this.orm.call(MODEL, "prepare_import",
                [Number(form.company_id), this.state.year, source, form.lines, useSource],
                {country: form.country || false});
            form.batch.company_id = Number(form.company_id);
            form.expected = JSON.parse(JSON.stringify(form.batch.rows));
            this.importRecount();
        } catch(e) { this.notif.add(this._err(e),{type:"danger"}); }
        finally { this.state.importBusy = false; }
    }
    openBatch(batch) {
        this.state.recount = { loading: false, lines: [], error: "" };
        this.state.importing = {batch:JSON.parse(JSON.stringify(batch)), expected:batch.rows, ack:false};
        if (batch.state !== "published" && this.canEdit) { this.importRecount(); }
    }
    /** TIMEOFF2 P4: before publishing, what it does to leave (the rows
     *  still marked Include, on the version's country). */
    importRecount() {
        const form = this.state.importing;
        if (!form || !form.batch || !form.batch.id) { return; }
        const lines = (form.batch.rows || []).filter(r => r.decision === "include")
            .map(r => `${r.name} | ${r.date} | ${r.date_to || r.date}`).join("\n");
        const companyId = form.batch.company_id || Number(form.company_id) || 0;
        this._recount({ company: companyId, country: form.batch.country_code || false, lines_text: lines || false });
    }
    get importReady() {
        const form = this.state.importing;
        return !!(form?.batch && !form.edit && form.ack && !this.state.recount.loading
            && !this.state.recount.error && form.batch.rows.every(r => r.decision !== "review")
            && form.batch.rows.some(r => r.decision === "include"));
    }
    editImportRow(row) {
        const form = this.state.importing;
        form.edit = { id: row.id, name: row.name, date: row.date, kind: row.kind,
                      date_to: row.date_to === row.date ? "" : row.date_to };
        form.error = "";
    }
    importDecisionChanged() {
        this.state.importing.ack = false;
        this.state.blocked = null;
        this.importRecount();
    }
    async saveImport(publish=false) {
        const form = this.state.importing;
        if (this.state.importBusy || (publish && !this.importReady)) return;
        this.state.importBusy = true;
        form.error = "";
        try {
            const decisions = Object.fromEntries(form.batch.rows.map(r => [String(r.id), r.decision]));
            const saved = await this.orm.call(MODEL, "resolve_import", [form.batch.id, decisions],
                { edit: form.edit || null, expected: form.expected });
            form.expected = saved.rows;
            if (form.edit) {
                form.batch.rows = JSON.parse(JSON.stringify(saved.rows));
                form.edit = null;
                this.importDecisionChanged();
                this.notif.add(_t("Draft saved. Publish when you have checked the dates."), {type: "success"});
                return;
            }
            if (publish) { const result=await this.orm.call(MODEL,"publish_import",[form.batch.id]); this.notif.add(_t("%s holidays published to the calendar.", result.added),{type:"success"}); }
            else this.notif.add(_t("Review decisions saved. The calendar has not changed."),{type:"success"});
            this.state.importing=null;this.state.blocked=null;await this.load();
            this._finished(publish);
        } catch (e) {
            if (form.edit) form.error = this._err(e);
            else if (!this._blocked(e)) this.notif.add(this._err(e), {type:"danger"});
        } finally { this.state.importBusy = false; }
    }
    async editPolicies() { try {await this.action.doAction(await this.orm.call(MODEL,"policy_action",[]));} catch(e) {this.notif.add(this._err(e),{type:"danger"});} }

    // -------------------------------------------------------------- year
    pickYear(year) {
        if (year === this.state.year) { return; }
        this.state.year = year;
        this.load();
    }

    // ------------------------------------------------------------ dialogs
    /** TIMEOFF2 P4: a column is a company AND a country of work. */
    _target(col) {
        const c = col && typeof col === "object" ? col : (this.columns.find(x => x.id === col) || {});
        return { companyId: c.company_id || c.id, country: c.country_code || "", label: c.name || "" };
    }
    editDay(row, col) {
        this.openOne(col);
        this.state.form = {id:row.id, name:row.name, date_from:row.date, date_to:row.date_to === row.date ? "" : row.date_to, kind:row.kind || "public"};
        this._recountSoon();
    }
    openOne(col) {
        this.state.blocked = null;
        this.state.form = { kind: "public", name: "", date_from: "", date_to: "", lines: "" };
        this.state.recount = { loading: false, lines: [], error: "" };
        this.state.dialog = { mode: "one", ...this._target(col) };
    }
    /** "Paste a list" — the plain paste dialog (one holiday a line). */
    openPaste(col) {
        this.state.blocked = null;
        this.state.form = { name: "", date_from: "", date_to: "", lines: "" };
        this.state.recount = { loading: false, lines: [], error: "" };
        this.state.dialog = { mode: "many", ...this._target(col) };
    }

    openMany(col) { this.startImport(col); }

    closeDialog() {
        this.state.dialog = null;
        this.state.blocked = null;
        this._finished(false);
    }
    closeImport() {
        if (this.state.importBusy) return;
        const saved = this.state.importing?.batch;
        if (saved && !this.props.dialogOnly) this.load();
        this.state.importing = null;
        this.state.blocked = null;
        this._finished(false);
    }

    onField(field, ev) {
        this.state.form[field] = ev.target.value;
        this.state.blocked = null;
        if (this.state.dialog) { this._recountSoon(); }
    }

    get dialogCompany() {
        const dlg = this.state.dialog || {};
        if (dlg.label) { return { name: dlg.label }; }
        return this.columns.find((c) => (c.company_id || c.id) === dlg.companyId) || { name: "" };
    }

    // ------------------------------------------------------- count first
    _recountSoon() {
        clearTimeout(this._rcTimer);
        this._rcTimer = setTimeout(() => {
            const dlg = this.state.dialog;
            if (!dlg) { return; }
            const f = this.state.form;
            if (dlg.mode === "one") {
                if (!f.date_from) { this.state.recount = { loading: false, lines: [], error: "" }; return; }
                this._recount({ company: dlg.companyId, country: dlg.country || false,
                                date_from: f.date_from, date_to: f.date_to || false });
            } else {
                if (!(f.lines || "").trim()) { this.state.recount = { loading: false, lines: [], error: "" }; return; }
                this._recount({ company: dlg.companyId, country: dlg.country || false, lines_text: f.lines });
            }
        }, 300);
    }
    async _recount({ company, country, date_from, date_to, lines_text, row_id }) {
        const seq = ++this._rcSeq;
        this.state.recount = { ...this.state.recount, loading: true, error: "" };
        try {
            const res = await this.orm.call(MODEL, "recount_preview", [company], {
                country: country || false, date_from: date_from || false, date_to: date_to || false,
                lines_text: lines_text || false, row_id: row_id || false });
            if (seq !== this._rcSeq) { return null; }
            this.state.recount = { loading: false, lines: res.lines || [], error: "" };
            return res;
        } catch (e) {
            if (seq === this._rcSeq) { this.state.recount = { loading: false, lines: [], error: this._err(e) }; }
            return null;
        }
    }

    get canSaveOne() {
        const f = this.state.form;
        return !!(f.name.trim() && f.date_from);
    }

    get canSaveMany() {
        return !!(this.state.form.lines || "").trim();
    }

    async saveOne() {
        const f = this.state.form;
        await this._write(async () => {
            await this.orm.call(MODEL, f.id ? "edit_day" : "add", [
                this.state.dialog.companyId, ...(f.id ? [f.id] : []), f.name, f.date_from,
                f.date_to || false], { country: this.state.dialog.country || false, kind: f.kind });
            this.notif.add(_t("Calendar saved."), { type: "success" });
        });
    }

    async saveMany() {
        await this._write(async () => {
            const res = await this.orm.call(MODEL, "add_many", [
                this.state.dialog.companyId, this.state.form.lines],
                { country: this.state.dialog.country || false });
            const added = counted(res.added, _t("day"), _t("days"));
            this.notif.add(
                res.already.length
                    ? _t("%(added)s added. Already there: %(names)s.",
                         { added, names: res.already.join(", ") })
                    : _t("%s added.", added),
                { type: "success" });
        });
    }

    /** TIMEOFF2 P4: count first, then ask — taking a holiday off re-counts
     *  the leave over its days too. */
    async remove(row, col) {
        const company = col ? (col.company_id || col.id) : (this.state.dialog && this.state.dialog.companyId);
        this.state.confirmRemove = { row, lines: [], loading: true };
        const res = await this._recount({ company, row_id: row.id });
        if (this.state.confirmRemove) {
            this.state.confirmRemove = { row, loading: false,
                lines: res ? res.lines || [] : [this.state.recount.error || _t("That did not work.")] };
        }
    }
    cancelRemove() { this.state.confirmRemove = null; }
    async confirmRemoveGo() {
        const pending = this.state.confirmRemove;
        if (!pending) { return; }
        await this._write(async () => {
            await this.orm.call(MODEL, "remove", [pending.row.id]);
            this.notif.add(_t("Taken off the calendar."), { type: "success" });
        });
        this.state.confirmRemove = null;
    }

    /** One write, one refusal path, one reload. */
    async _write(fn) {
        this.state.busy = true;
        try {
            await fn();
            this.state.dialog = null;
            this.state.blocked = null;
            await this.load();
            this._finished(true);
        } catch (e) {
            if (!this._blocked(e)) { this.notif.add(this._err(e), { type: "danger" }); }
        } finally {
            this.state.busy = false;
        }
    }

    /** TIMEOFF2 P7: stock refused the holiday over a request that is over its
     *  balance — keep the dialog open with the plain sentence and "Fix this"
     *  instead of a toast. */
    _blocked(e) {
        const payload = blockedPayload(e);
        if (!payload) { return false; }
        this.state.blocked = { message: this._err(e), payload, fixed: false };
        return true;
    }
    openFix() {
        const b = this.state.blocked;
        if (!b || !b.payload.can_fix) { return; }
        const p = b.payload;
        this.state.fix = { country: p.country, calendarId: p.calendar_id, calendarIds: p.calendar_ids || [],
                           key: p.key, name: p.name, label: p.label };
    }
    closeFix() { this.state.fix = null; }
    onFixResolved() { if (this.state.blocked) { this.state.blocked.fixed = true; } }
    get blockedFixedLine() {
        const b = this.state.blocked;
        return b ? _t("%s can be added now. Press the add button again.", b.payload.name || "") : "";
    }

    _err(e) {
        const message = e?.data?.message || e?.message;
        return message && !/odo{2}/i.test(message) ? message : _t("That did not work.");
    }
}

registry.category("actions").add("pb_holidays", PbHolidays);
