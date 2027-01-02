/** @odoo-module **/
/**
 * TIMEOFF2 P5 — the last two tabs of TIME OFF and the one place that changes
 * a balance:
 *
 *  - PbtoRecords  "Leave records": per country of work and kind of leave, a
 *                 Year summary (one line per person, totals over everyone the
 *                 line matches) or Every entry (newest first), a year switch,
 *                 "Change a balance" and a download of both views.
 *  - PbtoChange   "Change a balance": add days (an approved allocation) or take
 *                 days away (a balance correction), with a reason; undo a
 *                 correction by adding the days back.
 *  - PbtoReports  "Reports": five figures, taken and left by department, month
 *                 by month, by kind, the value of leave not yet taken (people
 *                 who can see pay only — the server sends it to nobody else),
 *                 days to use before the cut-off (Remind) and "No break lately".
 *
 * Layout and words: docs/design/time-off-poc.html (`records`, `adjustOpen`,
 * `reports`, `atRisk`). Every read goes to `pb.timeoff` (officer gate).
 */
import { Component, onMounted, onWillStart, onWillUnmount, onWillUpdateProps, useRef, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { saveFile } from "@pb_filter_kit/js/list_table";
import { ic } from "@pb_timeoff/js/pbto_icons";
import { fmtN, peopleWord } from "@pb_timeoff/js/timeoff_tabs";

const MODEL = "pb.timeoff";
const SUM_PAGE = 40;
const ENTRY_PAGE = 80;

function errText(e) {
    return (e && e.data && e.data.message) || (e && e.message) || _t("Something went wrong.");
}
function kindsWord(n) {
    return Number(n) === 1 ? _t("1 kind of leave") : _t("%s kinds of leave", n);
}
/** "+2" / "−1.5" / "0" — a change, signed. */
function signed(n, unit) {
    if (n === null || n === undefined) { return "–"; }
    const v = Math.round(Number(n) * 10) / 10;
    if (!v) { return "0"; }
    return (v > 0 ? "+" : "−") + fmtN(Math.abs(v), unit);
}

// ======================================================================= Leave records
export class PbtoRecords extends Component {
    static template = "pb_timeoff.Records";
    static props = {
        scope: { type: Object },
        info: { type: Object },
        refreshKey: { type: Number, optional: true },
        onPerson: { type: Function },
        onCountry: { type: Function },
        onChanged: { type: Function, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.ic = ic;
        this.fmtN = fmtN;
        this.signed = signed;
        this.state = useState({
            loading: true, error: "", data: null, typeId: false, view: "summary", year: false,
            offset: 0, downloading: false, changeOpen: false,
        });
        this._seq = 0;
        onWillStart(() => this.load(this.props));
        onWillUpdateProps((next) => {
            const changed = JSON.stringify(next.scope) !== JSON.stringify(this.props.scope);
            if (changed) {
                this.state.offset = 0;
                if ((next.scope || {}).country !== (this.props.scope || {}).country) { this.state.typeId = false; }
            }
            if (changed || next.refreshKey !== this.props.refreshKey) { this.load(next); }
        });
    }

    async load(props = this.props) {
        const seq = ++this._seq;
        this.state.loading = true;
        this.state.error = "";
        try {
            const d = await this.orm.call(MODEL, "get_records_tab", [], {
                scope: props.scope, type_id: this.state.typeId || false, view: this.state.view,
                year: this.state.year || false, offset: this.state.offset,
                limit: this.state.view === "entries" ? ENTRY_PAGE : SUM_PAGE,
            });
            if (seq !== this._seq) { return; }
            this.state.data = d;
            if (!d.needs_country) {
                this.state.typeId = d.type_id || false;
                this.state.year = d.year;
            }
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
    }

    get d() { return this.state.data || {}; }
    get needsCountry() { return !this.props.scope.country || this.d.needs_country; }
    get countries() { return this.props.info.countries || []; }
    get kinds() { return this.d.kinds || []; }
    get kind() { return this.d.kind || {}; }
    get rows() { return this.d.rows || []; }
    get unit() { return this.kind.unit || "day"; }
    get counted() { return Boolean(this.kind.counted); }
    get canChange() { return Boolean((this.d.flags || {}).can_change_balance); }
    /** The switch shows what was pressed; the table shows what the server
     *  sent (they differ for the moment a view is being read). */
    get isSummary() { return this.state.view === "summary"; }
    get dataSummary() { return (this.d.view || this.state.view) === "summary"; }
    get title() { return _t("Leave records %s", this.d.year_label || ""); }
    get hasFilters() { return !!(this.props.scope.department_id || this.props.scope.q || this.props.scope.no_cow); }
    get subLine() {
        if (!this.dataSummary) { return _t("newest first · brackets mean still waiting for approval"); }
        if (this.d.is_current === false) {
            return _t("what happened in %s · what is left shows on the current year", this.d.year_label || "");
        }
        return _t("one line per person: what came in, what went out, what is left");
    }
    chooserLine(c) { return `${peopleWord(c.people)} · ${kindsWord(c.kinds)}`; }
    get footLabel() {
        const total = this.d.total || 0;
        if (!total) { return ""; }
        const a = (this.d.offset || 0) + 1;
        const b = Math.min((this.d.offset || 0) + this.rows.length, total);
        return this.dataSummary
            ? _t("Showing %(a)s–%(b)s of %(n)s", { a, b, n: total })
            : _t("Entries %(a)s–%(b)s of %(n)s", { a, b, n: total });
    }
    get totalLabel() { return peopleWord(this.d.total || 0); }
    get canPrev() { return (this.d.offset || 0) > 0; }
    get canNext() { return (this.d.offset || 0) + this.rows.length < (this.d.total || 0); }
    get canPrevYear() { return this.d.year > this.d.min_year; }
    get canNextYear() { return this.d.year < this.d.current_year; }
    get emptyKinds() { return _t("No kinds of leave are set up for %s", (this.d.country || {}).name || ""); }

    // numbers in a row (hours kinds show hours)
    num(v) { return v === null || v === undefined ? "—" : fmtN(v, this.unit); }
    expired(v) {
        if (v === null || v === undefined) { return "—"; }
        return Number(v) > 0.004 ? `−${fmtN(v, this.unit)}` : "0";
    }
    changed(v) { return v === null || v === undefined ? "—" : signed(v, this.unit); }
    tot(k) { return this.num((this.d.totals || {})[k]); }
    entryDays(r) {
        if (r.history) { return "–"; }
        if (!r.effect) { return `(${fmtN(r.days, this.unit)})`; }
        return signed(r.days, this.unit);
    }
    entryTone(r) {
        if (!r.effect) { return ""; }
        if (r.days < 0) { return "neg"; }
        return r.days > 0 ? "pos" : "";
    }

    setView(v) {
        if (v === this.state.view) { return; }
        this.state.view = v;
        this.state.offset = 0;
        this.load();
    }
    onKind(ev) {
        this.state.typeId = Number(ev.target.value) || false;
        this.state.offset = 0;
        this.load();
    }
    shiftYear(delta) {
        const y = Number(this.d.year || 0) + delta;
        if (!y || y < this.d.min_year || y > this.d.current_year) { return; }
        this.state.year = y;
        this.state.offset = 0;
        this.load();
    }
    page(delta) {
        const size = this.isSummary ? SUM_PAGE : ENTRY_PAGE;
        this.state.offset = Math.max(0, (this.d.offset || 0) + delta * size);
        this.load();
    }
    clearFilters() { this.props.onCountry(this.props.scope.country, true); }
    openRow(row, ev) { this.props.onPerson(row.employee, ev && ev.currentTarget, this.state.typeId); }
    onRowKey(row, ev) {
        if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            this.openRow(row, ev);
        }
    }
    openChange() { this.state.changeOpen = true; }
    closeChange() { this.state.changeOpen = false; }
    onChangeDone(msg) {
        this.state.changeOpen = false;
        this.notif.add(msg, { type: "success" });
        if (this.props.onChanged) { this.props.onChanged(); }
        this.load();
    }

    async download() {
        if (this.state.downloading) { return; }
        this.state.downloading = true;
        try {
            const res = await this.orm.call(MODEL, "download_records", [], {
                scope: this.props.scope, type_id: this.state.typeId || false, year: this.state.year || false,
            });
            if (!res.ok) {
                this.notif.add(res.msg || _t("The file could not be made."), { type: "warning" });
                return;
            }
            saveFile(res);
            this.notif.add(res.truncated
                ? _t("The file holds the first %s rows — the most one file holds. Narrow the list to get the rest.", 10000)
                : _t("Downloaded: %(people)s, %(n)s entries.", { people: peopleWord(res.rows), n: res.entries }),
                { type: res.truncated ? "warning" : "success" });
        } catch (e) {
            this.notif.add(errText(e), { type: "danger" });
        } finally {
            this.state.downloading = false;
        }
    }
}

// ======================================================================= Change a balance
export class PbtoChange extends Component {
    static template = "pb_timeoff.Change";
    static props = {
        scope: { type: Object },
        kinds: { type: Array },
        typeId: { optional: true },
        onClose: { type: Function },
        onDone: { type: Function },
    };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.ic = ic;
        this.fmtN = fmtN;
        this.firstRef = useRef("first");
        const counted = this.props.kinds.filter((k) => k.counted);
        const start = counted.find((k) => k.id === this.props.typeId) || counted[0] || {};
        this.state = useState({
            q: "", results: [], active: -1, emp: null, typeId: start.id || false,
            dir: "remove", amount: "1", reason: "", form: null, loadingForm: false, saving: false, error: "",
        });
        this._t = null;
        this._seq = 0;
        this._key = (ev) => {
            if (ev.key === "Escape") {
                ev.stopPropagation();
                ev.preventDefault();
                this.props.onClose();
            }
        };
        onMounted(() => {
            window.addEventListener("keydown", this._key, true);
            if (this.firstRef.el) { this.firstRef.el.focus(); }
        });
        onWillUnmount(() => {
            window.removeEventListener("keydown", this._key, true);
            clearTimeout(this._t);
        });
    }

    get counted() { return this.props.kinds.filter((k) => k.counted); }
    get f() { return this.state.form || {}; }
    get unit() { return this.f.unit || "day"; }
    get hourly() { return this.unit === "hour"; }
    get amountNum() {
        const v = Number(String(this.state.amount).replace(",", "."));
        return Number.isFinite(v) ? v : 0;
    }
    get refusal() { return this.state.form ? ((this.f.refusals || {})[this.state.dir] || "") : ""; }
    get overMax() { return this.state.dir === "remove" && this.state.form && this.amountNum > Number(this.f.max_remove || 0) + 0.00001; }
    get maxLine() {
        const n = fmtN(this.f.max_remove, "");
        return this.hourly ? _t("Only %s hours are left to take away.", n) : _t("Only %s days are left to take away.", n);
    }
    get after() {
        const left = Number(this.f.left || 0);
        return this.state.dir === "add" ? left + this.amountNum : left - this.amountNum;
    }
    get previewLine() {
        return _t("Left now %(now)s → after %(after)s", {
            now: fmtN(this.f.left, this.unit), after: fmtN(this.after, this.unit),
        });
    }
    get amountLabel() {
        if (this.state.dir === "add") { return this.hourly ? _t("Hours to add") : _t("Days to add"); }
        return this.hourly ? _t("Hours to take away") : _t("Days to take away");
    }
    get reasonHint() { return _t("For example: Worked on a public holiday"); }
    get searchHint() { return _t("Type a name"); }
    get canSave() {
        return Boolean(this.state.emp && this.state.typeId && this.state.form && !this.refusal && !this.overMax
            && this.amountNum > 0 && this.state.reason.trim() && !this.state.saving);
    }
    undoLine(u) {
        return _t("%(date)s · −%(n)s · %(reason)s", {
            date: u.date_label, n: fmtN(u.days, this.unit), reason: u.reason,
        });
    }

    // ---- the person
    onQ(ev) {
        this.state.q = ev.target.value;
        this.state.emp = null;
        this.state.form = null;
        clearTimeout(this._t);
        this._t = setTimeout(() => this.search(), 200);
    }
    async search() {
        const seq = ++this._seq;
        try {
            const res = await this.orm.call(MODEL, "search_change_people", [], {
                scope: this.props.scope, query: this.state.q, limit: 8,
            });
            if (seq !== this._seq) { return; }
            this.state.results = res;
            this.state.active = res.length ? 0 : -1;
        } catch (e) {
            this.state.error = errText(e);
        }
    }
    onQKey(ev) {
        const n = this.state.results.length;
        if (!n) { return; }
        if (ev.key === "ArrowDown") { ev.preventDefault(); this.state.active = (this.state.active + 1) % n; }
        else if (ev.key === "ArrowUp") { ev.preventDefault(); this.state.active = (this.state.active - 1 + n) % n; }
        else if (ev.key === "Enter") {
            ev.preventDefault();
            this.pick(this.state.results[Math.max(0, this.state.active)]);
        }
    }
    pick(emp) {
        if (!emp) { return; }
        this.state.emp = emp;
        this.state.q = emp.name;
        this.state.results = [];
        this.loadForm();
    }
    onKind(ev) {
        this.state.typeId = Number(ev.target.value) || false;
        this.loadForm();
    }
    setDir(d) { this.state.dir = d; }
    async loadForm() {
        if (!this.state.emp || !this.state.typeId) { return; }
        const seq = ++this._seq;
        this.state.loadingForm = true;
        this.state.error = "";
        try {
            const form = await this.orm.call(MODEL, "get_change_form", [this.state.emp.id, this.state.typeId]);
            if (seq !== this._seq) { return; }
            this.state.form = form;
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); this.state.form = null; }
        } finally {
            if (seq === this._seq) { this.state.loadingForm = false; }
        }
    }

    async save() {
        if (!this.canSave) { return; }
        this.state.saving = true;
        this.state.error = "";
        try {
            const res = await this.orm.call(MODEL, "change_balance", [
                this.state.emp.id, this.state.typeId, this.state.dir, this.amountNum, this.state.reason.trim(),
            ]);
            this.props.onDone(res.message || _t("Saved."));
        } catch (e) {
            this.state.error = errText(e);
        } finally {
            this.state.saving = false;
        }
    }
    async undo(u) {
        if (this.state.saving) { return; }
        this.state.saving = true;
        this.state.error = "";
        try {
            const res = await this.orm.call(MODEL, "change_balance", [
                this.state.emp.id, this.state.typeId, "add", 0, "",
            ], { undo_of: u.id });
            this.props.onDone(res.message || _t("Saved."));
        } catch (e) {
            this.state.error = errText(e);
        } finally {
            this.state.saving = false;
        }
    }
}

