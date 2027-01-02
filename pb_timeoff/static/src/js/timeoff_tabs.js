/** @odoo-module **/
/**
 * TIMEOFF2 P1 — the pieces of TIME OFF's tabs:
 *
 *  - PbtoScopeLine  the shared line (Country of work · All departments ·
 *                   Find a person). TIME OFF's own small control — not the
 *                   filter kit, not the shell's `features` (FACTS F4, F5).
 *  - PbtoBalances   the Balances tab: one country's kinds of leave, a bar per
 *                   cell (taken / booked / waiting / left), quick filters with
 *                   counts over the WHOLE filtered set, paged rows, download.
 *  - PbtoPersonPanel the right-hand panel for one person: cards, balance on a
 *                   date, latest requests, leave record. Owned by TIME OFF (the
 *                   shell's person drawer is not used: `ownsPersonDrawer`).
 *
 * Every read goes to `pb.timeoff` (officer gate, then sudo, company-scoped).
 */
import { Component, onMounted, onWillStart, onWillUnmount, onWillUpdateProps, useRef, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { saveFile } from "@pb_filter_kit/js/list_table";
import { ic } from "@pb_timeoff/js/pbto_icons";

const MODEL = "pb.timeoff";
export const BAL_PAGE = 40;

/** A number as the board prints it: tabular, one decimal at most, no
 *  trailing ".0"; "h" after hours. */
export function fmtN(n, unit) {
    if (n === null || n === undefined || n === false) {
        return "–";
    }
    const v = Math.round(Number(n) * 10) / 10;
    const s = Object.is(v, -0) ? "0" : v.toLocaleString("en-US", { maximumFractionDigits: 1 });
    return unit === "hour" ? `${s}h` : s;
}

/** "1 person" / "12 people" — never "1 people". */
export function peopleWord(n) {
    return Number(n) === 1 ? _t("1 person") : _t("%s people", n);
}
function kindsWord(n) {
    return Number(n) === 1 ? _t("1 kind of leave") : _t("%s kinds of leave", n);
}

function errText(e) {
    return (e && e.data && e.data.message) || (e && e.message) || _t("Something went wrong.");
}

// ======================================================================= scope line
export class PbtoScopeLine extends Component {
    static template = "pb_timeoff.ScopeLine";
    static props = {
        info: { type: Object },
        scope: { type: Object },
        onChange: { type: Function },
        allowAll: { type: Boolean, optional: true },
    };
    static defaultProps = { allowAll: true };

    setup() {
        this.ic = ic;
        this.state = useState({ q: this.props.scope.q || "" });
        this._t = null;
        onWillUpdateProps((next) => {
            // a scope set from outside (a chooser card, a reset) wins over
            // what is typed only when the box is not being typed in
            if (!this._t && (next.scope.q || "") !== this.state.q) {
                this.state.q = next.scope.q || "";
            }
        });
        onWillUnmount(() => clearTimeout(this._t));
    }

    get countries() { return this.props.info.countries || []; }
    get departments() { return this.props.info.departments || []; }
    get single() { return this.countries.length === 1 ? this.countries[0] : null; }
    get showAll() { return this.props.allowAll && this.countries.length > 1; }

    pick(code) {
        if (code === this.props.scope.country) { return; }
        this.props.onChange({ ...this.props.scope, country: code, no_cow: false });
    }
    /** TIMEOFF2 P5 (ruling A10): people in scope whose Country of Work is
     *  not set (their company's country is used). */
    get noCowCount() {
        const code = this.props.scope.country;
        const list = code ? this.countries.filter((c) => c.code === code) : this.countries;
        return list.reduce((n, c) => n + (Number(c.from_company) || 0), 0);
    }
    get noCowLine() {
        const n = this.noCowCount;
        return n === 1
            ? _t("1 person has no Country of Work set; their company's country is used")
            : _t("%s people have no Country of Work set; their company's country is used", n);
    }
    setNoCow(on) { this.props.onChange({ ...this.props.scope, no_cow: Boolean(on) }); }
    onDept(ev) {
        this.props.onChange({ ...this.props.scope, department_id: Number(ev.target.value) || 0 });
    }
    onQ(ev) {
        this.state.q = ev.target.value;
        clearTimeout(this._t);
        this._t = setTimeout(() => {
            this._t = null;
            this.props.onChange({ ...this.props.scope, q: this.state.q.trim() });
        }, 250);
    }
    clearQ() {
        clearTimeout(this._t);
        this._t = null;
        this.state.q = "";
        this.props.onChange({ ...this.props.scope, q: "" });
    }
    /** Arrow keys move along the country chips (a radio group). */
    onChipKey(ev) {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(ev.key)) { return; }
        const chips = [...ev.currentTarget.querySelectorAll("button")];
        const i = chips.indexOf(document.activeElement);
        if (i < 0) { return; }
        ev.preventDefault();
        let j = i;
        if (ev.key === "ArrowLeft") { j = (i - 1 + chips.length) % chips.length; }
        if (ev.key === "ArrowRight") { j = (i + 1) % chips.length; }
        if (ev.key === "Home") { j = 0; }
        if (ev.key === "End") { j = chips.length - 1; }
        chips[j].focus();
        chips[j].click();
    }
    /** One chip in the radio group takes Tab: the chosen one, else the
     *  first (or "All" when it is shown). */
    chipTab(code, first) {
        const cur = this.props.scope.country;
        if (cur) { return cur === code ? "0" : "-1"; }
        return !this.showAll && first ? "0" : "-1";
    }
    peopleLabel(c) { return `${c.name} · ${peopleWord(c.people)}`; }
    get searchHint() { return _t("Find a person"); }
}

