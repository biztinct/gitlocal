/** @odoo-module **/
/**
 * `pb_hiring_board` — the Hiring lens on the Lifecycle hub.
 *
 * Journeys answers "what is running", New joiners "who is arriving", Exits
 * "who is leaving". This one comes BEFORE all of them in the story and so it
 * sits first on the rail: WHO ARE WE TRYING TO HIRE, AND WHAT IS STUCK.
 *
 * THE ORDER IS THE HERO. The board is not sorted by date; it is sorted by
 * what needs a person. Anything waiting on the reader's own signature comes
 * first, then anything over budget, then an open role with nobody recruiting
 * it, then the rest by age. A hiring board sorted newest-first hides the
 * request that has been stuck for a fortnight, which is the only one that
 * matters.
 *
 * THE DRAWER IS THE OTHER HALF. One request, everything about it: the money,
 * the advert versions, the adverts prepared per job board, the referrals, and
 * the candidates with the four screening answers inline. Every door it opens
 * is a server-built action, because a second opinion written in JavaScript
 * about what a person may do would only ever disagree with the one that
 * counts.
 *
 * WHAT THIS FILE DELIBERATELY DOES NOT DO: decide who may change anything.
 * `pb.hiring._require_recruit()` / `_require_write()` and the record rules are
 * the boundary; `state.canRecruit` and `state.canWrite` only decide whether a
 * control is OFFERED, because an offer the server would refuse is worse than
 * no offer. The two tiers are different work and not one permission: adverts,
 * job boards and screening are the RECRUITER's; agreeing, closing and filling
 * a role are the hiring MANAGER's.
 */
import { Component, markup, useState, onWillStart, onWillUpdateProps, useRef, useExternalListener, onWillUnmount } from "@odoo/owl";
import { CandidateApplications } from "./candidate_applications";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { useSortable } from "@web/core/utils/sortable_owl";
import { setPlaceSub } from "@pb_hub/js/hub_place";
import { useNavigationState } from "@pb_hub/js/navigation_state";
import { useFilterKit } from "@pb_filter_kit/js/filter_kit";
import { PbFilterLayout } from "@pb_filter_kit/js/filter_components";

/* =========================================================================
 * FILTER W3 — the shared filter panel on the four lists of this board.
 *
 * ONE kit, pointed at whichever list the tab shows (`kit.reconfigure` with
 * `ctx: {kind}` on a tab switch; ledger §3a). The server (`filters_w3.py`)
 * answers each kind with its own sections, views and saved-views key, so
 * every tab keeps its own filters: the kit remembers them per list for the
 * browser tab, and coming back to a list puts them back.
 *
 * The lists are paged on the server for the panel's state. Nothing here
 * filters a loaded array any more: the old selects, chips and the 300-row
 * window are gone, and every count beside a filter is a count of every
 * record the reader may see.
 * ========================================================================= */
export const KIT_TABS = ["roles", "interviews", "applicants", "offers"];
const ROLE_PAGE = 60;
const IV_PAGE = 60;
/** What each list is called in "12 of 40 roles". */
export function kitNoun(kind) {
    return {
        roles: _t("roles"), interviews: _t("interviews"),
        applicants: _t("people"), offers: _t("offers"),
    }[kind] || _t("records");
}
/** The Roles figures that filter, as the filters they tick (the same as
 *  the views where one exists, so pressing a figure lights its tab). */
const ROLE_FIGURES = {
    open: { status: ["open", "setup"] },
    waiting: { attention: ["signoff"] },
    norequest: { status: ["open", "setup"], request: ["none", "asked", "writing"] },
    mine: { attention: ["mine"] },
    over: { budget: ["over"] },
};
/** The Interviews doors the old focus chips were. */
const IV_FIGURES = {
    today: { when: ["today"] },
    week: { when: ["week"] },
    awaiting: { opinions: ["waiting"] },
    late: { opinions: ["late"] },
};

/** The four screening answers, in the order a screener weighs them. */
/** The four steps a role moves through, in order. A role is at exactly one
 *  (see `stageOf`), which is what lets the step counts add up. */
const JOURNEY_STAGES = [
    // RECRUIT P3: a role never waits for its request, so the first step is
    // the role's own set-up; the request is a chip on the card.
    { key: "setup", title: _t("Set up"), sub: _t("Name it and ask for the request") },
    { key: "publish", title: _t("Prepare & publish"), sub: _t("Write the advert and open it") },
    { key: "recruit", title: _t("Meet your candidates"), sub: _t("Screen, interview and offer") },
    { key: "joined", title: _t("Welcome aboard"), sub: _t("A smooth first day") },
];

const SCREEN_ORDER = ["shortlisted", "future_fit", "other_role", "rejected"];

const SCREEN_ICON = {
    shortlisted: "checkCircle",
    future_fit: "bookOpen",
    other_role: "arrowLeftRight",
    rejected: "xCircle",
};

const BUDGET_ICON = { within: "checkCircle", over: "alert", unknown: "info", hidden: "lock" };

/** How an interview is happening, drawn rather than spelled out. */
const MODE_ICON = { in_person: "mapPin", video: "monitor", phone: "smartphone" };

/** A recommendation is stored 1-4; this is what each number looks like. */
const VERDICT_ICON = {
    strong_yes: "smilePlus", yes: "smile", no: "meh", strong_no: "frown",
};

/**
 * A3 — THE PATH STRIP, which is the hero of the drawer.
 *
 * Six chips from "we have decided" to "they are here on Monday". Every one of
 * them is a state the SERVER computed and a door: a strip that only drew
 * progress would be a picture, and the thing a recruiter needs from this
 * screen is the next press.
 */
const PATH_ICON = {
    bgv: "shieldCheck",
    documents: "paperclip",
    offer: "scrollText",
    candidate: "user",
    signed: "stamp",
    day_one: "sunrise",
};

/** What each answer on a background-check line looks like. */
const BGV_ICON = {
    pending: "circle",
    ok: "checkCircle",
    flag: "alert",
    na: "minusCircle",
};

/* =========================================================================
 * RECRUIT P1 — the role board.
 *
 * THE HERO MOMENT IS THE DRAG. A card lifts (tilt + deep shadow), the column
 * under it lights up, it settles in 150 ms, the count pills tick and a toast
 * names what happened with Undo for five seconds. Nothing else animates.
 *
 * Who may move is the SERVER's answer (`board.can_move`, RC-D1); this file
 * only decides whether a handle is OFFERED.
 * ========================================================================= */
const HINTS_KEY = "pbhr.hints.v1";
const COL_PAGE = 30;
const COL_MORE = 40;
const TOAST_MS = 5000;
/** The first-look stages: "Not this time" from here is a CV reject. */
const CV_STAGES = ["screening", "shortlist", "panel_review"];

// A keyed child owns one candidate's pages. Closing the drawer or stepping
// to another card discards its pending reads, preview and confirmation.
class CandidateEmails extends Component {
    static template = "pb_hiring.CandidateEmails";
    static props = { candidate: Object, onQueued: Function };

    setup() {
        this.orm = useService("orm");
        this.ic = ic;
        this.action = useService("action");
        this.loadId = 0;
        this.sentHelp = _t("It left our mail server. We cannot see whether it was opened.");
        this.state = useState({ open: false, busy: false, error: "", rows: [], more: false,
            selected: null, confirm: null, cursor: false, editing: false, address: "",
            switchedOff: false, canSetup: false });
        // An action replaces the drawer data even when the same person stays
        // open. Discard stale buttons and any earlier pending page immediately.
        onWillUpdateProps((next) => {
            if (this.state.open && next.candidate !== this.props.candidate) { this.load(); }
        });
    }

    openSwitches() {
        return this.action.doAction({
            type: "ir.actions.client", tag: "pb_hiring_setup", name: _t("Hiring set-up"),
            context: { pb_setup_focus: "candidate_mail" },
        });
    }

    toggle() {
        this.state.open = !this.state.open;
        this.state.confirm = null;
        if (this.state.open) { this.load(); }
    }

    select(row) {
        this.state.selected = this.state.selected === row.id ? null : row.id;
        this.state.confirm = null;
        this.state.editing = false;
        this.state.address = "";
    }

    question(row) {
        return row.new_to ? _t("Send it to the new address %s?", row.new_to)
            : _t("Send this email to %s again?", row.to);
    }

    async correct(row) {
        const s = this.state;
        if (s.busy || !row.correct || !s.editing) { return; }
        s.busy = true;
        s.error = "";
        try {
            const result = await this.orm.call("pb.hiring", "correct_candidate_email",
                [this.props.candidate.id, row.id, s.address]);
            this.props.onQueued(this.props.candidate.id, result.address);
            // Other failures can now have a different retry destination too.
            await this.load();
            if (s.rows.some((item) => item.id === row.id)) { s.selected = row.id; }
        } catch {
            s.error = _t("Could not save the address. Check it and refresh the list.");
        } finally {
            s.busy = false;
        }
    }

    async load(append = false) {
        const s = this.state;
        if (append && s.busy) { return; }
        const loadId = ++this.loadId;
        s.busy = true;
        s.error = "";
        if (!append) {
            Object.assign(s, { rows: [], more: false, selected: null, confirm: null, cursor: false, editing: false, address: "" });
        }
        try {
            const page = await this.orm.call("pb.hiring", "get_candidate_emails",
                [this.props.candidate.id, s.cursor]);
            if (loadId !== this.loadId) { return; }
            s.switchedOff = !page.candidate_mail;
            s.canSetup = page.can_setup;
            const seen = new Set(s.rows.map((row) => row.id));
            s.rows.push(...page.rows.filter((row) => !seen.has(row.id)));
            s.more = page.more;
            s.cursor = page.cursor;
        } catch {
            if (loadId === this.loadId) { s.error = _t("Could not load emails. Please refresh."); }
        } finally {
            if (loadId === this.loadId) { s.busy = false; }
        }
    }

    async retry(row) {
        const s = this.state;
        if (s.busy || s.confirm !== row.id || !row.retry) { return; }
        s.busy = true;
        s.confirm = null;
        try {
            await this.orm.call("pb.hiring", "retry_candidate_email",
                [this.props.candidate.id, row.id, row.new_to || row.to]);
        } catch {
            await this.load();
            const fresh = s.rows.find((item) => item.id === row.id);
            if (!fresh || fresh.retry || !fresh.reason) {
                s.error = _t("Could not queue this email. Refresh to check its status.");
            }
            return;
        } finally {
            s.busy = false;
        }
        this.props.onQueued(this.props.candidate.id);
        await this.load();
    }
}

export class PbHiringBoard extends Component {
    static template = "pb_hiring.PbHiringBoard";
    static components = { PbFilterLayout, CandidateEmails, CandidateApplications };
    static props = ["*"];

    get labels() {
        return {
            extractCvHint: _t("Extract a CV to find skills, education and employment history."),
            roleNotSupplied: _t("Role not supplied"),
            employerNotSupplied: _t("Employer not supplied"),
            present: _t("Present"),
        };
    }
    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.descriptionRef = useRef("jobDescription");
        this.action = useService("action");
        // A client action with no control panel names itself, or the trail
        // above anything it opens reads "Unnamed".
        if (!this.props.embedded && this.env.config && this.env.config.setDisplayName) {
            this.env.config.setDisplayName(_t("Hiring"));
        }
        this.screenOrder = SCREEN_ORDER;
        // FILTER W3: the one kit, on the list this mount starts on (a hub
        // rail item hands its tab in as `startTab`).
        const start = this.props.startTab || "";
        this.kitKind = KIT_TABS.includes(start) ? start : "roles";
        this.kit = useFilterKit({
            model: "pb.hiring",
            ctx: { kind: this.kitKind },
            noun: kitNoun(this.kitKind),
            onChange: () => this.loadKitPage(),
        });

