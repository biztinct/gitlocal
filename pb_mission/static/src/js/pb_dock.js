/** @odoo-module **/
/**
 * <WfDock/> — the Needs-you dock (P3b §3.2), mockup B's right column.
 *
 * The five-inbox problem dissolves here. Overtime requests, business trips,
 * attendance corrections and time off are four different models with four
 * different approval chains and, until now, four different screens to remember
 * to visit. The dock is the same queue `pb.team` has always built, mounted
 * ONCE beside every lens: whatever you came to Workforce to do, the things
 * waiting for you are on the right of it.
 *
 * Three rules this component is built around:
 *
 *   W21/W21.1 — MOUNT HOOKS READ, CLICK HANDLERS WRITE. `onWillStart` and the
 *   60-second poll call `get_team_data`, which cannot write anything. Every
 *   approve and every refuse is reachable only from a `t-on-click`. This is the
 *   rule that makes it SAFE for an always-mounted, always-polling surface to
 *   carry approve buttons at all: P1a's 591 junk corrections came from a
 *   mount-time write on a surface nobody was even clicking.
 *
 *   W12 — the dock never decides anything itself. Every act goes through
 *   `pb.team.act`, which calls the target model's OWN gated method AS THE REAL
 *   USER. A tier this user lacks is refused BY THE MODEL and the dock quotes
 *   its words. There is no sudo anywhere on this path and no `state` write.
 *
 *   W37 — no z-index. The dock is a flex sibling of the canvas, so a lens's
 *   `position: fixed` modal still resolves against the ROOT stacking context.
 *
 * The hovercard is deliberately RPC-free (§3.4): everything on it — name, job,
 * source, when — is already in the payload the dock has. A hover that fires a
 * request is a hover that fires forty of them while you read the list.
 */
