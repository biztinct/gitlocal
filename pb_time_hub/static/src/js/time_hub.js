/** @odoo-module **/
/**
 * The Time hub — one surface, lens tabs, one shared context (mockup A).
 *
 * Timecards + Weekly Entry + Attendance Control collapse into this page. The
 * hub itself owns only four things:
 *
 *   1. the page header + the shared <WfContextBar/> (W4 — no private pickers);
 *   2. the lens tabs and which one is showing;
 *   3. the exception <WfRibbon/>, whose count comes from `pb.time.hub` through
 *      the SAME cohort the Exceptions lens uses;
 *   4. the person drawer — the door every avatar in every lens opens (W5).
 *
 * The lenses themselves are the EXISTING cockpit components mounted with
 * `embedded="true"` (W17). Nothing about their logic is re-implemented here.
 */
import { Component, useState, useEffect, onMounted, onWillStart, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { setPlaceSub } from "@pb_hub/js/hub_place";
import { WfContextBar } from "@pb_wf_kit/js/wf_context_bar";
import { WfDrawer } from "@pb_wf_kit/js/wf_drawer";
import { WfPersonWeek } from "@pb_wf_kit/js/wf_person_week";
import { WfRibbon } from "@pb_wf_kit/js/wf_ribbon";
import { dayLabel } from "@pb_wf_kit/js/wf_time_picker";
import { isoLocal } from "@pb_wf_kit/js/wf_context_service";
import { AttendanceWeekGrid } from "@pb_hr_workforce/js/attendance_weekgrid";
import { PbAttendanceFlow } from "@pb_attendance_flow/js/pb_attendance_flow";
import { TimeReview } from "./time_review";
import { TimelineLens } from "./timeline_lens";

const MODEL = "pb.time.hub";
const LENS_KEY = "pbth.lens.v1";
// PAYAI DESK P1: the last "this week" press already applied. Kept for the
// browser tab, because a reload opens the same action again.
const PRESS_KEY = "pbth.press.v1";
let takenPress = "";
function lastPress() {
    try { return window.sessionStorage.getItem(PRESS_KEY) || takenPress; } catch { return takenPress; }
}
function usePress(press) {
    takenPress = press;
    try { window.sessionStorage.setItem(PRESS_KEY, press); } catch { /* private mode */ }
}
// The four lenses this module mounts itself. Other modules add lenses through
// the "pb_time_hub.lenses" registry (CLOCK-1): each entry is
// { key, label, icon, Component, props?, sequence } and is shown AFTER these,
// in sequence order. A registered lens is mounted with embedded=true and the
// same host doors as the built-ins (onPerson, onChanged, onOpenLens) plus
// `seed`, the props another lens handed over when it opened this one.
const BUILTIN_LENSES = ["timeline", "grid", "exceptions", "import"];
export const lensRegistry = registry.category("pb_time_hub.lenses");

// a stable empty seed, so a registered lens without one never re-renders on
// every hub tick (see the STABLE prop references note in setup)
const EMPTY_SEED = Object.freeze({});

export class PbTimeHub extends Component {
    static template = "pb_time_hub.PbTimeHub";
    static components = {
        WfContextBar, WfDrawer, WfPersonWeek, WfRibbon,
        TimelineLens, TimeReview, AttendanceWeekGrid, PbAttendanceFlow,
    };
    static props = {
        // Also the ARRIVAL channel when the hub is embedded: Mission Control
        // hands it a synthetic `{ context: { pb_lens, pb_focus } }` rather than
        // inventing a second protocol, so `_arrival()` below is unchanged and
        // the deep-link contract (W26) has exactly one implementation.
        action: { type: Object, optional: true },
        // W17 (P3a): the shell owns the page title and the shared context bar.
        // `embedded` suppresses those two ONLY — the lens tabs, the exception
        // ribbon, the person drawer and every facade call stay put.
        embedded: { type: Boolean, optional: true },
        "*": true,
    };
    static defaultProps = { embedded: false };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.actionService = useService("action");

        // Shared context (W4). useState() on the service's reactive is what
        // subscribes the hub — including to changes another surface made.
        this.ctxSvc = useService("wf_context");
        this.wf = useState(this.ctxSvc.state);

        // An incoming deep-link may name the lens to open and ask for the
        // drawer to stay shut — see `_arrival` for why that is not the same as
        // "no person pinned".
        const arrival = this._arrival();

        this.state = useState({
            // props handed to a registered lens when another lens opened it
            // (e.g. the Import lens's "Assign now" → Time clocks on the
            // unknown numbers); keyed by lens, a nonce remounts the lens
            lensSeed: {},
            lensNonce: 0,
            lens: arrival.lens || this._restoreLens(),
            // The Today board hands a person over so the Exceptions queue lands
            // FILTERED; the drawer would sit on top of the very queue the
            // officer was sent to read. Any later person door clears this.
            drawerHidden: arrival.hideDrawer,
            summary: null,
            person: null,
            personLoading: false,
            // remount nonce for the Exceptions lens — bumped when the drawer
            // hands it a correction to seed (see fileCorrection)
            excNonce: 0,
            // guards a double-click while the create RPC is in flight
            filing: false,
            // `{}` rather than null: the prop is a typed optional Object, and a
            // stable identity keeps the lens from re-rendering on every tick.
            seed: arrival.onlyDay ? { only_day: arrival.onlyDay } : {},
            // TIMESHEETS S5: the path-to-payroll strip for the period in view
            path: null,
            // the Timeline / Hours grid's own period ({from, to, depts}); the
            // other tabs show the shared context's week
            range: null,
            // fix round 2 (F3): a new answer for the strip is on its way
            pathBusy: false,
        });
        this._pathKey = "";
        this._pathSeq = 0;

        // STABLE prop references. Fresh inline arrows / object literals on every
        // render make OWL treat a child's props as changed and recreate it,
        // which restarts its onWillStart fetch — the infinite-refetch trap the
        // Weekly Entry cockpit already had to fix once.
        this._h = {
            onPerson: (id) => this.openPerson(id),
            onChanged: async () => { await this._loadSummary(); this._loadPath(true); },
            onRange: (from, to, depts) => this.setRange(from, to, depts),
            onEscalate: (id) => this.escalate(id),
            onFileCorrection: () => this.fileCorrection(),
            onOpenProfile: () => this.openProfile(),
            onOpenLens: (key, seed) => this.openLens(key, seed),
        };

        // PAYAI DESK P1: tell the learning helper which tab is showing (Time
        // clocks tells it itself). Effects run once the last tab has gone and
        // said goodbye, so its "" never wipes this one.
        useEffect((lens) => { this._publishTab(lens); }, () => [this.state.lens]);
        onWillUnmount(() => {
            this._gone = true;
            if (this.props.embedded) { setPlaceSub("pb_workforce", "time", ""); }
        });
        if (arrival.thisWeek) {
            // The guide's "4 entries need fixing this week": show exactly
            // those, whatever week, department or person was picked before.
            // After the mount, so no write ever lands inside a render (W21).
            onMounted(() => this._takeThisWeek(arrival));
        }

        // Ribbon follows the context week/department, like every lens.
        // stages 4 + 5 merged: the strip waits for the badge's answer, so it
        // shows that same "to fix" without running the engine a second time
        const off = this.ctxSvc.onChange(async () => { await this._loadSummary(); this._loadPath(); });
        onWillUnmount(() => { off(); this._pathSeq++; });

        // The person drawer is driven ENTIRELY by ctx.personId, so all three
        // doors — a lens avatar, the bar's typeahead, a deep link restoring a
        // pinned person — land on exactly the same code path (§2.4).
        useEffect(
            (personId, weekStart) => { this._loadPerson(personId, weekStart); },
            () => [this.wf.personId, this.wf.weekStart],
        );

        onWillStart(async () => {
            await this._loadSummary();
            // the strip is a READ that never holds the page back (not awaited)
            this._loadPath();
        });
    }

    /** The tab on screen, for the learning helper. Not on the standalone
     *  page, which is no hub tab. */
    _publishTab(lens) {
        if (!this.props.embedded) { return; }
        if (!BUILTIN_LENSES.includes(lens)) {
            // A registered tab speaks for itself (Time clocks does, right
            // after this); one that does not must not keep the last tab's name.
            setPlaceSub("pb_workforce", "time", "");
            return;
        }
        // The Workforce shell takes ownership after its children mount, and
        // forgets what was said before: speak after that.
        queueMicrotask(() => {
            if (!this._gone && this.state.lens === lens) {
                setPlaceSub("pb_workforce", "time", lens);
            }
        });
    }

    // ------------------------------------------- S5: path-to-payroll strip
    get isReview() { return this.state.lens === "timeline" || this.state.lens === "grid"; }

    /** The period AND the filters the strip describes — always those of the
     *  tab under it (fix round 1, A2): the Timeline / Hours grid's own
     *  period, filters and search on those tabs; the shared context's week,
     *  department and picked person elsewhere (what the Exceptions tab reads).
     *  A picked person narrows the strip on every tab, as it narrows the
     *  Exceptions badge, so the two never show different numbers. */
    get pathRange() {
        const r = this.state.range;
        if (this.isReview && r) {
            const person = this.wf.personId || false;
            // the grid's own "N to fix" covers its whole list, not one
            // picked person: then the server counts that person itself
            return { from: r.from, to: r.to,
                     scope: { ...r.scope, employee_id: person, fix: person ? null : r.fix } };
        }
        const ws = this.wf.weekStart;
        const d = new Date(`${ws}T12:00:00`);
        d.setDate(d.getDate() + 6);
        const pad = (n) => String(n).padStart(2, "0");
        const to = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
        const s = this.state.summary;
        // stages 4 + 5 merged: the badge's answer is for exactly this week,
        // department and person — the strip takes it instead of asking again
        const same = s && s.week_start === ws && this._summaryFor
            === `${this.wf.departmentId || false}|${this.wf.personId || false}`;
        return { from: ws, to, scope: {
            department_id: this.wf.departmentId || false,
            employee_id: this.wf.personId || false,
            fix: same ? { n: s.open_exceptions || 0, first: s.first_day || false } : null,
        } };
    }

    /** The Timeline / Hours grid tell the hub their period, filters, search,
     *  "Show" choice and their own "N to fix" after each load (a READ on
     *  this side). */
    setRange(from, to, view) {
        const scope = { review: true, filters: (view && view.filters) || {},
                        search: (view && view.search) || "", focus: (view && view.focus) || "all" };
        const fix = (view && view.fix) || null;
        const r = this.state.range;
        const same = r && r.from === from && r.to === to
            && JSON.stringify(r.scope) === JSON.stringify(scope)
            && JSON.stringify(r.fix) === JSON.stringify(fix);
        if (same) { return; }
        this.state.range = { from, to, scope, fix };
        if (this.isReview) { this._loadPath(); }
    }

    async _loadPath(force = false) {
        // Timeline / Hours grid: wait for the screen to say its period,
        // filters and "to fix" (setRange) — one strip read, not two.
        // Fix round 2 (F3): meanwhile the strip shows that it is loading,
        // never the number of the tab before
        if (this.isReview && !this.state.range) {
            this._pathSeq++;            // an answer for the tab before is dropped
            this._pathKey = "";
            this.state.pathBusy = !!this.state.path;
            return;
        }
        const r = this.pathRange;
        if (!r.from) { return; }
        // a forced reload (something was just fixed) never reuses the grid's
        // number from before the change (the badge's was just read again)
        const scope = force && this.isReview ? { ...r.scope, fix: null } : r.scope;
        const key = `${r.from}|${r.to}|${JSON.stringify(scope)}`;
        if (!force && key === this._shownKey) {
            // the strip already shows exactly this answer
            this._pathKey = key;
            this._pathSeq++;
            this.state.pathBusy = false;
            return;
        }
        if (!force && key === this._pathKey) { return; }
        this._pathKey = key;
        const seq = ++this._pathSeq;
        this.state.pathBusy = !!this.state.path;
        try {
            const data = await this.orm.call(MODEL, "get_payroll_path",
                [r.from, r.to, scope]);
            if (seq === this._pathSeq) {
                this.state.path = data;
                this._shownKey = key;
                this.state.pathBusy = false;
            }
        } catch (e) {
            // a strip that cannot load never takes the tabs down with it
            if (seq === this._pathSeq) {
                this.state.path = null;
                this._pathKey = this._shownKey = "";
                this.state.pathBusy = false;
            }
            console.warn("Time hub: payroll path unavailable", e);
        }
    }

    /** The strip's steps; while a new answer is on its way (fix round 2, F3)
     *  each shows "–" and no tick, so an old number never shows on a new tab. */
    get pathSteps() {
        const steps = (this.state.path && this.state.path.steps) || [];
        if (!this.state.pathBusy) { return steps; }
        return steps.map((s) => (s.hidden ? s : { ...s, value: "–", done: false }));
    }
    /** The step to do next ("" while loading). */
    get pathCurKey() {
        const p = this.state.path;
        return p && !this.state.pathBusy ? (p.current || "") : "";
    }
    /** The one step a phone shows: the current one, else the last step the
     *  reader may see (never a "Managers only" step). */
    get pathPhoneKey() {
        const p = this.state.path;
        if (!p) { return ""; }
        if (p.current) { return p.current; }
        const shown = this.pathSteps.filter((s) => !s.hidden);
        return shown.length ? shown[shown.length - 1].key : "";
    }
    get pathCurrent() {
        const p = this.state.path;
        return (p && this.pathSteps.find((s) => s.key === p.current)) || null;
    }
    /** The strip's "to fix" for what is on screen, or null while unknown. */
    get pathFix() {
        if (!this.state.path || this.state.pathBusy) { return null; }
        const s = this.pathSteps.find((x) => x.key === "exceptions");
        return s && !s.hidden && typeof s.n === "number" ? s.n : null;
    }
    /** "Mon 14 Dec – Sun 20 Dec": the period the steps describe. */
    get pathLabel() {
        const p = this.state.path;
        if (!p) { return ""; }
        const cross = p.date_from.slice(0, 4) !== p.date_to.slice(0, 4);
        return `${dayLabel(p.date_from, cross)} – ${dayLabel(p.date_to, cross)}`;
    }

    /** A step's door: a hub tab, or a Workforce screen (overtime desk,
     *  Close & send to payroll). A click handler only (W21). */
    openStep(step) {
        const link = step && step.link;
        if (!link) { return; }
        if (link.lens) {
            if (link.lens === "exceptions" && link.day) {
                // the Exceptions tab shows the week of the first day to fix
                this.ctxSvc.set({ day: link.day });
            }
            this.setLens(link.lens);
            return;
        }
        if (link.shell) {
            if (link.day) { this.ctxSvc.set({ day: link.day }); }
            if (this.props.onHandOff) {
                this.props.onHandOff(link.shell);
                return;
            }
            this.actionService.doAction("pb_mission.action_pb_workforce", {
                additionalContext: { pb_shell_lens: link.shell },
            }).catch((e) => console.warn("Time hub: Workforce is not installed", e));
        }
    }

    ic(n, s = 15) { return ic(n, s); }

    // ------------------------------------------------------------ lenses
    get lenses() {
        return [
            { key: "timeline", label: _t("Timeline"), icon: "activity" },
            { key: "grid", label: _t("Hours grid"), icon: "table" },
            { key: "exceptions", label: _t("Exceptions"), icon: "alert" },
            { key: "import", label: _t("Import"), icon: "upload" },
            ...this.extraLenses.map((l) => ({ key: l.key, label: l.label, icon: l.icon })),
        ];
    }

    /** Lenses other modules registered, in sequence order, never shadowing a
     *  built-in key. */
    get extraLenses() {
        return lensRegistry.getAll()
            .filter((l) => l && l.key && l.Component && !BUILTIN_LENSES.includes(l.key))
            .sort((a, b) => (a.sequence || 100) - (b.sequence || 100));
    }

    get lensKeys() {
        return [...BUILTIN_LENSES, ...this.extraLenses.map((l) => l.key)];
    }

    /** The registered lens showing now, or null when a built-in is. */
    get activeExtra() {
        return this.extraLenses.find((l) => l.key === this.state.lens) || null;
    }

    /** A registered lens's own static props (stable identity). */
    get activeExtraProps() {
        const l = this.activeExtra;
        return (l && l.props) || EMPTY_SEED;
    }

    lensSeedFor(key) {
        return this.state.lensSeed[key] || EMPTY_SEED;
    }

    /** One lens opens another, handing it props (a click handler only). */
    openLens(key, seed) {
        if (!this.lensKeys.includes(key)) { return; }
        if (key === "exceptions") {
            // the Exceptions lens already has its own hand-off: a correction
            // id to open, with a nonce that remounts it (see fileCorrection)
            if (seed && seed.correction_id) {
                this.state.seed = { correction_id: seed.correction_id };
                this.state.excNonce += 1;
            }
            // TIMESHEETS S3: the day sheet's "Fix on Exceptions" hands over a
            // person and a day. The pin narrows the queue to that person and
            // the context week to that day's week — the Today board's own
            // door (pb_focus "queue"): the person drawer stays shut.
            if (seed && seed.employee_id) {
                this.state.drawerHidden = true;
                this.ctxSvc.set({ personId: seed.employee_id, day: seed.date || this.wf.day });
            }
            // TIMESHEETS S4: ... and that single day. The nonce remounts the
            // lens so it reads the day on mount (a pure read, W21).
            if (seed && seed.only_day) {
                this.state.seed = { only_day: seed.only_day };
                this.state.excNonce += 1;
            }
            this.setLens(key);
            return;
        }
        this.state.lensSeed = { ...this.state.lensSeed, [key]: seed || {} };
        this.state.lensNonce += 1;
        if (this.state.lens === key) {
            // already showing: the nonce in its t-key remounts it with the seed
            return;
        }
        this.setLens(key);
    }

    lensCount(key) {
        // fix round 2 (F7): on the Timeline / Hours grid the Exceptions badge
        // says the strip's number — the people the grid shows, with its own
        // filters and search — so one screen never shows two "to fix" numbers;
        // nothing while that number is loading
        if (key === "exceptions" && this.isReview) { return this.pathFix || 0; }
        const counts = (this.state.summary && this.state.summary.lens_counts) || {};
        return counts[key] || 0;
    }

    /**
     * What the action that opened this hub asked for.
     *
     * `pb_lens`  — open on this lens instead of the remembered one.
     * `pb_focus` — "queue" means "the person on the context is a FILTER, not a
     *              drawer to open": the Today board pins the person so the
     *              Exceptions lens narrows to them, and popping the drawer on
     *              arrival would cover the queue it just filtered.
     *              "this_week:<press>" means "everybody, this week": the
     *              Screen guide counted exactly that, so the pins are cleared
     *              on arrival. ONCE per press: Workforce hands the same props
     *              over each time it shows this tab again, and Back or a reload
     *              does too, so a press already taken asks for nothing.
     *
     * Read once, in setup, from props — never written back anywhere.
     */
    _arrival() {
        const ctx = (this.props.action && this.props.action.context) || {};
        const press = String(ctx.pb_focus || "").startsWith("this_week:") ? ctx.pb_focus : "";
        if (press && lastPress() === press) {
            return { lens: null, thisWeek: false, hideDrawer: false };
        }
        const lens = this.lensKeys.includes(ctx.pb_lens) ? ctx.pb_lens : null;
        const thisWeek = !!press && !!lens;
        const onlyDay = lens === "exceptions" && ctx.pb_focus === "queue" ? ctx.only_day : "";
        return { lens, thisWeek, press, onlyDay, hideDrawer: thisWeek || (ctx.pb_focus === "queue" && !!lens) };
    }

    /** Everybody, this week, on the tab asked for; then the press is used up.
     *  The tab is remembered as if it had been clicked, so coming back later
     *  finds the screen as it was left. */
    _takeThisWeek({ press, lens }) {
        usePress(press);
        try { window.localStorage.setItem(LENS_KEY, lens); } catch { /* private mode */ }
        this.ctxSvc.set({ departmentId: false, personId: false, day: isoLocal(new Date()) });
    }

    _restoreLens() {
        try {
            const v = window.localStorage.getItem(LENS_KEY);
            if (this.lensKeys.includes(v)) { return v; }
        } catch { /* private mode */ }
        // Default to the grid: it is the surface the owner named as the pain
        // point ("time entry in a table format"), so the hub opens on it.
        return "grid";
    }

    /** A tab click: the one-day narrowing handed over by "Fix on Exceptions"
     *  is used once — coming back by a tab shows the whole week (fix round 1). */
    onTab(key) {
        this._dropOnlyDay();
        this.setLens(key);
    }

    /** The single day is used once: cleared, it stays cleared (C3). */
    _dropOnlyDay() {
        if (this.state.seed && this.state.seed.only_day) {
            const { only_day, ...rest } = this.state.seed;
            this.state.seed = rest;
        }
    }

    setLens(key) {
        if (!this.lensKeys.includes(key) || this.state.lens === key) { return; }
        // leaving Exceptions by any door (tab, ribbon, a lens link) drops
        // the one-day narrowing, so coming back shows the whole week
        if (this.state.lens === "exceptions") { this._dropOnlyDay(); }
        const wasReview = this.isReview;
        this.state.lens = key;
        // fix round 2 (F3): the Timeline / Hours grid mount again and say
        // their own period, filters and count once loaded; until then nothing
        // from before may stand in for them. (Between the two the screen is
        // kept, with the same data: its answer still holds.)
        if (this.isReview && !wasReview) { this.state.range = null; }
        try { window.localStorage.setItem(LENS_KEY, key); } catch { /* private mode */ }
        this._loadPath();
    }

    // -------------------------------------------------------------- data
    async _loadSummary() {
        try {
            // personId travels with it: the Exceptions lens narrows its queue
            // by the same pin, so an unfiltered summary would badge the tab
            // with the whole week's count above a queue showing one person's
            // (P1b §2.4).
            const asked = `${this.wf.departmentId || false}|${this.wf.personId || false}`;
            const summary = await this.orm.call(MODEL, "get_hub_summary", [
                this.wf.departmentId || false, this.wf.weekStart,
                this.wf.personId || false,
            ]);
            this._summaryFor = asked;
            this.state.summary = summary;
        } catch (e) {
            this._summaryFor = "";
            // A ribbon that cannot load must never take the hub down with it —
            // the lenses below it are the actual work surface.
            this.state.summary = null;
            console.warn("Time hub: summary unavailable", e);
        }
    }

    get ribbon() {
        const s = this.state.summary;
        if (!s || !s.ribbon) { return null; }
        if (this.state.path) {
            // fix round 1 (A2): the strip already says how many exceptions
            // there are to fix; the banner stays only for what the strip does
            // not say (time-clock alerts)
            if (!s.ribbon.extra) { return null; }
            return { tone: "amber", text: s.ribbon.extra_text || s.ribbon.text,
                     lens: s.ribbon.extra_lens || s.ribbon.lens };
        }
        if (!(s.open_exceptions || s.ribbon.extra)) { return null; }
        return s.ribbon;
    }

    /** CLOCK-3: with only time-clock alerts open, the ribbon's door opens
     *  the Time clocks lens instead of Exceptions. */
    get ribbonLens() {
        const r = this.ribbon;
        const lens = r && r.lens;
        return lens && this.lensKeys.includes(lens) ? lens : "exceptions";
    }

    get ribbonActionLabel() {
        return this.ribbonLens === "exceptions" ? _t("Review exceptions →") : _t("Open time clocks →");
    }

    openRibbonLens() { this.setLens(this.ribbonLens); }

    // ------------------------------------------------------- person door
    /** The ONE way to open the drawer: pin the person on the shared context. */
    openPerson(employeeId) {
        if (!employeeId) { return; }
        // A person door was CLICKED, so the drawer is wanted again even if this
        // hub was opened by a deep-link that asked for the queue.
        this.state.drawerHidden = false;
        this.ctxSvc.set({ personId: employeeId });
        // Re-clicking the person already pinned by a deep-link changes nothing
        // on the context, so nothing would re-render; the flag above is the
        // whole state change and it must land on its own.
    }

    closePerson() {
        // Clearing the pin is what closes the drawer — the bar's person chip
        // and the drawer are two views of the same piece of context.
        this.state.drawerHidden = false;
        this.ctxSvc.set({ personId: false });
    }

    async _loadPerson(personId, weekStart) {
        if (!personId) {
            this.state.person = null;
            return;
        }
        this.state.personLoading = true;
        try {
            const data = await this.orm.call(MODEL, "get_person_week", [personId, weekStart]);
            // A late reply must not paint over a person the officer has since
            // changed (or a drawer they have since closed).
            if (this.wf.personId !== personId) { return; }
            this.state.person = data && data.employee ? data : null;
            if (!this.state.person) {
                this.notif.add(_t("That employee is not available in this company."),
                    { type: "warning" });
                this.ctxSvc.set({ personId: false });
            }
        } catch (e) {
            this.state.person = null;
            this.notif.add((e && e.data && e.data.message) || _t("Could not load that person."),
                { type: "danger" });
        } finally {
            this.state.personLoading = false;
        }
    }

    get drawerTitle() {
        const p = this.state.person;
        return (p && p.employee.name) || _t("Loading…");
    }

    get drawerSubtitle() {
        const p = this.state.person;
        if (!p) { return ""; }
        return [p.employee.job, p.employee.dept, p.employee.badge]
            .filter((x) => x).join(" · ");
    }

    // ------------------------------------------------------ drawer actions
    /**
     * Hand the Exceptions lens a correction to open, prefilled for this person
     * and the most useful day of their week: the first flagged day, else today
     * if it is in the week, else the Monday. Remounting the lens (nonce) is what
     * makes the hand-off unambiguous — see PbAttendanceFlow.seedCorrection.
     */
    async fileCorrection() {
        const p = this.state.person;
        if (!p || this.state.filing) { return; }
        const flagged = p.days.find(
            (d) => d.flags.includes("missing") || d.flags.includes("open"))
            || p.days.find((d) => d.is_today)
            || p.days[0];
        const missing = flagged.flags.includes("missing");

        // The WRITE happens HERE, in the click handler — never in the lens's
        // mount (W21). OWL restarts an in-flight mount whenever the parent
        // re-renders, so a create in `onWillStart` fires twice; two concurrent
        // transactions cannot see each other's row, so even the server-side
        // reuse guard cannot dedupe them. The lens is handed an ID and only
        // READS it, which is safe to repeat.
        this.state.filing = true;
        try {
            const corr = await this.orm.call("pb.attendance.flow", "create_correction", [{
                employee_id: p.employee.id,
                date: flagged.date,
                correction_type: missing ? "create" : "adjust",
                exception_kind: missing ? "missing_punch" : false,
                reason: _t("Correction filed from the person drawer for %(date)s.",
                           { date: flagged.date }),
                // repeated hand-offs for the same person+day reopen the same
                // draft rather than stacking duplicates in the pipeline
                reuse_draft: true,
            }]);
            this.state.seed = { correction_id: corr.id };
            this.state.excNonce += 1;
            this.setLens("exceptions");
            this.closePerson();
        } catch (e) {
            this.notif.add((e && e.data && e.data.message) || _t("Could not file a correction."),
                { type: "danger" });
        } finally {
            this.state.filing = false;
        }
    }

    /**
     * The Week Grid's over-ceiling door: an employee past their monthly or
     * annual OT cap is a problem the exceptions queue exists to resolve, so
     * the grid hands them here rather than dead-ending on a red bar.
     */
    escalate(employeeId) {
        this.setLens("exceptions");
        // Carry the person across with them: the drawer's "File correction" is
        // the concrete next step for someone past their ceiling, and the queue
        // stays visible behind it.
        this.openPerson(employeeId);
    }

    /** Native-form escape as a DIALOG with a return path (W5). */
    openProfile() {
        const p = this.state.person;
        if (!p) { return; }
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "hr.employee",
            res_id: p.employee.id,
            views: [[false, "form"]],
            target: "new",
        });
    }

    // The drawer's number formatting (fmt / fmtDelta / deltaTone / dayTone)
    // moved to <WfPersonWeek/> in pb_wf_kit with the markup it serves (W6).
}

registry.category("actions").add("pb_time_hub", PbTimeHub);
