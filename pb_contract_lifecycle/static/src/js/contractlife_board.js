/** @odoo-module **/
/**
 * `pb_contractlife_board` — the Contracts lens on the Lifecycle hub.
 *
 * Journeys answers "what is running", New joiners "who is arriving", Exits
 * "who is leaving", Probation "who is still being decided about". This one
 * answers the question nobody asks until it is too late: WHOSE AGREEMENT RUNS
 * OUT, AND HAS ANYBODY DECIDED.
 *
 * THE COUNTDOWN IS THE HERO. Every row carries the number of days left and the
 * words for it ("in 42 days", "ends tomorrow"), and the board is sorted by it,
 * so the page reads top to bottom as an order of work rather than as a table
 * somebody has to sort.
 *
 * THE DECISION DRAWER IS THE OTHER HALF. Three buttons, and above each one the
 * server's own list of exactly what pressing it does to somebody's employment,
 * their contract and their inbox. That list comes from `decision_preview` on
 * the server, because a second opinion written in JavaScript would only ever
 * disagree with the one that counts.
 *
 * THE CONTRACT ITSELF OPENS IN THE PEOPLE CONTRACT DRAWER (owner, 2026-09-24:
 * "it is more descriptive"). Every "open the contract" door on this board —
 * "Open this contract", "The contract record", "The new contract" — mounts the
 * same Terms / Components / History drawer the People > Contracts board opens,
 * found through the SAME soft "pb_contracts_drawer" registry, so this module
 * gains no dependency and falls back to the plain contract form when the
 * drawer is absent. The decision panel stays this board's own: the card's
 * header and "The decision" open it, because deciding is what this lens is for.
 *
 * NO WAGE ON THIS BOARD, ON PURPOSE. A screen that lists what everybody earns
 * is a screen nobody can leave open. The number appears once, inside the
 * confirm summary, at the moment somebody is about to agree to it.
 *
 * WHAT THIS FILE DELIBERATELY DOES NOT DO: decide who may change anything.
 * `pb.contractlife._require_write()`, `pb.contract.review._require_manager()`
 * and the approval chain are the boundary; `state.canWrite` only decides
 * whether a control is OFFERED, because an offer the server would refuse is
 * worse than no offer.
 */
import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { user } from "@web/core/user";
import { openHub } from "@pb_hub/js/hub_nav";
import { CONTRACT_GATE } from "@pb_people_hub/js/people_hub";
import { useFilterKit } from "@pb_filter_kit/js/filter_kit";
import { PbFilterLayout } from "@pb_filter_kit/js/filter_components";

/** Cards per page; "Show N more" loads the next one. */
const PAGE = 60;

/** The three choices, in the order a person weighs them. */
const CHOICES = ["convert", "extend", "terminate"];

const CHOICE_TITLE = {
    convert: _t("Make it permanent"),
    extend: _t("Extend it"),
    terminate: _t("Let it end"),
};

const CHOICE_BLURB = {
    convert: _t("Their colleagues are asked, and if that goes well a contract with no end date is prepared."),
    extend: _t("Write down why, their manager agrees it, and a new contract on the same terms is prepared."),
    terminate: _t("The contract runs to its date and stops. Their leaving checklist opens."),
};

const CHOICE_ICON = { convert: "award", extend: "rotate", terminate: "powerOff" };

export class PbContractLifeBoard extends Component {
    static template = "pb_contract_lifecycle.PbContractLifeBoard";
    static components = { PbFilterLayout };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");
        this.choices = CHOICES;

        this.state = useState({
            loaded: false,
            allowed: true,
            canWrite: false,
            autoOn: false,
            wouldRaise: 0,
            leadDays: 60,
            defaultMonths: 12,
            kpis: {},
            total: 0,               // every contract the board decides about
            allTotal: 0,            // every draft or running contract (CONTRACTLIFE SCOPE)
            openEnded: 0,           // of which open-ended: nothing to decide
            glanceFilters: {},      // what each figure means as a filter

            // the page the filter panel produced (FILTER wave 2)
            rows: [],
            rowsTotal: 0,
            listLoaded: false,
            loadingMore: false,
            stepCounts: {},

            // the open contract
            drawer: null,
            drawerBusy: false,

            // the contract itself, in the People contract drawer
            contractId: null,

            // one dialog at a time, each one plain state
            deciding: null,
            typing: null,

            // NAV P2: may this reader open the contracts register itself?
            canRegister: false,
        });
        onWillStart(async () => { this.state.canRegister = await this._canRegister(); });

