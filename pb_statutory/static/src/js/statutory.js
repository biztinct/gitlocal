/** @odoo-module **/
/**
 * The Statutory cockpit — insurance rates, tax brackets, and (IA Cycle 4) the
 * four VN tables that used to be launch tiles.
 *
 * The board is what it always was: KPIs, the active policy's rates, the active
 * tax table's brackets, and the two rosters. What changed is the FIVE TILES
 * that used to sit at the bottom of it, each opening an `act_window` in
 * `pb_hr_payroll_vietnam` — four raw `list,form` views and one modal wizard.
 *
 *   * the four tables are now a **Data view** of this cockpit: a tab strip, a
 *     grid, and the shared 320px drawer on row click. No native list is a
 *     destination any more (flow doctrine 2);
 *   * the fifth, Insurance Analytics, is a `target: "new"` WIZARD and not a
 *     table at all. It stays a modal, launched from a labelled button in the
 *     header rather than from a tile that looks like navigation. Calling it a
 *     ledger would have meant inventing a table it does not have.
 *
 * The legacy actions are untouched and still registered: this cycle replaces
 * the doors, not the models.
 *
 * The drawer is imported from `pb_wf_kit`, never forked (W6). The GRID around
 * it is a deliberate clone of the C3 integrations ledger's shape rather than an
 * import of it — `pb_integrations` is a Setup-area cockpit with connector
 * dependencies this module has no reason to acquire, and two hundred lines that
 * look alike cost less than a dependency that cannot install.
 *
 * READ PATH ONLY this cycle: the grid and the drawer, no edit UI. Records stay
 * editable through their existing native forms.
 */
import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { HubBackChip, hubBack } from "@pb_hub/js/hub_nav";
import { WfDrawer } from "@pb_wf_kit/js/wf_drawer";
import { useFilterKit } from "@pb_filter_kit/js/filter_kit";
import { PbFilterLayout } from "@pb_filter_kit/js/filter_components";

/**
 * The four ledgers, in the order an operator meets them: what you contribute,
 * what you tax, what you corrected, and who is relieved.
 */
const LEDGER_TABS = [
    { id: "policy", icon: "checkCircle", label: _t("Insurance policies"), noun: () => _t("policies") },
    { id: "tax", icon: "sigma", label: _t("Tax tables"), noun: () => _t("tax tables") },
    { id: "adjustment", icon: "settings", label: _t("Adjustments"), noun: () => _t("adjustments") },
    { id: "dependent", icon: "users", label: _t("Dependents"), noun: () => _t("dependents") },
];
const PAGE = 60;

export class PbStatutory extends Component {
    static template = "pb_statutory.PbStatutory";
    static components = { HubBackChip, WfDrawer, PbFilterLayout };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notif = useService("notification");
        // The return door a caller passed (Settings, a hub, another cockpit).
        // Read ONCE, from props, never written back — the arrival protocol's
        // rule since Cycle 1. Null when nobody sent us, and the chip is then
        // ABSENT rather than inert (W5/W29).
        this.back = hubBack(this.props);
        const ctx = (this.props.action && this.props.action.context) || {};
        const askedKind = LEDGER_TABS.some((t) => t.id === ctx.pb_ledger)
            ? ctx.pb_ledger : "";

