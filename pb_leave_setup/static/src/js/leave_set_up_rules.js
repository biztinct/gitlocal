/** @odoo-module **/
/**
 * LEAVEUNIFY — step 3 of Leave set-up, "Rules and requests".
 *
 * The rules of each leave policy now sit on Leave set-up, so nobody jumps to
 * another screen to see them:
 *
 * - "How people ask for leave": one row per leave policy, changed in place.
 *   Online (people ask in Payobook and their approvers say yes on screen) or
 *   with the manager's email and a signed form. A live policy is never
 *   rewritten: the change starts on a day the person picks (tomorrow or
 *   later). The full rules of a policy open from the same row.
 * - "Requests that need attention": leave that was approved but never
 *   recorded, or that nobody was asked about, each with the one button that
 *   fixes it, in plain words.
 *
 * R1 — no `t-as` variable is named lt/gt/lte/gte/and/or/not/in.
 * R2 — icons are the shell's cached markup (`gsIcon`).
 * R3 — every sentence is a `_t()` literal or comes from the server translated.
 */
import { Component, onWillStart, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { MODEL, refusal } from "./leave_set_up_board";

const POLICY_STUDIO = "pb_leave_setup.action_pb_leave_policy_studio";

function tomorrow(today) {
    const d = today ? new Date(`${today}T00:00:00`) : new Date();
    d.setDate(d.getDate() + 1);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export class LsRules extends Component {
    static template = "pb_leave_setup.LsRules";
    static props = ["data", "studio", "run", "onCount?"];
    icon = gsIcon;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            asking: null, attention: null, failed: false, loaded: false,
            edit: 0, online: true, start: "", agreed: "", err: "", busy: "",
        });
        onWillStart(() => this.load());
    }

    get d() { return this.props.data; }
    async load() {
        try {
            const [asking, attention] = await Promise.all([
                this.orm.silent.call(MODEL, "get_asking", []),
                this.orm.silent.call(MODEL, "get_attention", []),
            ]);
            this.state.asking = asking;
            this.state.attention = attention;
            this.state.failed = false;
            this.props.onCount?.(attention.count);
        } catch {
            this.state.failed = true;
        } finally {
            this.state.loaded = true;
        }
    }

    // ------------------------------------------------------------ words
    askWords(row) { return row.online ? _t("Online") : _t("Email and signed form"); }
    askLine(row) {
        return row.online
            ? _t("People ask in Payobook. Their approvers say yes on screen. Nothing else is needed.")
            : _t("The manager's email and a signed leave form are needed before leave is recorded.");
    }
    periodWords(row) {
        if (!row.live) { return _t("Starts %s", row.from); }
        return row.to ? _t("In use until %s", row.to) : _t("In use now");
    }
    peopleWords(row) { return row.people === 1 ? _t("1 person") : _t("%s people", row.people); }
    agreedWords(row) { return row.online && row.agreed_by ? _t("Agreed by: %s", row.agreed_by) : ""; }
    get choices() {
        return [
            { value: true, title: _t("Online"), line: _t("People ask in Payobook. Their approvers say yes on screen.") },
            { value: false, title: _t("Email and signed form"), line: _t("HR also keeps the manager's email and a signed leave form.") },
        ];
    }
    get labels() {
        return {
            start: _t("From which day?"),
            startHint: _t("Leave that starts on or after this day follows the new way. Leave before it keeps today's rules."),
            agreed: _t("Who agreed to this?"),
            agreedHint: _t("For example: the HR head, by email on 13 December."),
        };
    }
    get rows() { return this.state.asking?.policies || []; }
    get canChange() { return Boolean(this.state.asking?.can_change); }
    get fixes() { return this.state.attention?.rows || []; }
    get canFix() { return Boolean(this.state.attention?.can_fix); }
    whenWords(row) {
        const days = row.days === 1 ? _t("1 day") : _t("%s days", row.days);
        const when = row.start === row.end ? row.start : _t("%(start)s to %(end)s", { start: row.start, end: row.end });
        return `${when} · ${days}`;
    }
    approvedWords(row) { return row.approved_by.length ? _t("Approved by %s", row.approved_by.join(", ")) : ""; }

    get cutoffs() {
        const dates = this.rows.filter(r => r.online).map(r => r.from);
        if (this.state.asking.earlier) dates.push(this.state.asking.earlier);
        return [...new Set(dates)].sort();
    }
    async changeCutoff(ev) {
        const date = ev.target.value || false;
        const old = this.state.asking.earlier || false;
        ev.target.value = old || "";
        if (this.state.busy || old === date) return;
        const company = this.d.company;
        if (!await this.props.studio.confirm({title: company.name,
            line: date ? _t("Accept online approval for leave starting before %s?", date)
                : _t("Use the original document rules again?"),
            ok: _t("Save"), safe: "cancel"})) return;
        this.state.busy = "cutoff";
        try {
            await this.props.run(async () => {
                this.state.asking = await this.orm.call(MODEL, "set_online_before", [company.id, date, old]);
            });
        } finally { this.state.busy = ""; }
    }

    // ------------------------------------------------------------ how people ask
    open(row) {
        this.state.edit = row.id;
        this.state.online = !row.online;
        this.state.start = tomorrow(this.state.asking.today);
        this.state.agreed = "";
        this.state.err = "";
    }
    close() { this.state.edit = 0; this.state.err = ""; }
    pick(value) { this.state.online = value; this.state.err = ""; }
    setStart(ev) { this.state.start = ev.target.value; this.state.err = ""; }
    setAgreed(ev) { this.state.agreed = ev.target.value; this.state.err = ""; }
    async save(row) {
        if (this.state.online && !this.state.agreed.trim()) {
            this.state.err = _t("Say who agreed that people ask online.");
            return;
        }
        this.state.busy = "ask:" + row.id;
        let refused = "";
        const ok = await this.props.run(async () => {
            try {
                this.state.asking = await this.orm.call(MODEL, "set_policy_asking",
                    [row.id, this.state.online, this.state.start, this.state.agreed]);
            } catch (error) {
                refused = refusal(error, _t("That could not be saved."));
                return false;
            }
        }, { reload: false });
        this.state.busy = "";
        if (refused) { this.state.err = refused; return; }
        if (ok) {
            const start = this.state.start;
            this.state.edit = 0;
            this.props.studio.toast(_t("Saved. It starts on %s.", start), { kind: "ok" });
            await this.load();
        }
    }
    openPolicy(row) {
        return this.action.doAction(POLICY_STUDIO, { additionalContext: { pb_lp_edition: row.id } });
    }

    // ------------------------------------------------------------ fixing requests
    async fix(row) {
        const sure = await this.props.studio.confirm({
            title: row.action, line: row.after, ok: row.action, cancel: _t("Cancel"), safe: "cancel",
        });
        if (!sure) { return; }
        this.state.busy = row.key;
        let refused = "";
        const ok = await this.props.run(async () => {
            try {
                this.state.attention = await this.orm.call(MODEL, "fix_request", [row.key]);
            } catch (error) {
                refused = refusal(error, _t("That could not be done just now."));
                return false;
            }
        }, { reload: false });
        this.state.busy = "";
        if (refused) {
            this.props.studio.toast(refused, { kind: "error" });
            await this.load();
            return;
        }
        if (ok) {
            this.props.onCount?.(this.state.attention.count);
            this.props.studio.toast(_t("Done: %s", row.person), { kind: "ok" });
        }
    }
}