        // The shared filter panel (pb_filter_kit): it owns the filters, the
        // counts and the views; this board loads one page of cards for
        // kit.query, counted and filtered on the server (no 300-row cap).
        this.kit = useFilterKit({
            model: "pb.contractlife",
            noun: _t("contracts"),
            onChange: () => this.loadPage(),
        });
        onWillStart(async () => { await this.load(); });
    }

    ic(n, s = 16) { return ic(n, s); }

    // ------------------------------------------------------------------ read
    /** The numbers line, the switch notice and the flags — counted over
     *  every contract the board is about, whatever is filtered. */
    async load() {
        try {
            const d = await this.orm.call("pb.contractlife", "get_board_head", []);
            Object.assign(this.state, {
                allowed: d.allowed,
                canWrite: d.can_write,
                autoOn: !!d.auto_on,
                wouldRaise: d.would_raise || 0,
                leadDays: d.lead_days || 60,
                defaultMonths: d.default_months || 12,
                kpis: d.kpis || {},
                total: d.total || 0,
                allTotal: d.all_total || 0,
                openEnded: d.open_ended || 0,
                glanceFilters: d.glance_filters || {},
                loaded: true,
            });
        } catch (e) {
            // Reported, never swallowed into a decoration.
            console.warn("pb_contract_lifecycle: could not read the board", e);
            this.state.loaded = true;
            this.state.allowed = false;
        }
    }

    /** One page of cards (and, on the first, the step counts) for the
     *  panel's current filters. A reply for an older filter state is dropped. */
    loadPage({ more = false } = {}) {
        const key = JSON.stringify([this.kit.query, more, this.state.rows.length]);
        if (this._pageRequest?.key === key) {
            return this._pageRequest.promise;
        }
        const promise = this._fetchPage(more).finally(() => {
            if (this._pageRequest?.promise === promise) {
                this._pageRequest = null;
            }
        });
        this._pageRequest = { key, promise };
        return promise;
    }

    async _fetchPage(more) {
        const q = this.kit.query;
        const offset = more ? this.state.rows.length : 0;
        if (more) { this.state.loadingMore = true; }
        try {
            const d = await this.orm.call("pb.contractlife", "get_board_page", [], {
                filters: q.filters, search: q.search, sort: q.sort, offset, limit: PAGE,
            });
            if (!this.kit.isCurrent(q.seq)) { return; }
            this.state.rows = more ? [...this.state.rows, ...d.rows] : d.rows;
            this.state.rowsTotal = d.total;
            if (!more) { this.state.stepCounts = d.steps || {}; }
            this.state.listLoaded = true;
        } catch (e) {
            console.warn("pb_contract_lifecycle: could not load the cards", e);
            if (this.kit.isCurrent(q.seq)) {
                this.notif.add(_t("The contracts could not be loaded. Try again in a moment."),
                               { type: "warning" });
                this.state.listLoaded = true;
            }
        } finally {
            this.state.loadingMore = false;
        }
    }

    loadMore() {
        if (!this.state.loadingMore) { this.loadPage({ more: true }); }
    }

    get hasMore() { return this.state.rows.length < this.state.rowsTotal; }

    get nextPage() { return Math.min(PAGE, this.state.rowsTotal - this.state.rows.length); }

    fmtInt(n) { return Number(n || 0).toLocaleString("en-US"); }

    async refresh() {
        await Promise.all([this.load(), this.kit.refresh()]);
        if (this.state.drawer) {
            await this.openContract(this.state.drawer.row.id);
        }
    }

    /** Back to every contract: the "All contracts" view (CONTRACTLIFE
     *  SCOPE), or the first view where a database lacks it. */
    showAll() {
        if ((this.kit.views || []).some((v) => v.key === "all")) {
            this.kit.useView("all");
        } else {
            this.kit.toggleFilters({});
        }
    }

    /** The line under the four steps: "170 open-ended contracts have
     *  nothing to decide". Empty (and hidden) at zero. */
    get openEndedNote() {
        const n = this.state.openEnded || 0;
        if (!n) { return ""; }
        return n === 1
            ? _t("1 open-ended contract has nothing to decide —")
            : _t("%s open-ended contracts have nothing to decide —", this.fmtInt(n));
    }

    showOpenEnded() {
        if ((this.kit.views || []).some((v) => v.key === "open_ended")) {
            this.kit.useView("open_ended");
        }
    }

    /** Why the list is empty, in one translatable sentence (R34). */
    get emptyText() {
        if (this.kit.chips.length) {
            return _t("There are %s contracts on this board, but none of them fits every filter you have set. Remove a filter above, or start again from all of them.",
                      this.fmtInt(this.state.allTotal || this.state.total));
        }
        if (this.kit.search) {
            return _t("Nobody matches “%s”. Check the spelling, or search by job, team or contract.",
                      this.kit.search);
        }
        return _t("Nothing could be listed just now. Show all contracts to start again.");
    }

    // ----------------------------------------------------- the quiet board
    //
    // One slim line of numbers instead of a row of tiles, and the four steps
    // a contract's decision moves through. A contract is at EXACTLY ONE step,
    // so the step counts add up to what the panel lists. A figure that
    // filters ticks exactly its filters in the panel (and lights the view
    // tab with the same filters); pressing it again shows everyone.
    glanceRun(key) {
        const f = this.state.glanceFilters[key];
        return f ? () => this.kit.toggleFilters(f) : null;
    }

    /** Which figure is lit: the one whose filters are exactly what is on. */
    get glanceOn() {
        if (!this.kit.loaded) { return ""; }
        for (const [key, f] of Object.entries(this.state.glanceFilters || {})) {
            if (this.kit.isExactly(f)) { return key; }
        }
        return "";
    }

    get glance() {
        const k = this.state.kpis || {};
        const tone = (v, t) => (v ? t : "");
        return [
            { key: "ending", n: k.ending || 0, label: _t("Ending within %s days", this.state.leadDays), tone: "",
              run: this.glanceRun("ending") },
            { key: "undecided", n: k.undecided || 0, label: _t("Nobody has decided"), tone: tone(k.undecided, "rose"),
              run: this.glanceRun("undecided") },
            { key: "waiting", n: k.waiting || 0, label: _t("Waiting to be agreed"), tone: tone(k.waiting, "amber"),
              run: this.glanceRun("waiting") },
            { key: "running", n: k.running || 0, label: _t("Being evaluated"), tone: "",
              run: this.glanceRun("running") },
            // Counted across the year, not on this board — so it cannot filter it.
            { key: "converted", n: k.converted || 0, label: _t("Made permanent this year"), tone: tone(k.converted, "green"),
              run: null },
        ];
    }

    /** Not raised / waiting → running; decide → choose; extension or
     *  conversion → agree; done or lapsed → closed. */
    stepOf(r) {
        const st = r.review_state || "";
        if (st === "decide") { return "choose"; }
        if (st === "extension" || st === "conversion") { return "agree"; }
        if (st === "done" || st === "lapsed") { return "closed"; }
        return "running";
    }

    get stepDefs() {
        return [
            { key: "running", title: _t("Running"), sub: _t("No decision raised yet") },
            { key: "choose", title: _t("Decision needed"), sub: _t("End it, extend it or make it permanent") },
            { key: "agree", title: _t("Being agreed"), sub: _t("An extension to agree, or an evaluation running") },
            { key: "closed", title: _t("Decided"), sub: _t("Decided, or ended with nothing decided") },
        ];
    }

    /** The four steps, counted on the server for the panel's filters
     *  (everything except the step itself), so they follow the filters. */
    get steps() {
        const counts = this.state.stepCounts || {};
        return this.stepDefs.map((st, i) => {
            const c = counts[st.key] || {};
            const at = { length: c.n || 0 };
            const signoff = c.signoff || 0;
            const lapsed = c.lapsed || 0;
            const undecided = c.undecided || 0;
            let flag = "";
            let flagTone = "";
            if (signoff) {
                flag = signoff === 1 ? _t("1 waiting for a sign-off") : _t("%s waiting for a sign-off", signoff);
            } else if (lapsed) {
                flag = lapsed === 1 ? _t("1 ended with nothing decided") : _t("%s ended with nothing decided", lapsed);
                flagTone = "rose";
            } else if (undecided) {
                flag = undecided === 1 ? _t("1 needs a decision") : _t("%s need a decision", undecided);
                flagTone = "rose";
            }
            return {
                ...st,
                n: String(i + 1).padStart(2, "0"),
                count: at.length,
                countLabel: at.length === 1 ? _t("1 contract") : _t("%s contracts", at.length),
                flag,
                flagTone,
                on: this.stepIsOn(st.key),
            };
        });
    }

    stepIsOn(key) {
        const v = this.kit.values("step");
        return v.length === 1 && String(v[0]) === key;
    }

    /** A step narrows the panel's list to that step, keeping every other
     *  filter; pressing the lit step again lifts it. */
    pickStep(key) {
        if (this.stepIsOn(key)) { this.kit.clear("step"); } else { this.kit.only("step", key); }
    }

    stepMeta(r) {
        if (r.open_ended) {
            // a quiet card: no step, nothing to decide (CONTRACTLIFE SCOPE)
            return { label: _t("Open-ended"), title: _t("nothing to decide"), marks: [] };
        }
        const defs = this.stepDefs;
        const index = defs.findIndex((st) => st.key === this.stepOf(r));
        return {
            label: _t("Step %s of %s", index + 1, defs.length),
            title: defs[index].title,
            marks: defs.map((st, j) => (j < index ? "done" : j === index ? "here" : "")),
        };
    }

    // ------------------------------------------------------------ formatting
    day(value) {
        if (!value) { return "—"; }
        try {
            const d = new Date(value + "T00:00:00");
            return d.toLocaleDateString(undefined,
                { day: "numeric", month: "short", year: "numeric" });
        } catch (e) { return value; }
    }

    monthLabel(value) {
        if (!value) { return "—"; }
        try {
            const d = new Date(value + "-01T00:00:00");
            return d.toLocaleDateString(undefined,
                { month: "long", year: "numeric" });
        } catch (e) { return value; }
    }

    choiceTitle(kind) { return CHOICE_TITLE[kind] || kind; }
    choiceBlurb(kind) { return CHOICE_BLURB[kind] || ""; }
    choiceIcon(kind) { return CHOICE_ICON[kind] || "check"; }

    /** The countdown chip's tone. A colour AND a word, never a colour alone. */
    countdownCls(row) {
        if (row.days === null) { return "muted"; }
        if (row.days < 0) { return "err"; }
        if (row.urgent) { return "err"; }
        if (row.days <= this.state.leadDays) { return "warn"; }
        return "ok";
    }

    // --------------------------------------------------------------- plumbing
    fail(e) {
        const msg = (e && e.data && e.data.message) || (e && e.message)
            || _t("That did not work. Try again in a moment.");
        this.notif.add(msg, { type: "danger" });
    }

    async call(method, args, okMessage) {
        try {
            const res = await this.orm.call("pb.contractlife", method, args);
            if (okMessage) { this.notif.add(okMessage, { type: "success" }); }
            return res === undefined ? true : res;
        } catch (e) {
            this.fail(e);
            return false;
        }
    }

    // ------------------------------------------------------------- the drawer
    async openContract(contractId) {
        this.state.drawerBusy = true;
        try {
            this.state.drawer = await this.orm.call(
                "pb.contractlife", "get_contract", [contractId]);
        } catch (e) {
            this.fail(e);
            this.state.drawer = null;
        } finally {
            this.state.drawerBusy = false;
        }
    }

    closeDrawer() { this.state.drawer = null; }

    // ------------------------------------------- the People contract drawer
    // Soft registry, exactly as `pb_contracts/contracts.js` probes it: no
    // import, so this module still installs and works without pb_contracts.
    get contractDrawerCmp() {
        const r = registry.category("pb_contracts_drawer");
        return r.contains("contract_360") ? r.get("contract_360") : null;
    }

    get contractDrawerProps() {
        return { contractId: this.state.contractId,
                 onClose: () => this.closeContractDrawer() };
    }

    /**
     * Open the contract itself. The decision panel sits ABOVE the contract
     * drawer's layer, so it is folded away first and brought back when the
     * contract drawer closes — the person lands where they were.
     */
    async openContractDrawer(contractId) {
        if (!contractId) { return; }
        if (!this.contractDrawerCmp) {
            const act = await this.call("open_contract_action", [contractId]);
            if (act) { this.action.doAction(act); }
            return;
        }
        this._reopen = this.state.drawer ? this.state.drawer.row.id : null;
        this.state.drawer = null;
        this.state.contractId = Number(contractId);
    }

    async closeContractDrawer() {
        this.state.contractId = null;
        const reopen = this._reopen;
        this._reopen = null;
        // Dates and terms can change in that drawer; the countdowns read them.
        await Promise.all([this.load(), this.kit.refresh()]);
        if (reopen) { await this.openContract(reopen); }
    }

    async raiseDecision(row) {
        const res = await this.call("raise_decision", [row.id],
            _t("Raised. Their manager and the HR team have been asked to choose."));
        if (res) { await this.refresh(); }
    }

    // =====================================================================
    //  THE DECISION DIALOG
    // =====================================================================
    /** Open the dialog on one choice, with the server's own consequence list. */
    async askDecide(choice) {
        const d = this.state.drawer;
        if (!d || !d.review_id) { return; }
        this.state.deciding = {
            reviewId: d.review_id,
            who: d.row.employee,
            choice,
            reason: "",
            months: this.state.defaultMonths,
            preview: (d.previews && d.previews[choice]) || null,
            terms: d.terms || {},
            busy: false,
        };
        // Re-asked with the month count for an extension, because the dates in
        // the consequence copy depend on it.
        if (choice === "extend") { await this.refreshPreview(); }
    }

    async refreshPreview() {
        const v = this.state.deciding;
        if (!v) { return; }
        v.busy = true;
        try {
            v.preview = await this.orm.call(
                "pb.contractlife", "decision_preview",
                [v.reviewId, v.choice, v.months]);
        } catch (e) {
            this.fail(e);
        } finally {
            if (this.state.deciding) { this.state.deciding.busy = false; }
        }
    }

    cancelDecide() { this.state.deciding = null; }
    onReason(ev) { this.state.deciding.reason = ev.target.value; }

    onMonths(ev) {
        const n = parseInt(ev.target.value, 10);
        this.state.deciding.months = isNaN(n) ? 1 : Math.max(1, Math.min(n, 60));
        clearTimeout(this._monthTimer);
        this._monthTimer = setTimeout(() => this.refreshPreview(), 300);
    }

    get decideBlocked() {
        const v = this.state.deciding;
        if (!v) { return true; }
        if (v.preview && v.preview.blocked && v.preview.blocked.length) {
            return true;
        }
        if (v.choice === "extend" && !(v.reason || "").trim()) { return true; }
        return false;
    }

    /** The sentence under the reason box — ONE expression (R34). */
    get reasonHint() {
        const v = this.state.deciding;
        if (!v || v.choice !== "extend") { return ""; }
        return (v.reason || "").trim()
            ? _t("Good. Their manager reads this before agreeing.")
            : _t("Write down why before you can ask. In a year somebody will read this before agreeing the next one.");
    }

    async confirmDecide() {
        const v = this.state.deciding;
        if (!v || v.busy || this.decideBlocked) { return; }
        v.busy = true;
        let res = false;
        if (v.choice === "terminate") {
            res = await this.call("decide_terminate", [v.reviewId, false]);
            if (res) {
                this.notif.add(
                    _t("Recorded. Their leaving checklist is open, dated the last day of the contract."),
                    { type: "success" });
            }
        } else if (v.choice === "extend") {
            res = await this.call("request_extension",
                [v.reviewId, v.reason, v.months]);
            if (res) {
                this.notif.add(
                    _t("Asked. Their manager has until %s to agree it.",
                       res.approve_by || ""),
                    { type: "success" });
            }
        } else {
            res = await this.call("request_conversion", [v.reviewId]);
            if (res) {
                this.notif.add(
                    _t("The evaluation is open and their manager has been asked to name three to five colleagues."),
                    { type: "success" });
            }
        }
        if (res) {
            this.state.deciding = null;
            await this.refresh();
        } else if (this.state.deciding) {
            this.state.deciding.busy = false;
        }
    }

    // =====================================================================
    //  THE EXTENSION, FROM THE MANAGER'S SIDE
    // =====================================================================
    async approveExtension() {
        const d = this.state.drawer;
        if (!d || !d.extension) { return; }
        const ok = await this.call("approve_extension", [d.extension.id, false]);
        if (ok) {
            this.notif.add(
                _t("Agreed. A new contract has been prepared on the same terms, starting the day after this one ends."),
                { type: "success" });
            await this.refresh();
        }
    }

    async refuseExtension() {
        const d = this.state.drawer;
        if (!d || !d.extension) { return; }
        const ok = await this.call("refuse_extension", [d.extension.id, false]);
        if (ok) {
            this.notif.add(
                _t("Turned down. Nothing was created and the choice is back on this contract."),
                { type: "success" });
            await this.refresh();
        }
    }

    // =====================================================================
    //  TYPING SOMEBODY BY HAND
    // =====================================================================
    askType(row) {
        this.state.typing = {
            employeeId: row.employee_id,
            who: row.employee,
            kind: row.kind || "employee",
            options: (this.state.drawer && this.state.drawer.kinds) || [],
            busy: false,
        };
    }

    cancelType() { this.state.typing = null; }
    pickType(kind) { this.state.typing.kind = kind; }

    async saveType() {
        const t = this.state.typing;
        if (!t || t.busy) { return; }
        t.busy = true;
        const res = await this.call("set_employment_type", [t.employeeId, t.kind]);
        if (res) {
            this.state.typing = null;
            this.notif.add(_t("Recorded as %s.", res.label || ""),
                           { type: "success" });
            await this.refresh();
        } else if (this.state.typing) {
            this.state.typing.busy = false;
        }
    }

    // =====================================================================
    //  THE NIGHTLY WORK, BY HAND
    // =====================================================================
    async runAutomation() {
        const res = await this.call("run_automation", []);
        if (res) {
            const n = (c, one, many) => c + " " + (c === 1 ? one : many);
            this.notif.add(
                _t("%(raised)s raised, %(nudges)s nudged, %(lapsed)s marked as ended undecided.",
                   { raised: n(res.decisions || 0, _t("decision"), _t("decisions")),
                     nudges: n(res.nudges || 0, _t("reminder"), _t("reminders")),
                     lapsed: n(res.lapsed || 0, _t("contract"), _t("contracts")) }),
                { type: "success" });
            await this.refresh();
        }
    }

    // ------------------------------------------------------------- the doors
    // Both open the People contract drawer (see openContractDrawer); the
    // plain form is only its fallback.
    openContractRecord(row) { return this.openContractDrawer(row.id); }

    openNewContract(contractId) { return this.openContractDrawer(contractId); }

    async openEmployee(row) {
        if (!row.employee_id) { return; }
        const act = await this.call("open_employee_action", [row.employee_id]);
        if (act) { this.action.doAction(act); }
    }

    async openReview(reviewId) {
        if (!reviewId) { return; }
        const act = await this.call("open_review_action", [reviewId]);
        if (act) { this.action.doAction(act); }
    }

    async openEvaluation(evaluationId) {
        if (!evaluationId) { return; }
        const act = await this.call("open_evaluation_action", [evaluationId]);
        if (act) { this.action.doAction(act); }
    }

    async openLetter(letterId) {
        const act = await this.call("open_letter_action", [letterId]);
        if (act) { this.action.doAction(act); }
    }

    async openCase(caseId) {
        const act = await this.call("open_case_action", [caseId]);
        if (act) { this.action.doAction(act); }
    }

    openDecisions() {
        this.action.doAction("pb_contract_lifecycle.action_pb_contract_review");
    }

    /**
     * NAV P2 — People › CONTRACTS is this board (renewals); the register of
     * every contract is one press away, with the way back to this tab. The
     * register's own gate (hr.contract read), failing open per group like
     * every hub gate; the register enforces its own access regardless.
     */
    async _canRegister() {
        const flags = await Promise.all(CONTRACT_GATE.map(async (g) => {
            try { return await user.hasGroup(g); } catch { return true; }
        }));
        return flags.some(Boolean);
    }

    openRegister() {
        openHub(this.action, {
            xmlid: "pb_people_hub.action_pb_people_contracts",
            back: { label: _t("People"), xmlid: "pb_people_hub.action_pb_people_hub",
                    lens: "contracts" },
        });
    }

    openExtensions() {
        this.action.doAction("pb_contract_lifecycle.action_pb_contract_extension");
    }
}

registry.category("actions").add("pb_contractlife_board", PbContractLifeBoard);