import {
    Component, useState, onWillStart, onWillUnmount,
} from "@odoo/owl";
import { useBus, useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
// The same "Tue 15 Sept, 07:20" the inbox card shows, in the reader's own
// time. The server hands the dock a plain UTC stamp; printing it as it comes
// put "2026-09-14 21:20:04" on the dock beside a card that said "07:20".
import { when } from "@pb_approval_config/js/sentence";

// The dock reads the one approvals inbox. It used to read a queue of its own
// that knew four kinds of request by name; the same request can now only be
// described one way, so the dock and the screen beside it can never disagree.
const MODEL = "pb.approval.inbox";
const DOCK_KEY = "pbwf.dock.v1";
const POLL_MS = 60000;
/** Below this the canvas cannot spare 268px, so the dock starts as a strip. */
const NARROW = 1280;

/**
 * Source → identity. The tones are P0's semantic map, promoted from the pbim
 * palette and used nowhere else in the shell: amber overtime (the Overtime
 * Desk's own promoted identity), indigo trips (the brand primary), blue
 * corrections, green leave (the canonical promoted-green scale). No hex here —
 * `tone` only ever becomes a class name (W1).
 */
const SOURCES = [
    { key: "ot", icon: "zap", tone: "ot", label: _t("Overtime") },
    { key: "trip", icon: "plane", tone: "trip", label: _t("Trips") },
    { key: "correction", icon: "fileText", tone: "correction", label: _t("Attendance") },
    { key: "leave", icon: "umbrella", tone: "leave", label: _t("Time off") },
    // Everything else people ask for — equipment, a trip advance, a bank
    // account, a rise, a resignation. The dock stopped being a list of four
    // things somebody had to remember to add to.
    { key: "other", icon: "inbox", tone: "other", label: _t("Other requests") },
];
const SOURCE_BY_KEY = Object.fromEntries(SOURCES.map((s) => [s.key, s]));

export class WfDock extends Component {
    static template = "pb_mission.WfDock";
    static props = {
        // a card's employee is a door (W5) — the shell decides what opens
        onOpenPerson: { type: Function },
        // "+N more" and "Open full queue →" — the shell raises the Approvals lens
        onOpenQueue: { type: Function },
    };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.when = when;

        this.state = useState({
            loading: true,
            data: null,
            failed: false,
            // "team" | "org" — only offered when the SERVER says can_org
            scope: "team",
            collapsed: this._restoreCollapsed(),
            busy: {},          // "model:id" → true while an act is in flight
            removed: {},       // optimistic removal after a successful act
            refuseFor: null,   // "model:id" whose required-note box is open
            refuseNote: "",
            hover: null,       // "model:id" whose hovercard is showing
            hoverAt: { top: 0, right: 0 },
            batching: false,   // the clean batch is in flight (P4 WP-6)
        });

        // READ ONLY (W21). `get_team_data` has no write path in it at all, which
        // is exactly why an always-mounted surface may call it on mount.
        this._loadId = 0;
        onWillStart(() => this.load());
        useBus(this.env.bus, "pb:approvals-changed", () => this.load(true));

        // Ambient means ambient: the queue ages while you work in a lens. The
        // poll is the same pure read, skipped when the tab is hidden so a
        // forgotten background tab is not a standing query every minute.
        this._poll = window.setInterval(() => {
            if (!document.hidden && !this.state.loading) { this.load(true); }
        }, POLL_MS);
        onWillUnmount(() => window.clearInterval(this._poll));
    }

    ic(n, s = 14) { return ic(n, s); }

    // ------------------------------------------------------------------ data
    /**
     * @param {boolean} quiet - a poll must not flash the loader over a list the
     *   officer is reading, and must not clear the note box they are typing in.
     */
    async load(quiet = false) {
        // A poll started before an approval must not restore the old queue.
        const loadId = ++this._loadId;
        if (!quiet) { this.state.loading = true; }
        try {
            const data = await this.orm.call(MODEL, "get_team_data", [], {
                recursive: true,
                scope: this.state.scope,
                // the dock renders a queue, never a roster — see pb.team's
                // docstring for why org scope would otherwise walk 4 500 people
                // four times a minute
                queues_only: true,
            });
            if (loadId !== this._loadId) { return; }
            this.state.data = data;
            this.state.failed = false;
            if (quiet) {
                // A poll must not clear an optimistic removal the officer can
                // still see — but a key whose row the SERVER has stopped
                // sending has done its job, and keeping it would make `total`
                // subtract the same approval twice (found live, P3b).
                this._pruneRemoved();
            } else {
                this.state.removed = {};
            }
        } catch (e) {
            if (loadId !== this._loadId) { return; }
            // W40: a catch may narrow a feature only for the reason it was
            // written for. This one records the failure and SAYS so on the
            // surface; it never silently retires the dock.
            this.state.failed = true;
            console.warn("pb_mission: the dock could not load its queue", e);
        } finally {
            if (loadId === this._loadId) { this.state.loading = false; }
        }
    }

    key(it) { return `${it.model}:${it.res_id}`; }

    /** Drop removal keys the server no longer lists — see `load(quiet)`. */
    _pruneRemoved() {
        const live = new Set(
            (((this.state.data || {}).queues || {}).items || [])
                .map((it) => this.key(it)));
        for (const k of Object.keys(this.state.removed)) {
            if (!live.has(k)) { delete this.state.removed[k]; }
        }
    }

    get items() {
        const items = (this.state.data && this.state.data.queues
                       && this.state.data.queues.items) || [];
        return items.filter((it) => !this.state.removed[this.key(it)]);
    }

    get counts() {
        return (this.state.data && this.state.data.queues
                && this.state.data.queues.counts) || {};
    }

    get hasMore() {
        return (this.state.data && this.state.data.queues
                && this.state.data.queues.has_more) || {};
    }

    /**
     * The header number is the SERVER's true total (a search_count), minus the
     * rows this session has cleared but the server has not caught up with yet.
     * The list is capped at 20 per source, so counting the rows on screen would
     * report a shrinking backlog as the real one grew past the cap.
     *
     * Subtracting `removed` WHOLESALE was wrong, and it was wrong for exactly
     * one refresh cycle — long enough to be a live bug, short enough to look
     * like a rendering glitch (found in P3b's own validation run: approve one
     * of five and the header said 3). The re-read that follows every act drops
     * the approved row from `items` AND from `total`, so the optimistic
     * subtraction has to stop applying at the same moment. Counting only the
     * removals still present in the payload is self-correcting: it needs no
     * ordering between the act, the reload and the render.
     */
    get total() {
        const q = (this.state.data && this.state.data.queues) || {};
        const pending = (q.items || [])
            .filter((it) => this.state.removed[this.key(it)]).length;
        return Math.max(0, (q.total || 0) - pending);
    }

    get canOrg() { return !!(this.state.data && this.state.data.can_org); }

    /** WF2 P4b (D20): workflow tasks waiting for me — one line, no cards.
     *  The count is the inbox's own (`queues.tasks`), read in the same call. */
    get taskCount() {
        return Number((this.state.data && this.state.data.queues && this.state.data.queues.tasks) || 0);
    }

    get showEmpty() {
        return !this.state.loading && !this.state.failed && !this.items.length
            && !this.total && !this.taskCount;
    }

    get approveOvertimeLabel() {
        const n = this.cleanItems.length;
        return n === 1 ? _t("Approve 1 overtime request") : _t("Approve %s overtime requests", n);
    }

    get dockTitle() { return _t("Needs you · %s", this.total); }
    get taskTitle() {
        return this.taskCount === 1 ? _t("1 task for you. Open Approvals.")
            : _t("%s tasks for you. Open Approvals.", this.taskCount);
    }
    approveTitle(it) { return _t("Approve · %s", it.employee.name); }
    refuseTitle(it) { return _t("Refuse · %s", it.employee.name); }

    get hasTeam() { return !!(this.state.data && this.state.data.has_team); }

    /** Cards grouped by source, in the semantic order, with the cut marker. */
    get groups() {
        const by = {};
        for (const it of this.items) {
            (by[it.source] = by[it.source] || []).push(it);
        }
        const out = [];
        for (const s of SOURCES) {
            const rows = by[s.key];
            if (!rows || !rows.length) { continue; }
            const total = this.counts[s.key] || rows.length;
            out.push({
                key: s.key,
                label: s.label,
                rows,
                // "+N more" counts what is NOT on screen, from the true total
                more: this.hasMore[s.key] ? Math.max(0, total - rows.length) : 0,
            });
        }
        return out;
    }

    /**
     * The clean batch (P4 §3.7) — mockup B's dock footer.
     *
     * `is_clean` is the SERVER's verdict, computed in `pb.team._ot_clean_map`
     * from three conditions (the request still says what the grid entered,
     * there is ceiling headroom, the day is not locked) and fail-closed on any
     * read it could not make. Nothing here re-derives it: a client that decided
     * for itself which requests are clean would be a client that can be told to
     * approve anything.
     *
     * Only OVERTIME participates in v1, and the copy says so out loud — a
     * button labelled "approve all clean" over a queue containing trips, leaves
     * and corrections would promise something it does not do.
     */
    get cleanItems() {
        return this.items.filter(
            (it) => it.is_clean && !this.state.busy[this.key(it)]);
    }

    /**
     * Loop `pb.team.act` SEQUENTIALLY, as the real user (W12).
     *
     * Sequential rather than parallel for two reasons that are both about
     * truth: each approve re-splits the OT against the ceiling allowance at
     * approval time (`action_approve` recomputes it), so twenty simultaneous
     * approvals would each be splitting against a stale allowance; and stopping
     * on the first refusal is only meaningful if there IS a first.
     *
     * A partial result is reported as a partial result. The reload afterwards
     * is not optional — the rest of the queue has moved.
     */
    async approveAllClean() {
        if (this.state.batching) { return; }
        const todo = this.cleanItems;
        if (!todo.length) { return; }
        this.state.batching = true;
        let done = 0;
        let refused = false;
        let failure = "";
        try {
            for (const it of todo) {
                let res;
                try {
                    res = await this.orm.call(MODEL, "act", [
                        it.model, it.res_id, "approve",
                    ]);
                } catch (e) {
                    failure = (e && e.data && e.data.message) || (e && e.message)
                        || _t("Something went wrong.");
                    break;
                }
                if (!res || !res.ok) {
                    failure = (res && res.error)
                        || _t("The request could not be processed.");
                    break;
                }
                // A server guard may refuse the RECORD while the call itself
                // succeeded — that is not an approval and must not be counted
                // as one (the `_afterAct` distinction, kept identical).
                if (res.state === "refused") {
                    refused = true;
                    failure = _t("Refused by a server guard · %s",
                                 it.employee.name);
                    break;
                }
                this.state.removed[this.key(it)] = true;
                done += 1;
            }
        } finally {
            this.state.batching = false;
        }
        if (failure) {
            this.notif.add(
                done
                    ? _t("%(n)s approved, then stopped: %(why)s",
                         { n: done, why: failure })
                    : failure,
                { type: "warning", title: _t("Partly done") });
        } else {
            this.notif.add(
                done === 1 ? _t("1 clean overtime approved")
                    : _t("%s clean overtime requests approved", done),
                { type: "success" });
        }
        if (done || refused) {
            this.env.bus.trigger("pb:approvals-changed", { from: "dock" });
        } else {
            await this.load(true);
        }
    }

    sourceIcon(source) {
        const s = SOURCE_BY_KEY[source];
        return ic(s ? s.icon : "inbox", 11);
    }

    sourceTone(source) {
        const s = SOURCE_BY_KEY[source];
        return s ? s.tone : "slate";
    }

    sourceLabel(source) {
        const s = SOURCE_BY_KEY[source];
        return s ? s.label : source;
    }

    /** "today" · "2d" · "11d" — the age is why a queue is a problem. */
    ageLabel(it) {
        const n = it.age || 0;
        return n <= 0 ? _t("today") : _t("%sd", n);
    }

    /** Three days is the point at which a pending request is a complaint. */
    ageTone(it) { return (it.age || 0) >= 3 ? "old" : ""; }

    // ---------------------------------------------------------------- scope
    async setScope(scope) {
        if (this.state.scope === scope) { return; }
        // Belt and braces on top of the server gate: never SEND a scope the
        // payload says this user does not have.
        if (scope === "org" && !this.canOrg) { return; }
        this.state.scope = scope;
        this.state.removed = {};
        this.state.refuseFor = null;
        await this.load();
    }

    // ------------------------------------------------------------- collapse
    _restoreCollapsed() {
        try {
            const raw = window.localStorage.getItem(DOCK_KEY);
            if (raw) {
                const v = JSON.parse(raw);
                if (typeof v.collapsed === "boolean") { return v.collapsed; }
            }
        } catch { /* private mode, or somebody's hand-edited JSON */ }
        // No stored preference: on a laptop the canvas cannot spare 268px, so
        // the dock arrives as a badge strip and expands on one click.
        return window.innerWidth < NARROW;
    }

    toggleCollapsed() {
        this.state.collapsed = !this.state.collapsed;
        this.state.refuseFor = null;
        this.state.hover = null;
        try {
            window.localStorage.setItem(
                DOCK_KEY, JSON.stringify({ collapsed: this.state.collapsed }));
        } catch { /* private mode */ }
    }

    /** The strip's per-source dots — same order, same tones, just the numbers. */
    get stripCounts() {
        return SOURCES
            .map((s) => ({ key: s.key, tone: s.tone, label: s.label,
                           n: this.counts[s.key] || 0 }))
            .filter((s) => s.n > 0);
    }

    // ------------------------------------------------------------ hovercard
    /**
     * Pure presentation off data already in hand (§3.4) — no RPC, no endpoint.
     *
     * `position: fixed` with a measured origin, not an absolute child of the
     * card: the dock body is a `overflow-y: auto` scroller, and per CSS Overflow
     * that also makes it a horizontal clipper — an absolutely-positioned
     * hovercard would be sliced off at the dock's left edge and look like a
     * rendering bug (the same geometry lesson as W34). Fixed positioning escapes
     * every ancestor's overflow, and the shell creates no transform/filter
     * context that would break it.
     *
     * The card is `pointer-events: none`: the pointer must never be able to
     * land ON it, because the 8px gap between it and the row would then make it
     * flicker. The DOOR is the card's own identity row, which is a real button;
     * the hovercard's last line just names what that click does.
     */
    onCardEnter(it, ev) {
        const el = ev && ev.currentTarget;
        if (el && el.getBoundingClientRect) {
            const r = el.getBoundingClientRect();
            this.state.hoverAt = {
                // clamp so a card near the bottom of a long queue still shows
                top: Math.max(8, Math.min(window.innerHeight - 150, r.top - 4)),
                right: Math.max(8, window.innerWidth - r.left + 10),
            };
        }
        this.state.hover = this.key(it);
    }

    onCardLeave(it) {
        if (this.state.hover === this.key(it)) { this.state.hover = null; }
    }

    hoverItem() {
        return this.items.find((it) => this.key(it) === this.state.hover) || null;
    }

    // ------------------------------------------------------------- the acts
    // Everything below is reachable ONLY from a click handler (W21.1).
    async approve(it) {
        const k = this.key(it);
        if (this.state.busy[k]) { return; }
        this.state.busy[k] = true;
        try {
            const res = await this.orm.call(MODEL, "act", [
                it.model, it.res_id, "approve",
            ]);
            this._afterAct(it, res, _t("Approved"));
        } catch (e) {
            this._error(e);
        } finally {
            delete this.state.busy[k];
        }
    }

    openRefuse(it) {
        this.state.refuseFor = this.key(it);
        this.state.refuseNote = "";
        this.state.hover = null;
    }

    cancelRefuse() {
        this.state.refuseFor = null;
        this.state.refuseNote = "";
    }

    onRefuseNote(ev) { this.state.refuseNote = ev.target.value; }

    /**
     * The note is REQUIRED here, unlike the Team cockpit's optional one —
     * but only on the two sources that actually KEEP it.
     *
     * `pb.business.trip.action_refuse_chain` and `hr.attendance.correction.
     * action_refuse` take a `note` and record it, and there it is the only
     * account the employee will ever get of why. `hr.overtime.request` and
     * `hr.leave` have no note parameter at all, so anything typed for them is
     * discarded on the way in — and a required field whose value is thrown away
     * is a control that lies about what it does. The server says which is which
     * (`takes_note` on each queue item, from the `act` whitelist itself, so the
     * two can never drift apart).
     */
    takesNote(it) { return !!it.takes_note; }

    notePlaceholder(it) {
        return this.takesNote(it)
            ? _t("Why is this refused? (required)")
            : _t("Reason (optional) — this request type does not store it");
    }

    canConfirmRefuse(it) {
        return !this.takesNote(it) || !!this.state.refuseNote.trim();
    }

    async confirmRefuse(it) {
        const k = this.key(it);
        if (this.state.busy[k] || !this.canConfirmRefuse(it)) { return; }
        this.state.busy[k] = true;
        try {
            const res = await this.orm.call(MODEL, "act", [
                it.model, it.res_id, "refuse", this.state.refuseNote.trim(),
            ]);
            this.state.refuseFor = null;
            this.state.refuseNote = "";
            this._afterAct(it, res, _t("Refused"));
        } catch (e) {
            this._error(e);
        } finally {
            delete this.state.busy[k];
        }
    }

    /**
     * `act` answers three different ways and they must not be conflated
     * (the Team cockpit's precedent, kept identical):
     *   ok + the record's own state changed  → cleared, success toast;
     *   ok but the MODEL refused the record (a young-worker guard on apply)
     *                                        → cleared, WARNING toast — never
     *                                          reported as approved;
     *   not ok                               → the model's own words, row kept.
     */
    _afterAct(it, res, okLabel) {
        if (res && res.ok && res.state === "refused" && okLabel !== _t("Refused")) {
            this.state.removed[this.key(it)] = true;
            this.notif.add(_t("Refused by a server guard · %s", it.employee.name),
                           { type: "warning", title: _t("Not applied") });
        } else if (res && res.ok) {
            this.state.removed[this.key(it)] = true;
            this.notif.add(`${okLabel} · ${it.employee.name}`, { type: "success" });
        } else {
            this.notif.add((res && res.error)
                || _t("The request could not be processed."),
                { type: "warning", title: _t("Not allowed") });
            return;     // the row stays; nothing changed, so nothing to refetch
        }
        // Both the dock and the open approval queue listen for this decision.
        this.env.bus.trigger("pb:approvals-changed", { from: "dock" });
    }

    _error(e) {
        const msg = (e && e.data && e.data.message) || (e && e.message)
            || _t("Something went wrong.");
        this.notif.add(msg, { type: "danger" });
    }

    // ----------------------------------------------------------- the doors
    openPerson(it) {
        this.state.hover = null;
        this.props.onOpenPerson(it.employee.id);
    }

    openQueue() { this.props.onOpenQueue(); }
}
