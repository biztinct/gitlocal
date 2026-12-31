/** @odoo-module **/
/**
 * Leave Command Center — a bespoke HR cockpit over core hr.leave. One board with
 * on-leave-today strip + KPIs, an approval queue (one-click ✓/✗, required note on
 * refuse), a department×day month heatmap, and a paged balance board; plus an
 * apply-on-behalf drawer. RPC facade: pb.timeoff (facade-only, acts as the real
 * user — no sudo, no leave logic). pbim-tokenized (.pbto.pbim), fresh-green tint.
 */
import { Component, useState, onMounted, onWillStart, onWillUnmount, onWillUpdateProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { ic } from "@pb_timeoff/js/pbto_icons";
import { ic as kic } from "@pb_import_kit/js/import_icons";
import { useFilterKit } from "@pb_filter_kit/js/filter_kit";
import { PbFilterLayout } from "@pb_filter_kit/js/filter_components";
import { setPlaceSub } from "@pb_hub/js/hub_place";
import { PbtoBalances, PbtoPersonPanel, PbtoScopeLine } from "@pb_timeoff/js/timeoff_tabs";
import { LeaveChange } from "@pb_timeoff/js/leave_change";
import { PbtoCalendar } from "@pb_timeoff/js/timeoff_calendar";
import { PbtoHolidays, PbtoNextHolidays } from "@pb_timeoff/js/timeoff_holidays";
import { PbtoRecords, PbtoReports } from "@pb_timeoff/js/timeoff_records";

const MODEL = "pb.timeoff";
// FILTER wave 7: the approval queue sits on the shared filter panel and
// pages; "Waiting for approval" (its first view) is the queue as it was.
const QUEUE_PAGE = 30;
const WAITING = ["confirm", "validate1"];
// TIMEOFF2 P1: the tabs of TIME OFF. Only the tabs that are built show — a
// later phase adds its own (never a dead tab, ruling A1).
// TIMEOFF2 P3: + "Leave calendar" (Month, By person, By department).
// TIMEOFF2 P4: + "Holiday calendar" (Year view, Compare countries).
// TIMEOFF2 P5: + "Leave records", "Reports" — all six tabs of the mock-up.
const TABS = ["overview", "balances", "calendar", "holidays", "records", "reports"];
const EMPTY_SCOPE = { country: "", department_id: 0, q: "", no_cow: false };
const { DateTime } = luxon;
// TIMEOFF2 P2: the "Apply for" panel re-counts as the dates move
const PREVIEW_MS = 250;
const BULK_MAX = 50;
// TIMEOFF2 P3 (ruling A15): approve-several goes in batches of this size
export const BULK_BATCH = 10;
// the employee form's own document limits (the server checks them again)
const DOC_MAX = 5;
const DOC_MAX_BYTES = 10 * 1024 * 1024;
const DOC_TYPES = ["image/jpeg", "image/png", "image/webp", "application/pdf"];
const EMPTY_APPLY = {
    employee_id: "", employee_name: "", employee_country: "", type_id: "",
    date_from: "", date_to: "", note: "", again_of: false,
    part: "full", half_first: false, half_last: false, hour_from: "", hour_to: "", files: [],
};

/** Per-viewer memory (the last tab, the shared line). Never required: a
 *  private window or blocked storage simply starts on Overview. */
function recall(key, fallback) {
    try {
        const raw = window.localStorage.getItem(`${key}:${user.userId}`);
        return raw ? JSON.parse(raw) : fallback;
    } catch {
        return fallback;
    }
}
function remember(key, value) {
    try {
        window.localStorage.setItem(`${key}:${user.userId}`, JSON.stringify(value));
    } catch {
        // storage blocked: the screen works, it just does not remember
    }
}
function cleanScope(raw) {
    const v = raw && typeof raw === "object" ? raw : {};
    return {
        country: typeof v.country === "string" ? v.country : "",
        department_id: Number(v.department_id) || 0,
        q: typeof v.q === "string" ? v.q : "",
        // TIMEOFF2 P5 (ruling A10): only the people with no Country of Work
        no_cow: Boolean(v.no_cow),
    };
}

export class PbTimeoff extends Component {
    static template = "pb_timeoff.PbTimeoff";
    static components = { LeaveChange, PbFilterLayout, PbtoScopeLine, PbtoBalances, PbtoPersonPanel, PbtoCalendar,
                          PbtoHolidays, PbtoNextHolidays, PbtoRecords, PbtoReports };
    static props = {
        action: { type: Object, optional: true },
        // W17 (P3a): Mission Control owns the page identity, so `embedded`
        // suppresses the hero's eyebrow/title/subtitle and nothing else. The
        // MONTH NAV STAYS (P3a §3.4): the month is this cockpit's own dimension,
        // not a duplicate of the shared context's week — the shell has no
        // opinion about it and taking it away would make the board unusable.
        embedded: { type: Boolean, optional: true },
        // P3b §3.6 — one palette instruction, consumed by nonce. Always an
        // object, never null: a TYPED optional prop rejects null (W35).
        pbCmd: { type: Object, optional: true },
        "*": true,
    };
    static defaultProps = { embedded: false, pbCmd: { name: "", nonce: 0 } };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");
        this.ic = ic;
        this.kic = kic;
        this.state = useState({
            loaded: false,
            busy: false,
            data: null,
            // the queue the filter panel produced, one page at a time
            queue: [],
            queueTotal: 0,
            queueLoaded: false,
            queueMore: false,
            // TIMEOFF2 P3: ONE month for the whole page (the Leave calendar's)
            month: DateTime.now().toFormat("yyyy-MM"),
            refuseId: null,
            refuseNote: "",
            applyOpen: false,
            apply: { ...EMPTY_APPLY },
            empQuery: "",
            empResults: [],
            // TIMEOFF2 P2: the kind cards of the picked person, the live panel
            applyInfo: { kinds: [], country_line: "", loading: false },
            pv: { loading: false, data: null },
            empActive: -1,
            // approve several at once: ticked request ids, the last result
            sel: {},
            bulkBusy: false,
            bulkStop: false,
            bulkProgress: null,
            bulkResult: null,
            // TIMEOFF2 P1: the tab, the shared line, the person panel
            tab: TABS.includes(recall("pbto:tab", "overview")) ? recall("pbto:tab", "overview") : "overview",
            scope: cleanScope(recall("pbto:scope", EMPTY_SCOPE)),
            scopeInfo: { countries: [], departments: [] },
            personId: 0,
            personLeave: false,
            approved: null,
            personType: false,
            refreshKey: 0,
            // TIMEOFF2 P5: Overview's fourth quiet number (read after the rest)
            expiring: null,
        });
        // the department and the search are this visit's; the country is kept
        this.state.scope = { ...EMPTY_SCOPE, country: this.state.scope.country };
        this._empTimer = null;
        this._pvTimer = null;
        this._pvSeq = 0;
        this._lastSel = -1;
        this._cmdNonce = 0;
        this._opener = null;
        // The shared filter panel over the approval queue (pb_filter_kit):
        // it owns the filters, the counts and the views; the queue below it
        // is one page of its rows. The heatmap and the balances keep their
        // own month and pages.
        this.kit = useFilterKit({
            model: MODEL,
            noun: _t("requests"),
            onChange: () => this.loadQueue(),
            // TIMEOFF2 P1: the shared line narrows the panel's counts too
            ctx: this._kitCtx(this.state.scope),
            defer: true,
        });
        useBus(this.env.bus, "pb:leave-changed", () => {
            this._overviewStale = true;
            this.state.refreshKey += 1;
        });
        useBus(this.env.bus, "pb:approvals-changed", (event) => {
            // Decisions made here already refresh the queue and totals.
            if (event.detail?.from === "dock") {
                return Promise.all([this.kit.refresh(), this._reloadKpis()]);
            }
        });
        onWillUpdateProps((next) => { this._applyPbCmd(next.pbCmd); });
        onWillStart(async () => {
            await this.loadScope();
            await Promise.all([this.load(), this.kit.load()]);
            this._applyPbCmd(this.props.pbCmd);
        });
        onMounted(() => {
            if (this.props.embedded) {
                // the shell takes ownership after its children mount (the
                // Time lens precedent): say which tab after that
                queueMicrotask(() => setPlaceSub("pb_workforce", "timeoff", this.state.tab));
            }
        });
        onWillUnmount(() => {
            if (this.props.embedded) { setPlaceSub("pb_workforce", "timeoff", ""); }
            clearTimeout(this._pvTimer);
            clearTimeout(this._empTimer);
        });
    }

    // ------------------------------------------------------------- the shared line
    _kitCtx(scope) {
        const sc = cleanScope(scope);
        return sc.country || sc.department_id || sc.q || sc.no_cow ? { scope: sc } : null;
    }
    /** The countries, departments and flags the line offers. A remembered
     *  country that no longer has people is dropped. */
    async loadScope() {
        try {
            const info = await this.orm.call(MODEL, "get_scope", []);
            this.state.scopeInfo = info;
            const codes = (info.countries || []).map((c) => c.code);
            let country = this.state.scope.country;
            if (!codes.includes(country)) { country = ""; }
            if (!country && info.default_country) { country = info.default_country; }
            if (country !== this.state.scope.country) {
                this.state.scope = { ...this.state.scope, country };
                this.kit.ctx = this._kitCtx(this.state.scope);
            }
        } catch (e) {
            // the line stays empty; the tabs still work for everybody
            this.state.scopeInfo = { countries: [], departments: [] };
        }
    }
    onScope(next) {
        const scope = cleanScope(next);
        this.state.scope = scope;
        remember("pbto:scope", { country: scope.country });
        if (this.state.tab === "overview") {
            this.load();
            // the panel reads its layout again (its "of N" total and its
            // counts follow the line); its filters come back from its own
            // session memory
            this.kit.reconfigure({ ctx: this._kitCtx(scope) });
        } else {
            this.kit.ctx = this._kitCtx(scope);
            // Overview reads again when it is opened
            this._overviewStale = true;
        }
    }
    /** A chooser card / "Clear the filters" on Balances. */
    pickCountry(code, reset) {
        const base = reset ? EMPTY_SCOPE : this.state.scope;
        this.onScope({ ...base, country: code });
    }

    // ------------------------------------------------------------- tabs
    get tabs() {
        return [
            { key: "overview", label: _t("Overview"), icon: "inbox" },
            { key: "balances", label: _t("Balances"), icon: "scale" },
            { key: "calendar", label: _t("Leave calendar"), icon: "grid" },
            { key: "holidays", label: _t("Holiday calendar"), icon: "sun" },
            { key: "records", label: _t("Leave records"), icon: "book" },
            { key: "reports", label: _t("Reports"), icon: "chart" },
        ];
    }
    /** TIMEOFF2 P4: a holiday was added or taken off — the views that draw
     *  holidays (the Leave calendar's "H", Next holidays) read again. */
    onHolidaysChanged() { this.state.refreshKey += 1; }
    openHolidayTab() { this.setTab("holidays"); }
    /** TIMEOFF2 P5: a balance was changed — every view that shows one reads
     *  again (Balances, the person panel, Leave records, Reports). */
    onBalanceChanged() { this.state.refreshKey += 1; }
    setTab(key) {
        if (!TABS.includes(key) || key === this.state.tab) { return; }
        this.state.tab = key;
        remember("pbto:tab", key);
        if (this.props.embedded) { setPlaceSub("pb_workforce", "timeoff", key); }
        if (key === "overview" && this._overviewStale) {
            this._overviewStale = false;
            this.load();
            this.kit.reconfigure({ ctx: this.kit.ctx });
        }
    }
    /** Arrow keys move between the tabs (and open them). */
    onTabKey(ev) {
        const i = TABS.indexOf(this.state.tab);
        let j = i;
        if (ev.key === "ArrowRight") { j = (i + 1) % TABS.length; }
        else if (ev.key === "ArrowLeft") { j = (i - 1 + TABS.length) % TABS.length; }
        else if (ev.key === "Home") { j = 0; }
        else if (ev.key === "End") { j = TABS.length - 1; }
        else { return; }
        ev.preventDefault();
        this.setTab(TABS[j]);
        const btn = ev.currentTarget.querySelectorAll("[role=tab]")[j];
        if (btn) { btn.focus(); }
    }

    // ------------------------------------------------------------- person panel
    openApproved(row, name, action) {
        this.state.approved = { facts: row.change, name, kind: row.type.name, action };
    }
    closeApproved() { this.state.approved = null; }
    async approvedSaved(result) {
        const facts = this.state.approved.facts;
        this.closeApproved();
        this.notif.add(result.state === "cancel" ? _t("Leave cancelled.") : _t("Leave dates saved."), { type: "success" });
        if (!result.notified) {
            this.notif.add(_t("No email was queued. Please tell the employee."), { type: "warning" });
        }
        if (this.state.personId === facts.employee_id) {
            this.state.personLeave = result.id;
            this.state.personType = facts.type_id;
        }
        this.state.refreshKey += 1;
        if (this.state.tab === "overview") {
            await Promise.all([this.load(), this.kit.refresh()]);
        } else {
            this._overviewStale = true;
        }
    }

    openPerson(employee, el, typeId, leaveId) {
        this.state.personLeave = Number(leaveId) || false;
        this._opener = el || document.activeElement;
        // TIMEOFF2 P5: Leave records / Reports open the panel on their kind
        this.state.personType = Number(typeId) || false;
        this.state.personId = Number(employee.id) || 0;
    }
    closePerson() {
        this.state.personId = 0;
        const el = this._opener;
        this._opener = null;
        if (el && el.isConnected && el.focus) { setTimeout(() => el.focus(), 0); }
    }
    applyFromPanel(emp) {
        this.openApply();
        this.pickEmployee(emp);
    }
    /** By person: an empty working day pressed — "Apply for" with that
     *  person and that day filled in (P2's drawer, every rule as usual). */
    applyFor(emp, iso) {
        this.openApply();
        this.pickEmployee({ id: emp.id, name: emp.name, country: emp.country_code || "" });
        this.state.apply.date_from = iso;
        this.state.apply.date_to = iso;
    }
    /** "Clear the filters" from By person: the country stays. */
    clearScopeKeepCountry() { this.pickCountry(this.state.scope.country, true); }

    async load() {
        this.state.busy = true;
        try {
            // the queue is not part of this read any more: it is paged for
            // the filter panel (`loadQueue`). TIMEOFF2 P1: the board without
            // the balance grid (its own tab now), narrowed by the shared line
            // TIMEOFF2 P3: the heatmap moved to Leave calendar › By
            // department, so Overview no longer asks for it
            this.state.data = await this.orm.call(
                MODEL, "get_overview", [], { month: this.state.month, scope: this._scopeArg, with_heatmap: false });
            this.state.loaded = true;
            this.loadExpiring();
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
            this.state.loaded = true;
        } finally {
            this.state.busy = false;
        }
    }

    /** TIMEOFF2 P5: "Days that will expire by <cut-off>" — the same figure
     *  as Reports, read after the board so Overview never waits for it. */
    async loadExpiring() {
        const seq = (this._expSeq = (this._expSeq || 0) + 1);
        try {
            const res = await this.orm.call(MODEL, "get_expiring_total", [], { scope: this._scopeArg });
            if (seq === this._expSeq) { this.state.expiring = res; }
        } catch {
            if (seq === this._expSeq) { this.state.expiring = null; }
        }
    }

    // ------------------------------------------------------------- getters
    get d() { return this.state.data || {}; }
    get kpis() { return this.d.kpis || {}; }

    /**
     * THE QUIET NUMBERS (the Hiring look): one slim line instead of the KPI
     * cards. Amber only for requests waiting on a sign-off. The week's bars
     * became one figure — the most people out on any one day this week —
     * and the faces of who is out today sit in a slim row under the line.
     * No step strip: the queue holds only requests still waiting.
     */
    get glance() {
        const k = this.kpis;
        const week = k.week || [];
        const peak = week.reduce((max, w) => Math.max(max, w.count || 0), 0);
        return [
            { key: "out", n: k.out_today_count || 0, label: _t("Out today"), tone: "", run: null },
            { key: "pending", n: k.pending || 0, label: _t("Waiting for approval"), tone: k.pending ? "amber" : "",
              run: this.kit.loaded && !this.kit.failed ? () => this.kit.toggleFilters({ status: [...WAITING] }) : null },
            { key: "week", n: peak, label: _t("Most out on one day this week"), tone: "", run: null },
            ...this._expiringGlance,
        ];
    }
    get _expiringGlance() {
        const ex = this.state.expiring;
        if (!ex) { return []; }
        const n = Number(ex.days || 0);
        return [{ key: "expire", n: Math.round(n * 10) / 10, label: _t("Days that will expire by %s", ex.cutoff_label),
                  tone: n > 0 ? "amber" : "", run: () => this.setTab("reports") }];
    }
    /** The shared line as the server reads it (null = everybody). */
    get _scopeArg() {
        const sc = this.state.scope;
        return sc.country || sc.department_id || sc.q || sc.no_cow ? { ...sc } : null;
    }
    get glanceOn() {
        return this.kit.loaded && this.kit.isExactly({ status: [...WAITING] }) ? "pending" : "";
    }

    // ------------------------------------------------------------- queue page
    /** One page of the queue for the filter panel's current state. */
    async loadQueue({ more = false } = {}) {
        if (this.kit.failed) {
            this.state.queueLoaded = true;
            return;
        }
        const q = this.kit.query;
        const offset = more ? this.state.queue.length : 0;
        if (more) { this.state.queueMore = true; }
        try {
            const d = await this.orm.call(MODEL, "get_queue_page", [], {
                filters: q.filters, search: q.search, sort: q.sort, offset, limit: QUEUE_PAGE,
                scope: this._scopeArg,
            });
            if (!this.kit.isCurrent(q.seq)) { return; }
            this.state.queue = more ? [...this.state.queue, ...d.cards] : d.cards;
            this.state.queueTotal = d.total;
            this.state.queueLoaded = true;
        } catch (e) {
            if (this.kit.isCurrent(q.seq)) {
                this.notif.add(_t("The leave requests could not be listed. Try again in a moment."), { type: "danger" });
                this.state.queueLoaded = true;
            }
        } finally {
            this.state.queueMore = false;
        }
    }
    loadMoreQueue() {
        if (!this.state.queueMore) { this.loadQueue({ more: true }); }
    }
    get queue() { return this.state.queue; }
    get queueHasMore() { return this.state.queue.length < this.state.queueTotal; }
    get queueNext() { return Math.min(QUEUE_PAGE, this.state.queueTotal - this.state.queue.length); }

    /** Which empty state the queue shows: "clear" (nothing waiting, the
     *  first view), "search", "filters", or "" (cards to show). */
    get queueEmpty() {
        if (!this.state.queueLoaded || this.queue.length) { return ""; }
        if (this.kit.search && !this.kit.activeCount) { return "search"; }
        if (this.kit.isExactly({ status: [...WAITING] })) { return "clear"; }
        return "filters";
    }
    queueStartAgain() { this.kit.home(); }
    /** The queue's search hint (a template literal is never translated, F29). */
    get searchHint() { return _t("Find a name, a leave type or a note"); }

    leaveDates(from, to) {
        const format = (iso) => DateTime.fromISO(iso).setLocale(user.lang.replace("_", "-")).toFormat("d MMM yyyy");
        if (!from && !to) { return "—"; }
        if (!from || !to || from === to) { return format(from || to); }
        return _t("%(start)s – %(end)s", { start: format(from), end: format(to) });
    }

    leaveDuration(days) {
        const n = Number(days || 0);
        return n === 1 ? _t("1 day") : _t("%s days", n.toLocaleString(user.lang.replace("_", "-")));
    }

    returnTitle(p) {
        const name = p.name;
        return p.return_date
            ? _t("%(name)s · %(type)s · back %(date)s", {
                name, type: p.type.name, date: this.leaveDates(p.return_date),
            })
            : _t("%(name)s · %(type)s", { name, type: p.type.name });
    }

    fmtDays(n) {
        const v = Number(n || 0);
        return Number.isInteger(v) ? String(v) : String(Math.round(v * 100) / 100);
    }

    // ------------------------------------------------------------- the page's month
    /** The Leave calendar moves the page's one month: -1 / +1, 0 = today.
     *  Overview's numbers do not depend on the month, so nothing else reads. */
    shiftMonth(delta) {
        const now = DateTime.now().startOf("month");
        const cur = DateTime.fromISO(`${this.state.month}-01`);
        const next = delta ? (cur.isValid ? cur : now).plus({ months: delta }) : now;
        this.state.month = next.toFormat("yyyy-MM");
    }

    // ------------------------------------------------------------- queue
    async approve(id) { await this._act(id, "approve"); }

    // ------------------------------------------------------------- approve several (TIMEOFF2 P2)
    /** A card may be ticked when it is still waiting and this user may
     *  approve it (the server decides again, per request). */
    canTick(q) { return Boolean(q.in_queue && q.can_approve); }
    get tickable() { return this.queue.filter((q) => this.canTick(q)); }
    get selIds() {
        const on = this.state.sel;
        return this.tickable.filter((q) => on[q.id]).map((q) => q.id);
    }
    get selCount() { return this.selIds.length; }
    isSel(q) { return Boolean(this.state.sel[q.id]); }
    /** Shift-click ticks every card between the last one and this one. */
    toggleSel(q, ev) {
        const list = this.tickable;
        const i = list.findIndex((x) => x.id === q.id);
        const on = !this.state.sel[q.id];
        const next = { ...this.state.sel };
        if (ev && ev.shiftKey && this._lastSel >= 0 && i >= 0) {
            const [a, b] = this._lastSel < i ? [this._lastSel, i] : [i, this._lastSel];
            for (const x of list.slice(a, b + 1)) { next[x.id] = on; }
        } else {
            next[q.id] = on;
        }
        this._lastSel = i;
        this.state.sel = next;
        this.state.bulkResult = null;
    }
    get allTicked() {
        const list = this.tickable;
        return list.length > 0 && list.every((q) => this.state.sel[q.id]);
    }
    toggleAllPage() {
        const on = !this.allTicked;
        const next = {};
        if (on) { for (const q of this.tickable.slice(0, BULK_MAX)) { next[q.id] = true; } }
        this.state.sel = next;
        this._lastSel = -1;
        this.state.bulkResult = null;
    }
    clearSel() { this.state.sel = {}; this._lastSel = -1; }
    get selLabel() {
        const n = this.selCount;
        return n === 1 ? _t("Approve 1 selected") : _t("Approve %s selected", n);
    }
    get selTooMany() { return this.selCount > BULK_MAX; }
    /**
     * TIMEOFF2 P3 (ruling A15): the ticked requests go to the server in
     * batches of ten, so the screen can say how far it got ("20 of 50
     * approved…") and can stop between two batches. Whatever was not sent
     * stays ticked, so "Approve N selected" carries on from there.
     */
    async bulkApprove() {
        const ids = this.selIds;
        if (!ids.length || this.state.bulkBusy) { return; }
        if (ids.length > BULK_MAX) {
            this.notif.add(_t("Approve at most %s requests at a time.", BULK_MAX), { type: "warning" });
            return;
        }
        this.state.bulkBusy = true;
        this.state.bulkStop = false;
        this.state.bulkResult = null;
        this.state.bulkProgress = { sent: 0, ok: 0, total: ids.length };
        const rows = [];
        let failed = "";
        try {
            for (let i = 0; i < ids.length; i += BULK_BATCH) {
                if (this.state.bulkStop) { break; }
                const part = await this.orm.call(MODEL, "act_many", [ids.slice(i, i + BULK_BATCH)]);
                rows.push(...part);
                this.state.bulkProgress = {
                    sent: rows.length, ok: rows.filter((r) => r.ok).length, total: ids.length,
                };
            }
        } catch (e) {
            failed = this._err(e);
        }
        const done = new Set(rows.map((r) => r.id));
        const untouched = ids.filter((id) => !done.has(id));
        const ok = rows.filter((r) => r.ok);
        const fail = rows.filter((r) => !r.ok);
        const head = ok.length === 1 ? _t("1 approved") : _t("%s approved", ok.length);
        let title = !fail.length ? head
            : !ok.length
                ? (fail.length === 1 ? _t("1 needs you to open it")
                    : _t("%s need you to open them", fail.length))
                : (fail.length === 1
                    ? _t("%s, 1 needs you to open it", head)
                    : _t("%(head)s, %(n)s need you to open them", { head, n: fail.length }));
        let stopped = "";
        if (untouched.length) {
            stopped = failed
                ? _t("Stopped: %s. The requests still ticked were not touched.", failed)
                : untouched.length === 1
                    ? _t("Stopped. 1 request was not touched and is still ticked.")
                    : _t("Stopped. %s requests were not touched and are still ticked.", untouched.length);
            if (!rows.length) { title = _t("Nothing was approved"); }
        }
        this.state.bulkResult = {
            tone: fail.length || untouched.length ? (ok.length ? "mixed" : "bad") : "ok",
            title,
            stopped,
            fails: fail.map((r) => ({ id: r.id, name: r.name, error: r.error })),
        };
        if (!fail.length && !untouched.length) { this.notif.add(head, { type: "success" }); }
        // what was not sent stays ticked: "Approve N selected" carries on
        const keep = {};
        for (const id of untouched) { keep[id] = true; }
        this.state.sel = keep;
        this._lastSel = -1;
        this.state.bulkBusy = false;
        this.state.bulkStop = false;
        this.state.bulkProgress = null;
        if (ok.length) { this.env.bus.trigger("pb:approvals-changed"); }
        if (rows.length) {
            try {
                await Promise.all([this.kit.refresh(), this._reloadKpis()]);
            } catch {
                // the result box already says what happened
            }
            this.state.refreshKey += 1;
        }
    }
    /** Stop after the batch on its way (never in the middle of one). */
    stopBulk() { if (this.state.bulkBusy) { this.state.bulkStop = true; } }
    get bulkProgressLabel() {
        const p = this.state.bulkProgress;
        if (!p) { return ""; }
        return _t("%(done)s of %(total)s approved…", { done: p.ok, total: p.total });
    }
    get bulkProgressWidth() {
        const p = this.state.bulkProgress;
        return p && p.total ? `${Math.round((p.sent / p.total) * 100)}%` : "0%";
    }
    dismissBulk() { this.state.bulkResult = null; }

    // ------------------------------------------------------------- queue card context
    ctxLeft(q) {
        const c = q.ctx;
        if (!c) { return null; }
        if (!c.counted_kind) {
            return { tone: "", text: c.unpaid ? _t("Unpaid · reduces pay") : _t("Not counted against a balance") };
        }
        const u = c.unit === "hour" ? "h" : "";
        return {
            tone: c.after < 0 ? "err" : "ok",
            text: _t("%(left)s left now · %(after)s after this", {
                left: this.fmtDays(c.left) + u, after: this.fmtDays(c.after) + u }),
        };
    }
    ctxTeam(q) {
        const c = q.ctx;
        if (!c || !c.department) { return null; }
        if (!c.team_count) {
            return { tone: "", text: _t("Nobody else in %s is off then", c.department) };
        }
        const names = c.team_names.join(", ") + (c.team_count > c.team_names.length
            ? " " + _t("and %s more", c.team_count - c.team_names.length) : "");
        return {
            tone: c.team_count >= 2 ? "warn" : "",
            text: c.team_count === 1
                ? _t("1 other in %(dept)s off then: %(names)s", { dept: c.department, names })
                : _t("%(n)s others in %(dept)s off then: %(names)s", { n: c.team_count, dept: c.department, names }),
        };
    }
    openRefuse(id) { this.state.refuseId = id; this.state.refuseNote = ""; }
    cancelRefuse() { this.state.refuseId = null; this.state.refuseNote = ""; }
    onRefuseNote(ev) { this.state.refuseNote = ev.target.value; }
    async confirmRefuse() {
        const id = this.state.refuseId;
        if (!(this.state.refuseNote || "").trim()) {
            this.notif.add(_t("A reason is required to refuse."), { type: "warning" });
            return;
        }
        this.state.refuseId = null;
        await this._act(id, "refuse", this.state.refuseNote);
    }
    async _act(id, action, note) {
        this.state.busy = true;
        try {
            const result = await this.orm.call(MODEL, "act", [id, action], { note: note || false });
            this.env.bus.trigger("pb:approvals-changed");
            const message = action === "refuse" ? _t("Leave refused.")
                : result.state === "validate" ? _t("Leave approved.")
                : result.next_step ? _t("Approved. Now waiting for %s.", result.next_step)
                : _t("Approved. Now waiting for the next approval.");
            this.notif.add(message, { type: "success" });
            // the queue page, the panel's counts and the numbers line; the
            // heatmap and the balances stay as they are (FILTER W7)
            await Promise.all([this.kit.refresh(), this._reloadKpis()]);
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    async _reloadKpis() {
        try {
            const kpis = await this.orm.call(MODEL, "get_kpis", [], { scope: this._scopeArg });
            if (this.state.data) { this.state.data.kpis = kpis; }
        } catch {
            // the numbers keep their last value; the queue already moved on
        }
    }

    // ------------------------------------------------------------- apply
    /**
     * The `pb_cmd` channel (P3b §3.6).
     *
     * Mission Control forwards ONE palette instruction as a prop with a NONCE,
     * and this lens tracks the last nonce it ran. That is the whole protocol,
     * and it is shaped that way on purpose: a "consumed" callback would be a
     * CHILD writing HOST state from a mount hook, which is the bug that cost
     * P1a 591 junk records and then bit a second time on a keyed child
     * (W21/W21.1). Nothing here writes anything but this component's own state,
     * and an unknown command is ignored — a lens that does not implement a verb
     * is not an error.
     */
    _applyPbCmd(cmd) {
        if (!cmd || !cmd.nonce || cmd.nonce === this._cmdNonce) { return; }
        this._cmdNonce = cmd.nonce;
        if (cmd.name === "apply") { this.openApply(); }
        // TIMEOFF2 P1: a deep link to a tab rides the same nonce channel
        // (no new shell action: the shell's action list is pinned at nine)
        else if (cmd.name === "tab_overview") { this.setTab("overview"); }
        else if (cmd.name === "tab_balances") { this.setTab("balances"); }
        else if (cmd.name === "tab_calendar") { this.setTab("calendar"); }
        else if (cmd.name === "tab_holidays") { this.setTab("holidays"); }
        // LEAVESETUP P3: Leave set-up's "Change holidays" opens one country's holidays
        // (`tab_holidays:<country code>`; a country with no people here keeps the line as it is)
        else if (cmd.name.startsWith("tab_holidays:")) {
            const code = cmd.name.slice("tab_holidays:".length);
            if ((this.state.scopeInfo.countries || []).some((c) => c.code === code)) { this.pickCountry(code); }
            this.setTab("holidays");
        }
        else if (cmd.name === "tab_records") { this.setTab("records"); }
        else if (cmd.name === "tab_reports") { this.setTab("reports"); }
    }

    openApply() {
        this.state.apply = { ...EMPTY_APPLY, files: [] };
        this.state.applyInfo = { kinds: [], country_line: "", loading: false };
        this.state.pv = { loading: false, data: null };
        this.state.empQuery = "";
        this.state.empResults = [];
        this.state.empActive = -1;
        this.state.applyOpen = true;
        this._focusApply(".emp-pick input");
    }
    closeApply() {
        this.state.applyOpen = false;
        clearTimeout(this._pvTimer);
        this._pvSeq += 1;
    }
    _focusApply(sel) {
        setTimeout(() => {
            const el = document.querySelector(`.pbto-apply ${sel}`);
            if (el && el.focus) { el.focus(); }
        }, 30);
    }
    /** Escape closes the drawer (an open name list first). */
    onApplyKey(ev) {
        if (ev.key !== "Escape") { return; }
        ev.stopPropagation();
        if (this.state.empResults.length) { this.state.empResults = []; return; }
        this.closeApply();
    }
    /**
     * WF2 P6c (D36) — "Ask again" on a sent-back card: the "Apply for" drawer
     * filled in from that request (person, kind, days, part of the day, note).
     * Filing it makes a NEW request through the same door, so every normal
     * rule runs; the server links the two and refuses a second "ask again".
     */
    askAgain(q) {
        const a = q.again;
        if (!a) { return; }
        this.openApply();
        const pf = a.period_from || "full";
        const pt = a.period_to || "full";
        Object.assign(this.state.apply, {
            employee_id: a.employee_id, employee_name: a.employee_name,
            employee_country: a.employee_country || "",
            type_id: String(a.type_id || ""), date_from: a.date_from, date_to: a.date_to,
            note: a.note || "", again_of: a.id, reason: a.reason || "",
            part_label: a.part_label || "", documents_note: a.documents_note || "",
            part: a.date_from === a.date_to ? pf : "full",
            half_first: pf === "pm", half_last: pt === "am",
            hour_from: a.hour_from || "", hour_to: a.hour_to || "",
        });
        this.state.empQuery = a.employee_name;
        this.loadKinds(a.employee_id, true);
    }
    /** The standard time-off form of one request (the two link lines). */
    openLeave(id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "hr.leave",
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }
    onApplyField(f, ev) {
        const a = this.state.apply;
        a[f] = ev.target.value;
        if (f === "date_from" && a.date_from && (!a.date_to || a.date_to < a.date_from || this.kindUnit === "hour")) {
            a.date_to = a.date_from;
        }
        if (f !== "note") { this.schedulePreview(); }
    }
    onEmpQuery(ev) {
        const q = ev.target.value;
        this.state.empQuery = q;
        this.state.apply.employee_id = "";       // clears until a pick
        this.state.apply.type_id = "";           // the types follow the employee
        this.state.apply.again_of = false;       // "ask again" is for the same person
        this.state.applyInfo = { kinds: [], country_line: "", loading: false };
        this.state.pv = { loading: false, data: null };
        this.state.empActive = -1;
        if (this._empTimer) { clearTimeout(this._empTimer); }
        this._empTimer = setTimeout(async () => {
            if (!q.trim()) { this.state.empResults = []; return; }
            try {
                this.state.empResults = await this.orm.call(MODEL, "search_employees", [q]);
                this.state.empActive = this.state.empResults.length ? 0 : -1;
            } catch (e) {
                this.state.empResults = [];
            }
        }, 220);
    }
    /** Arrow keys and Enter in the name list. */
    onEmpKey(ev) {
        const list = this.state.empResults;
        if (!list.length) { return; }
        if (ev.key === "ArrowDown") {
            ev.preventDefault();
            this.state.empActive = (this.state.empActive + 1) % list.length;
        } else if (ev.key === "ArrowUp") {
            ev.preventDefault();
            this.state.empActive = (this.state.empActive - 1 + list.length) % list.length;
        } else if (ev.key === "Enter") {
            ev.preventDefault();
            this.pickEmployee(list[Math.max(0, this.state.empActive)]);
        }
    }
    pickEmployee(emp) {
        this.state.apply.employee_id = emp.id;
        this.state.apply.employee_name = emp.name;
        this.state.apply.employee_country = emp.country || "";
        this.state.apply.type_id = "";
        this.state.empQuery = emp.name;
        this.state.empResults = [];
        this.state.empActive = -1;
        this.loadKinds(emp.id, false);
    }
    /** The kind cards for the picked person (days left and waiting). The
     *  first kind with a balance is chosen, as the mock-up does. */
    async loadKinds(empId, keepType) {
        this.state.applyInfo = { kinds: [], country_line: "", loading: true };
        try {
            const info = await this.orm.call(MODEL, "get_apply_kinds", [Number(empId)]);
            if (String(this.state.apply.employee_id) !== String(empId)) { return; }
            this.state.applyInfo = { kinds: info.kinds || [], country_line: info.country_line || "", loading: false };
            const a = this.state.apply;
            const kinds = this.state.applyInfo.kinds;
            if (!(keepType && kinds.some((k) => String(k.id) === String(a.type_id)))) {
                a.type_id = kinds.length ? String(kinds[0].id) : "";
            }
            this._fitDatesToKind();
            this.schedulePreview(0);
        } catch (e) {
            this.state.applyInfo = { kinds: [], country_line: "", loading: false };
            this.notif.add(this._err(e), { type: "danger" });
        }
    }
    /** Only the leave types of the picked employee's country, plus the
     *  types that name no country. Nothing until an employee is picked. */
    get applyTypes() {
        if (!this.state.apply.employee_id) { return []; }
        return this.state.applyInfo.kinds || [];
    }
    get applyKind() {
        const id = String(this.state.apply.type_id || "");
        return this.applyTypes.find((k) => String(k.id) === id) || null;
    }
    /** The KIND's unit: "day", "half_day" or "hour" (never a per-request choice). */
    get kindUnit() { return (this.applyKind && this.applyKind.request_unit) || "day"; }
    get oneDay() {
        const a = this.state.apply;
        return Boolean(a.date_from && a.date_to && a.date_from === a.date_to);
    }
    pickKind(k) {
        if (String(this.state.apply.type_id) === String(k.id)) { return; }
        this.state.apply.type_id = String(k.id);
        this._fitDatesToKind();
        this.schedulePreview(0);
    }
    /** Arrow keys move between the kind cards (a radio group). */
    onKindKey(ev) {
        const list = this.applyTypes;
        if (!list.length || !["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(ev.key)) { return; }
        ev.preventDefault();
        const i = Math.max(0, list.findIndex((k) => String(k.id) === String(this.state.apply.type_id)));
        const step = ev.key === "ArrowRight" || ev.key === "ArrowDown" ? 1 : -1;
        const k = list[(i + step + list.length) % list.length];
        this.pickKind(k);
        const btn = ev.currentTarget.querySelector(`[data-kind="${k.id}"]`);
        if (btn) { btn.focus(); }
    }
    _fitDatesToKind() {
        const a = this.state.apply;
        if (this.kindUnit === "hour" && a.date_from) { a.date_to = a.date_from; }
    }
    setPart(v) { this.state.apply.part = v; this.schedulePreview(); }
    toggleHalf(which, ev) { this.state.apply[which] = ev.target.checked; this.schedulePreview(); }
    onHour(f, ev) { this.state.apply[f] = ev.target.value; this.schedulePreview(); }
    /** The part of the day / the times, by the kind's unit (the server's
     *  shared builder reads them; a whole-day kind sends none). */
    get unitArgs() {
        const a = this.state.apply;
        const unit = this.kindUnit;
        if (unit === "half_day") {
            if (this.oneDay) { return { period_from: a.part || "full", period_to: "" }; }
            return { period_from: a.half_first ? "pm" : "full", period_to: a.half_last ? "am" : "full" };
        }
        if (unit === "hour") { return { hour_from: a.hour_from || "", hour_to: a.hour_to || "" }; }
        return {};
    }
    get applyReady() {
        const a = this.state.apply;
        return Boolean(a.employee_id && a.type_id && a.date_from && a.date_to);
    }
    schedulePreview(ms = PREVIEW_MS) {
        clearTimeout(this._pvTimer);
        const seq = ++this._pvSeq;
        if (!this.applyReady) {
            this.state.pv = { loading: false, data: null };
            return;
        }
        this.state.pv.loading = true;
        this._pvTimer = setTimeout(() => this.runPreview(seq), ms);
    }
    async runPreview(seq) {
        const a = this.state.apply;
        try {
            const data = await this.orm.call(MODEL, "preview_request", [
                Number(a.employee_id), Number(a.type_id), a.date_from, a.date_to,
            ], { ...this.unitArgs, again_of: a.again_of ? Number(a.again_of) : false });
            if (seq !== this._pvSeq || !this.state.applyOpen) { return; }    // a newer one is on its way
            this.state.pv = { loading: false, data };
        } catch (e) {
            if (seq !== this._pvSeq) { return; }
            this.state.pv = { loading: false, data: { ok: false, error: this._err(e) } };
        }
    }
    get pv() { return this.state.pv.data; }
    get pvBar() {
        const d = this.pv;
        if (!d || !d.ledger || !d.counted_kind) { return null; }
        const L = d.ledger;
        const base = Math.max(L.given || 0, (L.taken || 0) + (L.booked || 0) + Math.max(0, d.amount || 0), 1);
        const w = (v) => `${Math.max(0, Math.min(100, (Math.max(0, v) / base) * 100))}%`;
        return {
            taken: w(L.taken), booked: w(L.booked),
            req: w(Math.min(d.amount || 0, Math.max(0, L.left || 0))),
            over: w(Math.max(0, (d.amount || 0) - Math.max(0, L.left || 0))),
        };
    }
    get pvBig() {
        const d = this.pv;
        return d && d.unit === "hour" ? _t("hours left after this request") : _t("days left after this request");
    }
    get pvUnpaidBig() {
        const d = this.pv;
        if (!d) { return ""; }
        if (d.unit === "hour") { return d.unpaid ? _t("unpaid hours") : _t("hours, not counted"); }
        return d.unpaid ? _t("unpaid days") : _t("days, not counted");
    }
    teamTitle(t) { return _t("Also away from %s", t.department); }
    neg(v) { return Number(v) < 0; }
    signed(v) {
        const n = Math.abs(Number(v) || 0);
        return n ? `−${this.fmtDays(n)}` : "0";
    }
    // ------------------------------------------------------------- documents
    get needsDocument() { return Boolean(this.applyKind && this.applyKind.needs_document); }
    get docBad() { return this.state.apply.files.some((f) => f.bad); }
    async onFiles(ev) {
        const picked = [...(ev.target.files || [])];
        ev.target.value = "";
        const files = [...this.state.apply.files];
        for (const file of picked) {
            if (files.length >= DOC_MAX) {
                this.notif.add(_t("A request can carry up to %s documents.", DOC_MAX), { type: "warning" });
                break;
            }
            const bad = file.size > DOC_MAX_BYTES
                ? _t("That file is over 10 MB. Try a smaller photo, or a PDF of the page.")
                : (file.type && !DOC_TYPES.includes(file.type)
                    ? _t("A document can be a photo (JPG, PNG or WEBP) or a PDF. Choose another file.") : "");
            const data = bad ? "" : await new Promise((resolve) => {
                const reader = new FileReader();
                reader.onload = () => resolve(String(reader.result || "").split(",").pop());
                reader.onerror = () => resolve("");
                reader.readAsDataURL(file);
            });
            files.push({ name: file.name, size: file.size, data, bad });
        }
        this.state.apply.files = files;
    }
    removeFile(i) {
        const files = [...this.state.apply.files];
        files.splice(i, 1);
        this.state.apply.files = files;
    }
    fileSize(f) {
        const kb = (f.size || 0) / 1024;
        return kb >= 1024 ? `${(kb / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(kb))} KB`;
    }
    // ------------------------------------------------------------- file it
    get canApply() {
        const d = this.pv;
        return Boolean(this.applyReady && d && d.ok && !this.state.pv.loading && !d.blocked && !d.clash
            && (d.amount || 0) > 0 && !this.docBad && !this.state.busy);
    }
    get applySummary() {
        const d = this.pv;
        return d && d.ok && !this.state.pv.loading ? d.summary || "" : "";
    }
    async submitApply() {
        if (!this.canApply) { return; }
        const a = this.state.apply;
        this.state.busy = true;
        try {
            const kw = { again_of: a.again_of ? Number(a.again_of) : false, ...this.unitArgs };
            const files = a.files.filter((f) => f.data && !f.bad).map((f) => ({ name: f.name, data: f.data }));
            if (files.length) { kw.files = files; }
            await this.orm.call(MODEL, "apply_on_behalf",
                [Number(a.employee_id), Number(a.type_id), a.date_from, a.date_to, a.note || false], kw);
            this.notif.add(
                a.again_of ? _t("Asked again — the new request is waiting for approval.")
                    : _t("Leave filed — pending approval."),
                { type: "success" });
            this.state.applyOpen = false;
            // the balances and an open person panel read again too
            this.state.refreshKey += 1;
            await Promise.all([this.load(), this.kit.refresh()]);
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    _err(e) { return (e && e.data && e.data.message) || (e && e.message) || _t("Action failed."); }
}

registry.category("actions").add("pb_timeoff", PbTimeoff);
