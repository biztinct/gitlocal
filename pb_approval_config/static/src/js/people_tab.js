/** @odoo-module **/
/**
 * People & backups — who fills each responsibility, where.
 *
 * THE GRID IS THE WHOLE SCREEN. Responsibilities down the side, the parts of
 * the business across the top, and in every cell exactly one of four honest
 * answers: a named person, a group of people, "covered by the company-wide
 * person" where the responsibility allows that, or a gap in rose with the one
 * button that mends it. There is deliberately no fifth answer — no "anybody in
 * HR", no "the first match", nothing the engine would have had to guess.
 *
 * A GAP IS NOT A WARNING, IT IS A PLACE REQUESTS CANNOT COME FROM. So it is
 * said at the top, in a bar that names the seats, before anybody scrolls.
 *
 * FILLING A SEAT GRANTS NOBODY ANYTHING. The picker offers people who cannot
 * yet open this kind of request, marks them "Needs permission" and says where
 * that is given — because hiding them would leave the reader unable to finish
 * the job and unable to see why.
 *
 * HAND-OVERS ARE TIME-BOXED AND END BY THEMSELVES. Every card in the inbox says
 * "covering for", and the decision is recorded under both names.
 */
import { Component, onWillStart, useEffect, useRef, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { day, initials } from "@pb_approval_config/js/sentence";

// GROUPINGS P2 — the grouping the grid was last split by, kept for this
// browser tab's session only (no stored field: ledger P2 §3.3).
const GROUPING_MEMORY = "pbam.people.grouping";

function rememberedGrouping() {
    try {
        return Number(window.sessionStorage.getItem(GROUPING_MEMORY) || 0);
    } catch {
        return 0;
    }
}

function rememberGrouping(id) {
    try {
        window.sessionStorage.setItem(GROUPING_MEMORY, String(id || 0));
    } catch {
        // private window or blocked storage: the default grouping is fine
    }
}

export class PeopleTab extends Component {
    static template = "pb_approval_config.PeopleTab";
    static props = {
        companyId: { type: Number, optional: true },
        focus: { type: Object, optional: true },
    };

    setup() {
        this.ic = ic;
        this.initials = initials;
        this.day = day;
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");

        this.state = useState({
            loading: true,
            failed: "",
            data: null,
            assign: null,
            candidates: [],
            search: "",
            handover: null,
            busy: false,
        });

        this.gridRef = useRef("responsibilities");
        this.scroll = useState({ position: 0, max: 0 });
        useEffect((grid) => {
            if (!grid) {
                return;
            }
            const observer = new ResizeObserver(() => this.readScroll());
            observer.observe(grid);
            observer.observe(grid.firstElementChild);
            this.readScroll();
            return () => observer.disconnect();
        }, () => [this.gridRef.el]);

        onWillStart(async () => {
            await this.load();
            const focus = this.props.focus;
            if (focus && focus.role_key) {
                this.openAssign(focus.role_key, focus.scope_key || "");
            }
        });
    }

    readScroll() {
        const grid = this.gridRef.el;
        if (grid) {
            const max = Math.max(0, grid.scrollWidth - grid.clientWidth);
            const offset = getComputedStyle(grid).direction === "rtl" ? max : 0;
            this.scroll.max = max;
            this.scroll.position = Math.max(0, Math.min(max, Math.round(grid.scrollLeft + offset)));
        }
    }

    scrollToPosition(position) {
        const grid = this.gridRef.el;
        const offset = getComputedStyle(grid).direction === "rtl" ? this.scroll.max : 0;
        grid.scrollLeft = position - offset;
        this.readScroll();
    }

    pageAcross(direction) {
        this.scrollToPosition(this.scroll.position + direction * this.gridRef.el.clientWidth * 0.8);
    }

    async load(options = {}) {
        // A grouping switch keeps the screen up while the new columns load.
        this.state.loading = !options.quiet;
        this.state.failed = "";
        try {
            // A screen opened on one seat (the Matrix's "fix this gap")
            // starts on the built-in grouping, whose columns carry that
            // seat's key; otherwise the last grouping chosen in this tab.
            const focused = Boolean(this.props.focus && this.props.focus.scope_key);
            // GROUPINGS P3: a route's "Name the people" / a unit's seat says
            // which grouping to open on
            const wanted = Number((this.props.focus || {}).grouping_id || 0);
            if (!this.state.data && wanted) {
                rememberGrouping(wanted);
            }
            const grouping = this.state.data ? this.state.data.grouping_id
                : (wanted || (focused ? 0 : rememberedGrouping()));
            // The keyword travels only when a grouping was chosen, so the
            // call with the feature off is the call it always was.
            this.state.data = await this.orm.call(
                "pb.approval.matrix", "get_people",
                [this.props.companyId || false],
                grouping ? { grouping_id: grouping } : {});
        } catch (error) {
            this.state.failed = (error.data && error.data.message)
                || _t("This could not be read.");
        } finally {
            this.state.loading = false;
        }
    }

    get data() { return this.state.data || { roles: [], scopes: [], gaps: [] }; }
    get gaps() { return this.data.gaps || []; }

    // ------------------------------------------------- GROUPINGS P2: split by
    get groupingsOn() { return Boolean(this.data.groupings_on); }
    get groupings() { return this.data.groupings || []; }
    get otherGaps() { return this.data.other_gaps || []; }
    get shownGrouping() {
        return this.groupings.find((one) => one.id === this.data.grouping_id)
            || this.groupings[0] || null;
    }

    async showGrouping(id) {
        if (!this.state.data || id === this.state.data.grouping_id) {
            return;
        }
        rememberGrouping(id);
        this.state.data.grouping_id = id;
        await this.load({ quiet: true });
        const grid = this.gridRef.el;
        if (grid) {
            grid.scrollLeft = 0;
            this.readScroll();
        }
    }

    otherGapLabel(other) {
        return _t("%(n)s more in %(name)s", { n: other.count, name: other.name });
    }

    newGrouping() {
        this.action.doAction("pb_group.action_pb_grouping_studio");
    }

    /** The small "Time off · by country of work" chips under a role. */
    usedChips(role) {
        const shown = this.shownGrouping;
        const here = [];
        const whole = [];
        for (const use of role.used_by || []) {
            if (use.scope === "company") {
                whole.push(use.name);
            } else if (shown && ((use.scope === "grouping" && use.grouping_id === shown.id)
                                 || (use.scope === "area" && shown.main))) {
                here.push(use.name);
            }
        }
        const names = (list) => {
            const unique = [...new Set(list)];
            return unique.slice(0, 2).join(", ")
                + (unique.length > 2 ? ` +${unique.length - 2}` : "");
        };
        const chips = [];
        if (here.length) {
            chips.push({
                key: "here", tone: "pbam-ok",
                text: _t("%(routes)s · by %(field)s", {
                    routes: names(here),
                    field: (shown.field_label || "").toLowerCase(),
                }),
            });
        }
        if (whole.length) {
            chips.push({
                key: "whole", tone: "pbam-muted",
                text: _t("%(routes)s · whole company", { routes: names(whole) }),
            });
        }
        return chips;
    }

    // ---------------------------------------------------------- the drawer
    async openAssign(roleKey, scopeKey) {
        const role = (this.data.roles || []).find((one) => one.key === roleKey);
        const scope = (this.data.scopes || [])
            .find((one) => one.key === (scopeKey || ""));
        // APPROVALS P8 — a group opens with its people already ticked, so
        // adding one more is one tick rather than picking everybody again.
        const cell = role && (role.cells || [])
            .find((one) => one.scope_key === (scopeKey || ""));
        const pool = Boolean(role && role.pool);
        this.state.assign = {
            roleKey,
            roleName: role ? role.name : roleKey,
            pool,
            scopeKey: scopeKey || "",
            scopeLabel: scope ? scope.label : this.data.company_name,
            picked: pool && cell && cell.state === "pool"
                ? [...(cell.pool_ids || [])] : [],
            backup: 0,
        };
        this.state.search = "";
        await this.loadCandidates();
    }

    closeAssign() { this.state.assign = null; }

    async loadCandidates() {
        const args = [this.state.search, this.state.assign.roleKey,
                      this.props.companyId || false, false];
        if (this.groupingsOn && this.state.assign.scopeKey) {
            // GROUPINGS P2 — people who work in the unit come first
            args.push(this.state.assign.scopeKey);
        }
        this.state.candidates = await this.orm.call(
            "pb.approval.matrix", "user_options", args);
    }

    async onSearch(ev) {
        this.state.search = ev.target.value;
        await this.loadCandidates();
    }

    pick(id) {
        const assign = this.state.assign;
        if (assign.pool) {
            assign.picked = assign.picked.includes(id)
                ? assign.picked.filter((one) => one !== id)
                : assign.picked.concat(id);
        } else {
            assign.picked = [id];
        }
    }

    setBackup(ev) {
        this.state.assign.backup = Number(ev.target.value || 0);
    }

    get canAssign() {
        return Boolean(this.state.assign
                       && this.state.assign.picked.length);
    }

    async saveAssign() {
        const assign = this.state.assign;
        this.state.busy = true;
        try {
            const saved = await this.orm.call(
                "pb.approval.matrix", "set_responsibility",
                [this.data.company_id, assign.roleKey, assign.scopeKey,
                 assign.picked[0], assign.backup || false, false, "",
                 assign.pool ? assign.picked : []]);
            this.state.assign = null;
            await this.load();
            const added = (saved && saved.added_to_waiting) || 0;
            this.notif.add(
                added
                    ? _t("Saved. The people you added can also decide what is already waiting for this group.")
                    : _t("Saved. New requests use this; anything already under way keeps the people it was given."),
                { type: "success" });
        } catch (error) {
            this.notif.add(
                (error.data && error.data.message)
                || _t("That person could not be given this responsibility."),
                { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    async clear(roleKey, scopeKey) {
        try {
            await this.orm.call(
                "pb.approval.matrix", "clear_responsibility",
                [this.data.company_id, roleKey, scopeKey || ""]);
            await this.load();
            this.notif.add(
                _t("Left empty. Requests from there will say so rather than go to the wrong person."),
                { type: "warning" });
        } catch (error) {
            this.notif.add(
                (error.data && error.data.message)
                || _t("That could not be changed."), { type: "danger" });
        }
    }

    // ------------------------------------------------------- the hand-overs
    async openHandover() {
        this.state.handover = {
            principal: 0, delegate: 0, from: "", to: "", reason: "",
        };
        this.state.search = "";
        this.state.candidates = await this.orm.call(
            "pb.approval.matrix", "user_options",
            ["", false, this.props.companyId || false, false]);
    }

    closeHandover() { this.state.handover = null; }

    setHandover(field, ev) {
        const value = ["principal", "delegate"].includes(field)
            ? Number(ev.target.value || 0) : ev.target.value;
        this.state.handover[field] = value;
    }

    get canHandover() {
        const held = this.state.handover;
        return Boolean(held && held.delegate && held.from && held.to
                       && held.reason.trim().length > 2
                       && held.delegate !== held.principal);
    }

    async saveHandover() {
        const held = this.state.handover;
        this.state.busy = true;
        try {
            await this.orm.call("pb.approval.matrix", "set_delegation", [{
                company_id: this.data.company_id,
                principal_user_id: held.principal || false,
                delegate_user_id: held.delegate,
                date_from: held.from,
                date_to: held.to,
                reason: held.reason,
            }]);
            this.state.handover = null;
            await this.load();
            this.notif.add(_t("Cover arranged. It ends by itself."),
                           { type: "success" });
        } catch (error) {
            this.notif.add(
                (error.data && error.data.message)
                || _t("That cover could not be arranged."),
                { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    async endHandover(id) {
        try {
            await this.orm.call("pb.approval.matrix", "end_delegation", [id]);
            await this.load();
            this.notif.add(_t("Stopped. They keep their own seats again."),
                           { type: "info" });
        } catch (error) {
            this.notif.add(
                (error.data && error.data.message)
                || _t("That could not be stopped."), { type: "danger" });
        }
    }
}
