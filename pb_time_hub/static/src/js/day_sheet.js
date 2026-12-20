/** @odoo-module **/
/**
 * <DaySheet/> — TIMESHEETS stage 3: what a click on a Timeline day opens.
 *
 * One compact row per person rostered or clocked that day, on a shared time
 * axis (shift band behind, worked bar, overtime part, night part, late / left
 * early gap), with the day's hours under their easier names. A row expands to
 * show every raw clock record with its source. The same rows, one per day,
 * are the one-person view ("mode: person").
 *
 * Data: ONE call, `pb.time.review.get_day(..., {sheet: true})`. Read-only:
 * nothing here edits a time; a row with an open exception links to the
 * Exceptions tab (the host's `onOpenExceptions`).
 *
 * Big days: rows are drawn 200 at a time ("Show 200 more"), so a 400-person
 * day paints at once.
 */
import { Component, useState, useRef, onWillStart, useExternalListener, toRaw } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { WfDrawer } from "@pb_wf_kit/js/wf_drawer";
import { clockLabel, dayLabel } from "@pb_wf_kit/js/wf_time_picker";
import { ic } from "@pb_import_kit/js/import_icons";
import { hoursText, minutesText } from "./hours_format";

const MODEL = "pb.time.review";
const PAGE = 200;