        this.state = useState({
            loaded: false, formPick: null,
            journey: { stages: [], managers: [], users: [], currencies: [], company_sections: [] },
            drawerSection: "description", stageMove: null, messageForm: null,
            // ---- RECRUIT P3, requests without friction ----
            openingRole: null, asking: null, askPeople: [], declining: null,
            budgetEdit: null, jdTemplatePick: "",
            allowed: true,
            canWrite: false,
            canRecruit: false,
            canAdmin: false,
            canRaise: false,
            kpis: {},
            rows: [],
            departments: [],
            countries: [],
            recruiters: [],
            states: [],
            roleTypes: [],
            budgetStates: [],
            screenTags: [],
            ruleCount: 0,
            total: 0,
            capped: false,

            // FILTER W3: the pages the filter panel produced. `tabTotals` is
            // what each tab's count says: the list as it is filtered now.
            roleRows: [], roleTotal: 0, roleSteps: {}, rolesLoaded: false,
            ivRows: [], ivTotal: 0, ivLoaded: false, ivRestricted: false,
            kitMore: false, tabTotals: {},

            // the open request
            drawer: null,
            drawerBusy: false,

            // one dialog at a time, each one plain state
            writingJd: null,
            moving: null,

            // ---- A2, the interview loop ----
            // The board has TWO questions and they are not the same
            // question: "which roles are we trying to fill" and "what is
            // happening this week". A single list that tried to answer both
            // would answer neither.
            tab: "roles",
            interviews: [],
            interviewStates: [],
            modes: [],
            stepKinds: [],
            noShowReasons: [],
            delayKinds: [],
            decisions: [],
            recommendations: [],
            scheduling: null,
            rescheduling: null,
            noShowing: null,
            debriefing: null,
            rejecting: null,
            panelQ: "",
            panelHits: null,

            // ---- A3, the offer ----
            // The drawer's second half. `journey` is the path strip and the
            // three panels behind it, all computed on the server: a second
            // opinion written here about where a candidate has got to would
            // only ever disagree with the one that counts.
            offerRows: [],
            offerStates: [],
            bgvResults: [],
            offerKinds: [],
            offerPeriods: [],
            agencies: [],
            covering: [],
            openPanel: "",
            noting: null,
            overriding: null,
            lineForm: null,
            signing: null,
            letter: null,
            coverForm: null,

            // ---- RECRUIT P1, the role page ----
            view: "home",
            roleTab: "board",
            roleLoading: false,
            canSetup: false,
            cand: null,
            candBusy: false,
            sel: [],
            lastPick: null,
            focusId: null,
            toast: null,
            outcome: null,
            moveMenu: null,
            showStages: null,
            noteForm: null,
            colLimit: {}, colOpen: {},
            boardFilter: "",
            railOpen: "",
            dragging: null,
            landed: [],
            hintsSeen: this.readHints(),

            // ---- RECRUIT P4, private until shared ----
            sharedWithMe: [], canBank: false, shareOnly: false,
            shareSheet: null, shareFlash: [], noteDraft: "", noteShareIds: [],
            noteEdit: null, bank: null, bankAdd: null, bankTag: null,
        });

        // THE DRAG. `useSortable` is the stock kanban's own hook (RC8): the
        // columns are its groups, the Closed rail is one more group, Joined
        // is not a group at all. It is enabled only for somebody who may move.
        this.boardRef = useRef("board");
        useSortable({
            enable: () => this.state.view === "role" && this.state.roleTab === "board"
                && this.canMove && !this.state.cand,
            ref: this.boardRef,
            elements: ".pbhr-kc.is-movable",
            groups: ".pbhr-col.is-drop",
            connectGroups: true,
            cursor: "grabbing",
            ignore: "button, input, a, .pbhr-kc-quick",
            placeholderClasses: ["pbhr-kc-ph"],
            // Gentler than the stock 20/60: at the stock pace a card held
            // near the board's edge flung the board to its far end.
            edgeScrolling: { speed: 8, threshold: 40 },
            onDragStart: ({ element }) => {
                this.state.dragging = Number(element.dataset.id) || null;
            },
            onGroupEnter: ({ group }) => group.classList.add("is-over"),
            onGroupLeave: ({ group }) => group.classList.remove("is-over"),
            onDragEnd: () => {
                for (const el of (this.boardRef.el || document).querySelectorAll(".pbhr-col.is-over")) {
                    el.classList.remove("is-over");
                }
                this.state.dragging = null;
            },
            onDrop: ({ element, parent }) => this.onCardDrop(element, parent),
        });
        // CAPTURE: the web client's own hotkey handling sees Escape first
        // otherwise, and the drawer never heard it.
        useExternalListener(window, "keydown", (ev) => this.onKey(ev), { capture: true });
        onWillUnmount(() => { clearTimeout(this._toastTimer); clearTimeout(this._landTimer); if (this.props.embedded) { setPlaceSub("pb_hiring_hub", this.props.placeLens || "overview", ""); } });

