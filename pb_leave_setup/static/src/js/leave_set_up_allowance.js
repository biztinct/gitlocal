/** @odoo-module **/
/**
 * LEAVESETUP P3 — step 3 of Leave set-up, "How many days, and is it paid?".
 *
 * One row per switched-on kind of leave: its days a year, "Is it paid?" and
 * who pays, edited in place on the shell's `GsListEditor`. This is the list
 * that used to sit under Workforce › Settings › Kinds of leave (SETTINGSFLOW
 * P6 `LISTS.leave` / `leaveRow`), MOVED here — the same `pb.leave.setup`
 * calls (`save_kind`), the same Undo of a pay change (`was`), the same
 * read-only words for a kind a leave policy owns. pb_settings no longer has
 * a copy. Rows with no pay answer come first, under "Still to decide (N)".
 * Under the list: the leave policies in use and their doors.
 *
 * R1 — no `t-as` variable is named lt/gt/lte/gte/and/or/not/in.
 * R2 — icons are the shell's cached markup (`gsIcon`).
 * R3 — every sentence is a `_t()` literal or comes from the server translated.
 */
import { Component, onWillStart, useEffect, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { GsListEditor } from "@pb_guided_studio/js/list_editor";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { MODEL, refusal } from "./leave_set_up_board";

const POLICY_STUDIO = "pb_leave_setup.action_pb_leave_policy_studio";
const POLICIES = "pb_leave_setup.action_pb_leave_policies";
/** One read: a company has a few dozen switched-on kinds at most. */
const MAX_ROWS = 200;

const PAY = () => [
    { value: "paid", label: _t("Paid") },
    { value: "unpaid", label: _t("Unpaid") },
    { value: "unconfigured", label: _t("Not decided yet") },
];
const FUNDING = () => [
    { value: "employer", label: _t("The company") },
    { value: "external", label: _t("An outside fund") },
    { value: "mixed", label: _t("Both") },
    { value: "unconfigured", label: _t("Not decided yet") },
];

/** A Kinds of leave row (`pb.leave.setup._row` / `get_kind`) as this list draws it. */
export function kindRow(kind, keep = null) {
    const row = {
        id: kind.id, name: kind.name, on: kind.state === "on", state: kind.state,
        days: kind.days_per_year || 0,
        earning: kind.earning || "none", counted: Boolean(kind.counted),
        pay: kind.pay || "unconfigured", funding: kind.funding || "unconfigured",
        // the paid share and the company's share, in % (Undo of a Pay change puts them back exactly)
        pct: kind.pay_pct, employerPct: kind.employer_pct,
        // the drawer's answer (`get_kind`) has no list words: a saved row keeps its own
        payLabel: keep ? keep.payLabel : kind.pay_label || "", policy: keep ? keep.policy : Boolean(kind.policy),
    };
    // no pay answer yet ("Still to decide"); a leave policy's kind is never asked
    row.open = !row.policy && (row.pay === "unconfigured" || row.funding === "unconfigured");
    return row;
}

/** The columns; a kind a leave policy owns reads its own words instead. */
export function allowanceColumns() {
    const byPolicy = _t("Set by your leave policy");
    return [
        // a kind's name never breaks inside a word, and "Given by HR" fits the days column (phones scroll the list)
        { key: "name", label: _t("Kind"), type: "static", show: (row) => row.name, width: "minmax(150px,1.6fr)" },
        { key: "days", label: _t("Days a year"), type: "number", min: 0, width: "minmax(110px,.8fr)",
            readonly: (row) => (row.policy ? byPolicy
                : row.earning === "none" ? (row.counted ? _t("Given by HR") : _t("Not counted")) : false) },
        { key: "pay", label: _t("Is it paid?"), type: "select",
            options: (row) => (row.pay === "partial" ? [{ value: "partial", label: _t("Partly paid") }, ...PAY()] : PAY()),
            readonly: (row) => (row.policy ? row.payLabel : false) },
        { key: "funding", label: _t("Who pays"), type: "select", options: () => FUNDING(),
            readonly: (row) => (row.policy ? byPolicy : row.pay === "unpaid" ? _t("Nobody (unpaid)")
                : row.pay === "unconfigured" ? _t("Not decided yet") : false) },
    ];
}

/**
 * One cell saved through the Kinds of leave screen's own server half.
 * `was` (Undo only): the row as it was before the change, so who pays and the
 * paid share come back too.
 */
export async function saveKindCell(orm, row, key, value, was = null) {
    let answer;
    if (key === "days") {
        answer = await orm.call(MODEL, "save_kind", [row.id, { days_per_year: Number(value) || 0 }]);
    } else if (key === "funding") {
        answer = await orm.call(MODEL, "save_kind", [row.id, { funding: value }]);
    } else if (key === "pay" && was) {
        // Undo: the pay, who pays and both shares exactly as they were (not worked out from the changed row)
        const vals = { pay: value, funding: was.funding };
        if (was.pct !== undefined && was.pct !== null) vals.pay_pct = was.pct;
        if (was.employerPct !== undefined && was.employerPct !== null) vals.employer_pct = was.employerPct;
        answer = await orm.call(MODEL, "save_kind", [row.id, vals]);
    } else if (key === "pay") {
        const funding = value === "paid" ? (["employer", "external", "mixed"].includes(row.funding) ? row.funding : "employer")
            : value === "unpaid" ? "none" : "unconfigured";
        answer = await orm.call(MODEL, "save_kind", [row.id, { pay: value, funding }]);
    }
    return kindRow(answer, row);
}

export class LsAllowance extends Component {
    static template = "pb_leave_setup.LsAllowance";
    static components = { GsListEditor };
    static props = ["data", "studio", "run"];
    icon = gsIcon;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ rows: [], total: 0, loaded: false, failed: false });
        this.columns = allowanceColumns();
        onWillStart(() => this.load());
        // a kind switched on or off elsewhere on the page: read the rows again
        useEffect(() => { if (this.state.loaded) { this.load(); } }, () => [this.props.data.steps.kinds.line]);
    }

    get d() { return this.props.data; }
    async load() {
        try {
            const page = await this.orm.silent.call(MODEL, "get_kinds_page", [{ state: ["on"] }, null, null, 0, MAX_ROWS]);
            this.state.rows = (page.rows || []).map(kindRow);
            this.state.total = page.total || 0;
            this.state.failed = false;
        } catch {
            this.state.failed = true;
        } finally {
            this.state.loaded = true;
        }
    }
    get open() { return this.state.rows.filter((r) => r.open); }
    get settled() { return this.state.rows.filter((r) => !r.open); }
    get openLabel() { return _t("Still to decide (%s)", this.open.length); }
    get settledLabel() { return this.open.length ? _t("Decided (%s)", this.settled.length) : _t("Switched-on kinds of leave"); }
    get moreWords() {
        const n = this.state.total - this.state.rows.length;
        return n > 0 ? _t("%s more are not shown here. Find them in step 1.", n) : "";
    }

    /** One cell: saved, the page read again, a toast with Undo. Answers the list's
     *  `onSave` (true, or the server's sentence shown under the cell). */
    async save(row, key, value) {
        const was = { ...row };
        const before = row[key];
        const put = (fresh) => {
            const at = this.state.rows.findIndex((r) => r.id === row.id);
            if (at >= 0) { this.state.rows[at] = fresh; }
        };
        let refused = "";
        const ok = await this.props.run(async () => {
            try {
                put(await saveKindCell(this.orm, row, key, value));
            } catch (error) {
                refused = refusal(error, _t("That could not be saved."));
                return false;
            }
        });
        if (refused) { return refused; }
        if (ok) {
            this.props.studio.toast(_t("%s saved", row.name), { kind: "ok", action: { label: _t("Undo"), icon: "undo",
                run: () => this.props.run(async () => {
                    const now = this.state.rows.find((r) => r.id === row.id) || row;
                    put(await saveKindCell(this.orm, now, key, before, was));
                }) } });
        }
        return true;
    }
    get listWords() { return { empty: _t("No kind of leave is switched on yet. Switch one on in step 1.") }; }

    // ------------------------------------------------------------ the policies
    policyLine(policy) {
        const people = policy.people === 1 ? _t("1 person") : _t("%s people", policy.people);
        return policy.country ? `${policy.country} · ${people}` : people;
    }
    openPolicy(policy) { return this.action.doAction(POLICY_STUDIO, { additionalContext: { pb_lp_edition: policy.id } }); }
    openPolicies() { return this.action.doAction(POLICIES); }
}