// ======================================================================= Reports
export class PbtoReports extends Component {
    static template = "pb_timeoff.Reports";
    static props = {
        scope: { type: Object },
        info: { type: Object },
        refreshKey: { type: Number, optional: true },
        onPerson: { type: Function },
        onCountry: { type: Function },
    };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.ic = ic;
        this.fmtN = fmtN;
        this.state = useState({ loading: true, error: "", data: null, year: false, downloading: false, busy: {} });
        this._seq = 0;
        onWillStart(() => this.load(this.props));
        onWillUpdateProps((next) => {
            const changed = JSON.stringify(next.scope) !== JSON.stringify(this.props.scope);
            if (changed || next.refreshKey !== this.props.refreshKey) { this.load(next); }
        });
    }

    async load(props = this.props) {
        const seq = ++this._seq;
        this.state.loading = true;
        this.state.error = "";
        try {
            const d = await this.orm.call(MODEL, "get_reports", [], {
                scope: props.scope, year: this.state.year || false,
            });
            if (seq !== this._seq) { return; }
            this.state.data = d;
            this.state.year = d.year;
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
    }

    get d() { return this.state.data || {}; }
    get f() { return this.d.figures || {}; }
    get title() { return _t("Reports %s", this.d.year_label || ""); }
    get hasFilters() { return !!(this.props.scope.department_id || this.props.scope.q || this.props.scope.no_cow); }
    get canPrevYear() { return this.d.year > this.d.min_year; }
    get canNextYear() { return this.d.year < this.d.current_year; }
    get figures() {
        const f = this.f;
        return [
            { key: "taken", n: fmtN(f.taken), label: _t("days taken in %s", this.d.year_label || "") },
            { key: "booked", n: fmtN(f.booked), label: _t("days booked, still to come") },
            { key: "left", n: fmtN(f.left), label: _t("days left to take") },
            { key: "pct", n: `${f.used_pct || 0}%`, label: _t("of this year's leave used or booked") },
            { key: "expire", n: fmtN(f.expire), label: _t("days that will expire by %s", f.cutoff_label || ""),
              tone: Number(f.expire || 0) > 0 ? "warn" : "" },
        ];
    }
    // ---- by department (stacked: taken, booked, left; numbers printed)
    get depts() { return this.d.departments || []; }
    get deptMax() { return Math.max(1, ...this.depts.map((r) => r.total || 0)); }
    w(v, max) { return `${Math.max(0, Math.min(100, (Number(v || 0) / max) * 100))}%`; }
    deptNums(r) {
        return _t("%(t)s taken · %(b)s booked · %(l)s left", { t: fmtN(r.taken), b: fmtN(r.booked), l: fmtN(r.left) });
    }
    pctUsed(r) { return _t("%(pct)s used", { pct: `${r.pct}%` }); }
    // ---- months
    get months() { return (this.d.months || {}).columns || []; }
    get monthMax() { return Math.max(1, (this.d.months || {}).max || 0); }
    h(v) { return `${Math.max(0, Math.min(100, (Number(v || 0) / this.monthMax) * 100))}%`; }
    monthTitle(m) {
        return _t("%(month)s: %(n)s days (%(b)s still to come)", { month: m.long, n: fmtN(m.total), b: fmtN(m.booked) });
    }
    get hasFuture() { return this.months.some((m) => Number(m.booked || 0) > 0); }
    get monthsEmpty() { return !this.months.some((m) => Number(m.total || 0) > 0); }
    // ---- kinds
    get kinds() { return this.d.kinds || []; }
    get kindMax() { return Math.max(1, ...this.kinds.map((k) => k.days || 0)); }
    // ---- money
    get money() { return this.d.money || null; }
    get moneyRows() { return ((this.money || {}).rows || []).filter((r) => r.value !== undefined); }
    get moneyMissing() { return ((this.money || {}).rows || []).filter((r) => r.missing); }
    moneySub(r) { return _t("%(days)s days of %(kind)s across %(people)s", { days: fmtN(r.days), kind: r.kind, people: peopleWord(r.people) }); }
    missingLine(r) {
        return Number(r.missing) === 1
            ? _t("%s: 1 person without a contract is not included.", r.name)
            : _t("%(country)s: %(n)s people without a contract are not included.", { country: r.name, n: fmtN(r.missing) });
    }
    // ---- at risk
    get risk() { return this.d.at_risk || { rows: [], warn: [] }; }
    get riskChip() { return peopleWord(this.risk.people || 0); }
    moreLine(n) { return _t("and %s more", n); }
    get noBreak() { return this.d.no_break || { rows: [] }; }

    shiftYear(delta) {
        const y = Number(this.d.year || 0) + delta;
        if (!y || y < this.d.min_year || y > this.d.current_year) { return; }
        this.state.year = y;
        this.load();
    }
    clearFilters() { this.props.onCountry(this.props.scope.country, true); }
    open(r, ev) { this.props.onPerson(r.employee, ev && ev.currentTarget, r.kind_id); }
    remindKey(r) { return `${r.employee.id}:${r.kind_id}`; }
    async remind(r) {
        const key = this.remindKey(r);
        if (r.reminded || this.state.busy[key]) { return; }
        this.state.busy[key] = true;
        try {
            const res = await this.orm.call(MODEL, "remind_carry", [r.employee.id, r.kind_id]);
            r.reminded = res.reminded;
            this.notif.add(res.message, { type: "success" });
        } catch (e) {
            this.notif.add(errText(e), { type: "warning" });
        } finally {
            this.state.busy[key] = false;
        }
    }
    async download() {
        if (this.state.downloading) { return; }
        this.state.downloading = true;
        try {
            const res = await this.orm.call(MODEL, "download_reports", [], {
                scope: this.props.scope, year: this.state.year || false,
            });
            if (!res.ok) {
                this.notif.add(res.msg || _t("The file could not be made."), { type: "warning" });
                return;
            }
            saveFile(res);
            this.notif.add(_t("Downloaded: one sheet per card."), { type: "success" });
        } catch (e) {
            this.notif.add(errText(e), { type: "danger" });
        } finally {
            this.state.downloading = false;
        }
    }
}
PbtoRecords.components = { PbtoChange };