        this.state = useState({
            loaded: false, currency: "", kpis: {}, policy: null, tax: null, actuals: null,
            policies: [], tax_tables: [], analyticsAction: "", ledgers: [],
            taxCountry: "", taxCountries: [], taxCurrency: "",
            view: askedKind ? "data" : "policies", year: "", showActive: false,

            // ---- the Data view ----
            kind: askedKind || "policy",
            ledger: null, ledgerLoading: false,
            // the rows: one page at a time for the filter panel's state
            lrows: [], ltotal: 0, llistLoaded: false, lloadingMore: false,
            drawer: null, drawerLoading: false,
        });
        this._opening = false;
        // FILTER W6 — the Data view's four tables are on the shared filter
        // panel, one record type at a time (`ctx.kind`): each table keeps its
        // own sections, views and remembered filters (screen keys
        // statutory:<kind>). Deferred: it loads the first time the Data view
        // opens, and a tab switch points it at the next table.
        this.kit = useFilterKit({
            model: "pb.statutory",
            noun: this.kindNoun(this.state.kind),
            ctx: { kind: this.state.kind },
            defer: true,
            onChange: () => this.loadLedgerPage(),
        });
        onWillStart(async () => {
            await this.load();
            if (this.state.view === "data") { await this.loadLedger(); }
        });
    }

    async load() {
        const d = await this.orm.call("pb.statutory", "get_statutory_data", [this.state.taxCountry || null]);
        Object.assign(this.state, {
            currency: d.currency, kpis: d.kpis, policy: d.policy, tax: d.tax,
            actuals: d.actuals, policies: d.policies, tax_tables: d.tax_tables,
            analyticsAction: d.analytics_action || "",
            ledgers: d.ledgers || [], loaded: true,
            taxCountry: d.tax_country, taxCountries: d.tax_countries || [], taxCurrency: d.tax_currency,
        });
    }

    ic(n, s = 16) { return ic(n, s); }
    money(n) {
        if (!n) return (this.state.currency || "₫") + "0";
        const a = Math.abs(n);
        const cur = this.state.currency || "₫";
        if (a >= 1e9) return cur + (n / 1e9).toFixed(1) + "B";
        if (a >= 1e6) return cur + (n / 1e6).toFixed(1) + "M";
        if (a >= 1e3) return cur + (n / 1e3).toFixed(0) + "K";
        return cur + Math.round(n);
    }
    moneyFull(n) { return (this.state.currency || "₫") + Math.round(n || 0).toLocaleString("en-US"); }
    taxMoney(n) { return (this.state.taxCurrency || "") + Math.round(n || 0).toLocaleString("en-US"); }
    async setTaxCountry(ev) {
        this.state.taxCountry = ev.target.value;
        this.state.year = "";
        if (this.state.kind === "tax" && this.state.taxCountry !== "VN") {
            this.state.kind = "policy";
            this.state.ledger = null;
            this.state.drawer = null;
            this.state.view = "tax";
        }
        await this.load();
    }
    manageTaxTables() {
        this.action.doAction({type: "ir.actions.act_window", name: _t("Country statutory tables"),
            res_model: "hr.payroll.tax.table", views: [[false, "list"], [false, "form"]],
            domain: [["country_code", "=", this.state.taxCountry]],
            context: {default_country_code: this.state.taxCountry}});
    }
    refreshTaxConstants() { this.action.doAction("pb_hr_payroll_formula.action_payroll_tax_refresh"); }

    // ================================================================ the views
    get ledgerTabs() {
        return LEDGER_TABS.filter((t) => this.state.ledgers.includes(t.id) && (t.id !== "tax" || this.state.taxCountry === "VN"));
    }
    get hasLedgers() { return this.ledgerTabs.length > 0; }

    /** The figures as one quiet line; none of them filters anything. */
    get glance() {
        const k = this.state.kpis || {};
        return [
            { key: "contrib", n: k.contributions ? this.money(k.contributions) : 0, label: _t("Contributions"), tone: "", run: null },
            { key: "emp", n: k.emp_leg ? this.money(k.emp_leg) : 0, label: _t("Employee leg"), tone: "", run: null },
            { key: "comp", n: k.comp_leg ? this.money(k.comp_leg) : 0, label: _t("Employer leg"), tone: "", run: null },
            { key: "policies", n: k.policies || 0, label: _t("Policies"), tone: "", run: null },
            { key: "tax", n: k.tax_tables || 0, label: _t("Tax tables"), tone: "", run: null },
            { key: "deps", n: k.dependents || 0, label: _t("Dependents"), tone: "", run: null },
        ];
    }

    /** A CLICK handler. Switching to Data loads it the first time only. */
    async setView(v) {
        if (this.state.view === v) { return; }
        this.state.view = v;
        this.state.year = "";
        this.state.drawer = null;
        if (v === "data" && !this.state.ledger) { await this.loadLedger(); }
    }

    kindNoun(kind) {
        const t = LEDGER_TABS.find((x) => x.id === kind);
        return t ? t.noun() : _t("rows");
    }

    async setKind(kind) {
        if (this.state.kind === kind) { return; }
        this.state.kind = kind;
        this.state.drawer = null;
        await this.loadLedger();
    }

    /** The table's words and columns, and the panel pointed at it. */
    async loadLedger() {
        const kind = this.state.kind;
        this.state.ledgerLoading = true;
        this.state.llistLoaded = false;
        this.state.lrows = [];
        // the first time this is the panel's first load; afterwards it is
        // pointed at the other table (reconfigure resets and loads again)
        const panel = this.kit.reconfigure({ ctx: { kind }, noun: this.kindNoun(kind) });
        try {
            const d = await this.orm.call("pb.statutory", "get_ledger_head", [kind]);
            if (kind === this.state.kind) { this.state.ledger = d; }
        } catch (e) {
            // Reported, never swallowed into an empty table (W40): an empty
            // grid and a failed read look identical and mean opposite things.
            console.warn("pb_statutory: could not load the ledger", e);
            this.notif.add(_t("Could not load this table."), { type: "danger" });
            this.state.ledger = null;
        } finally {
            this.state.ledgerLoading = false;
        }
        await panel;
    }

    /** One page of the table for the panel's current filters; a reply for an
     *  older filter state (or another table) is dropped. */
    async loadLedgerPage({ more = false } = {}) {
        const q = this.kit.query;
        const kind = this.state.kind;
        const offset = more ? this.state.lrows.length : 0;
        if (more) { this.state.lloadingMore = true; }
        try {
            const d = await this.orm.call("pb.statutory", "get_ledger_page", [kind], {
                filters: q.filters, search: q.search, sort: q.sort, offset, limit: PAGE,
            });
            if (!this.kit.isCurrent(q.seq) || kind !== this.state.kind) { return; }
            this.state.lrows = more ? [...this.state.lrows, ...d.rows] : d.rows;
            this.state.ltotal = d.total;
            this.state.llistLoaded = true;
        } catch (e) {
            console.warn("pb_statutory: could not load the rows", e);
            if (this.kit.isCurrent(q.seq)) {
                this.notif.add(_t("The rows could not be loaded. Try again in a moment."), { type: "warning" });
                this.state.llistLoaded = true;
            }
        } finally {
            this.state.lloadingMore = false;
        }
    }
    loadMoreLedger() { if (!this.state.lloadingMore) { this.loadLedgerPage({ more: true }); } }
    get ledgerHasMore() { return this.state.lrows.length < this.state.ltotal; }
    get ledgerNextPage() { return Math.min(PAGE, this.state.ltotal - this.state.lrows.length); }
    /** Back to the whole table (its first view). */
    showAllLedger() { this.kit.home(); }

    /** Why the table is empty — one translatable sentence each (R34). */
    get ledgerEmptyText() {
        if (!this.kit.total) { return (this.state.ledger && this.state.ledger.empty) || _t("Nothing here yet."); }
        if (this.kit.search && !this.kit.chips.length) {
            return _t("Nothing matches “%s”. Check the spelling, or search by name or code.", this.kit.search);
        }
        return _t("Nothing in this table fits every filter you have set. Remove a filter above, or show the whole table.");
    }

    /**
     * ONE getter, ONE sentence, ONE msgid: a translator cannot reorder
     * fragments assembled out of `t` nodes, and word order is exactly what
     * differs between languages (W80). This is also the one string on the Data
     * view that carries numbers.
     */
    get footLabel() {
        return _t("Showing %(shown)s of %(total)s",
                  { shown: this.state.lrows.length.toLocaleString("en-US"),
                    total: (this.state.ltotal || 0).toLocaleString("en-US") });
    }

    // ==================================================================== drawer
    /**
     * A row is a door that opens INWARDS. There is no navigation here at all —
     * that is the whole point of the view.
     */
    async openRow(r) {
        if (!r.id) { return; }
        // Shown immediately from what the row already knows, then filled in: an
        // empty panel that appears at once reads as loading, a click with
        // nothing on screen for 200ms reads as a dead row.
        this.state.drawer = { title: r.cells[0] || "—", subtitle: "", sections: [] };
        this.state.drawerLoading = true;
        try {
            const d = await this.orm.call("pb.statutory", "get_ledger_detail",
                                          [this.state.kind, r.id]);
            if (!this.state.drawer) { return; }        // closed while in flight
            this.state.drawer = {
                title: d.title || r.cells[0] || "—",
                subtitle: d.subtitle || "",
                sections: d.sections || [],
            };
        } catch (e) {
            console.warn("pb_statutory: get_ledger_detail failed", e);
            this.notif.add(_t("Could not load this row's detail."), { type: "danger" });
        } finally {
            this.state.drawerLoading = false;
        }
    }

    closeDrawer() { this.state.drawer = null; }

    // ================================================================ the board
    setYear(y) { this.state.year = this.state.year === y ? "" : y; }
    toggleActive() { this.state.showActive = !this.state.showActive; }
    get years() { return [...new Set(this.state.tax_tables.map(t => t.year))].sort((a, b) => b - a); }
    get filteredPolicies() { return this.state.policies.filter(p => !this.state.showActive || p.active); }
    get filteredTax() {
        return this.state.tax_tables.filter(t => (!this.state.showActive || t.active) && (!this.state.year || t.year === this.state.year));
    }

    openPolicy(id) { this.action.doAction({ type: "ir.actions.client", tag: "pb_policy_detail", name: "Insurance policy", params: { policy_id: id } }); }
    openTax(table) {
        if (table.model === "hr.payroll.tax.table") {
            this.action.doAction({type: "ir.actions.act_window", name: _t("Country statutory table"),
                res_model: table.model, res_id: table.id, views: [[false, "form"]], target: "new"},
                {onClose: () => this.load()});
        } else {
            this.action.doAction({ type: "ir.actions.client", tag: "pb_tax_detail", name: "Tax table", params: { tax_id: table.id } });
        }
    }
    newPolicy() {
        // SETTINGSFLOW P8b: opened from a Settings step, the wizard's Done / close goes back to that step
        this.action.doAction({ type: "ir.actions.client", tag: "pb_policy_wizard", name: "New policy" },
                             this.props.inSettings ? { props: { backToCaller: true } } : {});
    }
    newTax() { this.action.doAction({type: "ir.actions.act_window", name: _t("New country tax table"),
        res_model: "hr.payroll.tax.table", views: [[false, "form"]], target: "new",
        context: {default_country_code: this.state.taxCountry}}, {onClose: () => this.load()}); }

    /**
     * The one legacy launch that survived, and it is a MODAL.
     *
     * `vietnam.insurance.analytics` is a transient with `target: "new"` — a
     * wizard, not a list. It is opened WITHOUT clearing the breadcrumbs, so it
     * lands on top of this cockpit and closing it comes straight back; the old
     * tile used `clearBreadcrumbs: true`, which is how a "launch" became a
     * one-way trip.
     */
    openAnalytics() {
        const xmlid = this.state.analyticsAction;
        if (!xmlid || this._opening) { return; }
        this._opening = true;
        try {
            this.action.doAction(xmlid, { clearBreadcrumbs: false });
            this._opening = false;          // a modal does not replace this page
        } catch (e) {
            this._opening = false;
            console.warn("pb_statutory: could not open the analytics wizard", e);
        }
    }
}

registry.category("actions").add("pb_statutory", PbStatutory);
