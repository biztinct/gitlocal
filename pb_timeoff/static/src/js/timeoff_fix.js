/** @odoo-module **/
/**
 * TIMEOFF2 P7 (owner ruling O13) — "Fix this": why a holiday cannot be added
 * yet, and what to do about it.
 *
 * Opened from a "Cannot be added yet" row of the catch-up review (TIME OFF ›
 * Holiday calendar) and from the Holidays screen's own writers ("Add a day",
 * "Paste a list", import publish) when the system refused the holiday. One
 * card per request that blocks it, in plain words, and three choices — each
 * a button that says what it does, nothing automatic:
 *   1. "Add <n> days to <name>'s balance" — P5's Add days (`change_balance`,
 *      the real user, stock's approval), reason prefilled and required;
 *   2. "Open the request" — the request in the card, refused with a reason
 *      through the queue's existing `act` path (or P3's "waiting for <name>,
 *      not for you");
 *   3. "Leave it for now" — closes; nothing changes.
 * After 1 or 2 it reads again; when nothing blocks the holiday any more it
 * says so and tells the caller (`onResolved(item)`) so the review row can be
 * ticked at once.
 */
import { Component, onMounted, onWillStart, onWillUnmount, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { LeaveChange } from "@pb_timeoff/js/leave_change";
import { ic } from "@pb_timeoff/js/pbto_icons";

const HMODEL = "pb.holidays";
const MODEL = "pb.timeoff";

function errText(e) {
    return (e && e.data && e.data.message) || (e && e.message) || _t("Something went wrong.");
}

/** The guided-fix payload a writer's refusal carries, or null. */
export function blockedPayload(e) {
    const ctx = e && e.data && e.data.context;
    return (ctx && ctx.pb_holiday_blocked) || null;
}

export class PbtoHolidayFix extends Component {
    static template = "pb_timeoff.HolidayFix";
    static components = { LeaveChange };
    static props = {
        // {country, calendarId, calendarIds?, key, name, label}
        target: { type: Object },
        // "review" (the catch-up review) | "writer" (Add a day, Paste, import)
        from: { type: String, optional: true },
        onClose: { type: Function },
        onResolved: { type: Function, optional: true },
    };
    static defaultProps = { from: "review" };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.ic = ic;
        this.state = useState({
            loading: true, error: "", data: null, busy: 0,
            reasons: {}, open: {}, notes: {}, told: false, approved: null,
        });
        this._seq = 0;
        this._onKey = (ev) => {
            // the page (or the shell) handles Escape first: listen on window,
            // capture phase (ledger G24)
            if (ev.key === "Escape" && !this.state.approved) {
                ev.stopPropagation();
                ev.preventDefault();
                this.close();
            }
        };
        onWillStart(() => this.load());
        onMounted(() => window.addEventListener("keydown", this._onKey, true));
        onWillUnmount(() => window.removeEventListener("keydown", this._onKey, true));
    }

    async load() {
        const seq = ++this._seq;
        const t = this.props.target;
        this.state.loading = true;
        this.state.error = "";
        try {
            const d = await this.orm.call(HMODEL, "catchup_blockers", [t.country, t.calendarId, t.key], {
                calendar_ids: t.calendarIds || [] });
            if (seq !== this._seq) { return; }
            for (const b of d.blockers || []) {
                const k = this.groupKey(b);
                if (this.state.reasons[k] === undefined) { this.state.reasons[k] = b.reason_default || ""; }
            }
            this.state.data = d;
            if (!d.blocked && !this.state.told) {
                this.state.told = true;
                if (this.props.onResolved) { this.props.onResolved(d.item || {}); }
            }
        } catch (e) {
            if (seq === this._seq) { this.state.error = errText(e); }
        } finally {
            if (seq === this._seq) { this.state.loading = false; }
        }
    }

    // ---------------------------------------------------------------- getters
    get d() { return this.state.data || {}; }
    get title() { return this.d.title || _t("Why %s cannot be added yet", this.props.target.name || ""); }
    get sub() { return (this.d.holiday || {}).label || this.props.target.label || ""; }
    get blockers() { return this.d.blockers || []; }
    get done() { return !!this.state.data && !this.d.blocked; }
    get doneHint() {
        return this.props.from === "writer"
            ? _t("Press the add button again to add it.")
            : _t("It is ticked in the review. Press Add the holidays to add it.");
    }
    groupKey(b) { return `${b.employee_id}:${b.kind_id}`; }
    initial(name) { return (name || "?").trim().charAt(0).toUpperCase(); }

    // ---------------------------------------------------------------- actions
    close() { this.props.onClose(); }
    onReason(b, ev) { this.state.reasons[this.groupKey(b)] = ev.target.value; }
    onNote(b, ev) { this.state.notes[b.leave_id] = ev.target.value; }
    toggleOpen(b) { this.state.open[b.leave_id] = !this.state.open[b.leave_id]; }

    async addDays(b) {
        if (this.state.busy) { return; }
        const reason = (this.state.reasons[this.groupKey(b)] || "").trim();
        if (!reason) {
            this.notif.add(_t("Write a reason for the change."), { type: "warning" });
            return;
        }
        this.state.busy = b.leave_id;
        try {
            // read again first: someone else may have fixed it meanwhile, and
            // days added then would be days nobody needed
            await this.load();
            const still = this.blockers.find((x) => x.leave_id === b.leave_id && x.short_by === b.short_by);
            if (!still) {
                this.notif.add(_t("This has changed since you opened it. Look again before adding days."),
                               { type: "warning" });
                return;
            }
            const res = await this.orm.call(MODEL, "change_balance",
                [b.employee_id, b.kind_id, "add", b.short_by, reason], { valid_from: b.valid_from });
            this.notif.add(res.message || _t("Days added."), { type: "success" });
            await this.load();
        } catch (e) {
            this.notif.add(errText(e), { type: "danger" });
        } finally {
            this.state.busy = 0;
        }
    }

    openApproved(b, action) {
        this.state.approved = { facts: b.change, name: b.employee, kind: b.kind, action };
    }
    closeApproved() { this.state.approved = null; }
    async approvedSaved(result) {
        this.closeApproved();
        this.env.bus.trigger("pb:leave-changed");
        this.notif.add(result.state === "cancel" ? _t("Leave cancelled.") : _t("Leave dates saved."), { type: "success" });
        if (!result.notified) {
            this.notif.add(_t("No email was queued. Please tell the employee."), { type: "warning" });
        }
        await this.load();
    }

    async refuse(b) {
        if (this.state.busy) { return; }
        const note = (this.state.notes[b.leave_id] || "").trim();
        if (!note) {
            this.notif.add(_t("A reason is required to refuse."), { type: "warning" });
            return;
        }
        this.state.busy = b.leave_id;
        try {
            await this.orm.call(MODEL, "act", [b.leave_id, "refuse"], { note });
            this.env.bus.trigger("pb:approvals-changed");
            this.notif.add(_t("Leave refused."), { type: "success" });
            await this.load();
        } catch (e) {
            this.notif.add(errText(e), { type: "danger" });
        } finally {
            this.state.busy = 0;
        }
    }
}