// ======================================================================= balances
export class PbtoBalances extends Component {
    static template = "pb_timeoff.Balances";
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
        this.action = useService("action");
        this.ic = ic;
        this.fmtN = fmtN;
        this.state = useState({
            loading: true, error: "", data: null,
            show: "left", chip: "", sort: "name", offset: 0, downloading: false,
        });
        this._seq = 0;
        onWillStart(() => this.load(this.props));
        onWillUpdateProps((next) => {
            const changed = JSON.stringify(next.scope) !== JSON.stringify(this.props.scope);
            if (changed) {
                this.state.offset = 0;
                // a chip that does not exist in another country starts over
                this.state.chip = "";
            }
            if (changed || next.refreshKey !== this.props.refreshKey) {
                this.load(next);
            }
        });
    }

    async load(props = this.props) {
        const seq = ++this._seq;
        this.state.loading = true;
        this.state.error = "";
        try {
            const d = await this.orm.call(MODEL, "get_balances_tab", [], {
                scope: props.scope, chip: this.state.chip, sort: this.state.sort,
                offset: this.state.offset, limit: BAL_PAGE,
            });
            if (seq !== this._seq) { return; }
            this.state.data = d;
            if (d.sorts && !d.sorts.some((s) => s.key === this.state.sort)) {
                this.state.sort = "name";
            }
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
    }

    get d() { return this.state.data || {}; }
    get needsCountry() { return !this.props.scope.country || this.d.needs_country; }
    get types() { return this.d.types || []; }
    get rows() { return this.d.rows || []; }
    get countries() { return this.props.info.countries || []; }
    get hasFilters() { return !!(this.props.scope.department_id || this.props.scope.q || this.state.chip); }

    /** The quick filters with their counts (a filter that cannot apply in
     *  this country is left out). */
    get chips() {
        const c = this.d.chips || {};
        const all = [
            { key: "", label: _t("Everyone"), n: this.d.people },
            { key: "low", label: _t("2 days or less left"), n: c.low },
            { key: "waiting", label: _t("Has a request waiting"), n: c.waiting },
            { key: "expiring", label: _t("Has days that expire"), n: c.expiring },
            { key: "above_warning", label: _t("Above the carry-over warning"), n: c.above_warning },
            { key: "none", label: _t("Nothing taken this year"), n: c.none },
        ];
        return all.filter((x) => x.n !== null && x.n !== undefined);
    }
    chooserLine(c) { return `${peopleWord(c.people)} · ${kindsWord(c.kinds)}`; }
    get kindsLabel() { return kindsWord(this.types.length); }
    get footLabel() {
        const total = this.d.total || 0;
        if (!total) { return ""; }
        const a = (this.d.offset || 0) + 1;
        const b = Math.min((this.d.offset || 0) + this.rows.length, total);
        return _t("Showing %(a)s–%(b)s of %(n)s", { a, b, n: total });
    }
    get totalLabel() {
        const n = this.d.total || 0;
        return `${peopleWord(n)} · ${this.state.show === "left" ? _t("days left in total") : _t("days taken in total")}`;
    }
    get canPrev() { return (this.d.offset || 0) > 0; }
    get canNext() { return (this.d.offset || 0) + this.rows.length < (this.d.total || 0); }
    get emptyKinds() {
        return _t("No kinds of leave are set up for %s", (this.d.country || {}).name || "");
    }

    setShow(v) { this.state.show = v; }
    setChip(k) {
        if (k === this.state.chip) { return; }
        this.state.chip = k;
        this.state.offset = 0;
        this.load();
    }
    onSort(ev) {
        this.state.sort = ev.target.value;
        this.state.offset = 0;
        this.load();
    }
    page(delta) {
        const next = Math.max(0, (this.d.offset || 0) + delta * BAL_PAGE);
        this.state.offset = next;
        this.load();
    }
    clearFilters() {
        this.state.chip = "";
        this.state.offset = 0;
        if (this.props.scope.department_id || this.props.scope.q) {
            this.props.onCountry(this.props.scope.country, true);
        } else {
            this.load();
        }
    }
    openKinds() {
        if (this.d.kinds_action) { this.action.doAction(this.d.kinds_action); }
    }

    // ---------------------------------------------------------------- cells
    cell(row, t) { return (row.cells || {})[t.id] || {}; }
    isBlank(c, t) {
        if (!t.counted) { return !c.taken && !c.booked && !c.waiting; }
        return !c.given && !c.taken && !c.booked && !c.waiting;
    }
    mainNumber(c) { return this.state.show === "left" ? c.left : c.taken; }
    isLow(c) { return this.state.show === "left" && c.low; }
    seg(c) {
        const g = Number(c.given || 0);
        if (g <= 0) { return null; }
        const w = (v) => `${Math.max(0, Math.min(100, (Number(v || 0) / g) * 100))}%`;
        return {
            taken: w(c.taken), booked: w(c.booked),
            waiting: w(Math.min(Number(c.waiting || 0), Math.max(0, Number(c.left || 0)))),
        };
    }
    small(c, t) {
        if (Number(c.waiting || 0) > 0) { return _t("%s waiting", fmtN(c.waiting, t.unit)); }
        if (Number(c.booked || 0) > 0) { return _t("%s booked", fmtN(c.booked, t.unit)); }
        if (c.expiring) { return _t("%(n)s expire %(date)s", { n: fmtN(c.expiring.days, t.unit), date: c.expiring.label }); }
        return "";
    }
    cellTitle(c, t) {
        if (!t.counted) {
            return _t("Taken this year %(taken)s · booked %(booked)s · waiting %(waiting)s", {
                taken: fmtN(c.taken, t.unit), booked: fmtN(c.booked, t.unit), waiting: fmtN(c.waiting, t.unit),
            });
        }
        const line = _t("Given %(given)s · taken %(taken)s · booked %(booked)s · waiting %(waiting)s · left %(left)s", {
            given: fmtN(c.given, t.unit), taken: fmtN(c.taken, t.unit), booked: fmtN(c.booked, t.unit),
            waiting: fmtN(c.waiting, t.unit), left: fmtN(c.left, t.unit),
        });
        // TIMEOFF2 P5: a balance correction is said, so the numbers add up
        if (Number(c.corrected || 0) > 0) {
            return `${line} · ${_t("%s taken away by HR", fmtN(c.corrected, t.unit))}`;
        }
        return line;
    }
    total(t) {
        const tt = (this.d.totals || {})[t.id] || {};
        if (this.state.show === "left") { return t.counted ? fmtN(tt.left, t.unit) : "–"; }
        return fmtN(tt.taken, t.unit);
    }
    headLabel(t) {
        if (!t.counted) { return _t("not counted"); }
        return t.days_label || "";
    }

    openRow(row, ev) { this.props.onPerson(row.employee, ev && ev.currentTarget); }
    onRowKey(row, ev) {
        if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            this.openRow(row, ev);
        }
    }

    async download() {
        if (this.state.downloading) { return; }
        this.state.downloading = true;
        try {
            const res = await this.orm.call(MODEL, "download_balances", [], {
                scope: this.props.scope, chip: this.state.chip, sort: this.state.sort,
            });
            if (!res.ok) {
                this.notif.add(res.msg || _t("The file could not be made."), { type: "warning" });
                return;
            }
            saveFile(res);
            this.notif.add(res.truncated
                ? _t("%(rows)s of %(total)s people are in the file — the most one file holds. Narrow the list to get the rest.", { rows: res.rows, total: res.total })
                : _t("Downloaded: %s.", peopleWord(res.rows)), { type: res.truncated ? "warning" : "success" });
        } catch (e) {
            this.notif.add(errText(e), { type: "danger" });
        } finally {
            this.state.downloading = false;
        }
    }
}