        const saved = useNavigationState(this, "hiringPublish:" + (this.props.placeLens || "board"),
            () => ({role: this.state.p7Open && this.state.p7?.id}));
        onWillStart(async () => {
            await this.load();
            const ctx = (this.props.action && this.props.action.context) || {};
            const roleId = saved?.role || this.props.roleId || ctx.pb_role_id;
            if (roleId && this.state.allowed) {
                // OPENROLE P6: a door may name the role's tab ("Go to the request")
                const roleTab = this.props.roleTab || ctx.pb_role_tab;
                await this.openRole(Number(roleId), roleTab
                    ? { tab: roleTab, section: this.props.roleSection || ctx.pb_role_section || "" } : {});
                // OPENROLE P5: "Open the role's publishing" lands on the role's publish panel
                if ((saved?.role || this.props.openPublish || ctx.pb_publish) && this.state.canRecruit
                        && this.state.drawer && this.p7OpenSheet) { await this.p7OpenSheet(); }
            }
            const startTab = this.props.startTab || (ctx.pb_focus === "bank" ? "bank" : "");
            if (!roleId && startTab === "bank" && this.state.canBank) { this.setTab("bank"); }
            // NAV P2: the Hiring hub's INTERVIEWS rail item opens this tab.
            else if (!roleId && startTab === "interviews") { this.setTab("interviews"); }
        });
    }

    ic(n, s = 16) { return ic(n, s); }
    /** A literal written inside a template expression: OWL only translates
     *  text nodes and plain attributes, so the template passes it here. */
    tr(s, ...a) { return _t(s, ...a); }

    screenIcon(tag) { return SCREEN_ICON[tag] || "circle"; }

    /** Two letters for a candidate's badge. A "DEMO " prefix is skipped so
     *  the example people read as people, not as "DS". */
    initials(name) {
        const words = String(name || "").replace(/^DEMO\s+/, "").trim()
            .split(/\s+/).filter(Boolean);
        return ((words[0] || "?")[0] + (words.length > 1
            ? words[words.length - 1][0] : "")).toUpperCase();
    }

    /** The word for a screening answer, from the SERVER's own list — never a
     *  second copy in JavaScript that would drift out of step. */
    screenLabel(tag) {
        const row = (this.state.screenTags || []).find((t) => t.key === tag);
        return row ? row.label : tag;
    }

    designCareers(role = false) {
        return this.action.doAction({
            type: "ir.actions.client", tag: "pb_hiring_careers", name: _t("Careers page"),
            params: {from: role ? "publish" : "home", role, company: role && this.state.p7.company_id},
        });
    }

    budgetIcon(status) { return BUDGET_ICON[status] || "info"; }

    // ------------------------------------------------------------------ read
    async load() {
        try {
            const d = await this.orm.call("pb.hiring", "get_board", []);
            this.state.canSetup = !!d.can_setup;
            if (d.allowed) { this.state.journey = await this.orm.call("pb.hiring", "journey_options", []); }
            Object.assign(this.state, {
                allowed: d.allowed,
                canWrite: d.can_write,
                canRecruit: d.can_recruit,
                canAdmin: d.can_admin,
                canRaise: d.can_raise,
                kpis: d.kpis || {},
                rows: d.rows || [],
                departments: d.departments || [],
                countries: d.countries || [],
                recruiters: d.recruiters || [],
                states: d.states || [],
                roleTypes: d.role_types || [],
                budgetStates: d.budget_states || [],
                screenTags: d.screen_tags || [],
                ruleCount: d.rule_count || 0,
                total: d.total || 0,
                capped: !!d.capped,
                interviews: d.interviews || [],
                interviewStates: d.interview_states || [],
                modes: d.modes || [],
                stepKinds: d.step_kinds || [],
                noShowReasons: d.no_show_reasons || [],
                delayKinds: d.delay_kinds || [],
                decisions: d.decisions || [],
                recommendations: d.recommendations || [],
                offerRows: d.offer_rows || [],
                offerStates: d.offer_states || [],
                bgvResults: d.bgv_results || [],
                offerKinds: d.offer_kinds || [],
                offerPeriods: d.offer_periods || [],
                agencies: d.agencies || [],
                covering: d.covering || [],
                // RECRUIT P4: "Shared with you", and the Resume bank's door.
                sharedWithMe: d.shared_with_me || [],
                canBank: !!d.can_bank,
                shareOnly: !!d.share_only,
                loaded: true,
            });
        } catch (e) {
            this.state.loaded = true;
            this.state.allowed = false;
            console.warn("pb_hiring: the board could not be read", e);
        }
    }

    async refresh() {
        if (this.state.view === "role" && this.state.drawer) {
            // On the role page the board stays on screen while it re-reads:
            // a full-page spinner after every press is the opposite of calm.
            await Promise.all([this.load(), this.reloadRole()]);
            if (this.state.cand) { await this.openCand(this.state.cand.id, { quiet: true }); }
            return;
        }
        this.state.loaded = false;
        await Promise.all([this.load(), this.refreshKitList()]);
    }

    // ============================================== FILTER W3 — the kit's lists
    /** The list the kit is pointed at now. */
    get kitOn() { return (this.kit.ctx && this.kit.ctx.kind) || this.kitKind; }

    /** Read the shown list again after a press changed something. */
    async refreshKitList() {
        if (KIT_TABS.includes(this.state.tab) && this.kit.loaded) {
            await this.kit.refresh();
        }
    }

    /** The kit's onChange: load page one of whichever list it is on. */
    async loadKitPage({ more = false } = {}) {
        const kind = this.kitOn;
        if (kind === "roles") { return this.loadRolesPage({ more }); }
        if (kind === "interviews") { return this.loadIvPage({ more }); }
    }

    loadMoreKit() {
        if (!this.state.kitMore) { this.loadKitPage({ more: true }); }
    }

    /** Is the panel settled on its list? While it switches lists (between
     *  `reconfigure` and the new layout) the kit still files changes under
     *  the OLD list's memory, so a press then would land on the wrong list. */
    get kitReady() { return !!this.kit.loaded; }

    /**
     * Point the one panel at another list. Switches run ONE AT A TIME: the
     * kit's load has no guard against an older layout arriving last, so two
     * overlapping switches (a tab clicked twice, a figure pressed during a
     * switch) could leave the Roles panel on the Interviews tab. A queued
     * switch that a later one has overtaken is skipped.
     */
    _switchKit(tab, filters = null) {
        this.kitKind = tab;
        const run = async () => {
            if (this.kitKind !== tab) { return; }
            await this.kit.reconfigure({ ctx: { kind: tab }, noun: kitNoun(tab),
                                        initial: filters ? { filters } : null });
        };
        this._kitChain = (this._kitChain || Promise.resolve()).then(run, run);
        return this._kitChain;
    }

    /** A tab, opened with exactly these filters on (a figure, a door). */
    async openTabWith(tab, filters) {
        this.state.tab = tab;
        if (this.kitKind !== tab || !this.kitReady) {
            await this._switchKit(tab, filters);
        } else {
            this.kit.setFilters(filters);
        }
    }

    _kitFail(e, words) {
        console.warn("pb_hiring: a list could not be read", e);
        this.notif.add(words, { type: "warning" });
    }

    async loadRolesPage({ more = false } = {}) {
        const q = this.kit.query;
        const offset = more ? this.state.roleRows.length : 0;
        if (more) { this.state.kitMore = true; }
        try {
            const d = await this.orm.call("pb.hiring", "get_roles_page", [], {
                filters: q.filters, search: q.search, sort: q.sort, offset, limit: ROLE_PAGE,
            });
            if (!this.kit.isCurrent(q.seq) || this.kitOn !== "roles") { return; }
            this.state.roleRows = more ? [...this.state.roleRows, ...(d.rows || [])] : (d.rows || []);
            this.state.roleTotal = d.total || 0;
            if (!more) { this.state.roleSteps = d.steps || {}; }
            this.state.rolesLoaded = true;
            this.state.tabTotals = { ...this.state.tabTotals, roles: d.total || 0 };
        } catch (e) {
            this._kitFail(e, _t("The roles could not be read. Press Refresh the board, or try again in a moment."));
        } finally {
            this.state.kitMore = false;
        }
    }

    async loadIvPage({ more = false } = {}) {
        const q = this.kit.query;
        const offset = more ? this.state.ivRows.length : 0;
        if (more) { this.state.kitMore = true; }
        try {
            const d = await this.orm.call("pb.hiring", "get_interviews_page", [], {
                filters: q.filters, search: q.search, sort: q.sort, offset, limit: IV_PAGE,
            });
            if (!this.kit.isCurrent(q.seq) || this.kitOn !== "interviews") { return; }
            this.state.ivRestricted = !!d.restricted || !d.allowed;
            this.state.ivRows = more && !this.state.ivRestricted ? [...this.state.ivRows, ...(d.rows || [])] : (d.rows || []);
            this.state.ivTotal = d.total || 0;
            this.state.ivLoaded = true;
            this.state.tabTotals = { ...this.state.tabTotals, interviews: d.total || 0 };
        } catch (e) {
            this._kitFail(e, _t("The interviews could not be read. Press Refresh the board, or try again in a moment."));
        } finally {
            this.state.kitMore = false;
        }
    }

    /** What a home tab's count says: its list as filtered now, or, before
     *  that list was ever read, what the board read. */
    tabCount(tab) {
        const t = this.state.tabTotals[tab];
        if (t !== undefined) { return t; }
        if (tab === "roles") { return this.state.total || this.state.rows.length; }
        if (tab === "interviews") { return this.state.interviews.length; }
        return null;
    }

    get rolesSearchHint() { return _t("Search a role, a department, a recruiter…"); }
    get ivSearchHint() { return _t("Search a candidate, a role, a recruiter…"); }

    /** The roles the panel produced (the cards' own `_row` shape). */
    get filtered() { return this.state.roleRows; }

    get roleHasMore() { return this.state.roleRows.length < this.state.roleTotal; }
    get ivHasMore() { return this.state.ivRows.length < this.state.ivTotal; }
    nextCount(shown, total, page) { return Math.min(page, Math.max(0, total - shown)); }
    /** "Showing 60 of 212", one sentence so every language can order it. */
    showingWords(shown, total) {
        return _t("Showing %(n)s of %(total)s", { n: this.fmtInt(shown), total: this.fmtInt(total) });
    }
    /** The next page's button: "Show 60 more", or "Loading…" while it reads. */
    moreWords(shown, total, page) {
        return this.state.kitMore ? _t("Loading…") : _t("Show %s more", this.fmtInt(this.nextCount(shown, total, page)));
    }
    fmtInt(n) { return Number(n || 0).toLocaleString("en-US"); }

    // ================================================ the four steps
    //
    // A ROLE IS AT EXACTLY ONE STEP, so the step counts add up to the number
    // of live roles and clicking a step never shows a role that another step
    // also shows. The old strip filtered "open" twice ("open, not
    // advertised" AND "open"), which put the same role under two steps.
    //
    // A role that is open but not advertised is still "meeting candidates"
    // once somebody has applied or referrals are open: people are already
    // arriving, so preparing the advert is no longer where it is stuck.
    // Closed and refused roles are at no step; "Show all" still lists them.
    stageOf(r) {
        // RECRUIT P3: the ROLE's life (setup / open / filled / closed). The
        // request is its own chip and never decides where a role sits.
        if (r.state === "setup") return "setup";
        if (r.state === "open") {
            return (r.published || r.candidates || r.referral_open) ? "recruit" : "publish";
        }
        if (r.state === "filled") return "joined";
        return "";
    }

    get stages() {
        // FILTER W3 (ruling R1): the step counts follow the filters — the
        // server counts each step over every OTHER filter that is on, the
        // way the panel counts a section. Before the first page arrives
        // they are the board's own counts.
        const rows = this.state.rows;
        const counted = this.state.rolesLoaded ? this.state.roleSteps || {} : null;
        return JOURNEY_STAGES.map((st, i) => {
            const at = rows.filter((r) => this.stageOf(r) === st.key);
            const count = counted && counted[st.key] !== undefined ? counted[st.key] : at.length;
            return {
                ...st,
                n: String(i + 1).padStart(2, "0"),
                count,
                countLabel: count === 1 ? _t("1 role") : _t("%s roles", count),
                waiting: at.filter((r) => r.waiting).length,
                mine: at.filter((r) => r.waiting_mine).length,
                on: this.kitOn === "roles" && this.state.tab === "roles" && this.kit.isOn("step", st.key),
            };
        });
    }

    /* LEARN REFRESH step 5 — "Step 3 of 4" as ONE translatable sentence.
       It was built from two template words ("Step" + "of"), which Vietnamese
       read as "Bước 3 của 4"; one string lets it read "Bước 3/4". */
    stepOf(n, total) {
        return _t("Step %(n)s of %(total)s", { n, total });
    }

    stageMeta(r) {
        const key = this.stageOf(r);
        const index = JOURNEY_STAGES.findIndex((st) => st.key === key);
        if (index < 0) return null;
        return {
            index, total: JOURNEY_STAGES.length,
            title: JOURNEY_STAGES[index].title,
            marks: JOURNEY_STAGES.map((st, j) => (j < index ? "done" : j === index ? "here" : "")),
        };
    }

    get showingLine() {
        const kit = this.kit;
        const all = kit.loaded && this.kitOn === "roles" ? kit.total : this.state.total;
        const shown = this.state.roleTotal;
        const steps = this.kitOn === "roles" ? kit.values("step") : [];
        const st = steps.length === 1 ? JOURNEY_STAGES.find((x) => x.key === steps[0]) : null;
        if (!this.anyFilter) {
            return { all: true, text: !all ? _t("no roles yet") : all === 1 ? _t("all 1 role") : _t("all %s roles", this.fmtInt(all)) };
        }
        return { all: false, text: _t("%s of %s roles", this.fmtInt(shown), this.fmtInt(all)), where: st ? st.title : "" };
    }

    /** "Show all": every role again, whatever was on (the lesson's word). */
    showAll() {
        if (this.state.tab !== "roles" || this.kitOn !== "roles" || !this.kitReady) {
            return this.openTabWith("roles", {});
        }
        this.kit.toggleFilters({});
    }

    // ================================================ quiet numbers
    //
    // One slim line instead of a wall of tiles. A number takes a colour only
    // when a person has to act on it; zero is grey. Every figure is still a
    // filter, exactly as the tiles were.
    get glance() {
        const k = this.state.kpis || {};
        const tone = (v, t) => (v ? t : "");
        // NAV P3a: the three offer figures are doors onto the Offers register,
        // each opening it with one filter on (`openRegister`, in
        // hiring_registers_p9.js). Ten figures at most: "Offers out" gave way
        // to "Offers waiting on you", and the two count-only figures
        // (Candidates, Referrals this month) left the strip — Applicants is
        // one press away on the rail and says how many people are in play.
        return [
            { key: "open", n: k.open || 0, label: _t("Open roles"), tone: tone(k.open, "green"), run: () => this.toggleFocus("open") },
            { key: "waiting", n: k.waiting || 0, label: _t("Requests to agree"), tone: tone(k.waiting, "amber"), run: () => this.toggleFocus("waiting") },
            { key: "norequest", n: k.no_request || 0, label: _t("No agreed request"), tone: "", run: () => this.toggleFocus("norequest") },
            { key: "mine", n: k.waiting_mine || 0, label: _t("Waiting on you"), tone: tone(k.waiting_mine, "amber"), run: () => this.toggleFocus("mine") },
            // the budget is the hiring team's: nobody else has the filter
            { key: "over", n: k.over_budget || 0, label: _t("Over budget"), tone: tone(k.over_budget, "rose"), run: k.over_budget ? () => this.toggleFocus("over") : null },
            { key: "iv", n: k.interviews_week || 0, label: _t("Interviews this week"), tone: "", run: () => this.toggleIvFocus("week") },
            { key: "late", n: k.feedback_late || 0, label: _t("Opinions late"), tone: tone(k.feedback_late, "rose"), run: () => this.toggleIvFocus("late") },
            { key: "offers_mine", n: k.offers_waiting_mine || 0, label: _t("Offers waiting on you"), tone: tone(k.offers_waiting_mine, "amber"), run: () => this.openRegister("offers", { flag: "waiting_mine" }) },
            { key: "joining", n: k.joining_soon || 0, label: _t("Joining soon"), tone: "", run: () => this.openRegister("offers", { flag: "joining_soon" }) },
            { key: "joined", n: (k.joined_month ?? k.filled_month) || 0, label: _t("Joined this month"), tone: tone(k.joined_month ?? k.filled_month, "green"), run: () => this.openRegister("offers", { flag: "joined_month" }) },
        ];
    }

    pressGlance(item) {
        if (!item.run) return;
        item.run();
    }

    /** Which figure is lit: the one whose filters are exactly what is on. */
    get glanceOn() {
        if (!this.kit.loaded) { return ""; }
        const sets = this.kitOn === "roles" ? ROLE_FIGURES
            : this.kitOn === "interviews" ? { iv: IV_FIGURES.week, late: IV_FIGURES.late } : {};
        for (const [key, f] of Object.entries(sets)) {
            if (this.kit.isExactly(f)) { return key; }
        }
        return "";
    }

    // ================================================ what happens next
    //
    // One sentence and, where the next move is this reader's, the one
    // button that makes it. Every button calls an action the role pop-up
    // already has; nothing here can do what the pop-up could not. Where the
    // next move belongs to somebody else the box says who, with no button.
    nextStep(r) {
        const s = this.state;
        if (r.waiting_mine) {
            return { text: _t("The request waits for you to agree it"), label: _t("Agree it"), tone: "primary",
                     run: () => this.openRole(r.id, { tab: "details", section: "request" }) };
        }
        if (r.state === "setup") {
            // OPENROLE P1: a role being set up is finished in the guided screen.
            if (r.request_state === "none" && s.canRecruit) {
                return { text: _t("Being set up. Finish it and open it"), label: _t("Continue set-up"), tone: "ghost",
                         run: () => this.openRoleStudio(r.id) };
            }
            if (r.request_state === "not_approved" && s.canRecruit) {
                return { text: _t("The request was not approved. Talk to the manager, then ask again"),
                         label: _t("Ask a manager"), tone: "ghost", run: () => this.startAsk(r) };
            }
            if (["asked", "writing"].includes(r.request_state) && r.asked_name) {
                return { text: _t("Waiting on %s", r.asked_name) + (r.reminded_ago ? " · " + r.reminded_ago : ""),
                         label: s.canRecruit ? _t("Remind now") : "", tone: "wait",
                         run: s.canRecruit ? () => this.remindNow(r) : null };
            }
            return s.canRecruit
                ? { text: _t("Open it for candidates whenever you are ready"), label: _t("Continue set-up"), tone: "ghost",
                    run: () => this.openRoleStudio(r.id) }
                : { text: _t("Being set up") };
        }
        if (r.state === "open") {
            if (!r.recruiter) {
                return s.canSetup
                    ? { text: _t("Nobody is recruiting it yet"), label: _t("Countries"), tone: "ghost",
                        run: () => this.act("open_rules", { country_id: r.country_id || false }, { reload: false }) }
                    : { text: _t("Nobody is recruiting it yet"), tone: "wait" };
            }
            if (["asked", "writing"].includes(r.request_state) && r.asked_name && s.canRecruit && !r.candidates) {
                return { text: _t("Waiting on %s", r.asked_name) + (r.reminded_ago ? " · " + r.reminded_ago : ""),
                         label: _t("Remind now"), tone: "wait", run: () => this.remindNow(r) };
            }
            if (this.stageOf(r) === "publish") {
                if (!s.canRecruit) return { text: _t("The advert is being prepared") };
                if (r.is_confidential) {
                    return { text: _t("Confidential: not advertised. Add the people you want to meet"), label: _t("Open the board"),
                             tone: "ghost", run: () => this.openRole(r.id) };
                }
                return { text: _t("Put it on the careers page"), label: _t("Publish"), tone: "ghost",
                         run: () => this.act("publish", { requisition_id: r.id }) };
            }
            if (!r.candidates) {
                return (s.canRecruit && !r.referral_open && !r.is_confidential)
                    ? { text: _t("Nobody has applied yet. Let colleagues refer people"), label: _t("Open to referrals"), tone: "ghost",
                        run: () => this.act("toggle_referrals", { requisition_id: r.id }) }
                    : { text: _t("Waiting for the first applicant") };
            }
            // RECRUIT P1: the people still in play, not the closed ones too.
            const inPlay = Math.max(0, (r.candidates || 0) - (r.closed_total || 0));
            if (!inPlay) { return { text: _t("Everybody so far is closed. Publish again or add a candidate"), label: _t("Open the board"), tone: "ghost", run: () => this.openRole(r.id) }; }
            return { text: inPlay === 1 ? _t("1 candidate to look at") : _t("%s candidates to look at", inPlay),
                     label: _t("Review candidates"), tone: "ghost", run: () => this.openAt(r.id, "candidates") };
        }
        if (r.state === "filled") return { text: _t("Filled. Joining carries on under New joiners"), tone: "done" };
        return { text: _t("Closed") };
    }

    async openAt(id, section) {
        await this.openRole(id, section === "candidates"
            ? { tab: "board" } : { tab: "details", section });
    }

    async runNext(ev, row) {
        ev.stopPropagation();
        const step = this.nextStep(row);
        if (step.run) await step.run();
    }

    funnelLabel(pl) { return pl.name; }

    /** Is the list the kit shows narrowed by anything at all. */
    get anyFilter() {
        return !!(this.kit.activeCount || this.kit.search);
    }

    clearFilters() {
        if (this.kitReady) { this.kit.toggleFilters({}); }
    }

    /** A Roles figure: exactly its filters on the Roles list; pressed again,
     *  every role (from another tab it opens Roles with them on). */
    toggleFocus(key) {
        const f = ROLE_FIGURES[key];
        if (!f) { return; }
        if (this.state.tab === "roles" && this.kitOn === "roles" && this.kitReady) {
            this.kit.toggleFilters(f);
        } else {
            this.openTabWith("roles", f);
        }
    }

    // ------------------------------------------------------------ the role
    // RECRUIT P1: a role is a PAGE now (Board / Interviews / Details /
    // Activity), not a pop-up. `state.drawer` keeps its name because every
    // A1–A3 dialog reads the open role from it.
    async openDrawer(id) { await this.openRole(id); }

    async openRole(id, { tab = "", section = "" } = {}) {
        // OPENROLE P6: the candidate's offer has its own tab, "Offers"; an old
        // link to Details › offer lands there.
        if (section === "offer") { tab = "offers"; }
        const changed = !this.state.drawer || this.state.drawer.id !== id;
        if (!tab) { tab = section ? "details" : (changed ? "board" : this.state.roleTab); }
        Object.assign(this.state, {
            view: "role", roleTab: tab, cand: null, sel: [], focusId: null,
            boardFilter: "", colLimit: {}, colOpen: {}, moveMenu: null, outcome: null,
        });
        if (changed) {
            this._lastDetailSection = "description";
            this.state.drawerSection = "description";
        }
        if (section && section !== "offer") { this.state.drawerSection = section; }
        this._publishView();
        this._syncOfferSection(tab);
        if (changed) { this.state.drawer = null; this.state.roleLoading = true; }
        try {
            this.state.drawer = await this.orm.call("pb.hiring", "get_requisition", [id]);
        } catch (e) {
            this.fail(e);
            this.backHome();
        } finally {
            this.state.roleLoading = false;
        }
        const el = document.querySelector(".o_action_manager .pbhr, .pbhr");
        if (el && el.scrollIntoView) { el.scrollIntoView({ block: "start" }); }
    }

    async reloadRole() {
        if (!this.state.drawer) { return; }
        try {
            this.state.drawer = await this.orm.call("pb.hiring", "get_requisition", [this.state.drawer.id]);
        } catch (e) {
            this.fail(e);
        }
    }

    backHome() {
        // FILTER W3: whatever was done on the role's page shows on its card
        const fromRole = this.state.view === "role";
        Object.assign(this.state, {
            view: "home", drawer: null, cand: null, sel: [], focusId: null,
            toast: null, outcome: null, moveMenu: null, showStages: null,
            noteForm: null, writingJd: null, moving: null, openPanel: "",
            lineForm: null, noting: null, overriding: null, signing: null,
            letter: null, boardFilter: "",
        });
        this._publishView();
        if (fromRole) { this.refreshKitList(); }
    }

    /**
     * Inside the Hiring hub (NAV P2; it was the Lifecycle hub's Hiring tab
     * before), say whether the list of roles or one role's
     * page is showing, so the learning helper can tell the two apart (the
     * precedent is People › Pay's `_publishTab`). On its own the screen is
     * not a hub lens and publishes nothing.
     */
    _publishView() {
        if (this.props.embedded) {
            setPlaceSub("pb_hiring_hub", this.props.placeLens || "overview",
                        this.state.view === "role" ? "role" : "");
        }
    }

    closeDrawer() { this.backHome(); }

    setRoleTab(tab) {
        this.state.roleTab = tab;
        this.state.cand = null;
        this._syncOfferSection(tab);
    }

    /** OPENROLE P6: the Offers tab shows the role's offer part (the section
     *  key `offer` of the role's details). Remember the section behind it. */
    _syncOfferSection(tab) {
        if (tab === "offers") {
            if (this.state.drawerSection !== "offer") { this._lastDetailSection = this.state.drawerSection; }
            this.state.drawerSection = "offer";
        } else if (tab === "details" && this.state.drawerSection === "offer") {
            this.state.drawerSection = this._lastDetailSection || "description";
        }
    }

    openSetup() {
        this.action.doAction("pb_hiring.action_pb_hiring_setup");
    }

    // ------------------------------------------------------------------ acts
    async act(verb, payload, { reload = true, silent = false } = {}) {
        try {
            const res = await this.orm.call("pb.hiring", "act",
                                            [verb, payload || {}]);
            if (res && res.type === "ir.actions.act_window") {
                await this.action.doAction(res, res.target === "new" ? { onClose: () => this.refresh() } : {});
                return res;
            }
            if (res && res.note && !silent) {
                this.notif.add(res.note, { type: "success" });
            }
            if (reload) { await this.refresh(); }
            return res;
        } catch (e) {
            this.fail(e);
            return null;
        }
    }

    fail(e) {
        const message = (e && e.data && e.data.message)
            || (e && e.message) || _t("That did not work.");
        this.notif.add(message, { type: "danger" });
    }

    // ------------------------------------------------------- raise a request
    // OPENROLE P6b: the team head's 4-step pop-up is retired; "Raise a hiring
    // request" opens the guided screen in request mode (hiring_requests_p3.js).
    /** A step on the strip: only its roles; pressed again, the step filter
     *  goes (every other filter stays). From another tab it opens Roles. */
    chooseJourney(key) {
        if (this.state.tab !== "roles" || this.kitOn !== "roles" || !this.kitReady) {
            return this.openTabWith("roles", { step: [key] });
        }
        const on = this.kit.values("step");
        if (on.length === 1 && String(on[0]) === key) {
            this.kit.clear("step");
        } else {
            this.kit.only("step", key);
        }
    }
    startStageMove(candidate) { this.state.stageMove = {applicant_id: candidate.id, name: candidate.name, stage_id: "", reason: "", update_date: ""}; }
    async saveStageMove() { const res = await this.act("journey_stage", {...this.state.stageMove}); if (res) this.state.stageMove = null; }
    startMessage(candidate) { this.state.messageForm = {applicant_id: candidate.id, name: candidate.name, key: "phone", values: {}, preview: null, busy: false}; }
    get messageFields() {
        return this.state.journey.message_fields?.[this.state.messageForm?.key] || [];
    }
    messageFieldLabel(field) {
        if (field === "duration") { return _t("Duration (minutes)"); }
        if (field === "scheduling_link") { return _t("Scheduling link"); }
        const words = field.replaceAll("_", " ");
        return words.charAt(0).toUpperCase() + words.slice(1);
    }
    async previewMessage() {
        const f = this.state.messageForm;
        f.preview = await this.act("message_preview", {applicant_id: f.applicant_id, key: f.key, values: {...f.values}}, {reload: false, silent: true});
    }
    async sendMessage() {
        const f = this.state.messageForm;
        if (f.busy) return; f.busy = true;
        const ids = f.applicant_ids && f.applicant_ids.length ? f.applicant_ids : [f.applicant_id];
        let sent = 0;
        for (const id of ids) {
            const result = await this.act("message_send", {applicant_id: id, key: f.key, values: {...f.values}}, {reload: false, silent: ids.length > 1});
            if (result) { sent++; }
        }
        f.busy = false;
        if (sent) {
            if (ids.length > 1) { this.notif.add(_t("%s emails queued.", sent), { type: "success" }); }
            this.state.messageForm = null;
            this.state.sel = [];
        }
    }

    startMessageMany(ids) {
        const cards = ids.map((id) => this.cardById(id)).filter(Boolean);
        if (!cards.length) { return; }
        if (cards.length === 1) { this.startMessage(cards[0]); return; }
        this.state.messageForm = {
            applicant_id: cards[0].id, applicant_ids: cards.map((c) => c.id), many: true,
            name: _t("%s people", cards.length), key: "phone", values: {}, preview: null, busy: false,
        };
    }

    // ---------------------------------------------------------- the advert
    startJd() {
        const d = this.state.drawer;
        this.state.writingJd = { title: d ? d.title : "", summary: "", body: "", sections: {role: "", duties: "", must: "", nice: "", process: ""} };
    }

    cancelJd() { this.state.writingJd = null; }

    async saveJd() {
        const d = this.state.drawer;
        const form = this.state.writingJd;
        if (!d) { return; }
        const res = await this.act("new_jd", {
            requisition_id: d.id, title: form.title,
            summary: form.summary, body: form.body, sections: {...form.sections},
        });
        if (res) { this.state.writingJd = null; }
    }

    // -------------------------------------------------------- the screening
    async screen(applicant, tag) {
        if (tag === "other_role") {
            this.state.moving = { applicant_id: applicant.id,
                                  name: applicant.name, job_id: "" };
            return;
        }
        await this.act("screen", { applicant_id: applicant.id, tag });
    }

    cancelMove() { this.state.moving = null; }

    async saveMove() {
        const move = this.state.moving;
        if (!move || !move.job_id) {
            this.notif.add(_t("Pick the role they are better suited to."),
                           { type: "warning" });
            return;
        }
        const res = await this.act("screen", {
            applicant_id: move.applicant_id, tag: "other_role",
            job_id: Number(move.job_id),
        });
        if (res) { this.state.moving = null; }
    }

    // =====================================================================
    //  A2 — the interviews
    // =====================================================================
    modeIcon(mode) { return MODE_ICON[mode] || "calendar"; }

    verdictIcon(avg) {
        if (!avg) { return "circle"; }
        if (avg >= 3.5) { return VERDICT_ICON.strong_yes; }
        if (avg >= 2.5) { return VERDICT_ICON.yes; }
        if (avg >= 1.5) { return VERDICT_ICON.no; }
        return VERDICT_ICON.strong_no;
    }

    /** The interviews the panel produced. */
    get filteredInterviews() { return this.state.ivRows; }

    /** An Interviews door (a figure, the old focus chips): that list with
     *  exactly these filters; pressed again on the list, every interview. */
    toggleIvFocus(key) {
        const f = IV_FIGURES[key];
        if (!f) { return; }
        if (this.state.tab === "interviews" && this.kitOn === "interviews" && this.kitReady) {
            this.kit.toggleFilters(f);
        } else {
            this.openTabWith("interviews", f);
        }
    }

    /** A home tab. The four lists share ONE filter panel, pointed at the
     *  list the tab shows; each list keeps its own filters (the kit
     *  remembers them per list), so coming back puts them back. */
    setTab(tab) {
        this.state.tab = tab;
        if (KIT_TABS.includes(tab) && this.kitKind !== tab) {
            return this._switchKit(tab);
        }
    }

    /**
     * Tomorrow at ten, as the value a `datetime-local` input wants.
     *
     * A scheduling dialog that opens empty is a dialog where the first thing
     * anybody does is type today's date badly. Tomorrow at ten is almost
     * never right and is always close, which is the useful kind of default.
     */
    defaultStart() {
        return luxon.DateTime.now().setZone(user.tz || "UTC").plus({ days: 1 })
            .set({ hour: 10, minute: 0 }).toFormat("yyyy-MM-dd'T'HH:mm");
    }

    toServerTime(local) {
        if (!local) { return ""; }
        const when = luxon.DateTime.fromISO(local, { zone: user.tz || "UTC" });
        return when.isValid ? when.toUTC().toFormat("yyyy-MM-dd HH:mm:ss") : "";
    }

    boardDate(stored, format) {
        if (!stored) { return ""; }
        // A bare calendar date must never move to the previous day.
        const zone = user.tz || "UTC";
        const when = luxon.DateTime.fromSQL(String(stored), { zone: String(stored).length === 10 ? zone : "UTC" });
        return when.isValid ? when.setZone(zone).setLocale(user.lang).toFormat(format) : String(stored);
    }

    localWhen(stored) { return this.boardDate(stored, "d MMM, HH:mm"); }

    // --------------------------------------------------------- arranging one
    async startSchedule(candidate) {
        // Offers and Applicants can open a candidate without opening a role.
        // Keep scheduling context on the form so a previously viewed role
        // cannot supply another candidate's stages or panel.
        const request = this._scheduleRequest = {};
        let d;
        try {
            const cand = this.state.cand?.id === candidate.id ? this.state.cand
                : await this.orm.call("pb.hiring", "get_candidate", [candidate.id]);
            if (!cand.requisition_id) {
                this.notif.add(_t("This candidate is not on a hiring request, so there is nothing to arrange an interview against."), { type: "warning" });
                return;
            }
            d = await this.orm.call("pb.hiring", "get_requisition", [cand.requisition_id]);
        } catch (e) {
            this.fail(e);
            return;
        }
        if (this._scheduleRequest !== request) { return; }
        this.state.panelQ = "";
        this.state.panelHits = null;
        this.state.scheduling = {
            applicant_id: candidate.id,
            name: candidate.name,
            requisition_id: d.id,
            steps: d.steps || [],
            panel_people: d.panel_people || [],
            step_id: "",
            start: this.defaultStart(),
            duration_minutes: 45,
            mode: "in_person",
            location: "",
            panel: [],
            // OPENROLE P3: what the person changed by hand in THIS sheet — a
            // round's settings never overwrite those (hiring_p5.js)
            touched: {},
        };
        return this.state.scheduling;
    }

    cancelSchedule() { this._scheduleRequest = null; this.state.scheduling = null; }

    /** OPENROLE P3: a field of the scheduling sheet changed by hand. */
    touchSchedule(field) {
        const form = this.state.scheduling;
        if (form && form.touched) { form.touched[field] = true; }
    }

    /** OPENROLE P3: another stage picked in the sheet (hiring_p5.js re-reads the
     *  round's settings and the scorecard for it). */
    onScheduleStep(ev) {
        const form = this.state.scheduling;
        if (form) { form.step_id = ev.target.value; }
    }

    get panelChoices() {
        const d = this.state.scheduling || this.state.drawer;
        const people = (d && d.panel_people) || [];
        const q = (this.state.panelQ || "").trim().toLowerCase();
        if (!q) { return people.slice(0, 40); }
        // OPENROLE P7 (OR16): the list above holds a company's first 600
        // people only; once the server has answered for this name, its rows
        // (the whole company, accent-blind) are the choices.
        const hits = this.state.panelHits;
        if (hits && hits.q === q && d === this.state.scheduling) { return hits.rows.slice(0, 40); }
        // Folded on the server so an accent cannot hide a colleague (R78).
        return people.filter((p) => p.fold.includes(q)
                             || p.name.toLowerCase().includes(q)).slice(0, 40);
    }

    /** OPENROLE P7 (OR16): typing a name in the schedule sheet asks the server
     *  (the guided set-up's own people search, the sheet's own gate), so an
     *  interviewer past a company's first 600 people can be found. */
    onPanelQuery(ev) {
        const q = ev.target.value || "";
        this.state.panelQ = q;
        clearTimeout(this._panelTimer);
        const term = q.trim().toLowerCase();
        const form = this.state.scheduling;
        if (!form || !term) { this.state.panelHits = null; return; }
        this._panelTimer = setTimeout(() => this.panelSearch(form.requisition_id, term), 250);
    }

    async panelSearch(roleId, term) {
        const seq = (this._panelSeq = (this._panelSeq || 0) + 1);
        let rows;
        try {
            rows = await this.orm.silent.call("pb.hiring.role.studio", "interview_people", [roleId, term]);
        } catch {
            return; // the sheet keeps filtering its own list
        }
        const form = this.state.scheduling;
        if (seq !== this._panelSeq || !form || form.requisition_id !== roleId) { return; }
        const known = new Set((form.panel_people || []).map((p) => p.id));
        const found = (rows || []).map((r) => ({ id: r.id, name: r.name || "", role: r.role || "",
                                                 fold: (r.name || "").toLowerCase() }));
        for (const row of found) {
            if (!known.has(row.id)) { form.panel_people.push(row); known.add(row.id); }
        }
        this.state.panelHits = { q: term, rows: found };
    }

    onPanel(id) {
        const form = this.state.scheduling || this.state.rescheduling;
        return !!form && form.panel.includes(id);
    }

    togglePanel(id) {
        const form = this.state.scheduling || this.state.rescheduling;
        if (!form) { return; }
        if (form.touched) { form.touched.panel = true; }
        const at = form.panel.indexOf(id);
        if (at === -1) { form.panel.push(id); } else { form.panel.splice(at, 1); }
    }

    panelName(id) {
        const d = this.state.scheduling || this.state.drawer;
        const hit = ((d && d.panel_people) || []).find((p) => p.id === id);
        return hit ? hit.name : "";
    }

    async saveSchedule() {
        const form = this.state.scheduling;
        if (!form) { return; }
        if (!form.panel.length) {
            this.notif.add(
                _t("Say who is on the panel — nobody can give an opinion on a conversation they were not in."),
                { type: "warning" });
            return;
        }
        const start = this.toServerTime(form.start);
        if (!start) {
            this.notif.add(_t("Say when it is."), { type: "warning" });
            return;
        }
        const res = await this.act("schedule", {
            applicant_id: form.applicant_id,
            requisition_id: form.requisition_id,
            step_id: form.step_id || false,
            start,
            duration_minutes: Number(form.duration_minutes) || 45,
            mode: form.mode,
            location: form.location,
            panel_employee_ids: form.panel,
        });
        if (res) { this.state.scheduling = null; }
    }

    // ----------------------------------------------------------- moving one
    startReschedule(interview) {
        this.state.panelQ = "";
        this.state.panelHits = null;
        this.state.rescheduling = {
            interview_id: interview.id,
            name: interview.candidate,
            was: interview.start,
            start: this.defaultStart(),
            duration_minutes: 45,
            mode: interview.mode || "in_person",
            location: interview.location || "",
            reason: "",
            delay_kind: "",
            panel: [],
        };
    }

    cancelReschedule() { this.state.rescheduling = null; }

    async saveReschedule() {
        const form = this.state.rescheduling;
        if (!form) { return; }
        if (!form.reason.trim()) {
            this.notif.add(
                _t("Say why it is moving. In six weeks nobody will remember, and this is the only place the answer will be."),
                { type: "warning" });
            return;
        }
        if (!form.delay_kind) {
            this.notif.add(
                _t("Say whose side moved it. It is not about blame — it is the only way anybody can answer why hiring here takes as long as it does."),
                { type: "warning" });
            return;
        }
        const start = this.toServerTime(form.start);
        if (!start) {
            this.notif.add(_t("Say when it is moving to."), { type: "warning" });
            return;
        }
        const res = await this.act("reschedule", {
            interview_id: form.interview_id,
            start,
            duration_minutes: Number(form.duration_minutes) || 45,
            mode: form.mode,
            location: form.location,
            reason: form.reason,
            delay_kind: form.delay_kind,
        });
        if (res) { this.state.rescheduling = null; }
    }

    // --------------------------------------------------------- nobody came
    startNoShow(interview) {
        this.state.noShowing = {
            interview_id: interview.id,
            name: interview.candidate,
            by: "",
            note: "",
        };
    }

    cancelNoShow() { this.state.noShowing = null; }

    async saveNoShow() {
        const form = this.state.noShowing;
        if (!form) { return; }
        if (!form.by) {
            this.notif.add(
                _t("Say who did not come — the candidate, or somebody on our side."),
                { type: "warning" });
            return;
        }
        const res = await this.act("no_show", { ...form });
        if (res) { this.state.noShowing = null; }
    }

    // ------------------------------------------------------------ the debrief
    startDebrief(interview) {
        this.state.debriefing = {
            interview_id: interview.id,
            name: interview.candidate,
            notes: interview.decision ? "" : "",
            decision: interview.decision || "",
        };
    }

    cancelDebrief() { this.state.debriefing = null; }

    async saveDebrief() {
        const form = this.state.debriefing;
        if (!form) { return; }
        if (!form.decision) {
            this.notif.add(
                _t("Say what was decided: we want them, keep them warm, or not this time."),
                { type: "warning" });
            return;
        }
        const res = await this.act("debrief", { ...form });
        if (res) { this.state.debriefing = null; }
    }

    // ------------------------------------------------------- the two answers
    async nextRound(candidate, stepId) {
        await this.act("next_round", {
            applicant_id: candidate.id, step_id: stepId || false,
        });
    }

    startReject(candidate) {
        this.state.rejecting = {
            applicant_id: candidate.id,
            name: candidate.name,
            reason_id: "",
        };
    }

    cancelReject() { this.state.rejecting = null; }

    async saveReject() {
        const form = this.state.rejecting;
        if (!form) { return; }
        const res = await this.act("reject", {
            applicant_id: form.applicant_id,
            reason_id: form.reason_id || false,
        });
        if (res) { this.state.rejecting = null; }
    }

    async markDone(interview) {
        await this.act("mark_done", { interview_id: interview.id });
    }

    async copyFeedbackLink(feedbackId) {
        const res = await this.act("copy_feedback_link",
                                   { feedback_id: feedbackId },
                                   { reload: false, silent: true });
        if (res && res.link) {
            // A STICKY NOTIFICATION AND NOT A CLIPBOARD WRITE. The clipboard
            // API is refused outside a secure context and in a cross-origin
            // frame, and a copy button that silently does nothing is worse
            // than a link somebody can see and select.
            this.notif.add(res.link, {
                type: "info", sticky: true, title: _t("Their own link"),
            });
        }
    }

    // =====================================================================
    //  A3 — from "we have decided" to "they are here on Monday"
    // =====================================================================
    pathIcon(key) { return PATH_ICON[key] || "circle"; }

    bgvIcon(result) { return BGV_ICON[result] || "circle"; }

    get journey() {
        const d = this.state.drawer;
        return (d && d.journey) || {};
    }

    get offer() {
        return this.journey.offer || {};
    }

    /** One panel open at a time: three stacked accordions is a drawer nobody
     *  can find the bottom of. Pressing the open one closes it.
     *
     *  RC1: this was a SECOND `togglePanel`, which silently replaced the
     *  panel-picker's add/remove above, so picking an interviewer opened an
     *  accordion instead. Renamed. */
    toggleSection(key) {
        this.state.openPanel = this.state.openPanel === key ? "" : key;
    }

    /** Pressing a chip on the path strip opens the panel behind it, and the
     *  two that are not panels open the record instead. */
    async pressChip(chip) {
        if (chip.key === "day_one" && this.offer.employee_id) {
            await this.act("open_employee", { offer_id: this.offer.id },
                           { reload: false });
            return;
        }
        if (chip.key === "signed" && this.offer.id) {
            this.toggleSection("offer");
            return;
        }
        this.toggleSection(chip.key === "candidate" ? "offer" : chip.key);
    }

    // ------------------------------------------------- the background check
    async startBgv() {
        const d = this.state.drawer;
        if (!d) { return; }
        await this.act("open_bgv", { requisition_id: d.id });
        this.state.openPanel = "bgv";
    }

    async setBgv(item, result) {
        await this.act("set_bgv_item", { item_id: item.id, result,
                                         note: item.note || "" });
    }

    startNote(item) {
        this.state.noting = { item_id: item.id, name: item.name,
                              result: item.result, note: item.note || "" };
    }

    cancelNote() { this.state.noting = null; }

    async saveNote() {
        const form = this.state.noting;
        if (!form) { return; }
        const res = await this.act("set_bgv_item", {
            item_id: form.item_id, result: form.result, note: form.note,
        });
        if (res) { this.state.noting = null; }
    }

    startOverride() {
        const bgv = this.journey.bgv || {};
        this.state.overriding = { bgv_id: bgv.id, note: "" };
    }

    cancelOverride() { this.state.overriding = null; }

    async saveOverride() {
        const form = this.state.overriding;
        if (!form) { return; }
        if (!form.note.trim()) {
            this.notif.add(
                _t("Say why we are going ahead. In a year this sentence is the only thing that will explain the decision."),
                { type: "warning" });
            return;
        }
        const res = await this.act("bgv_override", { ...form });
        if (res) { this.state.overriding = null; }
    }

    // ------------------------------------------------------- the documents
    async askForDocuments() {
        const offer = this.offer;
        if (!offer.id) { return; }
        await this.act("request_documents", { offer_id: offer.id });
        this.state.openPanel = "documents";
    }

    async remindDocuments() {
        await this.act("remind_documents", { offer_id: this.offer.id });
    }

    async copyDocLink() {
        const res = await this.act("copy_doc_link", { offer_id: this.offer.id },
                                   { reload: false, silent: true });
        if (res && res.link) {
            // A STICKY NOTIFICATION AND NOT A CLIPBOARD WRITE: the clipboard
            // API is refused outside a secure context and in a cross-origin
            // frame, and a copy button that silently does nothing is worse
            // than a link somebody can see and select.
            this.notif.add(res.link, { type: "info", sticky: true,
                                       title: _t("Their own link") });
        }
    }

    // ------------------------------------------------------------ the offer
    async draftOffer() {
        const d = this.state.drawer;
        if (!d) { return; }
        const res = await this.act("draft_offer", { requisition_id: d.id });
        if (res) { this.state.openPanel = "offer"; }
    }

    startLine(line) {
        this.state.lineForm = line
            ? { line_id: line.id, name: line.name, kind: line.kind,
                amount: line.amount, period: line.period, note: line.note }
            : { line_id: 0, name: "", kind: "earning", amount: 0,
                period: "monthly", note: "" };
    }

    cancelLine() { this.state.lineForm = null; }

    async saveLine() {
        const form = this.state.lineForm;
        if (!form) { return; }
        if (!form.name.trim()) {
            this.notif.add(
                _t("Say what the line is. A number on its own is a number nobody can check."),
                { type: "warning" });
            return;
        }
        const res = await this.act("offer_line", {
            offer_id: this.offer.id, ...form,
            amount: Number(form.amount) || 0,
        });
        if (res) { this.state.lineForm = null; }
    }

    async removeLine(line) {
        await this.act("offer_line", { offer_id: this.offer.id,
                                       line_id: line.id, remove: true });
    }

    async setOfferField(field, value) {
        await this.act("offer_set", { offer_id: this.offer.id,
                                      [field]: value });
    }

    async previewLetter() {
        const res = await this.act("offer_letter", { offer_id: this.offer.id },
                                   { reload: false, silent: true });
        if (res) {
            this.state.letter = { html: markup(res.html || ""),
                                  id: this.offer.id };
        }
    }

    closeLetter() { this.state.letter = null; }

    async submitOffer() {
        await this.act("submit_offer", { offer_id: this.offer.id });
    }

    async sendOffer(force = false) {
        await this.act("send_offer", { offer_id: this.offer.id, force });
    }

    async openLetterPdf() {
        await this.act("open_letter", { offer_id: this.offer.id },
                       { reload: false });
    }

    async copyOfferLink() {
        const res = await this.act("copy_offer_link",
                                   { offer_id: this.offer.id },
                                   { reload: false, silent: true });
        if (res && res.link) {
            this.notif.add(res.link, { type: "info", sticky: true,
                                       title: _t("Their own link") });
        }
    }

    // ------------------------------------------------------------- signing
    startSigning() {
        this.state.signing = { filename: "", data: "", mimetype: "",
                               signed_on: "" };
    }

    cancelSigning() { this.state.signing = null; }

    /**
     * The signed copy, read in the browser and sent as base64.
     *
     * A FILE INPUT AND NOT A DROP ZONE: this is pressed once per hire, by
     * somebody who has the file open in another window, and a drop zone is a
     * bigger target for a smaller need.
     */
    onSignedFile(ev) {
        const file = ev.target.files && ev.target.files[0];
        if (!file || !this.state.signing) { return; }
        if (file.size > 5 * 1024 * 1024) {
            this.notif.add(
                _t("That file is bigger than 5 MB. A scan of a signed letter is usually well under that."),
                { type: "warning" });
            ev.target.value = "";
            return;
        }
        const reader = new FileReader();
        reader.onload = () => {
            const raw = String(reader.result || "");
            this.state.signing.data = raw.slice(raw.indexOf(",") + 1);
            this.state.signing.filename = file.name;
            this.state.signing.mimetype = file.type;
        };
        reader.readAsDataURL(file);
    }

    async saveSigning() {
        const form = this.state.signing;
        if (!form) { return; }
        if (!form.data) {
            this.notif.add(
                _t("Attach the copy they signed. Recording a signature with nothing behind it is the one thing this screen must never let anybody do."),
                { type: "warning" });
            return;
        }
        const res = await this.act("record_signed", {
            offer_id: this.offer.id, ...form,
        });
        if (res) { this.state.signing = null; }
    }

    async closeOffer() {
        await this.act("close_offer", { offer_id: this.offer.id });
    }

    // ----------------------------------------------------------- the agency
    async setAgency(vendorId) {
        const d = this.state.drawer;
        if (!d) { return; }
        await this.act("set_agency", { requisition_id: d.id,
                                       vendor_id: Number(vendorId) || 0 });
    }

    // ------------------------------------------------------------ the cover
    startCover() {
        const today = new Date();
        const back = new Date();
        back.setDate(back.getDate() + 14);
        const pad = (n) => String(n).padStart(2, "0");
        const iso = (w) => `${w.getFullYear()}-${pad(w.getMonth() + 1)}-`
            + `${pad(w.getDate())}`;
        this.state.coverForm = { cover_user_id: "", date_from: iso(today),
                                 date_to: iso(back), reason: "" };
    }

    cancelCover() { this.state.coverForm = null; }

    async saveCover() {
        const form = this.state.coverForm;
        if (!form) { return; }
        if (!form.cover_user_id) {
            this.notif.add(_t("Say who is standing in."), { type: "warning" });
            return;
        }
        if (!form.reason.trim()) {
            this.notif.add(
                _t("Say why. A cover request with no reason is one nobody can agree to in good conscience."),
                { type: "warning" });
            return;
        }
        const res = await this.act("request_cover", { ...form });
        if (res) { this.state.coverForm = null; }
    }

    async openCovers() {
        await this.act("open_covers", {}, { reload: false });
    }

    // =====================================================================
    //  RECRUIT P1 — the board
    // =====================================================================
    get board() { return (this.state.drawer && this.state.drawer.board) || {}; }

    get canMove() { return !!this.board.can_move; }

    /** May THIS card be ticked, dragged or advanced. On a role page that is
     *  the role's answer; the Applicants register (P3a) answers per card,
     *  because its cards come from many roles. */
    kcMove(cd) { return this.canMove; }

    get cards() { return (this.state.drawer && this.state.drawer.candidates_list) || []; }

    cardById(id) { return this.cards.find((c) => c.id === id); }

    // The Applicants register supplies its own columns instead of a role board.
    get candidateStages() { return this.board.stages || []; }

    stageByKey(key) {
        return this.candidateStages.find((s) => s.key === key) || this.railRows.find((s) => s.key === key);
    }

    get descriptionBody() {
        const body = this.state.drawer.job_description.body;
        if (this._descriptionSource !== body) {
            this._descriptionSource = body;
            this._descriptionMarkup = markup(body); // server allow-list for tags and safe links
        }
        return this._descriptionMarkup;
    }

    descriptionVersion(jd) {
        return jd.current && jd.since
            ? _t("Version %(number)s, in use since %(date)s", { number: jd.version, date: jd.since })
            : _t("Version %s", jd.version);
    }

    async copyDescription() {
        const el = this.descriptionRef.el;
        if (!el) { return; }
        try {
            await navigator.clipboard.writeText(el.innerText);
            this.notif.add(_t("Copied"), { type: "success" });
        } catch {
            const range = document.createRange();
            range.selectNodeContents(el);
            const selection = window.getSelection();
            selection.removeAllRanges();
            selection.addRange(range);
            this.notif.add(_t("The text is selected. Use Copy on your device."), { type: "info" });
        }
    }

    async refreshEmailHistory(id, address) {
        if (address && this.state.cand?.id === id) { this.state.cand.email = address; }
        try {
            const timeline = await this.orm.call("pb.hiring", "get_timeline", [id]);
            if (this.state.cand?.id === id) { this.state.cand.timeline = timeline; }
        } catch (e) { this.fail(e); }
    }

    get detailSections() {
        return [
            // OPENROLE P6: the offer moved to the role's own "Offers" tab
            { key: "description", label: _t("Job description") },
            { key: "request", label: _t("Request") },
            { key: "jd", label: _t("Advert and publishing") },
        ];
    }

    get filteredCards() {
        const f = this.state.boardFilter;
        if (!f) { return this.cards; }
        if (f === "play") { return this.cards.filter((c) => c.family === "open"); }
        return this.cards.filter((c) => (c.flags || []).includes(f));
    }

    /** The working columns: every open or done stage this role shows, plus
     *  any it hides that somebody is still sitting in (zero dead-ends). */
    get columns() {
        const by = {};
        for (const c of this.filteredCards) { (by[c.stage_id] = by[c.stage_id] || []).push(c); }
        return (this.board.stages || [])
            .filter((s) => s.family !== "closed" && (s.visible || s.count))
            .map((s) => ({
                ...s,
                cards: by[s.id] || [],
                hidden: !s.visible,
                drop: s.key !== "joined",
                limit: this.state.colLimit[s.key] || COL_PAGE,
            }));
    }

    get railRows() {
        const rows = this.candidateStages.filter((s) => s.family === "closed");
        // A drawer opened from e.g. Offers has neither board. Only the closed
        // outcomes are common to all roles and already in journey_options.
        return rows.length ? rows : this.state.journey.stages.filter((s) => s.family === "closed");
    }

    get railTotal() { return this.railRows.reduce((n, s) => n + (s.count || 0), 0); }

    get closedCards() {
        return this.filteredCards.filter((c) => c.family === "closed");
    }

    get hiddenStages() {
        return (this.board.stages || []).filter((s) => s.family === "open" && !s.visible && !s.always_on);
    }

    get roleGlance() {
        const pick = (key) => () => { this.state.boardFilter = this.state.boardFilter === key ? "" : key; this.state.roleTab = "board"; };
        return (this.board.role_glance || []).map((g) => ({ ...g, run: g.n ? pick(g.key) : null }));
    }

    get flatOrder() {
        const out = [];
        for (const col of this.columns) {
            for (const c of col.cards.slice(0, col.limit)) { out.push(c.id); }
        }
        return out;
    }

    daysHere(s) {
        if (s.avg_days === null || s.avg_days === undefined) { return _t("no timings yet"); }
        if (s.avg_days < 1) { return _t("under a day here"); }
        const n = Math.round(s.avg_days);
        return n === 1 ? _t("~1 day here") : _t("~%s days here", n);
    }

    colEmptyText(col) {
        if (col.key === "offer") {
            return this.board.request_agreed
                ? _t("The person you want to make an offer to. Sending needs the request agreed — it is.")
                : _t("The person you want to make an offer to. Sending needs the request agreed — it is not yet.");
        }
        if (col.key === "joined") {
            return _t("Joined is set when you confirm the person started, from their offer.");
        }
        return col.meaning || _t("Nobody is here yet.");
    }

    /** An empty column folds to a strip so the board scrolls less. Dragging
     *  over a strip opens it (CSS, on `is-over`); a card landing keeps it
     *  open because it is no longer empty. A press opens one to read it. */
    isFolded(col) { return !col.cards.length && !this.state.colOpen[col.key]; }

    toggleFold(col) { this.state.colOpen[col.key] = !this.state.colOpen[col.key]; }

    showMore(col) { this.state.colLimit[col.key] = (this.state.colLimit[col.key] || COL_PAGE) + COL_MORE; }

    /** RECRUIT P3: the request's own chip, worded by the server. */
    get requestChip() {
        const r = this.state.drawer || {};
        return { label: r.request_label || "", tone: r.request_tone || "" };
    }

    get seatsLabel() {
        const r = this.state.drawer || {};
        const seats = r.headcount || 1;
        const filled = r.filled_count || 0;
        return seats === 1 ? _t("1 opening · %s filled", filled) : _t("%(n)s openings · %(f)s filled", { n: seats, f: filled });
    }

    funnelTitle(row) {
        return (row.funnel || []).filter((f) => f.family !== "closed").map((f) => `${f.count} ${f.name}`).join(" · ");
    }

    // ------------------------------------------------------------- hints
    readHints() {
        try {
            return JSON.parse(window.localStorage.getItem(HINTS_KEY) || "[]") || [];
        } catch {
            return [];
        }
    }

    get hints() {
        const all = this.canMove ? [
            { key: "drag", icon: "grip", text: _t("Drag a card to move someone.") },
            { key: "numbers", icon: "filter", text: _t("Press a number to narrow the board.") },
            { key: "undo", icon: "undo", text: _t("Everything you move can be undone.") },
        ] : [
            { key: "view", icon: "eye", text: _t("Only recruiters and the talent lead move candidates.") },
            { key: "numbers", icon: "filter", text: _t("Press a number to narrow the board.") },
            { key: "note", icon: "pencil", text: _t("Open anyone to read their story and leave a note.") },
        ];
        return all.filter((h) => !this.state.hintsSeen.includes(h.key));
    }

    dismissHint(key) {
        this.state.hintsSeen = [...this.state.hintsSeen, key];
        try { window.localStorage.setItem(HINTS_KEY, JSON.stringify(this.state.hintsSeen)); } catch { /* a private window: fine */ }
    }

    dismissAllHints() {
        for (const h of this.hints) { this.dismissHint(h.key); }
    }

    // --------------------------------------------------------- selection
    isSel(id) { return this.state.sel.includes(id); }

    toggleSel(card, ev) {
        if (!this.canMove) { return; }
        const sel = this.state.sel;
        if (ev && ev.shiftKey && this.state.lastPick) {
            const order = this.flatOrder;
            const a = order.indexOf(this.state.lastPick);
            const b = order.indexOf(card.id);
            if (a > -1 && b > -1) {
                const [lo, hi] = a < b ? [a, b] : [b, a];
                this.state.sel = [...new Set([...sel, ...order.slice(lo, hi + 1)])];
                this.state.lastPick = card.id;
                return;
            }
        }
        this.state.sel = sel.includes(card.id) ? sel.filter((i) => i !== card.id) : [...sel, card.id];
        this.state.lastPick = card.id;
    }

    clearSel() { this.state.sel = []; this.state.lastPick = null; }

    onCardClick(ev, card) {
        this.state.focusId = card.id;
        if (this.canMove && (ev.shiftKey || ev.metaKey || ev.ctrlKey || this.state.sel.length)) {
            this.toggleSel(card, ev);
            return;
        }
        this.openCand(card.id);
    }

    // ------------------------------------------------------------ moving
    onCardDrop(element, parent) {
        const id = Number(element && element.dataset.id);
        const to = parent && parent.dataset.key;
        const card = this.cardById(id);
        if (!card || !to) { return; }
        const ids = this.state.sel.includes(id) ? [...this.state.sel] : [id];
        if (to === "__closed") {
            this.openOutcome(ids);
            return;
        }
        if (to === card.stage_key && ids.length === 1) { return; }
        this.moveTo(ids, to);
    }

    /** Move now, tell the server, and let Undo put it back. The card lands
     *  in its new column before the answer comes (it is the hero moment);
     *  a refusal puts the board back as the server has it. */
    async moveTo(ids, key, extra = {}) {
        const target = this.stageByKey(key);
        if (!target || !ids.length) { return; }
        for (const id of ids) {
            const c = this.cardById(id);
            if (!c || c.stage_key === key) { continue; }
            const from = this.stageByKey(c.stage_key);
            if (from) { from.count = Math.max(0, (from.count || 0) - 1); }
            target.count = (target.count || 0) + 1;
            Object.assign(c, { stage_key: key, stage_id: target.id, stage: target.name, family: target.family });
        }
        this.state.landed = ids;
        clearTimeout(this._landTimer);
        this._landTimer = setTimeout(() => { this.state.landed = []; }, 700);
        this.state.sel = [];
        let res = null;
        try {
            res = await this.orm.call("pb.hiring", "act", ["journey_stage", { applicant_ids: ids, key, ...extra }]);
        } catch (e) {
            this.fail(e);
            await this.reloadRole();
            return null;
        }
        this.showToast(res);
        await this.reloadRole();
        if (this.state.cand && ids.includes(this.state.cand.id)) { await this.openCand(this.state.cand.id, { quiet: true }); }
        return res;
    }

    showToast(res) {
        if (!res || !res.note) { return; }
        clearTimeout(this._toastTimer);
        this.state.toast = { text: res.note, moved: res.moved || [], prompt: res.interview_prompt || null };
        this._toastTimer = setTimeout(() => { this.state.toast = null; }, TOAST_MS);
    }

    closeToast() { clearTimeout(this._toastTimer); this.state.toast = null; }

    async undoToast() {
        const t = this.state.toast;
        if (t && t.undo) {
            // RECRUIT P4: a share, a note, a tag — anything that carries its
            // own way back.
            this.closeToast();
            await t.undo();
            return;
        }
        if (!t || !t.moved.length) { return; }
        this.closeToast();
        const groups = {};
        for (const m of t.moved) { (groups[m.from_key] = groups[m.from_key] || []).push(m.id); }
        let last = null;
        for (const [key, ids] of Object.entries(groups)) {
            if (!key) { continue; }
            try {
                last = await this.orm.call("pb.hiring", "act", ["journey_stage", { applicant_ids: ids, key, undo: true }]);
            } catch (e) {
                this.fail(e);
            }
        }
        await this.reloadRole();
        if (last) {
            this.state.toast = { text: last.note, moved: [], prompt: null };
            this._toastTimer = setTimeout(() => { this.state.toast = null; }, TOAST_MS);
        }
    }

    async toastPrompt() {
        const p = this.state.toast && this.state.toast.prompt;
        this.closeToast();
        if (p) { await this.openCand(p.applicant_id); }
    }

    nextKeyFor(card) {
        const cols = this.columns.filter((c) => c.family === "open");
        const i = cols.findIndex((c) => c.key === card.stage_key);
        const next = i > -1 ? cols[i + 1] : cols[1];
        return next ? next.key : "";
    }

    async advance(card) {
        const key = this.nextKeyFor(card);
        if (!key) {
            this.notif.add(_t("They are at the last working column. The offer comes next, from the Offers tab."), { type: "info" });
            return;
        }
        await this.moveTo([card.id], key);
    }

    notThisTimeKey(card) {
        return CV_STAGES.includes(card.stage_key) ? "cv_reject" : "interview_reject";
    }

    openOutcome(ids, key = "") {
        const first = this.cardById(ids[0]);
        this.state.outcome = {
            ids, key: key || (first ? this.notThisTimeKey(first) : "cv_reject"),
            reason: "", hold_until: "", send_email: false,
        };
    }

    async saveOutcome() {
        const o = this.state.outcome;
        if (!o) { return; }
        this.state.outcome = null;
        await this.moveTo(o.ids, o.key, {
            reason: o.reason, hold_until: o.key === "on_hold" ? o.hold_until : "",
            send_email: ["cv_reject", "interview_reject"].includes(o.key) && o.send_email,
        });
    }

    notThisTime(card) { this.openOutcome([card.id], this.notThisTimeKey(card)); }

    openMoveMenu(ids) {
        if (!this.canMove || !ids.length) { return; }
        this.state.moveMenu = { ids };
    }

    get moveTargets() {
        return (this.board.stages || []).filter((s) => s.key !== "joined" && (s.family === "closed" || s.visible || s.count));
    }

    async pickMove(stage) {
        const m = this.state.moveMenu;
        this.state.moveMenu = null;
        if (!m) { return; }
        if (stage.family === "closed") { this.openOutcome(m.ids, stage.key); return; }
        await this.moveTo(m.ids, stage.key);
    }

    openMoveMenuSel() { this.openMoveMenu([...this.state.sel]); }

    startMessageSel() { this.startMessageMany([...this.state.sel]); }

    moreLabel(col) { return _t("Show %s more", Math.min(COL_MORE, col.cards.length - col.limit)); }

    activityText(ac) {
        return ac.from ? _t("moved from %(from)s to %(to)s", { from: ac.from, to: ac.to }) : _t("arrived in %s", ac.to);
    }

    byLabel(who) { return _t("· by %s", who); }

    get outcomeTitle() {
        const o = this.state.outcome;
        if (!o) { return ""; }
        if (o.ids.length !== 1) { return _t("Close %s people as…", o.ids.length); }
        const card = this.cardById(o.ids[0]) || (this.state.cand?.id === o.ids[0] && this.state.cand);
        return _t("Close %s as…", card?.name || "");
    }

    get closeAsLabel() {
        const o = this.state.outcome;
        return _t("Close as %s", ((o && this.stageByKey(o.key)) || {}).name || "");
    }

    get moveTitle() {
        const m = this.state.moveMenu;
        if (!m) { return ""; }
        return m.ids.length === 1
            ? _t("Move %s to…", (this.cardById(m.ids[0]) || {}).name || "")
            : _t("Move %s people to…", m.ids.length);
    }

    get noteTitle() { return _t("A note on %s", (this.state.noteForm && this.state.noteForm.name) || ""); }

    opinionsTitle(sc) { return _t("Opinions · round %(n)s · %(when)s", { n: sc.round_no, when: this.dayShort(sc.when) }); }

    get selLabel() { return _t("%s selected", this.state.sel.length); }

    get recruiterLabel() { return _t("%s recruits", (this.state.drawer && this.state.drawer.recruiter) || ""); }

    tabLabel(key) {
        return { board: _t("Board"), interviews: _t("Interviews"), offers: _t("Offers"), details: _t("Details"),
                 activity: _t("Activity") }[key] || key;
    }

    bulkNotThisTime() {
        if (this.state.sel.length) { this.openOutcome([...this.state.sel]); }
    }

    // ----------------------------------------------- a hidden stage, shown
    startShowStages() {
        this.state.showStages = { picked: [] };
    }

    toggleShowStage(id) {
        const f = this.state.showStages;
        f.picked = f.picked.includes(id) ? f.picked.filter((i) => i !== id) : [...f.picked, id];
    }

    async saveShowStages() {
        const f = this.state.showStages;
        if (!f || !f.picked.length) { this.state.showStages = null; return; }
        const res = await this.act("role_stages", { requisition_id: this.state.drawer.id, add_ids: f.picked });
        if (res) { this.state.showStages = null; }
    }

    // -------------------------------------------------- the candidate drawer
    async openCand(id, { quiet = false, focusApplications = false } = {}) {
        if (!quiet) { this.state.candBusy = true; }
        this.state.focusId = id;
        try {
            const candidate = await this.orm.call("pb.hiring", "get_candidate", [id]);
            if (focusApplications) {
                this.applicationsRevision = (this.applicationsRevision || 0) + 1;
                candidate.focusApplications = this.applicationsRevision;
            }
            this.state.cand = candidate;
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.candBusy = false;
        }
    }

    closeCand() { this.state.cand = null; }

    /** WF2 P4b: "where this is" from Workflow Studio, drawn at the top of
     *  the drawer only when a workflow or a stage has something to say.
     *  Looked up by registry, so this screen never imports the strip. */
    get wfStrip() { return registry.category("pb_record_strips").get("workflow", null); }

    async openApplication(row, focusApplications = false) {
        if (this.state.drawer && this.state.drawer.id !== row.role_id) {
            await this.openRole(row.role_id);
        }
        await this.openCand(row.id, { focusApplications });
        if (focusApplications) { return; }
        const drawer = document.querySelector(".pbhr .pbhr-cdrawer");
        if (drawer) { drawer.scrollTop = 0; }
    }

    async applicationsChanged(row, note) {
        this.notif.add(note, { type: "success" });
        this.closeCand();
        this.clearSel();
        await Promise.all([this.reloadRole(), this.refreshKitList()]);
        await this.openApplication(row, true);
    }

    // RECRUIT P2: the role's application form — edit it, or start again
    // from a template (the role always gets its own copy).
    openForms(formId) {
        this.action.doAction("pb_hiring.action_pb_hiring_forms", {
            additionalContext: { pb_form_id: formId },
        });
    }

    async changeRoleForm() {
        const tid = Number(this.state.formPick);
        if (!tid || !this.state.drawer) { return; }
        const res = await this.act("form_copy_to_role", { template_id: tid, requisition_id: this.state.drawer.id }, { reload: false });
        if (res) { this.state.formPick = null; await this.reloadRole(); }
    }

    /** Arrow keys move to the next card without closing the drawer. */
    async stepCand(delta) {
        const order = this.flatOrder.concat(this.closedCards.map((c) => c.id).filter((id) => !this.flatOrder.includes(id)));
        const at = order.indexOf(this.state.cand ? this.state.cand.id : this.state.focusId);
        const next = order[at + delta];
        if (next) { await this.openCand(next, { quiet: true }); this.scrollToCard(next); }
    }

    scrollToCard(id) {
        const el = this.boardRef.el && this.boardRef.el.querySelector(`[data-id="${id}"]`);
        if (el && el.scrollIntoView) { el.scrollIntoView({ block: "nearest", inline: "nearest" }); }
    }

    async runNextBox(box, which = "main") {
        const step = which === "main" ? box : box[which];
        if (!step || !step.verb) { return; }
        const cand = this.state.cand;
        const payload = step.payload || {};
        if (step.verb === "advance") {
            const card = this.cardById(cand.id);
            if (card) { await this.advance(card); }
            return;
        }
        if (step.verb === "schedule_open") { this.startSchedule({ id: cand.id, name: cand.name }); return; }
        if (step.verb === "no_show_open") { this.startNoShow({ id: payload.interview_id, candidate: cand.name }); return; }
        const res = await this.act(step.verb, payload);
        if (res && res.link) {
            this.notif.add(res.link, { type: "info", sticky: true, title: _t("Their own link") });
        }
    }

    candScreen(tag) {
        const cand = this.state.cand;
        if (!cand) { return; }
        this.screen({ id: cand.id, name: cand.name }, tag);
    }

    candCard() {
        const cand = this.state.cand;
        return cand ? (this.cardById(cand.id) || { id: cand.id, name: cand.name, stage_key: cand.stage_key }) : null;
    }

    startNoteFor(id, name) { this.state.noteForm = { applicant_id: id, name, body: "" }; }

    async saveNote2() {
        const f = this.state.noteForm;
        if (!f || !f.body.trim()) { this.notif.add(_t("Write the note first."), { type: "warning" }); return; }
        const res = await this.act("candidate_note", { applicant_id: f.applicant_id, body: f.body });
        if (res) { this.state.noteForm = null; }
    }

    async addCandidate() {
        await this.act("add_candidate", { requisition_id: this.state.drawer.id }, { reload: false });
    }

    whenShort(stored) { return this.boardDate(stored, "ccc d MMM, HH:mm"); }

    dayShort(stored) { return this.boardDate(stored, "d MMM"); }

    get lockedTitle() { return _t("Only recruiters and the talent lead move candidates"); }

    // ------------------------------------------------------------ keyboard
    get anyDialog() {
        const s = this.state;
        return !!(s.outcome || s.moveMenu || s.showStages || s.noteForm || s.messageForm
            || s.openingRole || s.asking || s.declining || s.budgetEdit
            || s.writingJd || s.moving || s.scheduling || s.rescheduling || s.noShowing || s.debriefing
            || s.rejecting || s.noting || s.overriding || s.lineForm || s.letter || s.signing || s.coverForm);
    }

    onKey(ev) {
        const apps = ev.target?.closest?.(".pbhr-apps");
        if (apps && (ev.key !== "Escape" || apps.classList.contains("is-editing"))) { return; }
        if (this.state.view !== "role") { return; }
        const t = ev.target;
        const typing = t && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName));
        if (ev.key === "Escape") {
            const s = this.state;
            let done = true;
            if (s.outcome) { s.outcome = null; }
            else if (s.moveMenu) { s.moveMenu = null; }
            else if (s.showStages) { s.showStages = null; }
            else if (s.noteForm) { s.noteForm = null; }
            else if (typing || this.anyDialog) { done = false; }
            else if (s.cand) { this.closeCand(); }
            else if (s.sel.length) { this.clearSel(); }
            else if (s.boardFilter) { s.boardFilter = ""; }
            else { done = false; }
            if (done) { ev.stopPropagation(); ev.preventDefault(); }
            return;
        }
        if (typing || this.anyDialog || ev.metaKey || ev.ctrlKey || ev.altKey) { return; }
        if (this.state.roleTab !== "board") { return; }
        const key = ev.key;
        if (this.state.cand) {
            if (key === "ArrowDown" || key === "ArrowRight") { ev.preventDefault(); this.stepCand(1); return; }
            if (key === "ArrowUp" || key === "ArrowLeft") { ev.preventDefault(); this.stepCand(-1); return; }
            const c = this.state.cand;
            if (c.merged) { return; }
            if ((key === "m" || key === "M") && this.canMove) { ev.preventDefault(); this.openMoveMenu([c.id]); return; }
            if ((key === "e" || key === "E") && c.can_recruit) { ev.preventDefault(); this.startMessage({ id: c.id, name: c.name }); return; }
            if (key === "n" || key === "N") { ev.preventDefault(); this.startNoteFor(c.id, c.name); return; }
            return;
        }
        const cols = this.columns.map((col) => col.cards.slice(0, col.limit).map((c) => c.id)).filter((l) => l.length);
        if (!cols.length) { return; }
        let ci = -1;
        let ri = -1;
        cols.forEach((list, i) => { const j = list.indexOf(this.state.focusId); if (j > -1) { ci = i; ri = j; } });
        const focus = (id) => { this.state.focusId = id; this.scrollToCard(id); };
        if (["ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight"].includes(key)) {
            ev.preventDefault();
            if (ci < 0) { focus(cols[0][0]); return; }
            if (key === "ArrowDown") { focus(cols[ci][Math.min(ri + 1, cols[ci].length - 1)]); }
            if (key === "ArrowUp") { focus(cols[ci][Math.max(ri - 1, 0)]); }
            if (key === "ArrowRight" && ci < cols.length - 1) { focus(cols[ci + 1][Math.min(ri, cols[ci + 1].length - 1)]); }
            if (key === "ArrowLeft" && ci > 0) { focus(cols[ci - 1][Math.min(ri, cols[ci - 1].length - 1)]); }
            return;
        }
        const target = this.state.sel.length ? [...this.state.sel] : (this.state.focusId ? [this.state.focusId] : []);
        if (key === "Enter" && this.state.focusId) { ev.preventDefault(); this.openCand(this.state.focusId); return; }
        if ((key === "m" || key === "M") && target.length) { ev.preventDefault(); this.openMoveMenu(target); return; }
        if ((key === "e" || key === "E") && target.length && this.canMove) { ev.preventDefault(); this.startMessageMany(target); return; }
        if ((key === "n" || key === "N") && this.state.focusId) {
            ev.preventDefault();
            const c = this.cardById(this.state.focusId);
            if (c) { this.startNoteFor(c.id, c.name); }
            return;
        }
        if (key === " " && this.state.focusId && this.canMove) {
            ev.preventDefault();
            const c = this.cardById(this.state.focusId);
            if (c) { this.toggleSel(c, ev); }
        }
    }

    // ------------------------------------------------------------ the words
    /**
     * "1 role" and "3 roles", never "1 role(s)" (R46). Both words are passed
     * whole so the sentence can be translated as a sentence.
     */
    counted(n, one, many) { return n === 1 ? one : many; }

    daysWords(n) {
        if (!n) { return _t("opened today"); }
        if (n === 1) { return _t("open for a day"); }
        return _t("open for %s days", n);
    }

    money(amount, currency) {
        const n = Number(amount || 0);
        return `${n.toLocaleString()} ${currency || ""}`.trim();
    }
}

registry.category("actions").add("pb_hiring_board", PbHiringBoard);
