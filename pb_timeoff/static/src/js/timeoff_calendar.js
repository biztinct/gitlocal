/** @odoo-module **/
/**
 * TIMEOFF2 P3 — TIME OFF › Leave calendar.
 *
 *  - PbtoCalendar  the tab: "By person · Month · By department" (TIMEOFF2 P7,
 *                  owner ruling O14: By person first and the default; a
 *                  remembered choice still wins), Today and
 *                  the page's month (one month for the whole page — the page
 *                  owns it, this only asks to move it).
 *  - PbtoWall      By person (mock-up `.wall`): a row per person, a cell per
 *                  day. Solid kind colour = approved, striped = waiting,
 *                  "H" = a holiday on that person's own calendar, grey = not a
 *                  working day there, an empty working day = press to apply
 *                  for that person on that day. Arrow keys move, Enter acts.
 *  - By department the heatmap that used to sit on Overview, unchanged.
 *
 * Every read goes to `pb.timeoff` (officer gate, then sudo, company-scoped).
 */
import { Component, onWillStart, onWillUpdateProps, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { ic } from "@pb_timeoff/js/pbto_icons";
import { LeaveMonth, monthLabel } from "@pb_timeoff/js/leave_month";
import { peopleWord } from "@pb_timeoff/js/timeoff_tabs";

const MODEL = "pb.timeoff";
export const WALL_PAGE = 50;
const VIEWS = ["person", "month", "dept"];
/** TIMEOFF2 P7 (O14): the view a first visit opens on. */
export const DEFAULT_VIEW = "person";
const { DateTime } = luxon;

function errText(e) {
    return (e && e.data && e.data.message) || (e && e.message) || _t("Something went wrong.");
}
function recallView() {
    try {
        const v = window.localStorage.getItem(`pbto:calview:${user.userId}`);
        return VIEWS.includes(v) ? v : DEFAULT_VIEW;
    } catch {
        return DEFAULT_VIEW;
    }
}
function rememberView(v) {
    try {
        window.localStorage.setItem(`pbto:calview:${user.userId}`, v);
    } catch {
        // storage blocked: the tab simply opens on By person next time
    }
}

// ======================================================================= By person
export class PbtoWall extends Component {
    static template = "pb_timeoff.Wall";
    static props = {
        scope: { type: Object },
        month: { type: String },
        refreshKey: { type: Number, optional: true },
        onPerson: { type: Function },
        onApply: { type: Function },
        onClearScope: { type: Function, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.ic = ic;
        this.state = useState({
            loading: true, error: "", data: null, offset: 0, onlyOff: false, r: 0, c: -1,
        });
        this._seq = 0;
        onWillStart(() => this.load(this.props));
        onWillUpdateProps((next) => {
            const scopeChanged = JSON.stringify(next.scope) !== JSON.stringify(this.props.scope);
            if (scopeChanged || next.month !== this.props.month) {
                this.state.offset = 0;
                this.state.r = 0;
                this.state.c = -1;
            }
            if (scopeChanged || next.month !== this.props.month || next.refreshKey !== this.props.refreshKey) {
                this.load(next);
            }
        });
    }

    async load(props = this.props) {
        const seq = ++this._seq;
        this.state.loading = true;
        this.state.error = "";
        try {
            const d = await this.orm.call(MODEL, "get_calendar_people", [], {
                scope: props.scope, month: props.month, offset: this.state.offset,
                limit: WALL_PAGE, only_off: this.state.onlyOff,
            });
            if (seq !== this._seq) { return; }
            this.state.data = d;
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
    }

    get d() { return this.state.data || {}; }
    get days() { return this.d.days || []; }
    get rows() { return this.d.rows || []; }
    get todayIso() { return this.d.today || DateTime.now().toISODate(); }
    get limit() { return this.d.limit_per_day || 3; }
    count(day) { return (this.d.counts || {})[day.date] || 0; }
    /** TIMEOFF2 P5 (ruling A20): judged per department by the server —
     *  a team of 4 or more with a quarter of it (at least 2) off. */
    teams(day) { return (this.d.too_many || {})[day.date] || []; }
    hot(day) {
        if (this.d.too_many) { return this.teams(day).length > 0; }
        return this.count(day) >= this.limit;
    }
    countTitle(day) {
        const n = this.count(day);
        const people = n === 1 ? _t("1 person off") : _t("%s people off", n);
        const teams = this.teams(day);
        if (teams.length) {
            const list = teams.map((t) => _t("%(team)s: %(off)s of %(people)s off",
                { team: t.department, off: t.off, people: t.people })).join("; ");
            return _t("%(people)s. Too many from one team: %(list)s", { people, list });
        }
        return people;
    }
    get hasFilters() {
        const sc = this.props.scope || {};
        return Boolean(sc.department_id || sc.q || this.state.onlyOff);
    }

    // ---------------------------------------------------------------- cells
    cell(row, day) { return (row.cells || {})[day.date] || {}; }
    cellClass(row, day) {
        const c = this.cell(row, day);
        const today = day.date === this.todayIso ? " td" : "";
        if (c.off) { return `c we${today}`; }
        if (c.holiday) { return `c ho${today}`; }
        if (c.leave) { return `c lv${c.leave.state === "approved" ? "" : " pd"}${today}`; }
        return `c free${today}`;
    }
    cellStyle(row, day) {
        const c = this.cell(row, day);
        return c.leave ? `--c: ${c.leave.color}` : "";
    }
    stateWord(lv) { return lv.state === "approved" ? _t("approved") : _t("waiting for approval"); }
    dayText(day) { return DateTime.fromISO(day.date).toFormat("ccc d LLL"); }
    cellLabel(row, day) {
        const c = this.cell(row, day);
        const who = row.employee.name;
        if (c.leave) { return `${who} · ${c.leave.kind} · ${c.leave.range} · ${this.stateWord(c.leave)}`; }
        if (c.holiday) {
            return c.holiday.kind_label
                ? `${who} · ${this.dayText(day)} · ${c.holiday.name} · ${c.holiday.kind_label}`
                : `${who} · ${this.dayText(day)} · ${c.holiday.name}`;
        }
        if (c.off) { return _t("%(who)s · %(day)s · not a working day", { who, day: this.dayText(day) }); }
        return _t("Apply for %(who)s on %(day)s", { who, day: this.dayText(day) });
    }
    rowSub(row) {
        const e = row.employee;
        return this.d.multi_country && e.country_code ? `${e.country_code} · ${e.department || ""}` : e.department || "";
    }
    tabIndex(r, c) {
        // one cell takes Tab (roving): the last one focused, else the first name
        const rr = Math.min(this.state.r, Math.max(0, this.rows.length - 1));
        return rr === r && this.state.c === c ? "0" : "-1";
    }

    act(row, day, ev) {
        const c = this.cell(row, day);
        if (c.leave) {
            this.props.onPerson(row.employee, ev && ev.currentTarget, false, c.leave.id);
        } else if (!c.off && !c.holiday) {
            this.props.onApply(row.employee, day.date);
        }
    }
    openRow(row, ev) { this.props.onPerson(row.employee, ev && ev.currentTarget); }
    focusAt(r, c) {
        this.state.r = r;
        this.state.c = c;
        const el = document.querySelector(`.pbto-wall [data-r="${r}"][data-c="${c}"]`);
        if (el) { el.focus(); }
    }
    /** Arrow keys move between the cells (column -1 = the name), Home/End
     *  jump along the row, Enter or Space acts. */
    onKey(ev) {
        const t = ev.target.closest("[data-r]");
        if (!t) { return; }
        const r = Number(t.dataset.r);
        const c = Number(t.dataset.c);
        const lastR = this.rows.length - 1;
        const lastC = this.days.length - 1;
        let nr = r;
        let nc = c;
        switch (ev.key) {
            case "ArrowRight": nc = Math.min(lastC, c + 1); break;
            case "ArrowLeft": nc = Math.max(-1, c - 1); break;
            case "ArrowDown": nr = Math.min(lastR, r + 1); break;
            case "ArrowUp": nr = Math.max(0, r - 1); break;
            case "Home": nc = -1; break;
            case "End": nc = lastC; break;
            case "Enter":
            case " ": {
                ev.preventDefault();
                const row = this.rows[r];
                if (!row) { return; }
                if (c < 0) { this.openRow(row, ev); } else { this.act(row, this.days[c], ev); }
                return;
            }
            default: return;
        }
        ev.preventDefault();
        this.focusAt(nr, nc);
    }
    onFocus(r, c) { this.state.r = r; this.state.c = c; }

    // ---------------------------------------------------------------- paging, filters
    get footLabel() {
        const total = this.d.total || 0;
        if (!total) { return ""; }
        const a = (this.d.offset || 0) + 1;
        const b = Math.min((this.d.offset || 0) + this.rows.length, total);
        return _t("Showing %(a)s–%(b)s of %(n)s", { a, b, n: total });
    }
    get canPrev() { return (this.d.offset || 0) > 0; }
    get canNext() { return (this.d.offset || 0) + this.rows.length < (this.d.total || 0); }
    page(delta) {
        this.state.offset = Math.max(0, (this.d.offset || 0) + delta * WALL_PAGE);
        this.state.r = 0;
        this.state.c = -1;
        this.load();
    }
    setOnlyOff(on) {
        if (on === this.state.onlyOff) { return; }
        this.state.onlyOff = on;
        this.state.offset = 0;
        this.state.r = 0;
        this.state.c = -1;
        this.load();
    }
    get everyoneLabel() { return _t("Everyone"); }
    get offLabel() { return _t("Off this month"); }
    clearFilters() {
        this.state.onlyOff = false;
        this.state.offset = 0;
        if (this.props.onClearScope && (this.props.scope.department_id || this.props.scope.q)) {
            this.props.onClearScope();
        } else {
            this.load();
        }
    }
    get kinds() { return this.d.kinds_used || []; }
    get truncatedNote() {
        return _t("Partial: more than %s requests this month. Narrow the filters to see every one.", 3000);
    }
    peopleLine() { return peopleWord(this.d.people || 0); }
}

// ======================================================================= the tab
export class PbtoCalendar extends Component {
    static template = "pb_timeoff.Calendar";
    static components = { LeaveMonth, PbtoWall };
    static props = {
        scope: { type: Object },
        month: { type: String },
        refreshKey: { type: Number, optional: true },
        onMonth: { type: Function },
        onPerson: { type: Function },
        onApply: { type: Function },
        onClearScope: { type: Function, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.ic = ic;
        this.state = useState({ view: recallView(), heat: null, heatLoading: false, heatError: "" });
        this._seq = 0;
        onWillStart(() => (this.state.view === "dept" ? this.loadHeat(this.props) : null));
        onWillUpdateProps((next) => {
            if (this.state.view !== "dept") { return; }
            if (JSON.stringify(next.scope) !== JSON.stringify(this.props.scope)
                    || next.month !== this.props.month || next.refreshKey !== this.props.refreshKey) {
                this.loadHeat(next);
            }
        });
    }

    get views() {
        return [
            { key: "person", label: _t("By person") },
            { key: "month", label: _t("Month") },
            { key: "dept", label: _t("By department") },
        ];
    }
    setView(v) {
        if (!VIEWS.includes(v) || v === this.state.view) { return; }
        this.state.view = v;
        rememberView(v);
        if (v === "dept") { this.loadHeat(this.props); }
    }
    get title() {
        return { month: _t("Leave calendar"), person: _t("Who is off"), dept: _t("Absence heatmap") }[this.state.view];
    }
    get monthText() { return monthLabel(this.props.month); }
    get isThisMonth() { return this.props.month === DateTime.now().toFormat("yyyy-MM"); }

    // ---------------------------------------------------------------- By department
    async loadHeat(props = this.props) {
        const seq = ++this._seq;
        this.state.heatLoading = true;
        this.state.heatError = "";
        try {
            const d = await this.orm.call(MODEL, "get_calendar_heatmap", [], {
                scope: props.scope, month: props.month });
            if (seq !== this._seq) { return; }
            this.state.heat = d.heatmap;
        } catch (e) {
            if (seq === this._seq) { this.state.heatError = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.heatLoading = false; }
        }
    }
    get heatmap() { return this.state.heat || { days: [], rows: [], max: 0 }; }
    cellTone(count) {
        const max = this.heatmap.max || 1;
        if (!count) { return 0; }
        return Math.min(4, Math.ceil((4 * count) / max));
    }
    openDayInLeaves(iso) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: _t("Time Off — %s", iso),
            res_model: "hr.leave",
            views: [[false, "list"], [false, "form"]],
            domain: [["request_date_from", "<=", iso], ["request_date_to", ">=", iso],
                     ["state", "in", ["confirm", "validate1", "validate"]]],
            target: "current",
        });
    }
}
