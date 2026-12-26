/** @odoo-module **/
/**
 * TIMEOFF2 P4 — TIME OFF › Holiday calendar, and Overview's "Next holidays".
 *
 *  - PbtoHolidays      the tab: "Year view · Compare countries", the year
 *                      (this year and next), twelve small Monday-first months
 *                      with every holiday day filled in its kind's colour (and
 *                      named in its tooltip and in the list beside — never
 *                      colour alone), two counters, the list. "All" countries
 *                      → Compare countries. The catch-up line and its review,
 *                      and the "Working-hours calendars" list.
 *  - PbtoNextHolidays  Overview's side card: the next five holidays for the
 *                      shared line's country (country code shown on "All").
 *
 * "Add a day", "Import calendar" and "Paste a list" open the Holidays
 * screen's OWN dialogs (PbHolidays in dialog-only mode) with the country
 * preselected — reused, not rebuilt.
 */
import { Component, onWillStart, onWillUpdateProps, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { formatInteger } from "@web/views/fields/formatters";
import { ic } from "@pb_timeoff/js/pbto_icons";
import { PbHolidays } from "@pb_timeoff/js/pb_holidays";
import { PbtoHolidayFix } from "@pb_timeoff/js/timeoff_fix";
import { peopleWord } from "@pb_timeoff/js/timeoff_tabs";

const MODEL = "pb.timeoff";
const HMODEL = "pb.holidays";
const { DateTime } = luxon;

function errText(e) {
    return (e && e.data && e.data.message) || (e && e.message) || _t("Something went wrong.");
}
export function inDays(n) {
    if (n === 0) { return _t("today"); }
    if (n === 1) { return _t("tomorrow"); }
    return _t("in %s days", n);
}
/** 4,520 — never 4520. */
export function num(n) {
    return formatInteger(Number(n) || 0);
}
function holidaysWord(n) {
    return Number(n) === 1 ? _t("1 holiday") : _t("%s holidays", n);
}
function requestsWord(n) {
    return Number(n) === 1 ? _t("1 leave request re-counted") : _t("%s leave requests re-counted", num(n));
}

// ======================================================================= the tab
export class PbtoHolidays extends Component {
    static template = "pb_timeoff.Holidays";
    static components = { PbHolidays, PbtoHolidayFix };
    static props = {
        scope: { type: Object },
        download: { type: Function, optional: true },
        publicView: { type: Boolean, optional: true },
        manage: { type: Boolean, optional: true },
        year: { type: Number, optional: true },
        refreshKey: { type: Number, optional: true },
        onCountry: { type: Function, optional: true },
        onChanged: { type: Function, optional: true },
    };

    dayKey(ev, cell) {
        if (["Enter", " "].includes(ev.key)) {
            ev.preventDefault();
            this.state.selected = cell.key;
        }
    }
    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.ic = ic;
        this.peopleWord = (n) => peopleWord(num(n));
        this.num = num;
        this.state = useState({
            loading: true, error: "", data: null,
            year: this.props.year || DateTime.now().year, selected: "",
            compare: false,
            open: null,                 // the Holidays dialog to open
            review: null,               // the catch-up review
            fix: null,                  // P7: "Fix this" over a blocked review row
            cals: { open: false, loading: false, data: null, error: "", saving: 0 },
        });
        this._seq = 0;
        this._nonce = 0;
        onWillStart(() => this.load(this.props));
        onWillUpdateProps((next) => {
            if (JSON.stringify(next.scope) !== JSON.stringify(this.props.scope)
                    || next.refreshKey !== this.props.refreshKey) {
                if ((next.scope || {}).country !== (this.props.scope || {}).country) {
                    this.state.compare = false;
                }
                this.load(next);
            }
        });
    }

    async load(props = this.props) {
        const seq = ++this._seq;
        this.state.loading = true;
        this.state.error = "";
        try {
            const d = await this.orm.call(MODEL, props.publicView ? "public_holiday_year" : "get_holiday_calendar", [], {
                scope: props.scope, year: this.state.year });
            if (seq !== this._seq) { return; }
            this.state.data = d;
            this.state.year = d.year;
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
        if (this.state.cals.open) { this.loadCalendars(); }
    }

    // ---------------------------------------------------------------- getters
    get d() { return this.state.data || {}; }
    get v() { return this.d.view || {}; }
    get countryMode() { return this.d.mode === "year"; }
    get showCompare() { return !this.countryMode || this.state.compare; }
    get years() { return this.d.years || []; }
    get canPrev() { return this.years.length && this.state.year > this.years[0]; }
    get canNext() { return this.years.length && this.state.year < this.years[this.years.length - 1]; }
    get kinds() { return this.d.kinds || []; }
    get title() {
        if (!this.props.year || this.showCompare || !this.v.name) return _t("Holiday calendar %s", this.state.year);
        return _t("%(country)s · %(year)s", {country: this.v.name, year: this.state.year});
    }
    get yearSummary() {
        const dates = Object.keys(this.v.days || {}).sort();
        if (!dates.length) return _t("No holidays yet");
        const next = dates.find(day => day >= this.d.today);
        if (!next) return _t("No more holidays this year");
        return _t("%(date)s · %(name)s", {
            date: DateTime.fromISO(next).toFormat("d MMM"), name: this.v.days[next].name,
        });
    }
    get catchup() { return this.d.catchup || {}; }
    get catchupLines() {
        if (this.countryMode) { return this.catchup.sentence ? [this.catchup] : []; }
        return this.catchup.lines || [];
    }
    get canAdd() { return this.props.manage && this.countryMode && this.d.can_edit && (this.d.targets || []).length > 0; }
    get emptyYearText() { return _t("No holidays yet in %s", this.state.year); }
    get emptyCountryText() {
        return _t("No holidays yet for %(country)s in %(year)s", { country: this.v.name || "", year: this.state.year });
    }
    get daysOffText() { return _t("days off in %s", this.state.year); }
    calSub(row) {
        const bits = [];
        if ((this.state.cals.data || {}).many_companies) { bits.push(row.company); }
        if (row.tz) { bits.push(row.tz); }
        if (row.default) { bits.push(_t("company default")); }
        return bits.join(" · ");
    }
    get peopleLine() { if (this.props.publicView) return this.v.name; return `${this.v.name || ""} · ${peopleWord(num(this.v.people || 0))}`; }
    get hintCountry() { return this.v.name || ""; }

    /** Twelve months, Monday first, each day {n, iso, cls, title}. */
    get dayDetails() {
        const iso = this.state.selected;
        return (this.v.holidays || []).filter(h => h.date <= iso &&
            DateTime.fromISO(h.date).plus({days: h.days - 1}).toISODate() >= iso);
    }
    get months() {
        const days = this.v.days || {};
        const off = new Set(this.v.nonworking || []);
        const today = this.d.today;
        const out = [];
        for (let m = 1; m <= 12; m++) {
            const first = DateTime.fromObject({ year: this.state.year, month: m, day: 1 });
            const lead = first.weekday - 1;
            const cells = [];
            for (let i = 0; i < lead; i++) { cells.push({ key: `b${i}`, blank: true }); }
            for (let d = 1; d <= first.daysInMonth; d++) {
                const iso = first.set({ day: d }).toISODate();
                const h = days[iso];
                const cls = [h ? `h k-${h.kind}` : (off.has(iso) ? "we" : ""), iso === today ? "td" : ""]
                    .filter(Boolean).join(" ");
                cells.push({ key: iso, n: d, cls, title: h ? `${h.name} · ${h.kind_label}` : "",
                             label: h ? `${first.set({ day: d }).toFormat("d MMMM")} · ${h.name} · ${h.kind_label}` : "" });
            }
            out.push({ key: m, name: first.toFormat("MMMM"), cells });
        }
        return out;
    }
    get weekLetters() {
        const monday = DateTime.fromObject({ year: 2024, month: 1, day: 1 });
        return [0, 1, 2, 3, 4, 5, 6].map((i) => ({ key: i, l: monday.plus({ days: i }).toFormat("ccccc") }));
    }
    holSub(h) {
        const bits = [h.weekday];
        if (h.days > 1) { bits.push(_t("%s days", h.days)); }
        if (!h.past && h.days_away >= 0) { bits.push(inDays(h.days_away)); }
        if (h.today) { bits.push(_t("today")); }
        if (h.long_weekend && !h.past) { bits.push(_t("long weekend")); }
        return bits.join(" · ");
    }

    // ---------------------------------------------------------------- actions
    setYear(delta) {
        const y = this.state.year + delta;
        if (!this.years.includes(y)) { return; }
        this.state.selected = ""; this.state.year = y;
        this.load();
    }
    setCompare(on) {
        if (!this.countryMode) { return; }
        this.state.compare = on;
    }
    pickCountry(code) {
        this.state.compare = false;
        if (this.props.onCountry) { this.props.onCountry(code); }
    }
    /** Open one of the Holidays screen's own dialogs, for the chosen
     *  country, on the (first) company that has a calendar of it. */
    openDialog(mode) {
        const target = (this.d.targets || [])[0];
        if (!target) { return; }
        this.state.open = { mode, year: this.state.year, companyId: target.company_id, country: this.v.code,
                            label: `${target.company} · ${this.v.name}`, nonce: ++this._nonce };
    }
    onDialogDone() {
        this.state.open = null;
        this.load();
        if (this.props.onChanged) { this.props.onChanged(); }
    }
    onDialogClose() { this.state.open = null; }

    // ---------------------------------------------------------------- catch-up
    async openReview(code) {
        this.state.review = { code, loading: true, error: "", data: null, picks: {}, second: {},
                              busy: 0, results: {} };
        try {
            const d = await this.orm.call(HMODEL, "catchup_preview", [code], {});
            if (!this.state.review) { return; }
            const picks = {};
            for (const cal of d.calendars || []) {
                for (const m of cal.missing || []) {
                    // a calendar nobody works on is offered, not ticked
                    picks[`${cal.id}:${m.key}`] = !m.clash && !m.blocked && !m.needs_second && cal.people > 0;
                }
            }
            Object.assign(this.state.review, { loading: false, data: d, picks });
        } catch (e) {
            if (this.state.review) { Object.assign(this.state.review, { loading: false, error: errText(e) }); }
        }
    }
    closeReview() {
        const changed = this.state.review && Object.keys(this.state.review.results || {}).length;
        this.state.review = null;
        if (changed) {
            this.load();
            if (this.props.onChanged) { this.props.onChanged(); }
        }
    }
    pickKey(cal, m) { return `${cal.id}:${m.key}`; }
    togglePick(cal, m) {
        const k = this.pickKey(cal, m);
        this.state.review.picks[k] = !this.state.review.picks[k];
    }
    toggleSecond(cal, m) {
        const k = this.pickKey(cal, m);
        this.state.review.second[k] = !this.state.review.second[k];
        if (this.state.review.second[k]) { this.state.review.picks[k] = true; }
    }
    calPicked(cal) {
        return (cal.missing || []).filter((m) => !m.clash && !m.blocked && this.state.review.picks[this.pickKey(cal, m)]);
    }
    calRecount(cal) {
        return this.calPicked(cal).reduce((a, m) => a + (m.leaves || 0), 0);
    }
    calBlocked(cal) {
        // a holiday that needs the second confirmation is ticked but not confirmed
        return this.calPicked(cal).some((m) => m.needs_second && !this.state.review.second[this.pickKey(cal, m)]);
    }
    async applyCal(cal) {
        const r = this.state.review;
        if (!r || r.busy) { return; }
        const picked = this.calPicked(cal);
        if (!picked.length) { return; }
        r.busy = cal.id;
        try {
            const res = await this.orm.call(HMODEL, "catchup_apply", [r.code, cal.id,
                picked.map((m) => m.key)], {
                confirmed: picked.filter((m) => r.second[this.pickKey(cal, m)]).map((m) => m.key) });
            r.results[cal.id] = res;
            const n = (res.added || []).length;
            this.notif.add(n === 1 ? _t("1 holiday added to %s.", cal.name) : _t("%(n)s holidays added to %(cal)s.", { n, cal: cal.name }),
                { type: n ? "success" : "warning" });
        } catch (e) {
            this.notif.add(errText(e), { type: "danger" });
        } finally {
            if (this.state.review) { this.state.review.busy = 0; }
        }
    }
    reviewSummary(cal) {
        const n = this.calPicked(cal).length;
        return n ? `${holidaysWord(n)} · ${requestsWord(this.calRecount(cal))}` : _t("Nothing ticked");
    }
    // ---------------------------------------------------------------- P7: Fix this
    /** Open the guided fix for a "Cannot be added yet" row (O13). */
    openFix(cal, m) {
        const r = this.state.review;
        if (!r) { return; }
        this.state.fix = { calId: cal.id, mkey: m.key,
                           target: { country: r.code, calendarId: cal.id, key: m.key, name: m.name, label: m.label } };
    }
    closeFix() { this.state.fix = null; }
    /** Nothing blocks the holiday any more: the row takes the fresh numbers
     *  and is ticked (never added — the officer still presses Add). */
    onFixResolved(item) {
        const f = this.state.fix;
        const r = this.state.review;
        if (!f || !r || !r.data) { return; }
        const cal = (r.data.calendars || []).find((c) => c.id === f.calId);
        const m = cal && (cal.missing || []).find((x) => x.key === f.mkey);
        if (!m) { return; }
        Object.assign(m, item, { blocked: false });
        if (!m.clash && !m.needs_second && cal.people > 0) { r.picks[this.pickKey(cal, m)] = true; }
    }
    missingLine(m) {
        if (m.clash) { return _t("Another holiday is already on that day here."); }
        if (m.blocked) { return _t("Cannot be added yet"); }
        return requestsWord(m.leaves || 0);
    }
    fmtDays(n) {
        const v = Math.round((Number(n) || 0) * 100) / 100;
        return Number.isInteger(v) ? String(v) : v.toFixed(2).replace(/0+$/, "");
    }

    // ---------------------------------------------------------------- calendars
    async toggleCalendars() {
        this.state.cals.open = !this.state.cals.open;
        if (this.state.cals.open) { await this.loadCalendars(); }
    }
    async loadCalendars() {
        this.state.cals.loading = true;
        this.state.cals.error = "";
        try {
            this.state.cals.data = await this.orm.call(MODEL, "get_work_calendars", []);
        } catch (e) {
            this.state.cals.error = errText(e);
        } finally {
            this.state.cals.loading = false;
        }
    }
    async setCalCountry(row, ev) {
        const id = Number(ev.target.value) || 0;
        if (!id || id === row.country_id) { return; }
        this.state.cals.saving = row.id;
        try {
            this.state.cals.data = await this.orm.call(MODEL, "set_calendar_country", [row.id, id]);
            this.notif.add(_t("Saved. No holiday was moved."), { type: "success" });
            await this.load();
        } catch (e) {
            this.notif.add(errText(e), { type: "danger" });
            ev.target.value = String(row.country_id || "");
        } finally {
            this.state.cals.saving = 0;
        }
    }
    otherLine(row) {
        return row.other_country === 1 ? _t("1 person here works in another country")
            : _t("%s people here work in another country", num(row.other_country));
    }
}

// ======================================================================= next holidays
export class PbtoNextHolidays extends Component {
    static template = "pb_timeoff.NextHolidays";
    static props = {
        scope: { type: Object, optional: true },
        refreshKey: { type: Number, optional: true },
        onOpen: { type: Function, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.ic = ic;
        this.state = useState({ loading: true, error: "", data: null });
        this._seq = 0;
        onWillStart(() => this.load(this.props));
        onWillUpdateProps((next) => {
            if (JSON.stringify(next.scope) !== JSON.stringify(this.props.scope)
                    || next.refreshKey !== this.props.refreshKey) {
                this.load(next);
            }
        });
    }
    async load(props = this.props) {
        const seq = ++this._seq;
        this.state.loading = true;
        this.state.error = "";
        try {
            const d = await this.orm.call(MODEL, "get_next_holidays", [], { scope: props.scope || null });
            if (seq === this._seq) { this.state.data = d; }
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
    }
    get items() { return (this.state.data || {}).items || []; }
    get all() { return !!(this.state.data || {}).all; }
    sub(h) {
        const bits = [h.weekday];
        if (h.days > 1) { bits.push(_t("%s days", h.days)); }
        bits.push(inDays(Math.max(0, h.days_away)));
        return bits.join(" · ");
    }
}

// Register after both sides of the shared dialog are defined.
PbHolidays.components.PbtoHolidays = PbtoHolidays;
