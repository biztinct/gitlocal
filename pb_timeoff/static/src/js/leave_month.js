/** @odoo-module **/
/**
 * TIMEOFF2 P3 — the Month view of the Leave calendar, one component for two
 * doors (ruling A9, FACTS F35):
 *
 *  - mode "officer"  inside TIME OFF › Leave calendar: the shared line's
 *                    people, approved AND waiting requests (waiting striped),
 *                    pressing a name opens the person panel. The month is the
 *                    page's (a prop), one month for the whole page.
 *  - mode "public"   inside Calendar › Leave calendar: the reader's own view
 *                    (`get_calendar_month_public`, run as the real user):
 *                    approved leave only, a colleague's kind of leave hidden
 *                    ("Time off"), its own month, title and name search;
 *                    pressing a name opens the request read-only.
 *
 * The Calendar area (pb_hiring) finds this component through the registry
 * category below, by its literal name — no module depends on the other in
 * either direction. pb_hiring carries a test that the two spellings agree.
 */
import { Component, onWillStart, onWillUnmount, onWillUpdateProps, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_timeoff/js/pbto_icons";

/** The category the Calendar area reads (string literal on both sides). */
export const LEAVE_MONTH_VIEW = "pb_leave_month_view";
const MODEL = "pb.timeoff";
const SHOWN = 3;
const { DateTime, Info } = luxon;

function thisMonth() {
    return DateTime.now().toFormat("yyyy-MM");
}
function shiftMonth(month, delta) {
    const dt = DateTime.fromISO(`${month || thisMonth()}-01`);
    return (dt.isValid ? dt : DateTime.now().startOf("month")).plus({ months: delta }).toFormat("yyyy-MM");
}
export function monthLabel(month) {
    const dt = DateTime.fromISO(`${month || thisMonth()}-01`);
    return dt.isValid ? dt.toFormat("LLLL yyyy") : "";
}
function errText(e) {
    return (e && e.data && e.data.message) || (e && e.message) || _t("Something went wrong.");
}

export class LeaveMonth extends Component {
    static template = "pb_timeoff.LeaveMonth";
    static props = {
        mode: { type: String, optional: true },
        month: { type: String, optional: true },
        scope: { type: Object, optional: true },
        refreshKey: { type: Number, optional: true },
        onPerson: { type: Function, optional: true },
        // the Calendar area hands every lens `embedded` (and may add more)
        "*": true,
    };
    static defaultProps = { mode: "public" };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notif = useService("notification");
        this.ic = ic;
        this.state = useState({
            loading: true, error: "", data: null, more: "", query: "",
            moreRows: [], moreLoading: false,
            month: this.props.month || thisMonth(),
        });
        this._seq = 0;
        this._moreSeq = 0;
        onWillStart(() => this.load(this.props));
        // Escape closes "+N more" wherever the focus is (the page above
        // handles Escape for its own panels, so listen before it does)
        this._esc = (ev) => {
            if (ev.key === "Escape" && this.state.more) {
                ev.stopPropagation();
                ev.preventDefault();
                this.closeMore();
            }
        };
        window.addEventListener("keydown", this._esc, true);
        onWillUnmount(() => window.removeEventListener("keydown", this._esc, true));
        onWillUpdateProps((next) => {
            const scopeChanged = JSON.stringify(next.scope || null) !== JSON.stringify(this.props.scope || null);
            const monthChanged = this.officer && next.month && next.month !== this.state.month;
            if (monthChanged) { this.state.month = next.month; }
            if (scopeChanged || monthChanged || next.refreshKey !== this.props.refreshKey) {
                this.state.more = "";
                this.load(next);
            }
        });
    }

    get officer() { return this.props.mode === "officer"; }

    async load(props = this.props) {
        const seq = ++this._seq;
        this.state.loading = true;
        this.state.error = "";
        try {
            const d = this.officer
                ? await this.orm.call(MODEL, "get_calendar_month", [], {
                    scope: props.scope || null, month: this.state.month })
                : await this.orm.call(MODEL, "get_calendar_month_public", [], { month: this.state.month });
            if (seq !== this._seq) { return; }
            this.state.data = d;
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
    }

    // ------------------------------------------------------------ public door: its own month
    move(delta) {
        this.state.month = shiftMonth(this.state.month, delta);
        this.state.more = "";
        this.load();
    }
    today() {
        if (this.state.month === thisMonth()) { return; }
        this.state.month = thisMonth();
        this.state.more = "";
        this.load();
    }
    get monthText() { return monthLabel(this.state.month); }
    onQuery(ev) { this.state.query = ev.target.value; this.state.more = ""; }
    get searchHint() { return _t("Find a person"); }

    // ------------------------------------------------------------ the grid
    get d() { return this.state.data || {}; }
    get days() { return this.d.days || []; }
    get weekdays() {
        // Monday first, in the reader's language
        return Info.weekdays("short").map((label, i) => ({ key: i, label }));
    }
    get lead() {
        const first = this.days[0];
        return first ? Array.from({ length: first.weekday }, (_, i) => i) : [];
    }
    get trail() {
        const last = this.days[this.days.length - 1];
        return last ? Array.from({ length: 6 - last.weekday }, (_, i) => i) : [];
    }
    get todayIso() { return this.d.today || DateTime.now().toISODate(); }
    leave(id) { return (this.d.leaves || {})[String(id)]; }
    /** The requests drawn on a day, narrowed by the name search. */
    dayLeaves(day) {
        const q = (this.state.query || "").trim().toLocaleLowerCase();
        const rows = (day.leave_ids || []).map((id) => this.leave(id)).filter(Boolean);
        return q ? rows.filter((r) => (r.name || "").toLocaleLowerCase().includes(q)) : rows;
    }
    /** How many requests a day holds. The officer view sends only a day's
     *  first names and its total; the Calendar door sends them all (its
     *  name search narrows them here). */
    dayTotal(day) {
        if ((this.state.query || "").trim()) { return this.dayLeaves(day).length; }
        return day.count !== undefined ? day.count : (day.leave_ids || []).length;
    }
    shown(day) { return this.dayLeaves(day).slice(0, SHOWN); }
    moreCount(day) { return Math.max(0, this.dayTotal(day) - this.shown(day).length); }
    moreLabel(day) { return _t("+%s more", this.moreCount(day)); }
    get anyLeave() { return this.days.some((day) => this.dayTotal(day)); }
    holidayText(h) {
        return this.d.multi_country && h.country_code ? `${h.country_code} · ${h.name}` : h.name;
    }
    holidayTitle(h) { return h.kind_label ? `${h.name} · ${h.kind_label}` : h.name; }
    stateWord(r) { return r.state === "approved" ? _t("approved") : _t("waiting for approval"); }
    leaveTitle(r) { return `${r.name} · ${r.kind} · ${r.range} · ${this.stateWord(r)}`; }
    dayLong(day) { return DateTime.fromISO(day.date).toFormat("cccc d LLLL"); }
    dayAria(day) {
        const n = this.dayTotal(day);
        const parts = [this.dayLong(day)];
        for (const h of day.holidays || []) { parts.push(h.name); }
        if (n) { parts.push(n === 1 ? _t("1 person off") : _t("%s people off", n)); }
        return parts.join(" · ");
    }

    // ------------------------------------------------------------ "+N more"
    async openMore(day, ev) {
        this._moreOpener = ev && ev.currentTarget;
        this.state.more = day.date;
        this.state.moreRows = this.officer ? [] : this.dayLeaves(day);
        this.state.moreLoading = this.officer;
        // the list takes the focus, so Escape and Tab work from the keyboard
        setTimeout(() => {
            const el = document.querySelector(".pbto-lm .lm-more .lm-icb");
            if (el) { el.focus(); }
        }, 0);
        if (!this.officer) { return; }
        const seq = ++this._moreSeq;
        try {
            const d = await this.orm.call(MODEL, "get_calendar_day", [], {
                scope: this.props.scope || null, day: day.date });
            if (seq !== this._moreSeq || this.state.more !== day.date) { return; }
            this.state.moreRows = d.leaves || [];
        } catch (e) {
            if (seq === this._moreSeq) { this.notif.add(errText(e), { type: "danger" }); }
        } finally {
            if (seq === this._moreSeq) { this.state.moreLoading = false; }
        }
    }
    closeMore() {
        this.state.more = "";
        this.state.moreRows = [];
        const el = this._moreOpener;
        this._moreOpener = null;
        if (el && el.isConnected) { el.focus(); }
    }
    get moreDay() { return this.state.more ? this.days.find((x) => x.date === this.state.more) : null; }
    get moreTitle() {
        const day = this.moreDay;
        if (!day) { return ""; }
        const n = this.dayTotal(day);
        return `${this.dayLong(day)} · ${n === 1 ? _t("1 person off") : _t("%s people off", n)}`;
    }

    // ------------------------------------------------------------ a name
    get canPress() { return this.officer ? Boolean(this.props.onPerson) : Boolean(this.d.can_open); }
    async press(r, ev) {
        if (this.officer) {
            if (this.props.onPerson) {
                this.props.onPerson({ id: r.employee_id, name: r.name }, ev && ev.currentTarget, false, r.id);
            }
            return;
        }
        if (!this.d.can_open) { return; }
        try {
            const act = await this.orm.call("pb.shared.calendar", "open_record", [`leave:${r.id}`]);
            await this.action.doAction(act);
        } catch (e) {
            this.notif.add(errText(e), { type: "danger" });
        }
    }

    get kinds() { return this.d.kinds_used || []; }
    get truncatedNote() {
        return this.officer
            ? _t("Partial: more than %s requests this month. Narrow the filters to see every one.", 3000)
            : _t("Showing the first %s requests of this month. Narrow the filters to see the rest.", this.d.count || 0);
    }
}

// The Calendar area's door (pb_hiring CalendarHub › "Leave calendar").
registry.category(LEAVE_MONTH_VIEW).add("default", {
    Component: LeaveMonth,
    props: { mode: "public" },
});