// ======================================================================= person panel
export class PbtoPersonPanel extends Component {
    static template = "pb_timeoff.PersonPanel";
    static props = {
        employeeId: { type: Number },
        refreshKey: { type: Number, optional: true },
        // TIMEOFF2 P5: open on this kind (Leave records, Reports)
        typeId: { optional: true },
        blocked: { type: Boolean, optional: true },
        leaveId: { optional: true },
        onApproved: { type: Function },
        onClose: { type: Function },
        onApply: { type: Function },
    };

    setup() {
        this.orm = useService("orm");
        this.ic = ic;
        this.fmtN = fmtN;
        this.closeRef = useRef("close");
        this.state = useState({ loading: true, error: "", data: null, typeId: this.props.typeId || false, onDate: false });
        this._seq = 0;
        this._key = (ev) => {
            if (ev.key === "Escape" && !this.props.blocked) {
                ev.stopPropagation();
                this.props.onClose();
            }
        };
        onWillStart(() => this.load());
        onWillUpdateProps((next) => {
            if (next.employeeId !== this.props.employeeId) {
                this.state.typeId = next.typeId || false;
                this.state.onDate = false;
                this.load(next.employeeId, next.leaveId);
            } else if (next.refreshKey !== this.props.refreshKey) {
                if (next.leaveId && next.typeId) { this.state.typeId = next.typeId; }
                this.load(next.employeeId, next.leaveId);
            }
        });
        onMounted(() => {
            window.addEventListener("keydown", this._key, true);
            if (this.closeRef.el) { this.closeRef.el.focus(); }
        });
        onWillUnmount(() => window.removeEventListener("keydown", this._key, true));
    }