export class DaySheet extends Component {
    static template = "pb_time_hub.DaySheet";
    static components = { WfDrawer };
    static props = {
        start: String,
        end: String,
        day: String,
        filters: { optional: true },
        search: { type: String, optional: true },
        // the Timeline's "All employees / With entries / Needs review / Over
        // the limit" choice: the day lists the same people as the tile
        focus: { type: String, optional: true },
        // open straight on one person's period (the Hours grid name / cell)
        personId: { optional: true },
        expandDay: { optional: true },
        // S4: "8.5" or "8 h 30 min", the person's choice above the grid
        hoursStyle: { type: String, optional: true },
        onClose: Function,
        onOpenExceptions: { type: Function, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.searchRef = useRef("search");
        this.state = useState({
            day: this.props.day,
            personId: this.props.personId || false,
            back: null,              // the day view to go back to from a person
            data: null, busy: true, error: "",
            filter: "all", q: "", limit: PAGE,
            open: {},                // row key -> expanded
        });
        if (this.props.personId && this.props.expandDay) {
            this.state.open[`${this.props.personId}-${this.props.expandDay}`] = true;
        }
        this._seq = 0;
        useExternalListener(document, "keydown", this.onKeydown);
        onWillStart(() => this.load());
    }

    ic(n, s = 15) { return ic(n, s); }

    // ------------------------------------------------------------ data
    async load() {
        const seq = ++this._seq;
        this.state.busy = true;
        this.state.error = "";
        try {
            const data = await this.orm.call(MODEL, "get_day",
                [this.props.start, this.props.end, this.state.day,
                 this.props.filters || {}, this.props.search || "", false,
                 this.state.personId ? "all" : (this.props.focus || "all")],
                { sheet: true, employee_id: this.state.personId || false });
            if (seq !== this._seq) { return; }
            this.state.data = data;
            this.state.limit = PAGE;
        } catch (e) {
            if (seq !== this._seq) { return; }
            const msg = e && e.data && e.data.message;
            this.state.error = (msg && !/Traceback|odoo|\.py/i.test(msg))
                ? msg : _t("Check your connection, then try again.");
        } finally {
            if (seq === this._seq) { this.state.busy = false; }
        }
    }

    goDay(iso) {
        // never blocked by a load in flight: the newest day wins (`_seq`)
        if (!iso) { return; }
        this.state.day = iso;
        this.state.open = {};
        this.load();
    }

    openPerson(row) {
        this.state.back = { day: this.state.day, filter: this.state.filter, q: this.state.q,
            open: { ...this.state.open }, label: (this.state.data && this.state.data.title) || "" };
        this.state.personId = row.id;
        this.state.open = { [`${row.id}-${row.date}`]: true };
        this.state.data = null;
        this.load();
    }

    backToDay() {
        const b = this.state.back;
        if (!b) { return; }
        this.state.personId = false;
        this.state.back = null;
        this.state.day = b.day;
        this.state.filter = b.filter;
        this.state.q = b.q;
        this.state.open = b.open;
        this.state.data = null;
        this.load();
    }

    close() { this.props.onClose(this.state.day); }

    toggle(row) {
        this.state.open = { ...this.state.open, [row.key]: !this.state.open[row.key] };
    }

    /** a click on the row (not on one of its buttons) opens or closes it */
    rowClick(ev, row) {
        if (ev.target.closest("button, a, input")) { return; }
        this.toggle(row);
    }

    fixOnExceptions(row) {
        if (this.props.onOpenExceptions) {
            this.props.onOpenExceptions(row.id, row.date);
        }
    }

    onKeydown(ev) {
        if (!this.state.data || this.isPerson) { return; }
        const t = ev.target;
        const typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable);
        if (ev.key === "/" && !typing) {
            ev.preventDefault();
            // the hub's own "/" (filter kit, on window) must not take it next
            ev.stopPropagation();
            this.searchRef.el && this.searchRef.el.focus();
            return;
        }
        if (typing || ev.altKey || ev.ctrlKey || ev.metaKey) { return; }
        const top = document.querySelectorAll(".wfdr-scrim");
        const mine = t && t.closest && t.closest(".pbdy");
        if (!mine && top.length > 1) { return; }
        if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") {
            // step from the day asked for, not the day last loaded, so quick
            // presses are never lost while a day is still loading
            const next = this.stepDay(ev.key === "ArrowRight" ? 1 : -1);
            if (next) { ev.preventDefault(); this.goDay(next); }
        }
    }

    /** the day `n` days from the current one, inside the period, or false */
    stepDay(n) {
        const [y, m, d] = this.state.day.split("-").map(Number);
        const dt = new Date(Date.UTC(y, m - 1, d + n));
        const iso = dt.toISOString().slice(0, 10);
        return iso >= this.props.start && iso <= this.props.end ? iso : false;
    }

    // ------------------------------------------------------------ words
    get isPerson() { return !!this.state.personId; }

    get title() {
        const d = this.state.data;
        if (!this.isPerson && (!d || d.day !== this.state.day)) {
            // the day asked for shows at once, while its rows load
            const cross = this.props.start.slice(0, 4) !== this.props.end.slice(0, 4);
            return dayLabel(this.state.day, cross);
        }
        if (!d) { return this.isPerson ? _t("Loading…") : ""; }
        return this.isPerson ? (d.person && d.person.name) || "" : d.title;
    }

    get subtitle() {
        const d = this.state.data;
        if (!d) { return ""; }
        if (this.isPerson) {
            return _t("Whole period · %s", d.period_label);
        }
        const s = d.summary;
        const parts = [_t("%(n)s of %(m)s clocked in", { n: s.clocked, m: s.rostered })];
        if (s.late) { parts.push(_t("%s late", s.late)); }
        if (s.missing) { parts.push(_t("%s no clock times", s.missing)); }
        if (s.leave) { parts.push(_t("%s on leave", s.leave)); }
        return parts.join(" · ");
    }

    get chips() {
        const rows = (this.state.data && this.state.data.rows) || [];
        const n = (f) => rows.filter(f).length;
        return [
            { key: "all", label: _t("All"), n: rows.length },
            { key: "review", label: _t("Needs a look"), n: n((r) => r.flags.review), tone: "warn" },
            { key: "late", label: _t("Late"), n: n((r) => r.flags.late), tone: "warn" },
            { key: "missing", label: _t("No clock times"), n: n((r) => r.flags.missing), tone: "bad" },
            { key: "leave", label: _t("On leave"), n: n((r) => r.flags.leave), tone: "teal" },
        ];
    }

    setFilter(key) { this.state.filter = key; this.state.limit = PAGE; }
    onSearch(ev) { this.state.q = ev.target.value; this.state.limit = PAGE; }

    get filtered() {
        const rows = (this.state.data && this.state.data.rows) || [];
        if (this.isPerson) { return rows; }
        const f = this.state.filter;
        const q = (this.state.q || "").trim().toLowerCase();
        return rows.filter((r) => (f === "all" || r.flags[f])
            && (!q || `${r.name} ${r.department}`.toLowerCase().includes(q)));
    }
    get shown() { return this.filtered.slice(0, this.state.limit); }
    get more() { return Math.max(0, this.filtered.length - this.state.limit); }
    showMore() { this.state.limit += PAGE; }

    get measures() {
        return [
            { key: "normal", label: _t("Normal hours") },
            { key: "overtime", label: _t("Overtime worked") },
            { key: "approved", label: _t("Overtime approved") },
            { key: "excess", label: _t("Over the limit (estimate)") },
            { key: "bonus", label: _t("Bonus hours approved") },
            { key: "night", label: _t("Night hours") },
        ];
    }

    /** every hours figure goes through the one helper (S4) */
    fmt(n) { return hoursText(n, this.props.hoursStyle || "decimal"); }
    /** "2.5 h" or "2 h 30 min": an amount on its own, with its unit */
    fmtUnit(n) {
        return (this.props.hoursStyle || "decimal") === "hm" ? this.fmt(n) : _t("%s h", this.fmt(n));
    }
    hoursCell(row, key) {
        if (!row.hours) { return "—"; }
        if (row.kind !== "work") { return "—"; }
        const v = row.hours[key] || 0;
        return this.fmt(v);
    }
    /** Overtime as the Hours grid's Overall tag, "OT 5 h" — no plus sign
     *  that reads as "add this" (fix round 2). '' when there is none. */
    otTag(row) {
        if (row.pending_update || !row.hours || row.kind !== "work" || !row.hours.overtime) { return ""; }
        return _t("OT %s", this.fmt(row.hours.overtime));
    }
    otTitle(row) {
        return `${_t("Overtime worked")} ${this.fmt(row.hours.overtime)}`;
    }
    /** A total: in the "8 h 30 min" style, the sum of the whole minutes each
     *  row shows (fix round 1, C4), so it adds up to what the user sees. */
    fmtTotal(key) {
        const d = this.state.data || {};
        const style = this.props.hoursStyle || "decimal";
        if (style === "hm" && d.totals_minutes && key in d.totals_minutes) {
            return minutesText(d.totals_minutes[key], style);
        }
        return this.fmt((d.totals || {})[key]);
    }
    get totalsLine() {
        const t = this.state.data && this.state.data.totals;
        if (!t) { return []; }
        return [
            { key: "normal", label: _t("Normal hours"), v: this.fmtTotal("normal") },
            { key: "overtime", label: _t("Overtime worked"), v: this.fmtTotal("overtime") },
            { key: "excess", label: _t("Over the limit (estimate)"), v: this.fmtTotal("excess") },
        ];
    }

    eventDir(e) {
        return e.dir === "in" ? _t("In") : e.dir === "out" ? _t("Out") : _t("Tap");
    }

    // ------------------------------------------------------------ axis
    /** [start, end] minutes of the shared axis, whole hours, at least 12 h. */
    get axis() {
        // one pass per loaded day, not one per bar: every bar asks for the
        // axis, and reading 400 reactive rows 400 times froze a big day
        const data = this.state.data;
        const raw = data ? toRaw(data) : null;
        if (raw && this._axisFor === raw) { return this._axis; }
        const rows = (raw && raw.rows) || [];
        let lo = 360, hi = 1080;
        for (const r of rows) {
            const pts = [];
            if (r.shift && r.shift.s !== null) { pts.push(r.shift.s, r.shift.e); }
            for (const p of r.parts) { pts.push(p.s, p.e); }
            for (const e of r.events) { pts.push(e.m); }
            for (const m of pts) {
                if (m === null || m === undefined) { continue; }
                lo = Math.min(lo, m);
                hi = Math.max(hi, m);
            }
        }
        lo = Math.max(-720, Math.floor(lo / 60) * 60 - 60);
        hi = Math.min(2160, Math.ceil(hi / 60) * 60 + 60);
        if (hi - lo < 720) { hi = lo + 720; }
        this._axisFor = raw;
        this._axis = [lo, hi];
        return this._axis;
    }
    get ticks() {
        const [lo, hi] = this.axis;
        // three or four labels fit the bar at 1280 px; more would overlap
        const step = hi - lo > 1080 ? 720 : 360;
        const out = [];
        for (let m = Math.ceil(lo / step) * step; m <= hi; m += step) {
            const left = this.pct(m);
            const shift = left < 10 ? "0%" : left > 90 ? "-100%" : "-50%";
            out.push({ m, label: clockLabel(m), style: `left:${left}%;transform:translateX(${shift})` });
        }
        return out;
    }
    pct(m) {
        const [lo, hi] = this.axis;
        return Math.max(0, Math.min(100, ((m - lo) / (hi - lo)) * 100));
    }
    barStyle(s, e) {
        const a = this.pct(s);
        const b = this.pct(e);
        return `left:${a}%;width:${Math.max(0.6, b - a)}%`;
    }
    barTitle(row) {
        const bits = [];
        if (row.shift) {
            const end = row.shift.next_day ? _t("%s next day", row.shift.end) : row.shift.end;
            bits.push(_t("Shift %(a)s – %(b)s", { a: row.shift.start, b: end }));
        }
        if (row.clock_in) { bits.push(_t("Clock in %s", row.clock_in)); }
        if (row.clock_out) { bits.push(_t("Clock out %s", row.clock_out)); }
        if (row.late) { bits.push(_t("Late %s min", row.late)); }
        if (row.early) { bits.push(_t("Left %s min early", row.early)); }
        return bits.join(" · ");
    }
    get prevAria() {
        const d = this.state.data;
        return d && d.prev_label ? _t("Day before: %s", d.prev_label) : _t("Day before");
    }
    get nextAria() {
        const d = this.state.data;
        return d && d.next_label ? _t("Day after: %s", d.next_label) : _t("Day after");
    }
    get backLabel() {
        const b = this.state.back;
        return _t("Back to %s", (b && b.label) || _t("the day"));
    }
    get moreLabel() { return _t("Show %s more", Math.min(this.more, PAGE)); }
    seeLabel(row) { return _t("See %s for the whole period", row.name); }
    rowLabel(row) {
        return this.isPerson ? row.day_label : row.name;
    }
    expandLabel(row) {
        return this.state.open[row.key]
            ? _t("Hide clock records for %s", this.rowLabel(row))
            : _t("Show clock records for %s", this.rowLabel(row));
    }
}
