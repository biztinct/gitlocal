/** @odoo-module **/
/**
 * Attendance Control — a bespoke cockpit over the exception feed + correction
 * chain + bulk import. Three views: the board (KPIs · exceptions queue ·
 * corrections pipeline), the correction composer (day punches timeline + live
 * before/after + approval stepper), and the import stepper. RPC facade:
 * pb.attendance.flow. pbim-tokenized (.pbaf.pbim). Lucide icons only.
 *
 * ONE component, THREE mount points (W17): the client action `pb_attendance_flow`
 * keeps working untouched, and pb_time_hub mounts this same class twice —
 * `initialView="board"` as its Exceptions lens and `initialView="import"` as its
 * Import lens. `embedded` suppresses only the hero (the hub drew the page
 * header) and binds the feed's date window to the shared week (W4); every
 * facade call, every state machine and the whole composer are identical.
 */
import { Component, useState, onWillStart, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_attendance_flow/js/pbaf_icons";
import { addDays } from "@pb_wf_kit/js/wf_context_service";
import { useFilterKit } from "@pb_filter_kit/js/filter_kit";
import { PbFilterLayout } from "@pb_filter_kit/js/filter_components";
import { ic as kic } from "@pb_import_kit/js/import_icons";
import { WfTimeBox, clockLabel, wireTime, dayLabel as oneDayLabel } from "@pb_wf_kit/js/wf_time_picker";

const MODEL = "pb.attendance.flow";
// FILTER wave 7: the corrections pipeline sits on the shared filter panel and
// pages. The exceptions queue is computed, not records, so it keeps its tabs
// (ruling R5).
const CORR_PAGE = 30;
// what the shared context (week, department, pinned person) hands the panel
const CTX_KEYS = ["day", "department", "employee"];

// how long the toast with Undo stays (it waits while hovered or focused)
const TOAST_MS = 8000;

const KIND_META = {
    missing_punch:    { icon: "alertCircle", label: _t("No clock-in or clock-out"), tone: "rose" },
    missing_checkout: { icon: "logOut",      label: _t("No clock-out"), tone: "rose" },
    late:             { icon: "timer",       label: _t("Late arrival"),     tone: "amber" },
    early_leave:      { icon: "doorOpen",     label: _t("Early departure"),  tone: "amber" },
};

export class PbAttendanceFlow extends Component {
    static template = "pb_attendance_flow.PbAttendanceFlow";
    static components = { PbFilterLayout, WfTimeBox };
    static props = {
        action: { type: Object, optional: true },
        // mounted as a hub lens rather than as a standalone client action
        embedded: { type: Boolean, optional: true },
        // which of the internal views the lens opens on: board | import
        initialView: { type: String, optional: true },
        // host-supplied person door (the hub's drawer); absent => native form
        onPerson: { type: Function, optional: true },
        // {correction_id} — open this existing correction's composer on mount
        // (the hub drawer's "File correction" hand-off). An ID, never a
        // create-instruction: mount-time work must be read-only (W21).
        seed: { type: Object, optional: true },
        // host-supplied hook fired after a correction is filed/applied, so the
        // hub can refresh its ribbon without knowing anything about this state
        onChanged: { type: Function, optional: true },
        // host-supplied lens door (CLOCK-1): after a punch import, "Assign
        // now" asks the hub to open its Time clocks lens on the unknown numbers
        onOpenLens: { type: Function, optional: true },
        "*": true,
    };
    static defaultProps = { embedded: false, initialView: "board" };
    static _toastSeq = 0;

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");
        this.ic = ic;
        this.kic = kic;
        this.KIND_META = KIND_META;
        this.clockLabel = clockLabel;
        // TIMESHEETS S1: what each fixable row's form holds, keyed by the
        // row's own key and kept OUTSIDE the feed, so a reload (or a save on
        // another row) never loses a time somebody picked
        this.fx = useState({});

        // Embedded: department + week come from the shared context (W4). The
        // standalone action keeps its own 14-day look-back — passing no window
        // leaves the facade on its historical default, so nothing about the
        // retired-but-still-live cockpit changes.
        this.ctxSvc = useService("wf_context");
        this.wf = useState(this.ctxSvc.state);
        // TIMESHEETS S4: "Fix on Exceptions" from the day sheet narrows the
        // queue to ONE day (and the pinned person). A clearable chip says so;
        // moving to another week drops it.
        // Fix round 1 (C3): a day outside the week in view is never applied.
        const seedDay = (this.props.embedded && this.props.seed && this.props.seed.only_day) || "";
        const inWeek = seedDay && this.wf.weekStart
            && seedDay >= this.wf.weekStart && seedDay <= addDays(this.wf.weekStart, 6);
        this.onlyDay = useState({ iso: inWeek ? seedDay : "" });
        if (this.props.embedded) {
            // onChange (not a render dep) because a context change must REFETCH,
            // not merely re-render; unsubscribed on unmount so a lens switch
            // cannot leave a callback writing into a dead component.
            const off = this.ctxSvc.onChange(() => {
                const d = this.onlyDay.iso;
                if (d && !(d >= this.wf.weekStart && d <= addDays(this.wf.weekStart, 6))) {
                    this.onlyDay.iso = "";
                }
                this.load();
                this._syncKitFromContext();
            });
            onWillUnmount(off);
        }

        // The corrections pipeline on the shared filter panel. Embedded, the
        // host's week, department and pinned person arrive as the panel's own
        // filters (chips the officer can remove), on top of the first view.
        this.kit = useFilterKit({
            model: MODEL,
            noun: _t("corrections"),
            onChange: () => this.loadCorrections(),
            initial: this.props.embedded
                ? { filters: { status: ["submitted"], ...this._ctxFilters() }, viewKey: "waiting" }
                : null,
        });

        this.state = useState({
            loaded: false,
            busy: false,
            // board | composer | import
            view: this.props.initialView === "import" ? "import" : "board",
            data: null,
            activeKind: "all",
            refuseOpen: false,
            refuseNote: "",
            composer: null,             // correction detail
            // a host may open the importer on a kind of file (CLOCK-1: the
            // Time clocks lens opens it on "Time-clock punches")
            imp: this._blankImport((this.props.seed && this.props.seed.import_mode) || "days"),
            // the kinds of file the importer takes (CLOCK-1: days | punches);
            // the switch shows only when there is more than one
            modes: [],
            // the corrections the filter panel produced, one page at a time
            corrections: [],
            corrTotal: 0,
            corrLoaded: false,
            corrMore: false,
            // TIMESHEETS S1
            loadError: "",
            group: "day",               // day | person
            ticks: {},                  // row_key -> true
            saving: false,              // a ticked-rows save in flight
            // TIMESHEETS S2: the ticked-rows bar's own small form
            // (Convert to leave · Mark as day off · Mark as absent)
            bulk: { act: "", kinds: [], loading: false, type_id: 0, part: "full",
                    reason: "", note: "", error: "" },
            // fix round: the caller's own fixes still inside the undo window
            recent: [],                 // [{correction_id, name, date, times, outcome, until}]
            recentOpen: false,
            // TIMESHEETS S5: the recent imports beside the importer, and the
            // Undo of the latest one (ask → busy; or refused with a sentence)
            hist: { loaded: false, error: false, items: [], older: false },
            undo: { id: 0, phase: "", lines: [], refusal: "" },
        });
        // drop a recent fix from the list the moment its ten minutes end
        this._recentTimer = setInterval(() => this._pruneRecent(), 15000);
        onWillUnmount(() => {
            clearInterval(this._recentTimer);
            for (const stop of this._toastStops || []) { stop(); }
        });
        onWillStart(async () => {
            if (this.state.view === "import") {
                // S5: a READ, not awaited — the importer paints first
                this.loadImports();
                await this.loadModes();
            }
            if (!(this.props.seed && this.props.seed.correction_id)) {
                // TIMESHEETS S1: not awaited, so the first paint is the
                // skeleton and the rows arrive when the read returns (a pure
                // read; a restarted mount only reads twice)
                this.load();
                return;
            }
            await this.load();
            // The host remounts this lens (a keyed nonce) when it hands over a
            // seed. Consuming it here is safe ONLY because it is a pure READ:
            // the host already created (or reused) the correction in its click
            // handler and passes an id. A mount can run more than once — OWL
            // restarts an in-flight mount whenever the parent re-renders — so
            // nothing that WRITES may live in this hook (W21).
            if (this.props.seed && this.props.seed.correction_id) {
                await this.openCorrection(this.props.seed.correction_id);
            }
        });
    }

    _blankImport(mode = "days") {
        return {
            mode,                       // days | punches (CLOCK-1)
            step: "upload",             // upload | map | validate | done
            fileName: "",
            fileB64: null,
            columns: [],
            sample: [],
            total: 0,
            format: "",                 // punches: attlog | mitaco | table
            mapping: mode === "punches"
                ? { user_code: "", punch_at: "", punch_date: "", punch_time: "", direction: "", device: "" }
                : { employee: "", date: "", check_in: "", check_out: "" },
            validation: null,
            preview: null,              // punches: what the file holds
            result: null,
        };
    }

    /**
     * [date_from, date_to, department_id, employee_id] — the shared context
     * when embedded.
     *
     * `personId` (P1b §2.4) is what makes the Today board's "File correction"
     * door land on THAT person's exceptions: Today pins them before navigating,
     * this lens reads the same context on its mount, and the queue arrives
     * filtered. It is also why the person chip below is clearable — the pin is
     * shared state, so dropping it here drops it everywhere.
     */
    _windowArgs() {
        if (!this.props.embedded) { return [false, false, false, false]; }
        // addDays is the kit's LOCAL-date helper — never rebuild week maths with
        // toISOString(), it slips a day in every non-UTC timezone.
        const day = this.onlyDay.iso;
        return [day || this.wf.weekStart, day || addDays(this.wf.weekStart, 6),
                this.wf.departmentId || false, this.wf.personId || false];
    }

    /** The shared context as the corrections panel's filters (embedded
     *  only): the week's days, the department, the pinned person. */
    _ctxFilters() {
        if (!this.props.embedded) { return {}; }
        const f = {};
        if (this.onlyDay.iso) {
            f.day = { from: this.onlyDay.iso, to: this.onlyDay.iso };
        } else if (this.wf.weekStart) {
            f.day = { from: this.wf.weekStart, to: addDays(this.wf.weekStart, 6) };
        }
        if (this.wf.departmentId) { f.department = [this.wf.departmentId]; }
        if (this.wf.personId) { f.employee = [this.wf.personId]; }
        return f;
    }

    /** The host changed the week, the department or the pin: the panel
     *  follows (the other filters, the search and the view stay). A READ —
     *  nothing here tells the host anything (W21). */
    _syncKitFromContext() {
        if (!this.kit.loaded || this.kit.failed) { return; }
        const next = { ...this.kit.filters };
        for (const k of CTX_KEYS) { delete next[k]; }
        Object.assign(next, this._ctxFilters());
        this.kit.setFilters(next, { search: this.kit.search, viewKey: this.kit.viewKey });
    }

    // ---------------------------------------------------------- corrections
    /** One page of corrections for the filter panel's current state. Never
     *  calls `_changed()` — this runs on mount (W21). */
    async loadCorrections({ more = false } = {}) {
        if (this.kit.failed) {
            this.state.corrLoaded = true;
            return;
        }
        const q = this.kit.query;
        const offset = more ? this.state.corrections.length : 0;
        if (more) { this.state.corrMore = true; }
        try {
            const d = await this.orm.call(MODEL, "get_correction_page", [], {
                filters: q.filters, search: q.search, sort: q.sort, offset, limit: CORR_PAGE,
            });
            if (!this.kit.isCurrent(q.seq)) { return; }
            this.state.corrections = more ? [...this.state.corrections, ...d.cards] : d.cards;
            this.state.corrTotal = d.total;
            this.state.corrLoaded = true;
        } catch (e) {
            if (this.kit.isCurrent(q.seq)) {
                this.notif.add(_t("The corrections could not be listed. Try again in a moment."), { type: "danger" });
                this.state.corrLoaded = true;
            }
        } finally {
            this.state.corrMore = false;
        }
    }
    loadMoreCorrections() {
        if (!this.state.corrMore) { this.loadCorrections({ more: true }); }
    }
    get corrHasMore() { return this.state.corrections.length < this.state.corrTotal; }
    get corrNext() { return Math.min(CORR_PAGE, this.state.corrTotal - this.state.corrections.length); }

    /** "" (cards) · "none" (no correction at all) · "calm" (nothing waiting)
     *  · "search" · "filters". */
    get corrEmpty() {
        if (!this.state.corrLoaded || this.state.corrections.length) { return ""; }
        if (!this.kit.total && !this.kit.search) { return "none"; }
        if (this.kit.search && !this.kit.activeCount) { return "search"; }
        if (this.kit.isExactly({ status: ["submitted"] })) { return "calm"; }
        return "filters";
    }
    corrStartAgain() { this.kit.home(); }
    /** The corrections' search hint (a template literal is never translated, F29). */
    get searchHint() { return _t("Find a reference, a name or a reason"); }
    corrShowAll() {
        if (this.kit.views.some((v) => v.key === "all")) { this.kit.useView("all"); } else { this.kit.clearAll(); }
    }

    /** The person the queue is narrowed to, or null. */
    get personFilter() {
        return (this.state.data && this.state.data.person) || null;
    }

    /** Clearing the chip clears the shared pin — the ONE write door (W16). */
    clearPersonFilter() { this.ctxSvc.set({ personId: false }); }

    /** S4: the one day the queue is narrowed to ("Mon 14 Dec"), or "". */
    get onlyDayLabel() { return this.onlyDay.iso ? oneDayLabel(this.onlyDay.iso) : ""; }
    /** Back to the whole week: a READ of the same context (W21). */
    clearOnlyDay() {
        this.onlyDay.iso = "";
        this.load();
        this._syncKitFromContext();
    }

    /**
     * Tell the host something CHANGED (a correction filed/applied, an import
     * committed) so it can refresh its own counters.
     *
     * Never call this from `load()`. `load()` runs inside `onWillStart`, i.e.
     * DURING the host's render fiber, and the host's handler writes host state
     * — which invalidates that fiber, remounts this component, runs
     * `onWillStart` again, and loops forever while the DOM never updates. That
     * is not theoretical: it fired 591 duplicate draft corrections on the live
     * database in about 90 seconds before it was caught (W21).
     */
    _changed() {
        if (this.props.onChanged) { this.props.onChanged(); }
    }

    async load() {
        try {
            this.state.data = await this.orm.call(MODEL, "get_control_data", this._windowArgs());
            this.state.loadError = "";
            this._setRecent(this.state.data.recent_fixes);
            this._syncFx();
        } catch (e) {
            this.state.loadError = this._loadErr(e);
        } finally {
            this.state.loaded = true;
        }
    }
    /** What a failed load says on screen: a server's own plain sentence,
     *  never a technical address (a lost connection says nothing extra; the
     *  screen already says to check the connection). */
    _loadErr(e) {
        const data = e && e.data;
        if (data && data.message && /^odoo\.exceptions\./.test(data.name || "")) {
            return data.message;
        }
        return "";
    }
    retryLoad() {
        this.state.loaded = false;
        this.load();
    }

    // ---------------------------------------------------------- exceptions queue
    /** The four tiles as one quiet line; amber only where someone must act. */
    get glance() {
        const k = (this.state.data && this.state.data.kpis) || {};
        // fix round 2 (F2): the whole count, as the strip and the tab badge
        // say it — the rows on screen plus those past the 400-person list
        const open = this.allExceptions.length + ((this.state.data && this.state.data.hidden_open) || 0);
        return [
            { key: "exc", n: open, label: _t("open exceptions"), tone: open ? "amber" : "", run: null },
            { key: "corr", n: k.pending_corrections || 0, label: _t("pending corrections"), tone: k.pending_corrections ? "amber" : "",
              run: this.kit.loaded && !this.kit.failed ? () => this.kit.toggleFilters({ status: ["submitted"] }) : null },
            { key: "late", n: (k.late_pct || 0) + "%", label: _t("late this week"), tone: "", run: null },
            { key: "imports", n: k.imports_month || 0, label: _t("imports this month"), tone: "", run: null },
        ];
    }

    get glanceOn() {
        return this.kit.loaded && this.kit.isExactly({ status: ["submitted"] }) ? "corr" : "";
    }

    /** Counted from the rows on screen, so a save updates them at once. */
    get kindTabs() {
        const n = {};
        for (const x of this.allExceptions) { n[x.kind] = (n[x.kind] || 0) + 1; }
        return ["missing_punch", "missing_checkout", "late", "early_leave"]
            .filter((k) => n[k])
            .map((k) => ({ kind: k, count: n[k], ...KIND_META[k] }));
    }
    get allExceptions() {
        return (this.state.data && this.state.data.exceptions) || [];
    }
    get visibleExceptions() {
        const all = this.allExceptions;
        if (this.state.activeKind === "all") { return all; }
        return all.filter((x) => x.kind === this.state.activeKind);
    }
    setKind(kind) { this.state.activeKind = kind; }
    minutesTone(mins) { return mins >= 30 ? "rose" : "amber"; }
    kindIcon(kind) { return (KIND_META[kind] || {}).icon || "alertCircle"; }
    kindLabel(kind) { return (KIND_META[kind] || {}).label || kind; }

    // pre-fill a correction from an exception row and open the composer
    async fileCorrection(x) {
        this.state.busy = true;
        try {
            const type = x.kind === "missing_punch" ? "create"
                : x.kind === "missing_checkout" ? "adjust" : "adjust";
            const payload = {
                employee_id: x.employee_id,
                date: x.date,
                correction_type: type,
                exception_kind: x.kind,
                reason: this._seedReason(x),
            };
            // "More options" on a missing clock-out: the open punch is the one
            // to adjust, so the composer opens with it already picked
            if (x.open_punch_id) { payload.attendance_id = x.open_punch_id; }
            const corr = await this.orm.call(MODEL, "create_correction", [payload]);
            this._openComposer(corr);
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    _seedReason(x) {
        return _t("%(label)s on %(date)s — %(detail)s",
            { label: this.kindLabel(x.kind), date: this.dayLabel(x.date), detail: x.detail || "" });
    }

    // ================================================ TIMESHEETS S1: fix on the row
    /** Mon 9 Nov (the owner's date format), in the reader's language.
     *  TIMESHEETS S3 fix round 1 (N5): the one day formatter of the kit, so
     *  this screen, the Timeline and the server write a date the same way. */
    dayLabel(iso) { return oneDayLabel(iso); }
    dayLong(iso) { return oneDayLabel(iso, false, true); }
    /** The row's identifier: person, day, kind AND its shift (or open
     *  punch). The server sends it; this is the same shape for a row it did
     *  not (one person may have two shifts on one day). */
    rowKey(x) {
        if (x.row_key) { return x.row_key; }
        const tail = x.shift_id ? `s${x.shift_id}` : x.attendance_id ? `a${x.attendance_id}` : "0";
        return `${x.employee_id}-${x.date}-${x.kind}-${tail}`;
    }
    /** Which row of its day an item is about, for the server. */
    _ref(x) { return { shift_id: x.shift_id || false, attendance_id: x.attendance_id || false }; }
    /** The other rows with no clock times for the same person and day (a
     *  day with two shifts has one row per shift). */
    _sameDay(x) {
        if (x.kind !== "missing_punch") { return []; }
        const k = this.rowKey(x);
        return this.allExceptions.filter((y) => y.kind === "missing_punch"
            && y.employee_id === x.employee_id && y.date === x.date && this.rowKey(y) !== k);
    }
    isFixable(x) { return !!x.fixable; }

    /** One form per fixable row; existing picks survive any reload. */
    _syncFx() {
        const keep = new Set();
        for (const x of this.allExceptions) {
            if (!x.fixable) { continue; }
            const k = this.rowKey(x);
            keep.add(k);
            if (!this.fx[k]) {
                this.fx[k] = { in: null, out: null, reason: "forgot", error: "", busy: false, leaving: false,
                               ...this._blankBox() };
            }
        }
        for (const k of Object.keys(this.fx)) {
            if (!keep.has(k)) { delete this.fx[k]; }
        }
        for (const k of Object.keys(this.state.ticks)) {
            if (!keep.has(k)) { delete this.state.ticks[k]; }
        }
    }
    f(x) { return this.fx[this.rowKey(x)] || { in: null, out: null, reason: "forgot", error: "" }; }
    knownIn(x) { return x.kind === "missing_checkout" && x.known_in_min !== null && x.known_in_min !== undefined; }
    inValue(x) { return this.knownIn(x) ? x.known_in_min : this.f(x).in; }
    outValue(x) { return this.f(x).out; }

    get reasons() {
        return [
            { key: "forgot", label: _t("Forgot to clock") },
            { key: "clock_fault", label: _t("Time clock was not working") },
            { key: "off_site", label: _t("Worked away from site") },
            { key: "other", label: _t("Other") },
        ];
    }
    get w() {
        // words used inside template expressions (a template literal is
        // never translated, F29)
        return {
            clockIn: _t("Clock in"), clockOut: _t("Clock out"),
            fromClock: _t("From the time clock"),
            noShift: _t("No shift planned"),
            dayOff: _t("Mark as day off"), absent: _t("Mark as absent"),
        };
    }
    boxLabel(x, which) {
        return _t("%(what)s for %(name)s, %(day)s", {
            what: which === "in" ? this.w.clockIn : this.w.clockOut,
            name: x.name, day: this.dayLabel(x.date),
        });
    }
    tickLabel(x) { return _t("Tick %(name)s, %(day)s", { name: x.name, day: this.dayLabel(x.date) }); }
    shiftLine(x) {
        if (x.shift_start_min === null || x.shift_start_min === undefined) { return this.w.noShift; }
        const times = `${x.shift_start} – ${x.shift_end}`;
        return x.shift_name ? `${x.shift_name} · ${times}` : times;
    }

    /** The live result: only the errors that are certain. The server runs
     *  the same checks again. */
    liveError(x) {
        const i = this.inValue(x);
        const o = this.outValue(x);
        if (i === null || i === undefined || o === null || o === undefined) { return ""; }
        if (o === i) { return _t("Clock out must be after clock in."); }
        if (o < i && (!x.shift_overnight || this.startsNextDay(x))) {
            return _t("Clock out must be after clock in.");
        }
        const span = o > i ? o - i : o + 1440 - i;
        if (x.max_span_min && span > x.max_span_min) {
            const hours = Math.round((span / 60) * 10) / 10;
            return _t("That makes %(n)s hours in one clock record. A record can be at most %(max)s hours, so check the times.",
                { n: hours, max: x.max_span_min / 60 });
        }
        return "";
    }
    rowError(x) { return this.liveError(x) || this.f(x).error || ""; }
    /** A night shift: a clock-in picked in its after-midnight part belongs
     *  to the next date (the server decides the same way). */
    startsNextDay(x) {
        const i = this.inValue(x);
        if (!x.shift_overnight || this.knownIn(x) || i === null || i === undefined) { return false; }
        if (x.shift_end_min === null || x.shift_end_min === undefined) { return false; }
        return i < x.shift_end_min && (x.shift_start_min === null || x.shift_start_min === undefined || i < x.shift_start_min);
    }
    endsNextDay(x) {
        const i = this.inValue(x);
        const o = this.outValue(x);
        return x.shift_overnight && !this.startsNextDay(x)
            && i !== null && i !== undefined && o !== null && o !== undefined && o < i;
    }

    setTime(x, which, value) {
        const form = this.fx[this.rowKey(x)];
        if (!form) { return; }
        form[which] = value;
        form.error = "";
        form.actErr = "";
    }
    setReason(x, ev) {
        const form = this.fx[this.rowKey(x)];
        if (form) { form.reason = ev.target.value; }
    }
    canUseShift(x) { return x.shift_start_min !== null && x.shift_start_min !== undefined; }
    /** Fills only the EMPTY box(es) from that day's shift. */
    useShift(x) {
        const form = this.fx[this.rowKey(x)];
        if (!form) { return false; }
        if (!this.canUseShift(x)) {
            form.error = _t("There is no shift on this day to copy. Pick the times.");
            return false;
        }
        if (!this.knownIn(x) && (form.in === null || form.in === undefined)) { form.in = x.shift_start_min; }
        if (form.out === null || form.out === undefined) { form.out = x.shift_end_min; }
        form.error = "";
        return true;
    }
    _missing(x) {
        const noIn = this.inValue(x) === null || this.inValue(x) === undefined;
        const noOut = this.outValue(x) === null || this.outValue(x) === undefined;
        if (noIn && noOut) { return _t("Pick the clock-in and clock-out times."); }
        if (noIn) { return _t("Pick the clock-in time."); }
        if (noOut) { return _t("Pick the clock-out time."); }
        return "";
    }
    _item(x) {
        const form = this.f(x);
        return {
            row_key: this.rowKey(x),
            employee_id: x.employee_id,
            date: x.date,
            kind: x.kind,
            ...this._ref(x),
            check_in: this.knownIn(x) ? "" : wireTime(form.in),
            check_out: wireTime(form.out),
            reason_code: form.reason || "forgot",
        };
    }

    async saveRow(x) {
        const form = this.fx[this.rowKey(x)];
        if (!form || form.busy) { return; }
        const problem = this._missing(x) || this.liveError(x);
        if (problem) { form.error = problem; return; }
        await this._save([x]);
    }

    /** ONE fix_times call for any number of rows; one bad row never fails
     *  the others, and failed rows keep what was picked. */
    async _save(rows, skipped = 0) {
        if (!rows.length) { return; }
        for (const x of rows) { const fm = this.fx[this.rowKey(x)]; if (fm) { fm.busy = true; } }
        let results = [];
        try {
            results = await this.orm.call(MODEL, "fix_times", [rows.map((x) => this._item(x))]);
        } catch (e) {
            const msg = this._err(e);
            for (const x of rows) { const fm = this.fx[this.rowKey(x)]; if (fm) { fm.error = msg; } }
            this.notif.add(msg, { type: "danger" });
            return;
        } finally {
            for (const x of rows) { const fm = this.fx[this.rowKey(x)]; if (fm) { fm.busy = false; } }
        }
        const byKey = new Map(rows.map((x) => [this.rowKey(x), x]));
        const gone = [];
        const undoIds = [];
        let applied = 0, waiting = 0, failed = 0;
        for (const r of results) {
            const x = byKey.get(r.row_key);
            if (!x) { continue; }
            const form = this.fx[r.row_key];
            // clock times on one shift's row answer the whole day: the
            // day's other rows with no clock times go (or wait) with it
            const same = this._sameDay(x);
            if (r.ok && r.outcome === "applied") {
                applied += 1;
                undoIds.push(r.correction_id);
                for (const y of [x, ...same]) {
                    gone.push(this.rowKey(y));
                    delete this.state.ticks[this.rowKey(y)];
                }
            } else if (r.ok && r.outcome === "waiting") {
                waiting += 1;
                undoIds.push(r.correction_id);
                for (const y of [x, ...same]) {
                    y.waiting = r.waiting;
                    delete this.state.ticks[this.rowKey(y)];
                }
            } else {
                failed += 1;
                if (form) { form.error = r.message; }
                if (r.stale) { gone.push(r.row_key); delete this.state.ticks[r.row_key]; }
            }
        }
        this._leave(gone);
        if (applied || waiting) {
            this.kit.refresh();
            this._changed();
            this.loadRecent();
        }
        // rows the bar could not fill (no shift, or the times do not fit)
        // never reached the server, but they still need a look
        this._toast(rows, results, { applied, waiting, failed: failed + skipped, undoIds });
    }

    /** The short exit motion, then the row leaves the list (and every count
     *  with it) without a reload. */
    _leave(keys) {
        if (!keys.length) { return; }
        this._focusAfter(keys);
        for (const k of keys) { if (this.fx[k]) { this.fx[k].leaving = true; } }
        const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        setTimeout(() => {
            const drop = new Set(keys);
            if (this.state.data) {
                this.state.data.exceptions = this.allExceptions.filter((x) => !drop.has(this.rowKey(x)));
            }
            for (const k of keys) { delete this.fx[k]; }
        }, reduce ? 0 : 380);
    }
    /** Fix round B6: when the row that had keyboard focus leaves, focus goes
     *  to the next row still on the list (its tick box, else its first
     *  control), or to the tab's first control when none is left. */
    _focusAfter(keys) {
        const active = document.activeElement;
        const drop = new Set(keys);
        const mine = keys.some((k) => {
            const el = document.getElementById(this.rowDomId(k));
            return el && (el.contains(active) || active === document.body || !active);
        });
        if (!mine) { return; }
        const order = this.visibleExceptions.map((x) => this.rowKey(x));
        const at = Math.max(...keys.map((k) => order.indexOf(k)));
        const after = order.slice(at + 1).filter((k) => !drop.has(k));
        const before = order.slice(0, Math.max(at, 0)).filter((k) => !drop.has(k)).reverse();
        const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        setTimeout(() => {
            let target = null;
            for (const k of [...after, ...before]) {
                const row = document.getElementById(this.rowDomId(k));
                target = row && row.querySelector(
                    "input[type=checkbox], button:not([disabled]), select:not([disabled])");
                if (target) { break; }
            }
            target = target || document.querySelector(".pbaf-xtool .pbaf-tabs button");
            if (target) { target.focus(); }
        }, (reduce ? 0 : 380) + 60);
    }
    rowDomId(key) { return `pbaf-xr-${key}`; }

    _toast(rows, results, { applied, waiting, failed, undoIds }) {
        if (!applied && !waiting) {
            if (rows.length > 1 && failed) {
                this.notif.add(_t("Nothing was saved. Each row says why."), { type: "warning" });
            }
            return;
        }
        let msg;
        if (rows.length === 1 && !failed) {
            const x = rows[0];
            const who = x.first_name || x.name;
            const stuck = !applied && results[0] && results[0].waiting && results[0].waiting.stuck;
            msg = applied
                ? _t("Times saved for %(who)s, %(day)s.", { who, day: this.dayLabel(x.date) })
                : stuck
                    ? _t("Sent, but nobody can approve it yet: %(who)s, %(day)s. The row says why.", { who, day: this.dayLabel(x.date) })
                    : _t("Sent for approval: %(who)s, %(day)s.", { who, day: this.dayLabel(x.date) });
        } else {
            const parts = [];
            if (applied) { parts.push(_t("%s saved", applied)); }
            if (waiting) { parts.push(_t("%s sent for approval", waiting)); }
            if (failed) { parts.push(failed === 1 ? _t("1 needs a look") : _t("%s need a look", failed)); }
            msg = parts.join(", ");
        }
        const anyStuck = results.some((r) => r.waiting && r.waiting.stuck);
        this._undoToast(msg, failed || anyStuck ? "warning" : "success", undoIds);
    }

    /** The toast with Undo stays 8 seconds and waits while the pointer is on
     *  it or the keyboard is inside it. Undo stays reachable for the full ten
     *  minutes from the "Saved in the last 10 minutes" line. */
    _undoToast(msg, type, undoIds, undoFn = null) {
        const tag = `pbaf-undo-toast-${++PbAttendanceFlow._toastSeq}`;
        let left = TOAST_MS;
        let started = Date.now();
        let timer = null;
        let el = null;
        const listeners = [];
        const stop = () => {
            clearTimeout(timer);
            for (const [ev, fn] of listeners) { el && el.removeEventListener(ev, fn); }
            listeners.length = 0;
            this._toastStops = (this._toastStops || []).filter((s) => s !== stop);
        };
        const close = this.notif.add(msg, {
            type, sticky: true, className: tag,
            onClose: stop,
            buttons: [{
                name: _t("Undo"),
                onClick: () => { close(); (undoFn || ((ids) => this.undo(ids)))(undoIds); },
            }],
        });
        let paused = false;
        const run = () => { paused = false; started = Date.now(); clearTimeout(timer); timer = setTimeout(close, left); };
        const pause = () => {
            if (paused) { return; }
            paused = true;
            clearTimeout(timer);
            left = Math.max(1000, left - (Date.now() - started));
        };
        this._toastStops = [...(this._toastStops || []), stop];
        run();
        // the toast is drawn a moment later; hook hover and focus once it is there
        let tries = 0;
        const hook = () => {
            el = document.querySelector(`.${tag}`);
            if (!el) {
                if (++tries < 40) { setTimeout(hook, 50); }
                return;
            }
            if (el.matches(":hover") || el.contains(document.activeElement)) { pause(); }
            const busy = () => el.matches(":hover") || el.contains(document.activeElement);
            const on = (ev, fn) => { el.addEventListener(ev, fn); listeners.push([ev, fn]); };
            on("mouseenter", pause);
            on("focusin", pause);
            on("mouseleave", () => { if (!busy()) { run(); } });
            on("focusout", () => setTimeout(() => { if (!busy()) { run(); } }, 0));
        };
        setTimeout(hook, 0);
    }

    // ------------------------------------- the last ten minutes (Undo stays)
    _setRecent(list) {
        const now = Date.now();
        this.state.recent = (list || []).map((r) => ({ ...r, until: now + (r.seconds_left || 0) * 1000 }));
        if (!this.state.recent.length) { this.state.recentOpen = false; }
    }
    _pruneRecent() {
        const now = Date.now();
        const keep = this.state.recent.filter((r) => r.until > now);
        if (keep.length !== this.state.recent.length) {
            this.state.recent = keep;
            if (!keep.length) { this.state.recentOpen = false; }
        }
    }
    async loadRecent() {
        try {
            this._setRecent(await this.orm.call(MODEL, "recent_fixes", []));
        } catch {
            // the line is a convenience; the toast and the rows still work
        }
    }
    get recentLine() {
        return _t("Saved in the last 10 minutes · %s", this.state.recent.length);
    }
    toggleRecent() { this.state.recentOpen = !this.state.recentOpen; }
    /** Fix round B6: the button reads "Undo" for every kind of action. */
    undoLabel(r) { return _t("Undo, %(name)s, %(day)s", { name: r.name, day: this.dayLabel(r.date) }); }
    undoRecent(r) {
        if (r.mark_id) { this.undoMarks([r.mark_id]); } else { this.undo([r.correction_id]); }
    }

    async undo(ids) {
        if (!ids || !ids.length) { return; }
        let res = [];
        try {
            res = await this.orm.call(MODEL, "undo_fix", [ids]);
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
            return;
        }
        const bad = res.filter((r) => !r.ok);
        if (bad.length) {
            this.notif.add(bad[0].message, { type: "warning" });
        } else {
            this.notif.add(_t("Undone. The day is back as it was."), { type: "info" });
        }
        // load() also refreshes the "Saved in the last 10 minutes" line
        await this.load();
        this.kit.refresh();
        this._changed();
    }

    async withdraw(x) {
        if (!x.waiting) { return; }
        try {
            await this.orm.call(MODEL, "withdraw_fix", [x.waiting.correction_id]);
            x.waiting = false;
            this.notif.add(_t("Withdrawn. You can fix the day again."), { type: "info" });
            this.kit.refresh();
            this._changed();
            this.loadRecent();
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        }
    }

    // ---------------------------------------------- ticks (several rows at once)
    isTicked(x) { return !!this.state.ticks[this.rowKey(x)]; }
    toggleTick(x) {
        const k = this.rowKey(x);
        if (this.state.ticks[k]) { delete this.state.ticks[k]; } else { this.state.ticks[k] = true; }
    }
    get tickable() { return this.visibleExceptions.filter((x) => x.fixable && !x.waiting); }
    get tickCount() { return Object.keys(this.state.ticks).length; }
    tickAllShown() { for (const x of this.tickable) { this.state.ticks[this.rowKey(x)] = true; } }
    clearTicks() { this.state.ticks = {}; this.state.bulk.act = ""; }
    get tickedRows() { return this.allExceptions.filter((x) => this.isTicked(x) && x.fixable && !x.waiting); }
    get tickedLabel() { return this.tickCount === 1 ? _t("1 ticked") : _t("%s ticked", this.tickCount); }
    /** Fill the empty boxes of every ticked row from its shift and save them
     *  all in ONE call. Rows that cannot be filled stay ticked with a reason. */
    async bulkShift() {
        if (this.state.saving) { return; }
        const ready = [];
        let skipped = 0;
        for (const x of this.tickedRows) {
            if (!this.useShift(x)) { skipped += 1; continue; }
            const problem = this._missing(x) || this.liveError(x);
            if (problem) { this.fx[this.rowKey(x)].error = problem; skipped += 1; continue; }
            ready.push(x);
        }
        if (!ready.length) {
            this.notif.add(_t("Nothing was saved. Each row says why."), { type: "warning" });
            return;
        }
        this.state.saving = true;
        try {
            await this._save(ready, skipped);
        } finally {
            this.state.saving = false;
        }
    }

    // ======================= TIMESHEETS S2: the person was away (one row)
    // Convert to leave · Mark as day off · Mark as absent, on a row of kind
    // "No clock-in or clock-out". The server says per row which of the three
    // the reader may use (`x.acts`) and checks everything again on save.
    _blankBox() {
        return { box: "", boxErr: "", boxBusy: false,
                 kinds: [], kindsLoading: false, typeId: 0, part: "full",
                 preview: null, pvLoading: false, pvSeq: 0,
                 offReason: "roster_wrong", absReason: "no_show", note: "", actErr: "" };
    }
    acts(x) { return (x.kind === "missing_punch" && !x.waiting && x.acts) || {}; }
    hasActs(x) { const a = this.acts(x); return !!(a.leave || a.day_off || a.absent); }
    /** Ids for the box and its opener (focus goes back there on close). */
    boxId(x) { return `pbaf-box-${this.rowKey(x)}`; }
    openerId(x, act) { return `pbaf-op-${act}-${this.rowKey(x)}`; }
    boxOpen(x, act) { return this.f(x).box === act; }
    /** While a box is open its own button is the one solid button on the row. */
    saveSolid(x) { return !this.f(x).box; }

    get offReasons() {
        return [
            { key: "roster_wrong", label: _t("Roster was wrong") },
            { key: "swapped", label: _t("Swapped shift") },
            { key: "other", label: _t("Other") },
        ];
    }
    get absReasons() {
        return [
            { key: "no_show", label: _t("No show") },
            { key: "unpaid_agreed", label: _t("Unpaid day agreed") },
            { key: "other", label: _t("Other") },
        ];
    }
    get parts() {
        return [
            { key: "full", label: _t("Whole day") },
            { key: "am", label: _t("First half") },
            { key: "pm", label: _t("Second half") },
        ];
    }
    kindOption(k) {
        if (k.counted && k.left !== null && k.left !== undefined) {
            return `${k.name} · ${this.fmtNum(k.left)} ${k.sub}`;
        }
        return k.name;
    }
    fmtNum(n) {
        const v = Math.round((Number(n) || 0) * 100) / 100;
        return v.toLocaleString();
    }
    pickedKind(x) {
        const form = this.f(x);
        return (form.kinds || []).find((k) => k.id === form.typeId) || null;
    }
    halfOk(x) { const k = this.pickedKind(x); return !!(k && k.half_ok); }
    noteLabel(x) { return _t("Note for %(name)s, %(day)s", { name: x.name, day: this.dayLabel(x.date) }); }

    /** Focus the first match of each selector in turn (a comma list is one
     *  step). A step that finds nothing yet is retried for a moment, as the
     *  box may not have drawn its loaded list; then the next step is used. */
    _focus(id, sel = "", ...fallbacks) {
        const steps = [sel, ...fallbacks];
        let tries = 0;
        const attempt = () => {
            const el = document.getElementById(id);
            if (!el) { return; }
            const first = steps[0] ? el.querySelector(steps[0]) : el;
            if (first) { first.focus(); return; }
            if (++tries < 10) { setTimeout(attempt, 30); return; }
            for (const s of steps.slice(1)) {
                const t = el.querySelector(s);
                if (t) { t.focus(); return; }
            }
        };
        setTimeout(attempt, 30);
    }

    toggleBox(x, act) {
        const form = this.fx[this.rowKey(x)];
        if (!form || form.busy || form.boxBusy) { return; }
        if (form.box === act) { this.closeBox(x); return; }
        Object.assign(form, { box: act, boxErr: "", note: "", actErr: "" });
        if (act === "leave") {
            // the list is disabled until it arrives, so focus follows the load
            this._loadKinds(x).then(() => {
                if (form.box === "leave") { this._focus(this.boxId(x), "select:not([disabled])", "button.primary:not([disabled])", ".pbaf-link"); }
            });
        } else {
            this._focus(this.boxId(x), "select, input");
        }
    }
    closeBox(x) {
        const form = this.fx[this.rowKey(x)];
        if (!form) { return; }
        const act = form.box;
        form.box = "";
        form.boxErr = "";
        if (act) { this._focus(this.openerId(x, act)); }
    }
    onBoxKey(x, ev) {
        if (ev.key === "Escape") { ev.stopPropagation(); this.closeBox(x); }
    }

    async _loadKinds(x) {
        const form = this.fx[this.rowKey(x)];
        if (!form || form.kindsLoading) { return; }
        form.kindsLoading = true;
        form.boxErr = "";
        try {
            const r = await this.orm.call(MODEL, "leave_kinds", [x.employee_id, x.date]);
            form.kinds = r.kinds || [];
            if (!form.kinds.some((k) => k.id === form.typeId)) {
                // the leave module lists the kinds with days left first
                form.typeId = form.kinds.length ? form.kinds[0].id : 0;
                form.part = "full";
            }
        } catch (e) {
            form.kinds = [];
            form.boxErr = this._err(e);
        } finally {
            form.kindsLoading = false;
        }
        if (form.typeId) { this._loadPreview(x); }
    }
    setKindPick(x, ev) {
        const form = this.fx[this.rowKey(x)];
        if (!form) { return; }
        form.typeId = parseInt(ev.target.value, 10) || 0;
        if (!this.halfOk(x)) { form.part = "full"; }
        form.boxErr = "";
        this._loadPreview(x);
    }
    setPart(x, ev) {
        const form = this.fx[this.rowKey(x)];
        if (!form) { return; }
        form.part = ev.target.value;
        form.boxErr = "";
        this._loadPreview(x);
    }
    async _loadPreview(x) {
        const form = this.fx[this.rowKey(x)];
        if (!form || !form.typeId) { return; }
        const seq = ++form.pvSeq;
        form.pvLoading = true;
        try {
            const p = await this.orm.call(MODEL, "leave_preview",
                [x.employee_id, x.date, form.typeId, form.part], { day_label: this.dayLabel(x.date) });
            if (seq !== form.pvSeq) { return; }
            form.preview = p;
        } catch (e) {
            if (seq !== form.pvSeq) { return; }
            form.preview = { ok: false, error: this._err(e) };
        } finally {
            if (seq === form.pvSeq) { form.pvLoading = false; }
        }
    }
    /** What stops the leave, in the leave module's own words, or "". */
    leaveStop(x) {
        const p = this.f(x).preview;
        if (!p) { return ""; }
        if (!p.ok) { return p.error || ""; }
        return p.blocked ? (p.block_reason || "") : "";
    }
    canConvert(x) {
        const form = this.f(x);
        return !!(form.typeId && form.preview && !form.pvLoading && !this.leaveStop(x) && !form.boxBusy);
    }
    setBoxReason(x, ev) {
        const form = this.fx[this.rowKey(x)];
        if (!form) { return; }
        form[form.box === "off" ? "offReason" : "absReason"] = ev.target.value;
        form.boxErr = "";
    }
    setBoxNote(x, ev) {
        const form = this.fx[this.rowKey(x)];
        if (form) { form.note = ev.target.value; form.boxErr = ""; }
    }

    /** The plain sentence for a choice that is not complete yet, or "". */
    _reasonProblem(code, note) {
        if (!code) { return _t("Pick a reason."); }
        if (code === "other" && !(note || "").trim()) { return _t("Write a short note for Other."); }
        return "";
    }
    async confirmBox(x) {
        const form = this.fx[this.rowKey(x)];
        if (!form || form.boxBusy) { return; }
        const base = { row_key: this.rowKey(x), employee_id: x.employee_id, date: x.date, kind: x.kind,
                       ...this._ref(x), day_label: this.dayLabel(x.date) };
        let method, item;
        if (form.box === "leave") {
            if (!this.canConvert(x)) { return; }
            method = "convert_to_leave";
            item = { ...base, type_id: form.typeId, part: form.part };
        } else {
            const code = form.box === "off" ? form.offReason : form.absReason;
            const problem = this._reasonProblem(code, form.note);
            if (problem) { form.boxErr = problem; return; }
            method = form.box === "off" ? "mark_day_off" : "mark_absent";
            item = { ...base, reason_code: code, note: (form.note || "").trim() };
        }
        form.boxBusy = true;
        let results = [];
        try {
            results = await this.orm.call(MODEL, method, [[item]]);
        } catch (e) {
            form.boxErr = this._err(e);
            return;
        } finally {
            form.boxBusy = false;
        }
        this._afterDay(method, [x], results, 0);
    }

    /** Shared by one row and the ticked rows: the rows that are done leave
     *  the list (a half-day leave stays, the other half still needs times),
     *  the others keep their box and say why; then one toast with Undo. */
    _afterDay(method, rows, results, skipped) {
        const byKey = new Map(rows.map((x) => [this.rowKey(x), x]));
        const gone = [];
        const markIds = [];
        let done = 0, waiting = 0, stays = 0, failed = 0;
        for (const r of results) {
            const x = byKey.get(r.row_key);
            if (!x) { continue; }
            const form = this.fx[r.row_key];
            if (r.ok) {
                markIds.push(r.mark_id);
                delete this.state.ticks[r.row_key];
                if (r.outcome === "waiting") { waiting += 1; } else { done += 1; }
                if (r.stays) {
                    stays += 1;
                    if (form) { Object.assign(form, this._blankBox()); }
                } else {
                    gone.push(r.row_key);
                }
                if (r.whole_day) {
                    // absent, or leave for the whole day: every row of that
                    // day is dealt with (a day off is one shift only)
                    for (const y of this._sameDay(x)) {
                        gone.push(this.rowKey(y));
                        delete this.state.ticks[this.rowKey(y)];
                    }
                }
            } else {
                failed += 1;
                if (form) { if (form.box) { form.boxErr = r.message; } else { form.actErr = r.message; } }
                if (r.stale) { gone.push(r.row_key); delete this.state.ticks[r.row_key]; }
            }
        }
        // a day with two shifts, both ticked: one record answers both rows
        const marks = [...new Set(markIds)];
        this._leave([...new Set(gone)]);
        if (marks.length) {
            this.kit.refresh();
            this._changed();
            this.loadRecent();
        }
        failed += skipped;
        if (!marks.length) {
            if (rows.length > 1 && failed) {
                this.notif.add(_t("Nothing was saved. Each row says why."), { type: "warning" });
            }
            return;
        }
        let msg;
        if (rows.length === 1 && !failed) {
            const x = rows[0];
            const who = x.first_name || x.name;
            const day = this.dayLabel(x.date);
            if (method === "convert_to_leave") {
                msg = waiting
                    ? _t("Leave request made for %(who)s. It is waiting for approval.", { who })
                    : _t("Leave saved for %(who)s.", { who });
                if (stays) { msg = `${msg} ${_t("The other half of the day still needs clock times.")}`; }
            } else if (method === "mark_day_off") {
                msg = _t("Marked as day off: %(who)s, %(day)s.", { who, day });
            } else {
                msg = _t("Marked as absent: %(who)s, %(day)s.", { who, day });
            }
        } else {
            const n = marks.length;
            const parts = [];
            if (method === "convert_to_leave") {
                parts.push(n === 1 ? _t("1 leave request made") : _t("%s leave requests made", n));
            } else if (method === "mark_day_off") {
                parts.push(_t("%s marked as day off", n));
            } else {
                parts.push(_t("%s marked as absent", n));
            }
            if (failed) { parts.push(failed === 1 ? _t("1 needs a look") : _t("%s need a look", failed)); }
            msg = parts.join(", ");
        }
        this._undoToast(msg, failed ? "warning" : "success", marks, (ids) => this.undoMarks(ids));
    }

    async undoMarks(ids) {
        if (!ids || !ids.length) { return; }
        let res = [];
        try {
            res = await this.orm.call(MODEL, "undo_day_marks", [ids]);
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
            return;
        }
        const bad = res.filter((r) => !r.ok);
        if (bad.length) {
            this.notif.add(bad[0].message, { type: "warning" });
        } else {
            this.notif.add(_t("Undone. The day is back as it was."), { type: "info" });
        }
        await this.load();
        this.kit.refresh();
        this._changed();
    }

    // ===================== TIMESHEETS S2: the same three for the ticked rows
    _ticksFor(act) {
        return this.tickedRows.filter((x) => this.acts(x)[act]);
    }
    get bulkActs() {
        const rows = this.tickedRows;
        const any = (act) => rows.some((x) => this.acts(x)[act]);
        return { leave: any("leave"), day_off: any("day_off"), absent: any("absent") };
    }
    get bulkKind() {
        return (this.state.bulk.kinds || []).find((k) => k.id === this.state.bulk.type_id) || null;
    }
    /** Fix round B4: of the ticked rows that may be converted, the ones whose
     *  person can take the picked kind (their kind, and days left). */
    get bulkLeaveFit() {
        const rows = this._ticksFor("leave");
        const k = this.bulkKind;
        const ok = new Set((k && k.ok) || []);
        return { rows, fit: rows.filter((x) => ok.has(x.employee_id)) };
    }
    get bulkFitLabel() {
        const { rows, fit } = this.bulkLeaveFit;
        return _t("%(n)s of %(m)s can take this", { n: fit.length, m: rows.length });
    }
    _cannotTake(x, k) {
        if (k && (k.empty || []).includes(x.employee_id)) {
            // the server's own sentence: no "days" word next to a kind name
            // that may already say it, in any language
            return _t("%(name)s has no %(kind)s left.", { name: x.name, kind: k.name });
        }
        return _t("%(name)s cannot take %(kind)s.", { name: x.name, kind: k ? k.name : "" });
    }
    get bulkTitle() {
        const a = this.state.bulk.act;
        return a === "leave" ? _t("Convert to leave") : a === "off" ? _t("Mark as day off") : _t("Mark as absent");
    }
    bulkDoLabel() {
        const act = this.state.bulk.act;
        const n = act === "leave" ? this.bulkLeaveFit.fit.length
            : this._ticksFor(act === "off" ? "day_off" : act).length;
        if (act === "leave") { return _t("Convert %s to leave", n); }
        if (act === "off") { return _t("Mark %s as day off", n); }
        return _t("Mark %s as absent", n);
    }
    async openBulk(act) {
        const b = this.state.bulk;
        Object.assign(b, { act, error: "", note: "", part: "full",
                           reason: act === "off" ? "roster_wrong" : act === "absent" ? "no_show" : "" });
        if (act === "leave") {
            b.loading = true;
            try {
                const ids = [...new Set(this._ticksFor("leave").map((x) => x.employee_id))];
                const r = await this.orm.call(MODEL, "leave_kinds_many", [ids]);
                b.kinds = r.kinds || [];
                // the server lists first the kind most of them can take
                b.type_id = b.kinds.length ? b.kinds[0].id : 0;
                if (!b.kinds.length) { b.error = _t("None of these people can take leave from here."); }
            } catch (e) {
                b.kinds = [];
                b.error = this._err(e);
            } finally {
                b.loading = false;
            }
        }
        this._focus("pbaf-bulk-form", "select:not([disabled]), input:not([disabled])", "button:not([disabled])");
    }
    closeBulk() {
        const act = this.state.bulk.act;
        this.state.bulk.act = "";
        this.state.bulk.error = "";
        if (act) { this._focus(`pbaf-bulk-${act}`); }
    }
    onBulkKey(ev) {
        if (ev.key === "Escape") { ev.stopPropagation(); this.closeBulk(); }
    }
    setBulk(field, ev) {
        const b = this.state.bulk;
        b[field] = field === "type_id" ? (parseInt(ev.target.value, 10) || 0) : ev.target.value;
        if (field === "type_id" && !(this.bulkKind && this.bulkKind.half_ok)) { b.part = "full"; }
        b.error = "";
    }
    /** ONE call for every ticked row that allows the action; ticked rows that
     *  do not allow it stay ticked and say why. */
    async runBulk() {
        const b = this.state.bulk;
        if (this.state.saving || !b.act) { return; }
        const act = b.act;
        const key = act === "off" ? "day_off" : act;
        const method = act === "leave" ? "convert_to_leave" : act === "off" ? "mark_day_off" : "mark_absent";
        if (act === "leave" && !b.type_id) { b.error = _t("Pick a kind of leave."); return; }
        if (act !== "leave") {
            const problem = this._reasonProblem(b.reason, b.note);
            if (problem) { b.error = problem; return; }
        }
        const rows = [];
        let skipped = 0;
        const kind = act === "leave" ? this.bulkKind : null;
        const fit = new Set((kind && kind.ok) || []);
        for (const x of this.tickedRows) {
            const form = this.fx[this.rowKey(x)];
            if (this.acts(x)[key] && (act !== "leave" || fit.has(x.employee_id))) {
                rows.push(x);
                continue;
            }
            skipped += 1;
            if (form) {
                form.actErr = x.kind !== "missing_punch"
                    ? _t("This can only be done on a day with no clock-in or clock-out.")
                    : !this.acts(x)[key]
                        ? _t("You cannot do this for this person.")
                        : this._cannotTake(x, kind);
            }
        }
        if (!rows.length) {
            this.notif.add(_t("Nothing was saved. Each row says why."), { type: "warning" });
            return;
        }
        const items = rows.map((x) => {
            const base = { row_key: this.rowKey(x), employee_id: x.employee_id, date: x.date, kind: x.kind,
                           ...this._ref(x), day_label: this.dayLabel(x.date) };
            return act === "leave"
                ? { ...base, type_id: b.type_id, part: b.part }
                : { ...base, reason_code: b.reason, note: (b.note || "").trim() };
        });
        this.state.saving = true;
        for (const x of rows) { const fm = this.fx[this.rowKey(x)]; if (fm) { fm.boxBusy = true; fm.actErr = ""; } }
        let results = [];
        try {
            results = await this.orm.call(MODEL, method, [items]);
        } catch (e) {
            b.error = this._err(e);
            return;
        } finally {
            this.state.saving = false;
            for (const x of rows) { const fm = this.fx[this.rowKey(x)]; if (fm) { fm.boxBusy = false; } }
        }
        b.act = "";
        this._afterDay(method, rows, results, skipped);
    }

    // ---------------------------------------------- grouping and the header
    setGroup(g) { this.state.group = g; }
    get groups() {
        const list = [...this.visibleExceptions];
        const byPerson = this.state.group === "person";
        if (byPerson) {
            list.sort((a, b) => (a.name || "").localeCompare(b.name || "") || (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
        }
        const out = [];
        const index = new Map();
        for (const x of list) {
            const k = byPerson ? `p${x.employee_id}` : `d${x.date}`;
            let g = index.get(k);
            if (!g) {
                g = {
                    key: k,
                    label: byPerson ? (x.dept ? `${x.name} · ${x.dept}` : x.name) : this.dayLong(x.date),
                    rows: [],
                };
                index.set(k, g);
                out.push(g);
            }
            g.rows.push(x);
        }
        return out;
    }
    get zones() { return (this.state.data && this.state.data.zones) || []; }
    get manyZones() { return this.zones.length > 1; }
    get zoneLine() {
        if (!this.zones.length) { return ""; }
        if (this.zones.length === 1) {
            return _t("Times follow each person's work zone: %s", this.zones[0]);
        }
        return _t("Times follow each person's work zone. People here are in %s time zones, so each row shows its zone.", this.zones.length);
    }
    get truncatedLine() {
        const d = this.state.data || {};
        if (!d.truncated) { return ""; }
        if (d.hidden_open) {
            // fix round 2 (F2): say what the list leaves out, so its rows and
            // the whole count above never read as two answers
            return _t("Only the first %(n)s people are shown. %(m)s more to fix are not in this list. Pick a department to see the rest.",
                      { n: d.cohort_cap || 400, m: this.fmtN(d.hidden_open) });
        }
        return _t("Only the first %(n)s people are shown. Pick a department to see the rest.", { n: d.cohort_cap || 400 });
    }
    get canOpenGrid() { return !!this.props.onOpenLens; }
    openGrid() { if (this.props.onOpenLens) { this.props.onOpenLens("grid", {}); } }

    // ---------------------------------------------------------- composer
    async openCorrection(id) {
        this.state.busy = true;
        try {
            const corr = await this.orm.call(MODEL, "get_correction", [id]);
            this._openComposer(corr);
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    _openComposer(corr) {
        this.state.composer = corr;
        this.state.refuseOpen = false;
        this.state.refuseNote = "";
        this.state.view = "composer";
    }
    /** The view a lens/cockpit returns to when an internal flow is closed. */
    get rootView() {
        return this.props.embedded && this.props.initialView === "import" ? "import" : "board";
    }
    get canLeaveImport() { return this.rootView !== "import"; }

    backToBoard() {
        this.state.view = "board";
        this.state.composer = null;
        this.load();
        // the corrections page and the panel's counts (a click handler, so
        // telling the host below is safe — W21)
        this.kit.refresh();
        this._changed();
    }

    onComposerField(field, ev) { this.state.composer[field] = ev.target.value; }
    setComposerType(type) { this.state.composer.type = type; }
    pickTargetPunch(punchId) {
        this.state.composer.attendance_id = punchId;
        const p = (this.state.composer.day_punches || []).find((q) => q.id === punchId);
        if (p) {
            this.state.composer.new_in_min = p.in_min ?? null;
            this.state.composer.new_out_min = p.out_min ?? null;
        }
    }

    // TIMESHEETS S3: the draft composer's times are picked (WfTimeBox) in
    // the person's own zone, as minutes from the local midnight of the day.
    composerBox(which) {
        const v = this.state.composer[which === "in" ? "new_in_min" : "new_out_min"];
        return v === null || v === undefined ? null : ((v % 1440) + 1440) % 1440;
    }
    composerBoxLabel(which) {
        const c = this.state.composer;
        return which === "in"
            ? _t("Clock in for %(name)s, %(day)s", { name: c.employee || "", day: c.date_label || "" })
            : _t("Clock out for %(name)s, %(day)s", { name: c.employee || "", day: c.date_label || "" });
    }
    setComposerTime(which, minutes) {
        const c = this.state.composer;
        if (which === "in") {
            c.new_in_min = minutes;
        } else {
            c.new_out_min = minutes;
        }
        // a clock out at or before the clock in is the next day (night shift)
        if (c.new_out_min !== null && c.new_out_min !== undefined
                && c.new_in_min !== null && c.new_in_min !== undefined) {
            const out = ((c.new_out_min % 1440) + 1440) % 1440;
            const inn = ((c.new_in_min % 1440) + 1440) % 1440;
            c.new_in_min = inn;
            c.new_out_min = out <= inn ? out + 1440 : out;
        }
    }
    get composerNextDay() {
        const c = this.state.composer;
        return !!c && c.new_out_min !== null && c.new_out_min !== undefined && c.new_out_min >= 1440;
    }

    _composerVals() {
        const c = this.state.composer;
        const local = (v) => (v === null || v === undefined ? false : v);
        return {
            correction_type: c.type,
            attendance_id: c.attendance_id || false,
            new_in_local: local(c.new_in_min),
            new_out_local: local(c.new_out_min),
            reason: c.reason || "",
            date: c.date || false,
        };
    }
    async saveComposer() {
        const c = this.state.composer;
        this.state.busy = true;
        try {
            this.state.composer = await this.orm.call(
                MODEL, "save_correction", [c.id, this._composerVals()]);
            this.notif.add(_t("Saved."), { type: "success" });
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    async composerAction(action) {
        if (action === "refuse") { this.state.refuseOpen = true; return; }
        const c = this.state.composer;
        this.state.busy = true;
        try {
            if (action === "submit") {
                await this.orm.call(MODEL, "save_correction", [c.id, this._composerVals()]);
            }
            this.state.composer = await this.orm.call(
                MODEL, "correction_action", [c.id, action], {});
            const after = this.state.composer;
            if (action === "approve" && after.state === "refused") {
                this.notif.add(after.apply_error || _t("Correction refused."), { type: "warning" });
            } else if (action === "approve" && after.failed) {
                // approved, but the times could not be saved (fix round 2)
                this.notif.add(after.failed, { type: "warning" });
            } else {
                this.notif.add(_t("Done."), { type: "success" });
            }
            this._changed();
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    async confirmRefuse() {
        const c = this.state.composer;
        this.state.busy = true;
        try {
            this.state.composer = await this.orm.call(
                MODEL, "correction_action", [c.id, "refuse"],
                { note: this.state.refuseNote || false });
            this.state.refuseOpen = false;
            this.state.refuseNote = "";
            this.notif.add(_t("Correction refused."), { type: "warning" });
            this._changed();
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    cancelRefuse() { this.state.refuseOpen = false; this.state.refuseNote = ""; }
    onRefuseNote(ev) { this.state.refuseNote = ev.target.value; }

    parsedStepper(json) {
        try { return JSON.parse(json || "{}"); } catch (e) { return {}; }
    }
    typeLabel(t) {
        return { create: _t("Add a punch"), adjust: _t("Adjust a punch"),
                 delete: _t("Remove a punch") }[t] || t; }
    stateLabel(s) {
        return { draft: _t("Draft"), submitted: _t("Submitted"),
                 approved: _t("Applied"), refused: _t("Refused"),
                 undone: _t("Undone") }[s] || s; }
    cardState(c) { return c.undone ? "undone" : c.state; }
    stateTone(s) {
        return { approved: "ok", submitted: "info", refused: "bad", draft: "" }[s] || ""; }

    // ---------------------------------------------------------- import
    openImport() {
        this.state.imp = this._blankImport(this.state.imp.mode);
        this.state.view = "import";
        if (!this.state.modes.length) { this.loadModes(); }
        if (!this.state.hist.loaded) { this.loadImports(); }
    }

    // ------------------------------------------- S5: recent imports + undo
    /** The recent imports. A READ, safe on mount (W21). */
    async loadImports() {
        try {
            const r = await this.orm.call(MODEL, "import_history", []);
            this.state.hist = { loaded: true, error: false, items: r.imports || [], older: !!r.older };
        } catch {
            this.state.hist = { loaded: true, error: true, items: [], older: false };
        }
    }
    retryImports() {
        this.state.hist.loaded = false;
        this.loadImports();
    }
    /** The history shows beside the drop zone and the result, not over the
     *  wide column and check tables. */
    get showHistory() { return ["upload", "done"].includes(this.state.imp.step); }
    histAdded(it) {
        if (it.mode === "punches") {
            return it.added === 1 ? _t("1 punch") : _t("%s punches", this.fmtN(it.added));
        }
        return it.added === 1 ? _t("1 clock record") : _t("%s clock records", this.fmtN(it.added));
    }
    histRecords(it) {
        const parts = [];
        if (it.created) { parts.push(_t("%s added", this.fmtN(it.created))); }
        if (it.changed) { parts.push(_t("%s changed", this.fmtN(it.changed))); }
        return parts.join(" · ");
    }
    histSkipped(it) {
        return it.skipped === 1 ? _t("1 row") : _t("%s rows", this.fmtN(it.skipped));
    }
    /** One line for an older import: "312 clock records · 4 skipped". */
    histLine(it) {
        const parts = [it.added ? this.histAdded(it) : _t("Nothing added")];
        if (it.changed) { parts.push(_t("%s changed", this.fmtN(it.changed))); }
        if (it.skipped) { parts.push(_t("%s skipped", this.fmtN(it.skipped))); }
        return parts.join(" · ");
    }
    histUndone(it) {
        return _t("Undone by %(who)s on %(when)s", { who: it.undone_by, when: it.undone_when });
    }
    undoOpen(it) { return this.state.undo.id === it.id && ["ask", "busy", "loading"].includes(this.state.undo.phase); }
    undoRefused(it) { return this.state.undo.id === it.id && this.state.undo.phase === "refused"; }

    /** "Undo this import": the server says what would happen, in numbers. */
    async askUndo(it) {
        if (this.state.undo.phase === "busy") { return; }
        this.state.undo = { id: it.id, phase: "loading", lines: [], refusal: "" };
        try {
            const r = await this.orm.call(MODEL, "import_undo_preview", [it.id]);
            this.state.undo = r.ok
                ? { id: it.id, phase: "ask", lines: r.lines || [], refusal: "" }
                : { id: it.id, phase: "refused", lines: [], refusal: r.refusal || "" };
        } catch (e) {
            this.state.undo = { id: it.id, phase: "refused", lines: [], refusal: this._err(e) };
        }
        this._focusUndo();
    }
    /** Focus `selector` once the next render has put it on the page (the
     *  button that was clicked is gone by then, so focus must move on). */
    _focusSoon(selector, tries = 12) {
        setTimeout(() => {
            const el = document.querySelector(selector);
            if (el) { el.focus(); } else if (tries > 1) { this._focusSoon(selector, tries - 1); }
        }, 25);
    }
    _focusUndo() { this._focusSoon(".pbaf-undo-box [data-undo-focus]"); }
    cancelUndo() {
        const id = this.state.undo.id;
        if (this.state.undo.phase === "busy") { return; }
        this.state.undo = { id: 0, phase: "", lines: [], refusal: "" };
        this._focusSoon(`.pbaf-undo-btn[data-batch="${id}"]`);
    }
    onUndoKey(ev) {
        if (ev.key === "Escape") { ev.stopPropagation(); this.cancelUndo(); }
    }
    /** "Yes, undo it" — a click handler, so telling the host is safe (W21). */
    async confirmUndo() {
        const u = this.state.undo;
        if (u.phase !== "ask") { return; }
        u.phase = "busy";
        try {
            const r = await this.orm.call(MODEL, "import_undo", [u.id]);
            this.notif.add([r.message, ...(r.lines || [])].join(" "), { type: "success" });
            this.state.undo = { id: 0, phase: "", lines: [], refusal: "" };
            // fix round 2 (F7): the "Done" panel of this same import no longer
            // says what it added — it says it was undone
            const res = this.state.imp.result;
            if (this.state.imp.step === "done" && res && res.batch_id === u.id) {
                this.state.imp.undoneLines = r.lines || [];
            }
            await this.loadImports();
            // ... and the keyboard stays on the list, on the import just undone
            this._focusSoon(`.pbaf-imphist .hcard[data-batch="${u.id}"]`);
            this._changed();
        } catch (e) {
            this.state.undo = { id: u.id, phase: "refused", lines: [], refusal: this._err(e) };
            this._focusUndo();
        }
    }

    /** The kinds of file the importer takes. A READ, safe on mount (W21). */
    async loadModes() {
        try {
            this.state.modes = await this.orm.call(MODEL, "import_modes", []);
        } catch {
            this.state.modes = [];
        }
    }
    get isPunches() { return this.state.imp.mode === "punches"; }
    setImportMode(key) {
        if (this.state.imp.mode === key || this.state.busy) { return; }
        this.state.imp = this._blankImport(key);
    }
    get importSteps() {
        return [
            { key: "upload", label: _t("Upload") },
            { key: "map", label: _t("Columns") },
            { key: "validate", label: _t("Check") },
            { key: "done", label: _t("Done") },
        ];
    }
    /** The columns the officer maps, in plain words. */
    get importTargets() {
        if (this.isPunches) {
            if (this.state.imp.format === "mitaco") {
                return [
                    { key: "user_code", label: _t("Number on the machine") },
                    { key: "punch_date", label: _t("Date") },
                ];
            }
            return [
                { key: "user_code", label: _t("Number on the machine") },
                { key: "punch_at", label: _t("Date and time") },
                { key: "punch_date", label: _t("Date (when the time is separate)") },
                { key: "punch_time", label: _t("Time (when the date is separate)") },
                { key: "direction", label: _t("In / Out (optional)") },
                { key: "device", label: _t("Machine (optional)") },
            ];
        }
        return [
            { key: "employee", label: _t("Employee") },
            { key: "date", label: _t("Date") },
            { key: "check_in", label: _t("Check-in") },
            { key: "check_out", label: _t("Check-out (optional)") },
        ];
    }
    get importAccept() {
        return this.isPunches ? ".csv,.xlsx,.xlsm,.dat,.txt" : ".csv,.xlsx,.xlsm";
    }
    formatLabel(f) {
        return { attlog: _t("Machine log file"),
                 mitaco: _t("Attendance program daily sheet"),
                 table: _t("Table of punches") }[f] || "";
    }
    /** The seven-day sparkline of punches per day, as bar geometry. */
    get sparkBars() {
        const p = this.state.imp.preview;
        if (!p || !p.spark || !p.spark.length) { return []; }
        const max = Math.max(1, p.spark_max || 0);
        return p.spark.map((d, i) => ({
            ...d, x: i * 18 + 2,
            h: d.n ? Math.max(3, Math.round((d.n / max) * 40)) : 2,
            zero: !d.n,
        }));
    }
    fmtN(n) { return (Number(n) || 0).toLocaleString(); }
    // plural phrases live here, not in the template: a word inside a template
    // expression is never translated
    get tr() { return { day: _t("day"), days: _t("days") }; }
    unknownHeadline(n) {
        return n === 1 ? _t("1 number matches nobody yet")
                       : _t("%s numbers match nobody yet", this.fmtN(n));
    }
    addLabel(n) { return n === 1 ? _t("Add 1 punch") : _t("Add %s punches", this.fmtN(n)); }
    addedLabel(n) { return n === 1 ? _t("1 punch added") : _t("%s punches added", this.fmtN(n)); }
    newMachinesLabel(list) {
        return list.length === 1 ? _t("New machine added: %s", list[0])
                                 : _t("New machines added: %s", list.join(", "));
    }
    truncLabel(n) {
        return _t("Only the first %s rows were read. Split the file to add the rest.", this.fmtN(n));
    }
    /** "Assign now": the hub opens its Time clocks lens on these numbers. */
    get canOpenClocks() { return !!this.props.onOpenLens; }
    openClocks(codes) {
        if (this.props.onOpenLens) { this.props.onOpenLens("clocks", { codes: codes || [] }); }
    }

    onImportFile(ev) {
        const file = ev.target.files && ev.target.files[0];
        if (!file) { return; }
        const reader = new FileReader();
        reader.onload = () => {
            const b64 = String(reader.result).split(",")[1] || "";
            this.state.imp.fileB64 = b64;
            this.state.imp.fileName = file.name;
            this.parseImport();
        };
        reader.readAsDataURL(file);
    }
    async parseImport() {
        const imp = this.state.imp;
        this.state.busy = true;
        try {
            const r = await this.orm.call(MODEL, "import_parse", [imp.fileB64, imp.fileName, imp.mode]);
            imp.columns = r.columns;
            imp.sample = r.sample;
            imp.total = r.total;
            imp.mapping = r.mapping;
            imp.format = r.format || "";
            // a punch file whose shape was recognised goes straight to the
            // check — nothing for the officer to map (CLOCK-1)
            if (this.isPunches && r.ready && r.preview) {
                imp.preview = r.preview;
                imp.step = "validate";
            } else {
                imp.step = "map";
            }
            if (r.truncated) {
                this.notif.add(
                    _t("The file has more rows than the %s-row limit — only the first %s were read. Split the file to import the rest.", r.max_rows, r.max_rows),
                    { type: "warning", sticky: true });
            }
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    onMap(target, ev) { this.state.imp.mapping[target] = ev.target.value; }
    async validateImport() {
        const imp = this.state.imp;
        this.state.busy = true;
        try {
            const r = await this.orm.call(
                MODEL, "import_validate", [imp.fileB64, imp.fileName, imp.mapping, imp.mode]);
            if (this.isPunches) {
                imp.preview = r.preview;
            } else {
                imp.validation = r;
            }
            imp.step = "validate";
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    async commitImport() {
        const imp = this.state.imp;
        this.state.busy = true;
        try {
            imp.result = await this.orm.call(
                MODEL, "import_commit", [imp.fileB64, imp.fileName, imp.mapping, imp.mode]);
            imp.step = "done";
            this._changed();
            this.loadImports();
            if (this.isPunches) {
                this.notif.add(imp.result.message,
                    { type: imp.result.unknown_count ? "warning" : "success" });
            } else {
                this.notif.add(
                    _t("%s imported, %s skipped.", imp.result.created, imp.result.skipped),
                    { type: imp.result.skipped ? "warning" : "success" });
            }
            if (imp.result.truncated) {
                this.notif.add(
                    _t("Only the first %s rows were imported — split the file for the rest.", imp.result.max_rows),
                    { type: "warning", sticky: true });
            }
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }
    get canValidate() {
        const m = this.state.imp.mapping;
        if (this.isPunches) {
            if (this.state.imp.format === "mitaco") { return !!(m.user_code && m.punch_date); }
            return !!(m.user_code && (m.punch_at || (m.punch_date && m.punch_time)));
        }
        return !!(m.employee && m.date && m.check_in);
    }
    backToMap() { this.state.imp.step = "map"; }
    backFromImport() {
        // In the hub's Import lens there is no board to go back TO — the lens
        // IS the importer — so "done" resets the stepper instead of navigating.
        if (!this.canLeaveImport) {
            this.state.imp = this._blankImport(this.state.imp.mode);
            return;
        }
        this.state.view = "board";
        this.load();
    }

    // Every record is a door (W5). Inside the Time hub the door is the person
    // drawer — the host passes `onPerson`, nothing navigates, context is kept.
    // Standalone there is no drawer, so we fall back to the native form; as a
    // DIALOG, never target:"current", which would strand the officer with no
    // way back to the queue.
    openEmployee(employeeId) {
        if (this.props.onPerson) {
            this.props.onPerson(employeeId);
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "hr.employee",
            res_id: employeeId,
            views: [[false, "form"]],
            target: "new",
        });
    }

    // ---------------------------------------------------------- helpers
    _err(e) { return (e && e.data && e.data.message) || (e && e.message) || _t("Action failed."); }
}

registry.category("actions").add("pb_attendance_flow", PbAttendanceFlow);