    async load(employeeId = this.props.employeeId, leaveId = this.props.leaveId) {
        const seq = ++this._seq;
        this.state.loading = !this.state.data;
        this.state.error = "";
        try {
            const d = await this.orm.call(MODEL, "get_person_panel", [employeeId], {
                leave_id: leaveId || false, type_id: this.state.typeId || false, on_date: this.state.onDate || false,
            });
            if (seq !== this._seq) { return; }
            this.state.data = d;
            this.state.typeId = d.type_id;
            this.state.onDate = d.on_date;
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
    }

    get d() { return this.state.data || {}; }
    get emp() { return this.d.employee || {}; }
    get subLine() {
        const parts = [this.emp.department, (this.d.country || {}).name].filter(Boolean);
        return parts.join(" · ");
    }
    get worksIn() {
        const c = this.d.country || {};
        if (!c.code) { return _t("No country of work is set, so only the kinds of leave for every country apply."); }
        return _t("Works in %s, so only the kinds of leave for that country apply.", c.name);
    }
    get counted() { return (this.d.kinds || []).filter((k) => k.counted); }
    get pj() { return this.d.projection || {}; }
    get rec() { return this.d.record || { rows: [] }; }
    get recordTitle() { return _t("Leave record · %s", this.d.type_name || ""); }
    get waitingNote() {
        return _t("%s more would go if the waiting request is approved.", fmtN(this.pj.waiting, this.d.unit));
    }

    ring(card) {
        // an SVG ring: taken (solid), booked (faded), the rest grey
        const C = 2 * Math.PI * 22;
        const g = Number(card.given || 0);
        const part = (v) => (g > 0 ? Math.max(0, Math.min(1, Number(v || 0) / g)) * C : 0);
        const t = part(card.taken);
        const b = Math.min(part(card.booked), C - t);
        return { C, t, b, bOff: -t };
    }
    cardLine(card) {
        if (!card.counted) { return _t("%s taken this year", fmtN(card.taken, card.unit)); }
        return _t("%(left)s left of %(given)s", { left: fmtN(card.left, card.unit), given: fmtN(card.given, card.unit) });
    }
    cardSub(card) {
        const parts = [
            _t("%s taken", fmtN(card.taken, card.unit)),
            _t("%s booked", fmtN(card.booked, card.unit)),
        ];
        if (Number(card.waiting || 0) > 0) { parts.push(_t("%s waiting", fmtN(card.waiting, card.unit))); }
        if (Number(card.corrected || 0) > 0) { parts.push(_t("%s taken away by HR", fmtN(card.corrected, card.unit))); }
        return parts.join(" · ");
    }
    expiryLine(card) {
        return _t("%(n)s expire on %(date)s", { n: fmtN(card.expiring.days, card.unit), date: card.expiring.label });
    }
    stepDays(st) {
        if (st.start) { return fmtN(st.days, this.d.unit); }
        return (st.days > 0 ? "+" : "") + fmtN(st.days, this.d.unit);
    }
    recDays(r) {
        if (r.history) { return "–"; }
        if (!r.effect) { return `(${fmtN(r.days, this.d.unit)})`; }
        return (r.days > 0 ? "+" : "") + fmtN(r.days, this.d.unit);
    }

    onType(ev) {
        this.state.typeId = Number(ev.target.value) || false;
        this.load();
    }
    onDate(ev) {
        const v = ev.target.value;
        if (!v) { return; }
        this.state.onDate = v;
        this.load();
    }
    apply() {
        this.props.onApply({
            id: this.emp.id, name: this.emp.name, country: (this.d.country || {}).code || "",
        });
    }
}
