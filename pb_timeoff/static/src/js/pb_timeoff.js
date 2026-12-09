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
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { ic } from "@pb_timeoff/js/pbto_icons";
import { ic as kic } from "@pb_import_kit/js/import_icons";
import { useFilterKit } from "@pb_filter_kit/js/filter_kit";
import { PbFilterLayout } from "@pb_filter_kit/js/filter_components";
import { setPlaceSub } from "@pb_hub/js/hub_place";
import { PbtoBalances, PbtoPersonPanel, PbtoScopeLine } from "@pb_timeoff/js/timeoff_tabs";

const MODEL = "pb.timeoff";
// FILTER wave 7: the approval queue sits on the shared filter panel and
// pages; "Waiting for approval" (its first view) is the queue as it was.
const QUEUE_PAGE = 30;
const WAITING = ["confirm", "validate1"];
// TIMEOFF2 P1: the tabs of TIME OFF. Only the tabs that are built show — a
// later phase adds its own (never a dead tab, ruling A1).
const TABS = ["overview", "balances"];
const EMPTY_SCOPE = { country: "", department_id: 0, q: "" };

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
    };
}

export class PbTimeoff extends Component {
    static template = "pb_timeoff.PbTimeoff";
    static components = { PbFilterLayout, PbtoScopeLine, PbtoBalances, PbtoPersonPanel };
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
            month: false,
            refuseId: null,
            refuseNote: "",
            applyOpen: false,
            apply: { employee_id: "", employee_name: "", type_id: "", date_from: "", date_to: "", note: "" },
            empQuery: "",
            empResults: [],
            // TIMEOFF2 P1: the tab, the shared line, the person panel
            tab: TABS.includes(recall("pbto:tab", "overview")) ? recall("pbto:tab", "overview") : "overview",
            scope: cleanScope(recall("pbto:scope", EMPTY_SCOPE)),
            scopeInfo: { countries: [], departments: [] },
            personId: 0,
            refreshKey: 0,
        });
        // the department and the search are this visit's; the country is kept
        this.state.scope = { ...EMPTY_SCOPE, country: this.state.scope.country };
        this._empTimer = null;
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
        });
    }

    // ------------------------------------------------------------- the shared line
    _kitCtx(scope) {
        const s = cleanScope(scope);
        return s.country || s.department_id || s.q ? { scope: s } : null;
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
        ];
    }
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
    openPerson(employee, el) {
        this._opener = el || document.activeElement;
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
        this.state.apply.employee_id = emp.id;
        this.state.apply.employee_name = emp.name;
        this.state.apply.employee_country = emp.country || "";
        this.state.empQuery = emp.name;
    }

    async load() {
        this.state.busy = true;
        try {
            // the queue is not part of this read any more: it is paged for
            // the filter panel (`loadQueue`). TIMEOFF2 P1: the board without
            // the balance grid (its own tab now), narrowed by the shared line
            this.state.data = await this.orm.call(
                MODEL, "get_overview", [], { month: this.state.month, scope: this._scopeArg });
            this.state.month = this.state.data.month;
            this.state.loaded = true;
        } catch (e) {
            this.notif.add(this._err(e), { type: "danger" });
            this.state.loaded = true;
        } finally {
            this.state.busy = false;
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
        ];
    }
    /** The shared line as the server reads it (null = everybody). */
    get _scopeArg() {
        const s = this.state.scope;
        return s.country || s.department_id || s.q ? { ...s } : null;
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
    get heatmap() { return this.d.heatmap || { days: [], rows: [], max: 0 }; }

    fmtDays(n) {
        const v = Number(n || 0);
        return Number.isInteger(v) ? String(v) : String(Math.round(v * 100) / 100);
    }

    // ------------------------------------------------------------- month nav
    _shiftMonth(delta) {
        const [y, m] = String(this.state.month).split("-").map(Number);
        const dt = new Date(y, (m - 1) + delta, 1);
        this.state.month = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}`;
        this.state.heatDay = null;
        this.load();
    }
    prevMonth() { this._shiftMonth(-1); }
    nextMonth() { this._shiftMonth(1); }

    // ------------------------------------------------------------- queue
    async approve(id) { await this._act(id, "approve"); }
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
            await this.orm.call(MODEL, "act", [id, action], { note: note || false });
            this.notif.add(
                action === "approve" ? _t("Leave approved.") : _t("Leave refused."),
                { type: "success" });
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

    // ------------------------------------------------------------- heatmap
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
    }

    openApply() {
        this.state.apply = { employee_id: "", employee_name: "", employee_country: "", type_id: "", date_from: "", date_to: "", note: "", again_of: false };
        this.state.empQuery = "";
        this.state.empResults = [];
        this.state.applyOpen = true;
    }
    closeApply() { this.state.applyOpen = false; }
    /**
     * WF2 P6c (D36) — "Ask again" on a sent-back card: the "Apply for" drawer
     * filled in from that request (person, kind, days, note). Filing it makes
     * a NEW request through the same door, so every normal rule runs; the
     * server links the two and refuses a second "ask again".
     */
    askAgain(q) {
        const a = q.again;
        if (!a) { return; }
        this.state.apply = {
            employee_id: a.employee_id, employee_name: a.employee_name,
            employee_country: a.employee_country || "",
            type_id: String(a.type_id || ""), date_from: a.date_from, date_to: a.date_to,
            note: a.note || "", again_of: a.id, reason: a.reason || "",
            part_label: a.part_label || "", documents_note: a.documents_note || "",
        };
        this.state.empQuery = a.employee_name;
        this.state.empResults = [];
        this.state.applyOpen = true;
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
    onApplyField(f, ev) { this.state.apply[f] = ev.target.value; }
    onEmpQuery(ev) {
        const q = ev.target.value;
        this.state.empQuery = q;
        this.state.apply.employee_id = "";       // clears until a pick
        this.state.apply.type_id = "";           // the types follow the employee
        this.state.apply.again_of = false;       // "ask again" is for the same person
        if (this._empTimer) { clearTimeout(this._empTimer); }
        this._empTimer = setTimeout(async () => {
            if (!q.trim()) { this.state.empResults = []; return; }
            try {
                this.state.empResults = await this.orm.call(MODEL, "search_employees", [q]);
            } catch (e) {
                this.state.empResults = [];
            }
        }, 220);
    }
    pickEmployee(emp) {
        this.state.apply.employee_id = emp.id;
        this.state.apply.employee_name = emp.name;
        this.state.apply.employee_country = emp.country || "";
        this.state.apply.type_id = "";
        this.state.empQuery = emp.name;
        this.state.empResults = [];
    }
    /** Only the leave types of the picked employee's country, plus the
     *  types that name no country. Nothing until an employee is picked. */
    get applyTypes() {
        const a = this.state.apply;
        if (!a.employee_id) { return []; }
        return (this.d.leave_types || []).filter(
            (t) => !t.country || t.country === a.employee_country);
    }
    get canApply() {
        const a = this.state.apply;
        return !!(a.employee_id && a.type_id && a.date_from && a.date_to);
    }
    async submitApply() {
        const a = this.state.apply;
        this.state.busy = true;
        try {
            await this.orm.call(MODEL, "apply_on_behalf",
                [Number(a.employee_id), Number(a.type_id), a.date_from, a.date_to, a.note || false],
                { again_of: a.again_of ? Number(a.again_of) : false });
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
