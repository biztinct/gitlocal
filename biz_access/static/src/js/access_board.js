/** @odoo-module **/
/**
 * `pb_access_board` — the Access home behind the Settings cog.
 *
 * ONE HOME, AND LENSES OVER THE SAME TRUTH.
 *
 *   **Roles** — "who can do what". Each role is a card carrying its plain name,
 *   the sentence saying WHAT IT LETS SOMEONE DO, and the faces of the people
 *   who hold it. The sentence is the hero: a permission group called "Manager"
 *   tells nobody anything, and every mistake this screen exists to prevent
 *   starts with somebody granting a thing they could not name. Opened out, a
 *   card answers the three questions in the order somebody asks them: what does
 *   it OPEN, what does it LET THEM DO, and who HOLDS it.
 *
 *   **People** — "what does this person have". A searchable list of everybody
 *   with a login, and beside it a PASSPORT: their left menu drawn as they see
 *   it, and every role they carry with the reason they carry it. The picture of
 *   the menu is the hero, because "I cannot find the pay run screen" is the
 *   sentence this lens exists to answer, and a list of permission names does
 *   not answer it.
 *
 *   **Screens** — "who sees this screen". The left menu drawn AS the left menu,
 *   in its own order and with its own icons, each entry carrying the ROLES that
 *   open it and — while the spectacles are on — whether that person can open
 *   it. It is also the only place a gate is edited, which is the point: before
 *   it, the only way to change one was a list of permission-group names, and
 *   that is exactly why the live menu ended up with no gates on it at all.
 *
 *   **Hand-overs** — "who is covering for whom". A running hand-over shows the
 *   days left on it, because the thing worth knowing about temporary access is
 *   when it stops being temporary.
 *
 * THE LENS BAR IS A REGISTRY, NOT A ROW OF BUTTONS. `LENS_REGISTRY` below is
 * the list, the bar draws whatever is in it, and the body switches on the key —
 * which is how the Screens lens landed as one line in that array plus a branch
 * in the template rather than as a rewrite of this file.
 *
 * "SEE IT AS…" IS A VIEW AND CAN NEVER BE ANYTHING ELSE. The header picker
 * repaints the lenses as somebody else's reality; `state.seeing` is where that
 * choice lives and `state.seeingHeld` is what they hold. Nothing in this file
 * passes either into a write: granting and lending both name their target
 * outright, in their own dialog, and the simulator has no way to reach them.
 * The next lens subscribes by reading those two, and by nothing else.
 *
 * WHICH SCREENS A ROLE OPENS IS NOT DECIDED HERE, AND MUST NOT BE. It is worked
 * out on the server, by the same rule the left menu itself uses, and arrives
 * ready to draw (`pb.access.role_detail` / `preview_rail`). A copy of that rule
 * in this file would be a second answer to a question that must only ever have
 * one — and it would be the answer somebody trusts while it is wrong.
 *
 * THE DIALOG SHOWS THE SENTENCE BEFORE THE BUTTON. Granting and delegating both
 * put the description in front of the person doing it, at full size, with the
 * name of the person it will apply to. No confirmation dialog that only says
 * "Are you sure?" — a question nobody can answer is not a safety rail.
 *
 * THE ADMINISTRATOR PERMISSION IS NOT ON THIS SCREEN AND CANNOT BE PUT ON IT.
 * The catalogue excludes it, the model refuses it and the facade refuses it
 * again. This file does not need to know that, and deliberately does not check
 * — a client-side check on a server-side absolute is a check that will one day
 * be the only one.
 *
 * R1 — no `t-as` variable is named lt / gt / lte / gte / and / or / not / in.
 * R2 — every sentence is ONE expression.
 * R82 — people are drawn with `avatar_128`, never `image_128`: the latter
 * renders a grey camera when the field is unset, which answers 200 and looks
 * broken only to a human.
 */
import { Component, useRef, useState, onWillStart, useExternalListener } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { deserializeDateTime, formatDateTime } from "@web/core/l10n/dates";
import { ic } from "@pb_import_kit/js/import_icons";
import { HubBackChip, hubBack } from "@pb_hub/js/hub_nav";
import { featureForAction, featureGate } from "@pb_hub/js/hub_features";
import { PbMiniRail, railIcon } from "@biz_access/js/mini_rail";

/**
 * The lenses this home offers, in the order they are offered.
 *
 * The left-menu editor is the next one, and adding it is a line here plus a
 * branch in the template — which is the point of writing it down as data rather
 * than as a row of hard-coded buttons.
 */
const LENS_REGISTRY = [
    { key: "roles", icon: "idCard", label: _t("Roles") },
    { key: "people", icon: "users", label: _t("People") },
    { key: "screens", icon: "compass", label: _t("Screens") },
    { key: "handovers", icon: "arrowLeftRight", label: _t("Hand-overs") },
];

/** The context key a card or a palette row deep-links a lens through. */
const LENS_CONTEXT_KEY = "pb_lens";

/** How long the People search waits before asking the server. */
const SEARCH_PAUSE = 220;

/** The sign-in slip (first logins and NEWHIRE P8's new slips): one per person,
 *  English and Vietnamese, printed from a new window by the browser. `res` is
 *  the answer of `create_worker_logins` or `reissue_sign_in_slips`. */
export function printSignInSlips(res, notif) {
        if (!res || !res.created.length) { return; }
        const esc = (v) => String(v || "").replace(/[&<>"']/g,
            (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
        const url = esc(res.url || window.location.origin);
        const slips = res.created.map((c) => `
          <section class="slip">
            <h2>${esc(c.name)}</h2>
            <p class="dept">${esc(c.department)}</p>
            <table>
              <tr><th>${esc(_t("Address"))}<small>Địa chỉ</small></th><td>${url}</td></tr>
              <tr><th>${esc(_t("Sign in with"))}<small>Tên đăng nhập</small></th><td class="mono">${esc(c.login)}</td></tr>
              <tr><th>${esc(_t("First password"))}<small>Mật khẩu lần đầu</small></th><td class="mono big">${esc(c.password)}</td></tr>
            </table>
            <p class="note">${esc(_t("You choose your own password the first time you sign in. Keep this slip private."))}<br/>
            <i>Bạn sẽ tự đặt mật khẩu mới khi đăng nhập lần đầu. Vui lòng giữ phiếu này riêng tư.</i></p>
          </section>`).join("");
        const w = window.open("", "_blank");
        if (!w) {
            notif.add(_t("The browser blocked the new window. Allow pop-ups for this page and press Print again."),
                           { type: "warning", sticky: true });
            return;
        }
        w.document.write(`<!doctype html><html><head><meta charset="utf-8">
          <title>${esc(_t("Sign-in slips"))}</title>
          <style>
            body { font-family: -apple-system, Segoe UI, Roboto, Arial, sans-serif; color: #1B1733; margin: 16px; }
            .slip { border: 1px dashed #94A3B8; border-radius: 8px; padding: 14px 18px; margin: 0 0 14px;
                    break-inside: avoid; page-break-inside: avoid; }
            h2 { margin: 0; font-size: 17px; } .dept { margin: 2px 0 10px; color: #64748B; font-size: 12px; }
            table { border-collapse: collapse; width: 100%; } th { text-align: left; width: 38%; padding: 4px 8px 4px 0;
                    font-size: 12px; color: #475569; vertical-align: top; } th small { display: block; font-weight: 400; color: #94A3B8; }
            td { padding: 4px 0; font-size: 14px; } .mono { font-family: ui-monospace, Menlo, monospace; letter-spacing: .04em; }
            .big { font-size: 18px; font-weight: 700; } .note { font-size: 11px; color: #475569; margin: 10px 0 0; }
            @media print { body { margin: 0; } }
          </style></head><body>${slips}</body></html>`);
        w.document.close();
        w.focus();
        w.print();
}


export class PbAccessBoard extends Component {
    static template = "biz_access.PbAccessBoard";
    static components = { HubBackChip, PbMiniRail };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");

        this.back = hubBack(this.props);
        //: An answer to an older tick must never overwrite the answer to a
        //: newer one — ticking three boxes quickly is three requests, and the
        //: slowest is not the one that is true.
        this.previewSeq = 0;
        //: Same rule for the People search and the passport: an answer to an
        //: older keystroke must never overwrite the answer to a newer one.
        this.peopleSeq = 0;
        this.passportSeq = 0;
        this.searchTimer = null;

        // CAPTURE, NOT BUBBLE. Escape is a hotkey the web client already
        // handles, and its own handler stops the event before it ever reaches
        // a listener waiting on the way back up — which is why the first
        // version of this line did nothing at all. On the way DOWN nothing can
        // have swallowed it yet. Nothing here consumes the event either, so
        // the client still gets its turn.
        useExternalListener(window, "keydown", this.onKeyDown, { capture: true });

        //: Same rule again for the Screens lens and the entry beside it.
        this.screensSeq = 0;
        this.screenSeq = 0;
        this.screenList = useRef("screenList");
        this.screenDetail = useRef("screenDetail");
        //: What is being dragged, and over what. Plain fields rather than
        //: state: a drag redraws nothing until it is dropped, and putting the
        //: pointer's position into reactive state re-renders the list under the
        //: cursor forty times a second.
        this.dragFrom = null;

        // WHERE A CARD OR A ⌘K ROW ASKED US TO LAND. The Settings cog's
        // "Navigation" card opens this home on the Screens lens, and the
        // protocol's key for that is `pb_lens` (pb_hub/js/hub_nav.js) — the
        // same key every other hub in the product reads, so nobody has to
        // learn a second vocabulary to deep-link into this one.
        // SETTINGSFLOW P8a: inside a Settings step there is no action; the
        // step hands the lens over as a prop (Navigation = "screens").
        const asked = this.props.startLens || (this.props.action && this.props.action.context
                       && this.props.action.context[LENS_CONTEXT_KEY]) || "";
        const landing = LENS_REGISTRY.some((l) => l.key === asked)
            ? asked : "roles";

        this.state = useState({
            loaded: false,
            failed: "",
            board: null,

            lens: landing,             // see LENS_REGISTRY
            area: "",
            search: "",
            open: 0,                   // the role that is opened out
            detail: {},                // role id -> what it opens / lets / holders
            detailBusy: 0,

            // the role builder
            editorImpact: null, editorReview: false, editorReason: "",
            editorHistory: null, abilitySearch: "", composerTab: "abilities",
            composer: null,            // { name, description, area, abilities }
            options: null,             // the ability catalogue, read once
            preview: null,             // the left menu as a holder would see it
            creating: false,

            // the people lens
            peopleList: null,          // the rows, or null before the first read
            peopleBusy: false,
            peopleSearch: "",
            personId: 0,               // whose passport is open
            passport: null,
            passportBusy: false,
            passportFailed: "",
            addingPerson: null,          // { name, email }
            addingPersonBusy: false,
            // Employee | Staff (TIERS T2): { id, name, to, roles_ending, reason }
            switching: null,
            switchingBusy: false,
            // set a new password: { id, name, password, show }
            settingPassword: null,
            settingPasswordBusy: false,
            // the desk (sign-in card): confirm / change sign-in / zones
            deskAsk: null,             // { id, name, kind, title, line, press, icon }
            deskBusy: false,
            signIn: null,              // { id, name, login, alsoEmail }
            zones: null,
            // logins for workers: { search, data, picked, result }
            workers: null,
            workersBusy: false,
            leavers: null,             // { on }
            // WDGAP QF5: two-step required for…, sign out when idle
            signInRules: null,         // { two_step, idle }
            rulesEdit: null,           // the dialog's working copy
            rulesBusy: false,

            // the screens lens
            screens: null,             // the menu with its gates, or null
            screensBusy: false,
            screensFailed: "",
            screenId: 0,               // which entry is opened out
            screen: null,              // that entry, in full
            screenBusy: false,
            picking: false,            // the "add a role" picker is open
            pickSearch: "",
            dragOver: 0,               // the row the pointer is over

            // "see it as…" — a VIEW over the lenses, never an input to a write
            seeing: null,              // { id, name, avatar } or null for "you"
            seeingHeld: [],            // the role ids that person holds
            simOpen: false,
            simSearch: "",

            // grant / remove
            granting: null,            // { profile, mode: "grant" | "remove" }
            grantTarget: { id: 0, name: "" },
            grantReason: "",
            people: [],

            // delegate
            delegating: false,
            hand: {
                delegate_user_id: 0, delegate: "", profile_ids: [],
                kind: "temporary", date_start: "", date_end: "", reason: "",
            },

            busy: false,
        });

        onWillStart(async () => {
            await this.load();
            this.loadSignInRules();     // WDGAP QF5: the card, on any lens
            // A deep link lands ON a lens, so the lens's own read has to happen
            // before the first paint too — otherwise the card that promised the
            // menu opens on an empty pane and fills itself in afterwards.
            if (this.state.lens === "people") { await this.loadPeople(); }
            if (this.state.lens === "screens") { await this.loadScreens(); }
            const editId = this.props.action?.context?.pb_edit_role;
            if (editId && this.canManage) { await this.openRoleEditor(editId); }
        });
    }

    ic(n, s = 16) { return ic(n, s); }

    /** A LEFT-MENU icon, by the name the row actually carries.
     *
     * The Screens lens draws the menu as the menu, and an entry drawn with the
     * wrong icon is an entry somebody has to read to recognise. `railIcon` is
     * the miniature's own mapper (mini_rail.js) — one place, one answer, and a
     * plain dot for a name it cannot draw rather than a confident wrong one. */
    railIcon(n, s = 15) { return railIcon(n, s); }

    // ------------------------------------------------------------- reading
    async load() {
        try {
            this.state.board = await this.orm.call("pb.access", "get_board", [
                this.state.area || null, this.state.search || null,
            ]);
            this.state.failed = "";
        } catch (e) {
            this.state.board = null;
            this.state.failed = this._msg(
                e, _t("The access board could not be read."));
        } finally {
            this.state.loaded = true;
        }
    }

    /**
     * The door on the "sent for approval" toast.
     *
     * The approvals inbox where the product has one, and the request's own
     * form where it has not. This module is generic and may not DEPEND on
     * that inbox — but it may recognise one when it meets it, and sending
     * somebody to a raw form when a real screen exists would be the worse
     * half of that rule.
     */
    async openRequest(requestId) {
        // Where the product HAS an approvals inbox, that is where a person
        // expects to answer this — so try it first, by name, and fall back to
        // the request's own form where there is none. This module must not
        // depend on that inbox, but it may know it when it meets one.
        try {
            await this.action.doAction(
                "pb_approval_config.action_pb_approval_inbox");
            return;
        } catch {
            // no inbox on this database — the request's own form it is
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "biz.approval.request",
            res_id: requestId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    async reload() {
        this.state.loaded = false;
        // Everything opened out was read BEFORE whatever just happened, so it
        // is now a picture of a moment that has passed. Re-read the one that
        // is still open rather than leaving somebody looking at yesterday.
        this.state.detail = {};
        await this.load();
        if (this.state.open) { await this.loadDetail(this.state.open); }
        // The passport and the list beside it were also read before whatever
        // just happened. A take-back that left the rail showing the screens
        // somebody no longer has would be the worst kind of stale: the screen
        // reporting success and then contradicting it.
        if (this.state.peopleList) { await this.loadPeople(); }
        if (this.state.personId) { await this.loadPassport(this.state.personId); }
        if (this.state.screens) { await this.loadScreens(); }
        if (this.state.screenId) { await this.loadScreen(this.state.screenId); }
        if (this.state.seeing) { await this.loadSeeing(this.state.seeing.id); }
    }

    get board() { return this.state.board || {}; }
    get profiles() { return this.board.profiles || []; }
    get delegations() { return this.board.delegations || []; }
    get kpis() { return this.board.kpis || {}; }

    /** The five numbers as one quiet line; pressing one opens its lens. */
    get glance() {
        const k = this.kpis;
        const open = (lens) => () => this.setLens(lens);
        return [
            { key: "profiles", n: k.profiles || 0, label: _t("roles written down"), tone: "", run: open("roles") },
            { key: "people", n: k.people || 0, label: _t("people hold one"), tone: "", run: open("people") },
            { key: "active", n: k.active || 0, label: _t("hand-overs running now"), tone: "", run: open("handovers") },
            { key: "mine", n: k.mine || 0, label: _t("you hold yourself"), tone: "", run: null },
            { key: "entries", n: k.entries || 0, label: _t("entries on the left menu"), tone: "", run: open("screens") },
        ];
    }
    get canManage() { return Boolean(this.board.can_manage); }
    get mine() { return this.board.mine || []; }
    get lenses() { return LENS_REGISTRY; }

    setLens(key) {
        this.state.lens = key;
        // Read on first arrival, never on load: most visits to this home are
        // about a role, and a person list nobody asked for is a query nobody
        // needed.
        if (key === "people" && !this.state.peopleList) { this.loadPeople(); }
        if (key === "screens" && !this.state.screens) { this.loadScreens(); }
    }

    async setArea(key) {
        this.state.area = this.state.area === key ? "" : key;
        await this.reload();
    }

    async onSearch(ev) {
        this.state.search = ev.target.value;
        await this.load();
    }

    // ------------------------------------------------------- a role, opened out
    async toggleRole(id) {
        if (this.state.open === id) { this.state.open = 0; return; }
        this.state.open = id;
        if (!this.state.detail[id]) { await this.loadDetail(id); }
    }

    /** A card is a button, so it opens on Enter and on Space like one. */
    onRoleKey(ev, id) {
        if (ev.key !== "Enter" && ev.key !== " ") { return; }
        ev.preventDefault();
        this.toggleRole(id);
    }

    async loadDetail(id) {
        this.state.detailBusy = id;
        try {
            this.state.detail[id] = await this.orm.call(
                "pb.access", "role_detail", [id]);
        } catch (e) {
            this.state.detail[id] = { failed: this._msg(
                e, _t("That role could not be opened out.")) };
        } finally {
            this.state.detailBusy = 0;
        }
    }

    detailOf(id) { return this.state.detail[id] || null; }

    /** ONE expression per sentence, so the spaces survive (R34). */
    heldByLine(d) {
        if (!d.holder_count) { return _t("Held by nobody yet"); }
        if (d.holder_count === 1) { return _t("Held by 1 person"); }
        return _t("Held by %s people", d.holder_count);
    }

    holderNote(hd) {
        if (hd.source !== "lent") { return hd.login || ""; }
        if (!hd.until) { return _t("Lent by %s", hd.by || ""); }
        return _t("Lent by %s, until %s", hd.by || "", this.day(hd.until));
    }

    /**
     * "Plus Home and Learn, which everybody sees."
     *
     * Capped at three names and a count. A column that listed nine of them
     * would bury the two the role actually opens under the seven it does not.
     */
    everyoneLine(d) {
        const names = d.everyone || [];
        if (!names.length) { return ""; }
        if (names.length === 1) {
            return _t("Plus %s, which everybody sees.", names[0]);
        }
        if (names.length <= 3) {
            return _t("Plus %s and %s, which everybody sees.",
                      names.slice(0, -1).join(", "), names[names.length - 1]);
        }
        return _t("Plus %s and %s more, which everybody sees.",
                  names.slice(0, 3).join(", "), names.length - 3);
    }

    daysLine(d) {
        if (d.state !== "active") { return d.state_label; }
        if (!d.date_end) { return _t("Running, with no end date."); }
        if (d.days_left < 0) { return _t("Overdue — it should have ended."); }
        if (d.days_left === 0) { return _t("Ends today."); }
        if (d.days_left === 1) { return _t("Ends tomorrow."); }
        return _t("%s days left.", d.days_left);
    }

    day(s) {
        if (!s) { return ""; }
        const d = new Date(`${s}T00:00:00`);
        if (isNaN(d.getTime())) { return s; }
        return d.toLocaleDateString(undefined, {
            day: "numeric", month: "short", year: "numeric",
        });
    }

    // --------------------------------------------------------- the people lens
    /**
     * WHAT DOES THIS PERSON HAVE — the other half of the roles board.
     *
     * The list is people; the passport beside it is their LEFT MENU, drawn as
     * they see it, and then their roles with the reason they hold each one.
     * The menu comes first on purpose: "I cannot find the pay run screen" is
     * the sentence this lens exists to answer, and it is answered by a picture
     * of the thing they are looking at, not by a list of permission names.
     */
    async loadPeople() {
        const seq = ++this.peopleSeq;
        this.state.peopleBusy = true;
        try {
            const rows = await this.orm.call(
                "pb.access", "people", [this.state.peopleSearch || ""]);
            if (seq !== this.peopleSeq) { return; }
            this.state.peopleList = rows;
            if (this.canManage && !this.state.leavers) {
                this.orm.call("pb.access", "leavers_setting", [])
                    .then((r) => { this.state.leavers = r; })
                    .catch(() => {});
            }
            this.loadSignInRules();
            // LAND ON SOMEBODY, ONCE. An empty right-hand pane beside a list of
            // names is a screen asking a question it could have answered
            // itself. But only on the FIRST read: a search that swapped the
            // passport underneath somebody halfway through typing would be the
            // screen taking the page away from them.
            if (!this.state.personId) {
                const wanted = this.state.seeing ? this.state.seeing.id : 0;
                const pick = rows.find((r) => r.id === wanted)
                    || rows.find((r) => r.is_me) || rows[0];
                if (pick) { await this.loadPassport(pick.id); }
            }
        } catch (e) {
            if (seq !== this.peopleSeq) { return; }
            this.state.peopleList = [];
            this.notif.add(this._msg(e, _t("The list of people could not be read.")),
                           { type: "danger" });
        } finally {
            if (seq === this.peopleSeq) { this.state.peopleBusy = false; }
        }
    }

    /** Debounced, and searched on the SERVER — the list is the whole company. */
    onPeopleSearch(ev) {
        this.state.peopleSearch = ev.target.value;
        clearTimeout(this.searchTimer);
        this.searchTimer = setTimeout(() => this.loadPeople(), SEARCH_PAUSE);
    }

    async loadPassport(id) {
        const seq = ++this.passportSeq;
        this.state.personId = id;
        this.state.passportBusy = true;
        try {
            const catalogue = this.surfaceCatalogue();
            const [res, access] = await Promise.all([
                this.orm.call("pb.access", "passport", [id]),
                this.orm.call("pb.access", "surface_access", [
                    catalogue.map((row) => ({
                        key: row.key, groups: row.groups, action: row.action,
                        probe: row.probe,
                    })), id,
                ]),
            ]);
            if (seq !== this.passportSeq) { return; }
            this.addSurfaceAccess(res, catalogue, access);
            this.state.passport = res;
            if (this.canManage && !this.state.leavers) {
                this.orm.call("pb.access", "leavers_setting", [])
                    .then((r) => { this.state.leavers = r; })
                    .catch(() => {});
            }
            this.loadSignInRules();
            this.state.passportFailed = "";
        } catch (e) {
            if (seq !== this.passportSeq) { return; }
            this.state.passport = null;
            this.state.passportFailed = this._msg(
                e, _t("That person's access could not be read."));
        } finally {
            if (seq === this.passportSeq) { this.state.passportBusy = false; }
        }
    }

    /**
     * The screens to list under the menu entries: the ⌘K rows, filtered the
     * way ⌘K filters them for everybody on this database (hub_palette_service:
     * `isPresent`, `featureOf`), minus the rows that are only another name for
     * a screen another row lists (`sameAs` — Import Data is the Inputs tab) and
     * the rows that are not screens at all (`door: false`).
     */
    surfaceCatalogue() {
        const actions = registry.category("actions");
        const listed = [];
        for (const [index, entry] of registry.category("pb_hub_palette").getAll().entries()) {
            const label = String(entry.label || "").trim();
            if (!label || entry.door === false || typeof entry.onRun === "function") {
                continue;
            }
            const action = entry.action || {};
            if (action.tag ? !actions.contains(action.tag)
                : entry.requires && !actions.contains(entry.requires)) {
                continue;               // its module is not installed here
            }
            // A part of the product this company has not got: gone when the
            // platform said hide, listed as off when it said lock.
            const feature = featureGate(this.env, entry.feature || featureForAction(action));
            if (feature.shown) { listed.push({ index, entry, label, feature }); }
        }
        const ids = new Set(listed.map(({ entry }) => entry.id));
        const seen = new Set();
        const out = [];
        for (const { index, entry, label, feature } of listed) {
            if (entry.sameAs && ids.has(entry.sameAs)) { continue; }
            const identity = `${entry.id || index}\u0000${label}`;
            if (seen.has(identity)) { continue; }
            seen.add(identity);
            out.push({
                key: String(entry.id || `surface-${index}`),
                label, icon: entry.icon || "circle",
                action: entry.action || {},
                groups: Array.isArray(entry.groups) ? entry.groups : [],
                // A tab gated by a server question (`{model, method}`) as well
                // as groups; the facade asks it as the person.
                probe: entry.probe && entry.probe.model && entry.probe.method
                    ? { model: entry.probe.model, method: entry.probe.method }
                    : undefined,
                locked: feature.locked,
            });
        }
        return out;
    }

    addSurfaceAccess(passport, catalogue, access) {
        const byParent = new Map();
        for (const row of catalogue) {
            const result = access[row.key] || {};
            const parent = result.parent || "";
            if (!parent || row.label === parent) { continue; }
            if (!byParent.has(parent)) { byParent.set(parent, new Map()); }
            const siblings = byParent.get(parent);
            const existing = siblings.get(row.label);
            if (existing) {
                // A hub and the global palette may register the same door.
                // It is accessible if either legitimate route is accessible.
                if (result.allowed && !row.locked) { existing.state = "on"; }
            } else {
                siblings.set(row.label, {
                    id: `surface:${row.key}`,
                    label: row.label,
                    icon: row.icon,
                    state: result.allowed && !row.locked ? "on" : "off",
                    newly_lit: false,
                });
            }
        }
        for (const section of passport.rail || []) {
            for (const item of section.items || []) {
                const surfaces = byParent.get(item.label);
                // A screen cannot open through an entry that is not on their
                // menu (or is shown locked) — the rule the role builder's
                // `_rail_states` already applies to sub-entries.
                const reachable = item.state === "on";
                item.children = [
                    ...(item.children || []),
                    ...(surfaces ? [...surfaces.values()].map((child) => (
                        reachable ? child : { ...child, state: "off" })) : []),
                ];
            }
        }
    }

    get peopleRows() { return this.state.peopleList || []; }

    get passport() { return this.state.passport; }

    openAddPerson() {
        this.state.addingPerson = { name: "", email: "" };
    }

    closeAddPerson() {
        if (!this.state.addingPersonBusy) { this.state.addingPerson = null; }
    }

    onAddPersonField(field, ev) {
        this.state.addingPerson[field] = ev.target.value;
    }

    get canAddPerson() {
        const person = this.state.addingPerson;
        return Boolean(person && person.name.trim() && person.email.trim()
                       && person.email.includes("@"));
    }

    async createPerson() {
        const person = this.state.addingPerson;
        if (!person || !this.canAddPerson) { return; }
        this.state.addingPersonBusy = true;
        try {
            const result = await this.orm.call("pb.access", "create_user", [
                person.name, person.email,
            ]);
            this.state.addingPerson = null;
            this.state.peopleSearch = "";
            await this.loadPeople();
            await this.loadPassport(result.id);
            this.notif.add(result.message, {
                type: result.invitation_sent ? "success" : "warning",
                sticky: true,
            });
        } catch (e) {
            this.notif.add(
                this._msg(e, _t("That person could not be added.")),
                { type: "danger" });
        } finally {
            this.state.addingPersonBusy = false;
        }
    }

    // ------------------------------------------------- set a new password
    /**
     * The server decides who may be re-keyed (`header.password`) and checks
     * again on the write; this file only draws the answer. The password is
     * sent once and never kept: closing the dialog drops it from state.
     */
    openSetPassword(head) {
        if (!head || !head.password || !head.password.allowed) { return; }
        this.state.settingPassword = {
            id: head.id, name: head.name, password: "", show: false,
            mustChange: true,
        };
    }

    closeSetPassword() {
        if (!this.state.settingPasswordBusy) { this.state.settingPassword = null; }
    }

    onSetPasswordInput(ev) {
        if (this.state.settingPassword) {
            this.state.settingPassword.password = ev.target.value;
        }
    }

    onSetPasswordKey(ev) {
        if (ev.key === "Enter") { this.confirmSetPassword(); }
        if (ev.key === "Escape") { this.closeSetPassword(); }
    }

    toggleShowPassword() {
        const sp = this.state.settingPassword;
        if (sp) { sp.show = !sp.show; }
    }

    setPasswordTitle(sp) {
        return _t("New password for %s", this.callName(sp.name));
    }

    showPasswordTitle(sp) {
        return sp.show ? _t("Hide") : _t("Show");
    }

    /** Easy to read out over a counter: no 0/O, 1/l/I, three short groups. */
    makePassword() {
        const sp = this.state.settingPassword;
        if (!sp) { return; }
        const letters = "abcdefghjkmnpqrstuvwxyz";
        const digits = "23456789";
        const pick = (set, n) => {
            const out = [];
            const buf = new Uint32Array(n);
            window.crypto.getRandomValues(buf);
            for (const v of buf) { out.push(set[v % set.length]); }
            return out.join("");
        };
        const word = pick(letters, 4);
        sp.password = word[0].toUpperCase() + word.slice(1) + "-"
            + pick(digits, 4) + "-" + pick(letters, 4);
        sp.show = true;
    }

    async copyNewPassword() {
        const sp = this.state.settingPassword;
        if (!sp || !sp.password) { return; }
        try {
            await navigator.clipboard.writeText(sp.password);
            this.notif.add(_t("Copied."), { type: "success" });
        } catch {
            this.notif.add(_t("Copying is blocked in this browser. Select the password and copy it by hand."),
                           { type: "warning" });
        }
    }

    passwordOk(pw) {
        return (pw || "").trim().length >= 8;
    }

    passwordLevel(pw) {
        const s = (pw || "").trim();
        if (s.length < 8) { return s ? 1 : 0; }
        const kinds = [/[a-z]/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/]
            .filter((re) => re.test(s)).length;
        return s.length >= 12 && kinds >= 3 ? 3 : 2;
    }

    passwordHint(pw) {
        const s = (pw || "").trim();
        if (!s) { return _t("At least 8 characters."); }
        if (s.length < 8) {
            return _t("%s more characters.", 8 - s.length);
        }
        return this.passwordLevel(s) === 3
            ? _t("Strong.")
            : _t("Long enough. Mixing letters, numbers and a symbol makes it stronger.");
    }

    async confirmSetPassword() {
        const sp = this.state.settingPassword;
        if (!sp || this.state.settingPasswordBusy || !this.passwordOk(sp.password)) {
            return;
        }
        this.state.settingPasswordBusy = true;
        try {
            const res = await this.orm.call("pb.access", "set_user_password", [
                sp.id, sp.password, sp.mustChange,
            ]);
            this.state.settingPassword = null;
            this.notif.add(res.message, { type: "success", sticky: true });
        } catch (e) {
            this.notif.add(
                this._msg(e, _t("The password could not be set.")),
                { type: "danger" });
        } finally {
            this.state.settingPasswordBusy = false;
        }
    }

    onMustChange(ev) {
        if (this.state.settingPassword) {
            this.state.settingPassword.mustChange = ev.target.checked;
        }
    }

    // ------------------------------------------------------------ the desk
    lastLoginLine(desk) {
        return desk.last_login
            ? _t("Last signed in %s", this.agoLine(desk.last_login))
            : _t("Has never signed in");
    }

    get deviceFallback() { return _t("A browser"); }

    /** "3 min ago", "today 09:14", "12 Oct" — server times are UTC strings. */
    agoLine(utc) {
        if (!utc) { return ""; }
        const t = new Date(utc.replace(" ", "T") + "Z");
        const mins = Math.round((Date.now() - t.getTime()) / 60000);
        if (mins < 1) { return _t("just now"); }
        if (mins < 60) { return _t("%s min ago", mins); }
        const hm = t.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        if (new Date().toDateString() === t.toDateString()) { return _t("today %s", hm); }
        return t.toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });
    }

    deskConfirm(head, kind) {
        const who = this.callName(head.name);
        const asks = {
            two_step: {
                icon: "shield", press: _t("Turn it off"),
                title: _t("Turn off two-step sign-in for %s?", who),
                line: head.desk && head.desk.two_step_required
                    ? _t("For a lost or replaced phone. They sign in with their password only, and can set two-step up again from their profile.")
                      + " " + _t("They will be asked to set it up again the next time they sign in.")
                    : _t("For a lost or replaced phone. They sign in with their password only, and can set two-step up again from their profile."),
            },
            sign_out: {
                icon: "logOut", press: _t("Sign out everywhere"),
                title: _t("Sign %s out everywhere?", who),
                line: _t("For a lost laptop or phone. Their password does not change; they sign in again on the devices they still have."),
            },
            slip: {
                icon: "printer", press: _t("Make the new slip"),
                title: _t("Print a new sign-in slip for %s?", who),
                line: _t("They get a new first password on a slip, like their first one. Their old password stops working and they are signed out everywhere. They choose their own password the next time they sign in."),
            },
            invite: {
                icon: "mail", press: _t("Send the email"),
                title: _t("Email %s a set-password link?", who),
                line: _t("The link lets them choose a new password. It only arrives if this company's outgoing email is set up."),
            },
        };
        this.state.deskAsk = { id: head.id, name: head.name, kind, ...asks[kind] };
    }

    closeDeskAsk() {
        if (!this.state.deskBusy) { this.state.deskAsk = null; }
    }

    async runDeskAsk() {
        const da = this.state.deskAsk;
        if (!da || this.state.deskBusy) { return; }
        if (da.kind === "slip") {
            // P8 D: the slip opens in the workers dialog's result, where
            // "Print the slips" is a press of its own (a new window needs one)
            this.state.deskBusy = true;
            try {
                const res = await this.orm.call("pb.access", "reissue_sign_in_slips", [[], [da.id]]);
                this.state.deskAsk = null;
                this.state.workers = { search: "", data: null, picked: {}, result: res, mode: "slips" };
                if (!res.created.length) {
                    this.notif.add(res.message, { type: "warning" });
                }
            } catch (e) {
                this.notif.add(this._msg(e, _t("That could not be done.")), { type: "danger" });
            } finally {
                this.state.deskBusy = false;
            }
            return;
        }
        const method = { two_step: "turn_off_two_step", sign_out: "sign_out_everywhere",
                         invite: "send_invitation" }[da.kind];
        await this._deskCall(method, [da.id], () => { this.state.deskAsk = null; });
    }

    async _deskCall(method, args, onDone) {
        this.state.deskBusy = true;
        try {
            const res = await this.orm.call("pb.access", method, args);
            if (onDone) { onDone(); }
            this.notif.add(res.message, { type: res.ok === false ? "warning" : "success" });
            if (this.state.personId) { await this.loadPassport(this.state.personId); }
        } catch (e) {
            this.notif.add(this._msg(e, _t("That could not be done.")), { type: "danger" });
        } finally {
            this.state.deskBusy = false;
        }
    }

    openSignIn(head) {
        this.state.signIn = { id: head.id, name: head.name, login: head.login || "",
                              alsoEmail: true };
    }

    closeSignIn() {
        if (!this.state.deskBusy) { this.state.signIn = null; }
    }

    signInTitle(si) { return _t("Change how %s signs in", this.callName(si.name)); }

    onSignInInput(ev) { if (this.state.signIn) { this.state.signIn.login = ev.target.value; } }

    onSignInAlsoEmail(ev) {
        if (this.state.signIn) { this.state.signIn.alsoEmail = ev.target.checked; }
    }

    onSignInKey(ev) {
        if (ev.key === "Enter") { this.saveSignIn(); }
        if (ev.key === "Escape") { this.closeSignIn(); }
    }

    async saveSignIn() {
        const si = this.state.signIn;
        if (!si || !si.login.trim() || this.state.deskBusy) { return; }
        await this._deskCall("change_sign_in", [si.id, si.login.trim(), si.alsoEmail],
                             () => { this.state.signIn = null; });
        await this.loadPeople();
    }

    async loadZones() {
        if (this.state.zones) { return; }
        try {
            this.state.zones = await this.orm.call("pb.access", "time_zones", []);
        } catch { /* the select keeps the current value */ }
    }

    async savePreference(head, field, value) {
        if (!value) { return; }
        const args = field === "lang" ? [head.id, value, false] : [head.id, false, value];
        await this._deskCall("set_preferences", args);
    }

    // -------------------------------------------------- leavers switch
    async toggleLeavers(ev) {
        const on = ev.target.checked;
        try {
            const res = await this.orm.call("pb.access", "set_leavers_setting", [on]);
            this.state.leavers = { on: res.on };
            this.notif.add(res.message, { type: "success" });
        } catch (e) {
            ev.target.checked = !on;
            this.notif.add(this._msg(e, _t("The setting could not be saved.")), { type: "danger" });
        }
    }

    // ------------------------------------- sign-in rules (WDGAP QF5)
    async loadSignInRules(force = false) {
        if (!this.canManage || this.rulesLoading
                || (this.state.signInRules && !force)) { return; }
        this.rulesLoading = true;
        try {
            const [twoStep, idle] = await Promise.all([
                this.orm.call("pb.access", "two_step_setting", []),
                this.orm.call("pb.access", "idle_setting", []),
            ]);
            this.state.signInRules = { two_step: twoStep, idle };
        } catch {
            // the card stays hidden; the rest of the board is unaffected
        } finally {
            this.rulesLoading = false;
        }
    }

    twoStepLine(ts) {
        if (!ts.available) { return _t("Not available on this system"); }
        if (ts.mode === "nobody") { return _t("Not required"); }
        const who = ts.mode === "all" ? _t("Every staff login")
            : ts.role_ids.length === 1 ? _t("1 role") : _t("%s roles", ts.role_ids.length);
        return _t("%(who)s · %(ready)s of %(covered)s set up",
                  { who, ready: ts.ready, covered: ts.covered });
    }

    idleLine(idle) {
        return idle.minutes
            ? _t("After %s minutes without activity", idle.minutes)
            : _t("Off");
    }

    coverLine(p) {
        if (!p.covered) { return _t("This covers nobody yet."); }
        const who = p.covered === 1 ? _t("This covers 1 person.")
            : _t("This covers %s people.", p.covered);
        const ready = p.ready === 1 ? _t("1 has set it up.")
            : _t("%s have set it up.", p.ready);
        return who + " " + ready;
    }

    toSetUpLine(n) { return _t("%s to set up", n); }

    missingLine(p) {
        const names = p.missing.map((m) => m.name).join(", ");
        const more = p.missing_count - p.missing.length;
        return more > 0
            ? _t("Not set up yet: %(names)s and %(more)s more", { names, more })
            : _t("Not set up yet: %s", names);
    }

    signOutLine(p) {
        if (!p || !p.signed_out) { return ""; }
        return p.signed_out === 1
            ? _t("Saving signs out 1 person who has not set it up yet. They set it up when they sign in again.")
            : _t("Saving signs out %s people who have not set it up yet. They set it up when they sign in again.", p.signed_out);
    }

    openSignInRules() {
        const r = this.state.signInRules;
        if (!r) { return; }
        this.state.rulesEdit = {
            mode: r.two_step.mode, role_ids: [...r.two_step.role_ids],
            minutes: r.idle.minutes, preview: null,
        };
        this.previewSignInRules();
    }

    closeSignInRules() {
        if (!this.state.rulesBusy) { this.state.rulesEdit = null; }
    }

    setRulesMode(mode) {
        if (!this.state.rulesEdit) { return; }
        this.state.rulesEdit.mode = mode;
        this.previewSignInRules();
    }

    toggleRulesRole(id) {
        const ids = this.state.rulesEdit && this.state.rulesEdit.role_ids;
        if (!ids) { return; }
        const at = ids.indexOf(id);
        if (at >= 0) { ids.splice(at, 1); } else { ids.push(id); }
        this.previewSignInRules();
    }

    setRulesMinutes(ev) {
        if (this.state.rulesEdit) {
            this.state.rulesEdit.minutes = Number(ev.target.value) || 0;
        }
    }

    async previewSignInRules() {
        const re = this.state.rulesEdit;
        if (!re) { return; }
        const seq = this.rulesSeq = (this.rulesSeq || 0) + 1;
        try {
            const preview = await this.orm.call(
                "pb.access", "two_step_preview", [re.mode, re.role_ids]);
            if (seq === this.rulesSeq && this.state.rulesEdit) {
                this.state.rulesEdit.preview = preview;
            }
        } catch {
            // the dialog still saves; the count is a help, not a gate
        }
    }

    async saveSignInRules() {
        const re = this.state.rulesEdit;
        const r = this.state.signInRules;
        if (!re || !r || this.state.rulesBusy) { return; }
        if (re.mode === "roles" && !re.role_ids.length) {
            this.notif.add(_t("Tick at least one role, or choose Nobody."), { type: "warning" });
            return;
        }
        const sameRoles = [...re.role_ids].sort().join() === [...r.two_step.role_ids].sort().join();
        this.state.rulesBusy = true;
        try {
            const said = [];
            if (re.mode !== r.two_step.mode || (re.mode === "roles" && !sameRoles)) {
                const res = await this.orm.call(
                    "pb.access", "set_two_step_setting", [re.mode, re.role_ids]);
                said.push(res.message);
            }
            if (re.minutes !== r.idle.minutes) {
                const res = await this.orm.call("pb.access", "set_idle_setting", [re.minutes]);
                said.push(res.message);
            }
            this.state.rulesEdit = null;
            await this.loadSignInRules(true);
            this.notif.add(said.join(" ") || _t("Nothing changed."), { type: "success" });
        } catch (e) {
            this.notif.add(this._msg(e, _t("The setting could not be saved.")), { type: "danger" });
        } finally {
            this.state.rulesBusy = false;
        }
    }

    // ----------------------------------------------- logins for workers
    async openWorkers(mode = "new") {
        this.state.workers = { search: "", data: null, picked: {}, result: null, mode };
        await this.loadWorkers();
    }
    /** NEWHIRE P8 D: "New logins" | "New slips" in the same dialog. */
    async setWorkersMode(mode) {
        const wk = this.state.workers;
        if (!wk || wk.result || this.state.workersBusy || wk.mode === mode) { return; }
        this.state.workers = { search: wk.search, data: null, picked: {}, result: null, mode };
        await this.loadWorkers();
    }
    get workersSlips() { return Boolean(this.state.workers && this.state.workers.mode === "slips"); }

    closeWorkers() {
        if (this.state.workersBusy) { return; }
        const hadResult = this.state.workers && this.state.workers.result;
        // the first passwords leave memory with the dialog
        this.state.workers = null;
        if (hadResult) { this.loadPeople(); }
    }

    async loadWorkers() {
        const wk = this.state.workers;
        if (!wk) { return; }
        const seq = (this.workersSeq = (this.workersSeq || 0) + 1);
        try {
            const method = wk.mode === "slips" ? "worker_slip_candidates" : "worker_candidates";
            const data = await this.orm.call("pb.access", method, [wk.search || ""]);
            if (seq !== this.workersSeq || !this.state.workers) { return; }
            this.state.workers.data = data;
        } catch (e) {
            this.notif.add(this._msg(e, _t("The employees could not be read.")), { type: "danger" });
        }
    }

    onWorkersSearch(ev) {
        if (!this.state.workers) { return; }
        this.state.workers.search = ev.target.value;
        clearTimeout(this._workersT);
        this._workersT = setTimeout(() => this.loadWorkers(), 250);
    }

    get workersEligible() {
        const wk = this.state.workers;
        return ((wk && wk.data && wk.data.rows) || []).filter((r) => !r.why);
    }

    get workersPickedIds() {
        const wk = this.state.workers;
        return this.workersEligible.filter((r) => wk.picked[r.id]).map((r) => r.id);
    }

    get workersAllOn() {
        const el = this.workersEligible;
        return el.length > 0 && el.every((r) => this.state.workers.picked[r.id]);
    }

    pickWorker(id, on) { this.state.workers.picked[id] = on; this.state.workers.sure = false; }

    toggleWorkersAll(ev) {
        for (const r of this.workersEligible) { this.state.workers.picked[r.id] = ev.target.checked; }
        this.state.workers.sure = false;
    }

    get workersCountLine() {
        const n = this.workersPickedIds.length;
        const of = this.workersEligible.length;
        return _t("%(n)s of %(of)s chosen", { n, of });
    }

    get workersCapLine() {
        const d = this.state.workers.data;
        return _t("Showing %(shown)s of %(total)s. Search to find the rest.",
                  { shown: d.shown, total: d.total });
    }

    get workersPressLine() {
        const n = this.workersPickedIds.length;
        if (this.workersSlips) {
            return n === 1 ? _t("Make 1 new slip") : _t("Make %s new slips", n);
        }
        return n === 1 ? _t("Make 1 login") : _t("Make %s logins", n);
    }

    async makeWorkerLogins() {
        const ids = this.workersPickedIds;
        if (!ids.length || this.state.workersBusy) { return; }
        if (this.workersSlips && !this.state.workers.sure) {
            // P8 D: the old passwords stop working — said once, pressed twice
            this.state.workers.sure = true;
            return;
        }
        this.state.workersBusy = true;
        try {
            const res = this.workersSlips
                ? await this.orm.call("pb.access", "reissue_sign_in_slips", [ids])
                : await this.orm.call("pb.access", "create_worker_logins", [ids]);
            this.state.workers.result = res;
            this.notif.add(res.message, { type: res.created.length ? "success" : "warning",
                                          sticky: true });
        } catch (e) {
            this.notif.add(this._msg(e, _t("The logins could not be made.")), { type: "danger" });
        } finally {
            this.state.workersBusy = false;
        }
    }

    /** One slip per person, English and Vietnamese, printed from a new window.
     *  NEWHIRE P8 D: the same slip for "Print a new sign-in slip". */
    printSlips() {
        printSignInSlips(this.state.workers && this.state.workers.result, this.notif);
    }

    // ----------------------------------------------------- Employee | Staff
    /**
     * TIERS T2 — WHICH KIND OF LOGIN. An employee login is a portal account:
     * self-service pages only, no backend, no roles. A full login opens the backend
     * and carries roles. The server decides whether a switch is allowed and
     * says why not (`header.switch`); this file only draws that answer and
     * asks for the confirmation.
     */
    get kindOptions() {
        return [
            { key: "employee", icon: "user", label: _t("Employee") },
            { key: "staff", icon: "briefcase", label: _t("Staff") },
        ];
    }

    openSwitch(head, to) {
        if (!head || !head.switch || head.kind === to || !head.switch.allowed) {
            return;
        }
        this.state.switching = {
            id: head.id, name: head.name, to,
            roles_ending: head.switch.roles_ending || 0, reason: "",
        };
    }

    closeSwitch() {
        if (!this.state.switchingBusy) { this.state.switching = null; }
    }

    onSwitchReason(ev) {
        if (this.state.switching) { this.state.switching.reason = ev.target.value; }
    }

    /** ONE expression per sentence (R34). */
    switchTitle(sw) {
        const who = this.callName(sw.name);
        return sw.to === "employee"
            ? _t("Make %s an employee?", who)
            : _t("Make %s staff?", who);
    }

    switchRolesLine(n) {
        return n === 1 ? _t("1 role ends today.") : _t("%s roles end today.", n);
    }

    async confirmSwitch() {
        const sw = this.state.switching;
        if (!sw || this.state.switchingBusy) { return; }
        this.state.switchingBusy = true;
        try {
            const res = await this.orm.call("pb.access", "set_account_type", [
                sw.id, sw.to, sw.reason || "",
            ]);
            this.state.switching = null;
            this.notif.add(res.message, { type: "success" });
            await this.reload();
        } catch (e) {
            this.notif.add(
                this._msg(e, _t("The kind of login could not be changed.")),
                { type: "danger" });
        } finally {
            this.state.switchingBusy = false;
        }
    }

    /**
     * "The menu, as Mai sees it" — the name somebody would actually SAY.
     *
     * Vietnamese names run family-first and a person is called by the LAST
     * syllable, so "Nguyễn Thị Mai" is Mai. Two-word names are read the other
     * way round, so those keep the first word. Most of the people on this
     * system are the first kind, and getting somebody's name wrong on a screen
     * about them is not a small thing.
     */
    menuPreviewTitle(name) {
        return _t("The menu, as %s sees it", this.callName(name));
    }

    callName(name) {
        // Anything in brackets is a note about the account, not part of what
        // anybody calls them — "Ash (temporary)" is Ash.
        const bare = (name || "").replace(/\([^)]*\)/g, " ").trim();
        const parts = bare.split(/\s+/).filter(Boolean);
        if (!parts.length) { return (name || "").trim(); }
        return parts.length >= 3 ? parts[parts.length - 1] : parts[0];
    }

    /** ONE expression per sentence, so the spaces survive (R34). */
    seesLine(head) {
        if (head.kind === "employee") {
            return _t("Employee login — uses the self-service pages only.");
        }
        if (!head.of_y) { return _t("There is no left menu on this system."); }
        if (head.is_admin) {
            return _t("Sees all %s entries on the left menu — they are an "
                      + "administrator.", head.of_y);
        }
        if (head.locked_n) {
            return _t("Sees %s of %s entries on the left menu, plus %s shown "
                      + "locked.", head.sees_x, head.of_y, head.locked_n);
        }
        return _t("Sees %s of %s entries on the left menu.",
                  head.sees_x, head.of_y);
    }

    rolesLine(head) {
        if (!head.role_count) { return _t("No roles"); }
        if (head.role_count === 1) { return _t("1 role"); }
        return _t("%s roles", head.role_count);
    }

    personNote(row) {
        // the "Employee" chip beside the name already says it; a second word
        // here squeezed the chip on a narrow list
        if (row.kind === "employee") { return ""; }
        if (!row.role_count && !row.lent_count) { return _t("No roles"); }
        const roles = row.role_count === 1
            ? _t("1 role") : _t("%s roles", row.role_count);
        if (!row.lent_count) { return roles; }
        return _t("%s · %s lent", roles, row.lent_count);
    }

    roleSourceLine(row) {
        if (row.source !== "lent") { return _t("Theirs"); }
        if (!row.lent_until) { return _t("Lent by %s", row.lent_by || ""); }
        return _t("Lent by %s, until %s",
                  row.lent_by || "", this.day(row.lent_until));
    }

    /** Their own history, filtered to them — the same rows the Hand-overs lens
     *  shows, asked about one person. */
    openPersonHistory(head) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: _t("What %s was given, and when", head.name),
            res_model: "pb.access.delegation",
            views: [[false, "list"], [false, "form"]],
            domain: [["delegate_user_id", "=", head.id]],
            target: "current",
        });
    }

    /** "Give a role" from a passport: the person is known, the role is not —
     *  the same dialog, asking the other question. */
    openGiveRole(head) {
        this.state.granting = {
            profile: null, mode: "grant",
            person: { id: head.id, name: head.name },
            selectedIds: [], copyMode: false, copySource: null,
            copyPeople: [], copyRoles: [], copyBusy: false,
        };
        this.state.grantTarget = { id: head.id, name: head.name };
        this.state.grantReason = "";
        this.state.people = [];
    }

    toggleRoleToGive(profile) {
        const g = this.state.granting;
        if (!g) { return; }
        g.selectedIds = g.selectedIds.includes(profile.id)
            ? g.selectedIds.filter((id) => id !== profile.id)
            : [...g.selectedIds, profile.id];
    }

    roleIsSelected(id) {
        return Boolean(this.state.granting
            && this.state.granting.selectedIds.includes(id));
    }

    showCopyRoles() {
        const g = this.state.granting;
        if (!g) { return; }
        g.copyMode = true;
        g.copySource = null;
        g.copyPeople = [];
        g.copyRoles = [];
    }

    showChooseRoles() {
        const g = this.state.granting;
        if (g) { g.copyMode = false; }
    }

    async onCopyPersonSearch(ev) {
        const g = this.state.granting;
        if (!g) { return; }
        const term = ev.target.value;
        g.copySource = null;
        g.copyRoles = [];
        if (!term || term.length < 2) { g.copyPeople = []; return; }
        try {
            g.copyPeople = (await this.orm.call(
                "pb.access", "user_options", [term, true]))
                .filter((person) => person.id !== g.person.id);
        } catch (e) {
            g.copyPeople = [];
        }
    }

    async pickCopyPerson(person) {
        const g = this.state.granting;
        if (!g) { return; }
        g.copyBusy = true;
        g.copyPeople = [];
        try {
            const passport = await this.orm.call(
                "pb.access", "passport", [person.id]);
            const available = new Set(this.givableRoles.map((role) => role.id));
            g.copySource = person;
            g.copyRoles = passport.roles.filter(
                (role) => role.source !== "lent" && available.has(role.profile_id));
        } catch (e) {
            this.notif.add(this._msg(e, _t("Those roles could not be read.")),
                           { type: "danger" });
        } finally {
            g.copyBusy = false;
        }
    }

    /** The roles this person does not already hold — offering one they have is
     *  offering a refusal. */
    get givableRoles() {
        const held = new Set(
            ((this.state.passport && this.state.passport.roles) || [])
                .map((r) => r.profile_id));
        return this.profiles.filter((p) => !held.has(p.id));
    }

    takeBackRole(row) {
        this.openRemove(
            { id: row.profile_id, name: row.name, description: row.description },
            { id: this.state.passport.header.id,
              name: this.state.passport.header.name });
    }

    // -------------------------------------------------------- the screens lens
    /**
     * WHO SEES THIS SCREEN — the third question, and the one nobody could
     * answer before.
     *
     * THE MENU IS DRAWN AS THE MENU. Not a table of entries with a column of
     * permission names: the left-hand pane is the rail, in the rail's own
     * order, with its sections and its icons, because that is the thing
     * everybody in the company is already looking at. A gate is a ROLE chip on
     * the row — a name and a sentence — and the row says, in the same glance,
     * whether the person in the "see it as" picker can open it.
     *
     * AND IT IS THE ONLY PLACE A GATE IS EDITED. Before this lens, changing who
     * sees an entry meant a list view of permission-group names, which is
     * exactly how the live menu ended up with no gates at all: the screen that
     * could change them was unreadable, so nobody did.
     *
     * NOTHING HERE DECIDES ANYTHING. Every state comes from the server, from
     * the same rule that draws the real menu for the real person
     * (`pb.sidebar.item._state_for`). This file draws what it is handed.
     */
    async loadScreens() {
        const seq = ++this.screensSeq;
        this.state.screensBusy = true;
        try {
            const res = await this.orm.call("pb.access", "screens_board", [
                this.state.seeing ? this.state.seeing.id : null,
            ]);
            if (seq !== this.screensSeq) { return; }
            this.state.screens = res;
            this.state.screensFailed = "";
            // LAND ON AN ENTRY. An empty right-hand pane beside a drawing of
            // the menu is a screen asking a question it could have answered
            // itself — but only when nothing is open yet, so a reload after an
            // edit does not move the page under somebody.
            if (!this.state.screenId) {
                const first = this.screenRows.find(r => r.active && r.id === this.props.action?.context?.pb_screen_id)
                    || this.screenRows.find((r) => r.active);
                if (first) { await this.loadScreen(first.id); }
            }
        } catch (e) {
            if (seq !== this.screensSeq) { return; }
            this.state.screens = null;
            this.state.screensFailed = this._msg(
                e, _t("The left menu could not be read."));
        } finally {
            if (seq === this.screensSeq) { this.state.screensBusy = false; }
        }
    }

    async selectScreen(id) {
        await this.loadScreen(id);
        requestAnimationFrame(() => {
            const pane = this.screenDetail.el;
            if (!pane || this.state.screenId !== id) return;
            if (window.matchMedia("(max-width: 1250px)").matches) {
                pane.focus({ preventScroll: true });
                pane.scrollIntoView({ block: "start" });
            } else if (pane.getBoundingClientRect().top < 0) {
                pane.scrollIntoView({ block: "start" });
            }
        });
    }

    backToMenu() {
        const list = this.screenList.el;
        const row = list.querySelector(".pbva-scrrow.is-on") || list.querySelector(".pbva-scrrow");
        row?.focus({ preventScroll: true });
        row?.scrollIntoView({ block: "center" });
    }

    async loadScreen(id) {
        const seq = ++this.screenSeq;
        this.state.screenId = id;
        this.state.picking = false;
        this.state.screenBusy = true;
        try {
            const res = await this.orm.call("pb.access", "screen_detail", [
                id, this.state.seeing ? this.state.seeing.id : null,
            ]);
            if (seq !== this.screenSeq) { return; }
            this.state.screen = res;
        } catch (e) {
            if (seq !== this.screenSeq) { return; }
            this.state.screen = null;
            this.notif.add(this._msg(e, _t("That entry could not be opened out.")),
                           { type: "danger" });
        } finally {
            if (seq === this.screenSeq) { this.state.screenBusy = false; }
        }
    }

    get screenSections() {
        return (this.state.screens && this.state.screens.sections) || [];
    }

    /** Every top-level row, in menu order — used to land on the first one. */
    get screenRows() {
        return this.screenSections.flatMap((s) => s.items);
    }

    get screensCanManage() {
        return Boolean(this.state.screens && this.state.screens.can_manage);
    }

    /** ONE expression per sentence, so the spaces survive (R34). */
    seeingLine() {
        if (!this.state.seeing) {
            return _t("Showing what YOU can open. Pick somebody in "
                      + "\"See it as\" to look through their eyes.");
        }
        return _t("Showing what %s can open.", this.state.seeing.name);
    }

    stateWord(row) {
        if (!row.active) { return _t("off the menu"); }
        if (row.state === "on") { return _t("sees it"); }
        if (row.state === "locked") { return _t("sees it locked"); }
        return _t("not on their menu");
    }

    stateIcon(row) {
        if (!row.active) { return ic("eyeOff", 13); }
        if (row.state === "on") { return ic("checkCircle", 13); }
        if (row.state === "locked") { return ic("lock", 13); }
        return ic("eyeOff", 13);
    }

    /** "3 people", and never "3 person" or "1 people" (R46). */
    seenByLine(row) {
        if (row.audience.off) { return _t("Switched off"); }
        if (row.audience.everyone) { return _t("Everybody with a login"); }
        if (!row.seen_by) { return _t("Nobody can open it"); }
        if (row.seen_by === 1) { return _t("1 person can open it"); }
        return _t("%s people can open it", row.seen_by);
    }

    // ------------------------------------------------------------ editing gates
    /** Put a role on an entry, or take it off. */
    async toggleGate(role) {
        const sc = this.state.screen;
        if (!sc || !this.screensCanManage) { return; }
        const held = sc.gates.map((g) => g.id);
        const at = held.indexOf(role.id);
        const next = at >= 0
            ? held.filter((id) => id !== role.id)
            : held.concat([role.id]);
        await this._writeGates(sc.id, next);
    }

    async _writeGates(id, roleIds) {
        this.state.busy = true;
        try {
            const res = await this.orm.call(
                "pb.access", "set_screen_roles", [id, roleIds]);
            this.notif.add(res.message, { type: "success" });
            await this.afterScreenWrite();
        } catch (e) {
            this.notif.add(this._msg(e, _t("That gate could not be changed.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    async setScreenActive(row, on) {
        await this._flags(row.id, { active: on });
    }

    async setScreenRestricted(row, on) {
        await this._flags(row.id, { restricted: on });
    }

    async _flags(id, vals) {
        if (!this.screensCanManage) { return; }
        this.state.busy = true;
        try {
            const res = await this.orm.call(
                "pb.access", "set_screen_flags",
                [id, vals.active === undefined ? null : vals.active,
                 vals.restricted === undefined ? null : vals.restricted]);
            this.notif.add(res.message, { type: "success" });
            await this.afterScreenWrite();
        } catch (e) {
            this.notif.add(this._msg(e, _t("That could not be changed.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    /**
     * READ EVERYTHING THAT JUST BECAME YESTERDAY'S ANSWER — including the REAL
     * MENU down the side of the screen.
     *
     * A gate edit changes the very rows the rail is drawn from, and leaving the
     * rail showing the old answer two hundred pixels from the editor that just
     * changed it is the worst kind of stale: the screen contradicting itself.
     * `PB_SIDEBAR:RELOAD` is a bus event `pb_sidebar` listens for; it re-asks
     * the server rather than patching anything in the browser, so what the rail
     * shows afterwards is what the rail would show on a fresh page load.
     */
    async afterScreenWrite() {
        await this.loadScreens();
        if (this.state.screenId) { await this.loadScreen(this.state.screenId); }
        // The Roles lens's "opens on the left menu" column was read before this
        // and is now out of date for every role.
        this.state.detail = {};
        if (this.state.open) { await this.loadDetail(this.state.open); }
        if (this.state.personId) { await this.loadPassport(this.state.personId); }
        this.env.bus.trigger("PB_SIDEBAR:RELOAD");
    }

    togglePicker() {
        this.state.picking = !this.state.picking;
        this.state.pickSearch = "";
    }

    onPickSearch(ev) { this.state.pickSearch = ev.target.value; }

    /** The roles not already on this gate, narrowed by what has been typed. */
    get gateOptions() {
        const sc = this.state.screen;
        if (!sc) { return []; }
        const term = (this.state.pickSearch || "").trim().toLowerCase();
        if (!term) { return sc.options || []; }
        return (sc.options || []).filter(
            (r) => `${r.name} ${r.description}`.toLowerCase().includes(term));
    }

    /** "Give this role to somebody" straight from a gate nobody can pass. */
    giveMenuAccess() {
        const screen = this.state.screen;
        this.state.granting = { menu: screen, mode: "grant", profile: null, until: "" };
        this.state.grantTarget = { id: 0, name: "" };
        this.state.grantReason = "";
        this.state.people = [];
    }

    chooseMenuLevel(ev) {
        const g = this.state.granting;
        g.profile = g.menu.levels.find(level => level.id === Number(ev.target.value)) || null;
    }

    giveGateRole(gate) {
        this.state.granting = {
            profile: { id: gate.id, name: gate.name,
                       description: gate.description },
            mode: "grant",
        };
        this.state.grantTarget = { id: 0, name: "" };
        this.state.grantReason = "";
        this.state.people = [];
    }

    /** The raw tables, for the administrator who needs the row itself. */
    openAdvancedList() {
        this.action.doAction("pb_sidebar.action_pb_sidebar_item");
    }

    // ---------------------------------------------------------------- reorder
    /**
     * DRAG TO REORDER, INSIDE ONE BLOCK OF THE MENU.
     *
     * The order is `sequence` on the row, and it is renumbered in TENS on drop
     * so the next entry somebody adds by hand has somewhere to land between two
     * of them. Dragging across blocks is not offered: an entry's block is what
     * the section header says it is, and moving one is a different decision from
     * putting two in a different order.
     */
    onDragStart(ev, section, row) {
        if (!this.screensCanManage) { return; }
        this.dragFrom = { section: section.id, id: row.id };
        ev.dataTransfer.effectAllowed = "move";
        try { ev.dataTransfer.setData("text/plain", String(row.id)); }
        catch (e) { /* Safari refuses an empty payload */ }
    }

    onDragOver(ev, section, row) {
        if (!this.dragFrom || this.dragFrom.section !== section.id) { return; }
        ev.preventDefault();
        this.state.dragOver = row.id;
    }

    onDragEnd() {
        this.dragFrom = null;
        this.state.dragOver = 0;
    }

    async onDrop(ev, section, row) {
        if (!this.dragFrom || this.dragFrom.section !== section.id) { return; }
        ev.preventDefault();
        const moved = this.dragFrom.id;
        this.dragFrom = null;
        this.state.dragOver = 0;
        if (moved === row.id) { return; }
        const ids = section.items.map((i) => i.id).filter((i) => i !== moved);
        const at = ids.indexOf(row.id);
        ids.splice(at < 0 ? ids.length : at, 0, moved);
        this.state.busy = true;
        try {
            const res = await this.orm.call(
                "pb.access", "reorder_screens", [section.id, ids]);
            this.notif.add(res.message, { type: "success" });
            await this.afterScreenWrite();
        } catch (e) {
            this.notif.add(this._msg(e, _t("The order could not be saved.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    /** The keyboard's version of a drag — a list nobody can reorder without a
     *  mouse is a list some people cannot reorder. */
    async nudge(section, row, delta) {
        if (!this.screensCanManage) { return; }
        const ids = section.items.map((i) => i.id);
        const at = ids.indexOf(row.id);
        const to = at + delta;
        if (at < 0 || to < 0 || to >= ids.length) { return; }
        ids.splice(to, 0, ids.splice(at, 1)[0]);
        this.state.busy = true;
        try {
            const res = await this.orm.call(
                "pb.access", "reorder_screens", [section.id, ids]);
            this.notif.add(res.message, { type: "success" });
            await this.afterScreenWrite();
        } catch (e) {
            this.notif.add(this._msg(e, _t("The order could not be saved.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    onScreenKey(ev, section, row) {
        if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            this.selectScreen(row.id);
            return;
        }
        if (!ev.altKey) { return; }
        if (ev.key === "ArrowUp") { ev.preventDefault(); this.nudge(section, row, -1); }
        if (ev.key === "ArrowDown") { ev.preventDefault(); this.nudge(section, row, 1); }
    }

    // ------------------------------------------------------------ see it as…
    /**
     * THE SIMULATOR IS A PAIR OF SPECTACLES, NOT A LOGIN. It repaints what the
     * lenses SAY; it changes nothing about what the person using it can do, and
     * it is never an argument to a write. Roles cards gain a tag where the
     * chosen person holds them; the People lens jumps to their passport.
     *
     * The next lens subscribes by reading `state.seeing` and `state.seeingHeld`
     * — which is why they are two plain pieces of state and not a private field.
     */
    toggleSim() {
        this.state.simOpen = !this.state.simOpen;
        this.state.simSearch = "";
        if (this.state.simOpen) { this.state.people = []; }
    }

    async onSimSearch(ev) {
        const term = ev.target.value;
        this.state.simSearch = term;
        if (!term || term.length < 2) { this.state.people = []; return; }
        try {
            this.state.people = await this.orm.call(
                "pb.access", "user_options", [term]);
        } catch (e) {
            this.state.people = [];
        }
    }

    async seeAs(person) {
        this.state.simOpen = false;
        this.state.people = [];
        if (!person) { this.seeAsMe(); return; }
        this.state.seeing = {
            id: person.id, name: person.name, avatar: person.avatar || "",
        };
        await this.loadSeeing(person.id);
        // The People lens is about one person, so it goes to the one being
        // looked at rather than leaving two different answers on one screen.
        if (this.state.peopleList) { await this.loadPassport(person.id); }
        // The Screens lens says, on every row, whether the person in the picker
        // can open it — so putting the spectacles on repaints it (P4).
        await this.repaintScreens();
    }

    seeAsMe() {
        this.state.seeing = null;
        this.state.seeingHeld = [];
        this.state.simOpen = false;
        this.state.people = [];
        this.repaintScreens();
    }

    /** The Screens lens, re-read for whoever the spectacles are on now.
     *
     * Only when it has been opened at all: taking the spectacles off before
     * anybody has looked at the menu is not a reason to go and read it. */
    async repaintScreens() {
        if (!this.state.screens) { return; }
        await this.loadScreens();
        if (this.state.screenId) { await this.loadScreen(this.state.screenId); }
    }

    async loadSeeing(id) {
        try {
            const res = await this.orm.call("pb.access", "as_user", [id]);
            this.state.seeing = {
                id: res.id, name: res.name, avatar: res.avatar || "",
            };
            this.state.seeingHeld = res.profile_ids || [];
        } catch (e) {
            this.state.seeingHeld = [];
            this.notif.add(
                this._msg(e, _t("That person's access could not be read.")),
                { type: "danger" });
        }
    }

    get seeingName() {
        return this.state.seeing ? this.state.seeing.name : _t("you");
    }

    /** True when the simulated person holds this role. Never shown for "you" —
     *  the card already carries "You hold this". */
    simHolds(id) {
        return Boolean(this.state.seeing)
            && this.state.seeingHeld.includes(id);
    }

    simTag() {
        return _t("%s holds this", this.seeingName);
    }

    // ------------------------------------------------------ grant and remove
    openGrant(profile) {
        this.state.granting = { profile, mode: "grant" };
        this.state.grantTarget = { id: 0, name: "" };
        this.state.grantReason = "";
        this.state.people = [];
    }

    openRemove(profile, holder) {
        this.state.granting = { profile, mode: "remove" };
        this.state.grantTarget = { id: holder.id, name: holder.name };
        this.state.grantReason = "";
        this.state.people = [];
    }

    closeGrant() { this.state.granting = null; }

    onGrantReason(ev) { this.state.grantReason = ev.target.value; }

    async onPersonSearch(ev) {
        const term = ev.target.value;
        this.state.grantTarget = { id: 0, name: term };
        if (!term || term.length < 2) { this.state.people = []; return; }
        try {
            const matches = await this.orm.call("pb.access", "user_options", [term]);
            if (!this.state.grantTarget.id && this.state.grantTarget.name === term) {
                this.state.people = matches;
            }
        } catch (e) {
            this.state.people = [];
        }
    }

    pickPerson(person) {
        this.state.grantTarget = { id: person.id, name: person.name, login: person.login };
        this.state.people = [];
    }

    async confirmGrant() {
        const g = this.state.granting;
        if (!g) { return; }
        const passportGrant = Boolean(g.person && g.mode === "grant");
        if (passportGrant && g.copyMode && !g.copySource) {
            this.notif.add(_t("Choose whose roles to copy."),
                           { type: "warning" });
            return;
        }
        if (passportGrant && !g.copyMode && !g.selectedIds.length) {
            this.notif.add(_t("Choose at least one role."),
                           { type: "warning" });
            return;
        }
        if (!passportGrant && !g.profile) {
            this.notif.add(_t("Choose which role to give them."),
                           { type: "warning" });
            return;
        }
        if (!this.state.grantTarget.id) {
            this.notif.add(_t("Choose who it is for."), { type: "warning" });
            return;
        }
        this.state.busy = true;
        try {
            let method;
            let args;
            if (g.menu) {
                method = "give_menu_access";
                args = [g.menu.id, g.profile.id, g.profile.revision, this.state.grantTarget.id,
                        this.state.grantReason, g.until || false];
            } else if (passportGrant && g.copyMode) {
                method = "copy_roles";
                args = [g.copySource.id, this.state.grantTarget.id,
                        this.state.grantReason];
            } else if (passportGrant) {
                method = "grant_many";
                args = [g.selectedIds, this.state.grantTarget.id,
                        this.state.grantReason];
            } else {
                method = g.mode === "remove" ? "remove" : "grant";
                args = [g.profile.id, this.state.grantTarget.id,
                        this.state.grantReason];
            }
            const res = await this.orm.call("pb.access", method, args);
            this.state.granting = null;
            // A ROUTE MAY HAVE TAKEN IT INSTEAD OF THE BOARD. Where role
            // changes are approved, nothing has been written yet and saying
            // "done" would be a lie — the toast names who is holding it, and
            // its door opens the request itself.
            this.notif.add(res.message, {
                type: res.pending ? "info" : "success",
                sticky: true,
                buttons: res.pending && res.request_id
                    ? [{
                        name: _t("See the request"),
                        onClick: () => this.openRequest(res.request_id),
                    }]
                    : undefined,
            });
            await this.reload();
            if (g.menu && this.state.screenId === g.menu.id) {
                await this.loadScreen(g.menu.id);
            }
        } catch (e) {
            this.notif.add(this._msg(e, _t("That could not be done.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    // --------------------------------------------------------- putting one away
    /**
     * ARCHIVE A ROLE — the way out of the deadlock, and nothing more.
     *
     * NOT A DELETE. The history points at roles by name, and a role that was
     * given to somebody and taken away again is part of what happened here;
     * deleting the row would leave the trail saying "given X" about nothing.
     * The server refuses while anybody still holds it, and the refusal names
     * them — surfaced verbatim, because "who still has it" is the whole
     * instruction.
     */
    async archiveRole(profile) {
        this.state.busy = true;
        try {
            const res = await this.orm.call(
                "pb.access", "archive_role", [profile.id]);
            this.state.open = 0;
            this.notif.add(res.message, { type: "success", sticky: true });
            // A role that has been put away may have been the only way into a
            // left-menu entry, so the Screens lens and the real rail both have
            // to be re-read.
            this.state.options = null;
            await this.reload();
            this.env.bus.trigger("PB_SIDEBAR:RELOAD");
        } catch (e) {
            this.notif.add(this._msg(e, _t("That role could not be put away.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    // ----------------------------------------------------------- hand it over
    openDelegate() {
        const today = new Date();
        const end = new Date(today.getTime() + 14 * 86400000);
        this.state.hand = {
            delegate_user_id: 0, delegate: "", profile_ids: [],
            kind: "temporary",
            date_start: today.toISOString().slice(0, 10),
            date_end: end.toISOString().slice(0, 10),
            reason: "",
        };
        this.state.people = [];
        this.state.delegating = true;
    }

    closeDelegate() { this.state.delegating = false; }

    onHandField(field, ev) { this.state.hand[field] = ev.target.value; }

    setKind(kind) { this.state.hand.kind = kind; }

    toggleProfile(id) {
        const list = this.state.hand.profile_ids;
        const at = list.indexOf(id);
        if (at >= 0) { list.splice(at, 1); } else { list.push(id); }
    }

    hasProfile(id) { return this.state.hand.profile_ids.includes(id); }

    async onDelegateSearch(ev) {
        const term = ev.target.value;
        this.state.hand.delegate = term;
        this.state.hand.delegate_user_id = 0;
        if (!term || term.length < 2) { this.state.people = []; return; }
        try {
            this.state.people = await this.orm.call(
                "pb.access", "user_options", [term]);
        } catch (e) {
            this.state.people = [];
        }
    }

    pickDelegate(person) {
        this.state.hand.delegate_user_id = person.id;
        this.state.hand.delegate = person.name;
        this.state.people = [];
    }

    async confirmDelegate() {
        const h = this.state.hand;
        if (!h.delegate_user_id) {
            this.notif.add(_t("Choose who is covering for you."),
                           { type: "warning" });
            return;
        }
        if (!h.profile_ids.length) {
            this.notif.add(_t("Choose at least one thing to hand over."),
                           { type: "warning" });
            return;
        }
        if (h.kind === "temporary" && !h.date_end) {
            this.notif.add(
                _t("Say which day it ends. That is what takes it back "
                   + "without anybody having to remember."),
                { type: "warning" });
            return;
        }
        this.state.busy = true;
        try {
            const res = await this.orm.call("pb.access", "delegate", [{
                delegate_user_id: h.delegate_user_id,
                profile_ids: h.profile_ids,
                kind: h.kind,
                date_start: h.date_start,
                date_end: h.kind === "temporary" ? h.date_end : false,
                reason: h.reason,
            }]);
            this.state.delegating = false;
            this.state.lens = "handovers";
            this.notif.add(res.message, { type: "success", sticky: true });
            await this.reload();
        } catch (e) {
            this.notif.add(this._msg(e, _t("That could not be handed over.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    async revoke(d) {
        this.state.busy = true;
        try {
            const res = await this.orm.call("pb.access", "revoke", [d.id]);
            this.notif.add(res.message, { type: "success" });
            await this.reload();
        } catch (e) {
            this.notif.add(this._msg(e, _t("That could not be taken back.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    async runRevert() {
        this.state.busy = true;
        try {
            const res = await this.orm.call("pb.access", "run_auto_revert", []);
            this.notif.add(res.message, { type: "success", sticky: true });
            await this.reload();
        } catch (e) {
            this.notif.add(this._msg(e, _t("That check could not be run.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    // ------------------------------------------------------------ the builder
    /**
     * BUILD A ROLE OUT OF THINGS SOMEBODY CAN NAME, AND SHOW THE RESULT WHILE
     * THEY BUILD IT. The left-hand side is a name, one honest sentence and a
     * list of abilities; the right-hand side is the left menu, drawn small,
     * lighting up as boxes are ticked. Nobody has to imagine the outcome, which
     * is the only reliable way to stop somebody handing out more than they
     * meant to.
     *
     * ABILITIES, NEVER RAW PERMISSIONS. The list offers whole abilities and
     * nothing else, so a role can only ever be built out of things that carry a
     * sentence. That is structural, not a rule somebody has to remember.
     */
    async openComposer(source) {
        // THE CATALOGUE IS READ BEFORE THE DIALOG OPENS, never after. A dialog
        // that appears and then fills itself in is a dialog somebody starts
        // typing into a field that is about to be replaced.
        if (!this.state.options) {
            this.state.busy = true;
            try {
                this.state.options = await this.orm.call(
                    "pb.access", "composer_options", []);
            } catch (e) {
                this.notif.add(
                    this._msg(e, _t("The role builder could not be opened.")),
                    { type: "danger" });
                return;
            } finally {
                this.state.busy = false;
            }
        }
        this.state.composer = {
            name: source ? _t("Copy of %s", source.name) : "",
            description: source ? (source.description || "") : "",
            area: source ? (source.area || "") : "",
            abilities: source ? (source.ability_ids || []).slice() : [],
            picking: false,
            // The role this one was started from, so the comparison below
            // stays anchored on it even after a dozen ticks.
            fromId: source ? source.id : null,
        };
        this.state.preview = null;
        this.state.editorImpact = null; this.state.editorReview = false;
        this.state.editorReason = ""; this.state.editorHistory = null;
        this.state.abilitySearch = ""; this.state.composerTab = "abilities";
        await this.refreshPreview();
    }

    closeComposer() { if (!this.state.creating) { this.state.composer = null; ++this.previewSeq; } }

    async openRoleEditor(id) {
        this.state.busy = true;
        try {
            const res = await this.orm.call("pb.access", "role_editor", [id]);
            this.state.options = res.options;
            await this.openComposer({ name: res.name, description: res.description,
                area: res.area, ability_ids: res.ability_ids });
            Object.assign(this.state.composer, { id: res.id, revision: res.revision,
                name: res.name, fromId: res.id, assigned: res.assigned });
            this.state.composerTab = "screens";
            await this.refreshPreview();
        } catch (e) {
            this.notif.add(this._msg(e, _t("This role could not be opened for editing.")), { type: "danger" });
        } finally { this.state.busy = false; }
    }

    get composerSurfaces() {
        const rows = this.state.editorImpact?.surfaces || this.state.options?.surfaces || [];
        const needle = this.state.abilitySearch.trim().toLocaleLowerCase();
        return rows.filter(r => !needle || (r.parent + " / " + r.label + " " + r.abilities.map(a => a.name).join(" ")).toLocaleLowerCase().includes(needle));
    }

    surfaceState(row) {
        return {allowed: _t("Can open"), denied: _t("No access from this role"),
            unavailable: _t("Not installed"), feature_off: _t("Company feature off"), unknown: _t("Could not verify")}[row.status] || _t("Could not verify");
    }

    toggleScreenAbility(surface, id) {
        if (!this.hasAbility(id) && surface.exclusive_ids?.includes(id)) {
            this.state.composer.abilities = this.state.composer.abilities.filter(
                chosen => !surface.exclusive_ids.includes(chosen));
        }
        this.toggleAbility(id);
    }

    onScreenAbilityKey(ev, surface, id) {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        ev.preventDefault(); this.toggleScreenAbility(surface, id);
    }

    async reviewRoleChange() {
        if (!this.state.composer?.id) return;
        this.state.creating = true;
        try {
            this.state.editorImpact = await this.orm.call("pb.access", "preview_role_change", [
                this.state.composer.id, this.state.composer.abilities]);
            this.state.editorReview = true;
        } catch (e) {
            this.notif.add(this._msg(e, _t("The impact of this change could not be checked.")), { type: "danger" });
        } finally { this.state.creating = false; }
    }

    async saveRoleChange() {
        const c = this.state.composer;
        if (!c?.id || !this.state.editorReason.trim()) return;
        this.state.creating = true;
        try {
            const res = await this.orm.call("pb.access", "update_role", [c.id, c.revision,
                c.name, c.description, c.area, c.abilities, this.state.editorReason]);
            this.state.composer = null; this.state.options = null;
            this.notif.add(res.message, { type: "success", sticky: true });
            this.state.open = res.id;
            await this.reload(); await this.afterScreenWrite();
        } catch (e) {
            this.notif.add(this._msg(e, _t("The role could not be saved. No users were updated.")), { type: "danger", sticky: true });
        } finally { this.state.creating = false; }
    }

    historyDate(value) { return value ? formatDateTime(deserializeDateTime(value)) : ""; }

    async showRoleHistory() {
        this.state.editorReview = false;
        try { this.state.editorHistory = await this.orm.call("pb.access", "role_change_history", [this.state.composer.id]); }
        catch (e) { this.notif.add(this._msg(e, _t("Role history could not be read.")), {type:"danger"}); }
    }

    async restoreRoleDraft(change) {
        // Restore into the draft first. Publishing still requires the same
        // user-impact review, reason and current-revision check.
        const res = await this.orm.call("pb.access", "role_version_draft", [change.id]);
        Object.assign(this.state.composer, {name:res.name, description:res.description,
            area:res.area, abilities:res.ability_ids});
        this.state.editorHistory = null; this.state.editorReview = false;
        this.state.editorReason = _t("Restore version %s", change.revision);
        await this.refreshPreview();
    }

    onComposerField(field, ev) {
        this.state.composer[field] = ev.target.value;
        this.state.editorReview = false;
    }

    setComposerArea(key) { this.state.composer.area = key; }

    togglePicking() {
        this.state.composer.picking = !this.state.composer.picking;
    }

    /** Start from an existing role: same abilities, a name that says so. */
    async prefillFrom(role) {
        await this.openComposer(role);
    }

    toggleAbility(id) {
        this.state.editorReview = false;
        const list = this.state.composer.abilities;
        const at = list.indexOf(id);
        if (at >= 0) { list.splice(at, 1); } else { list.push(id); }
        this.refreshPreview();
    }

    onAbilityKey(ev, id) {
        if (ev.key !== "Enter" && ev.key !== " ") { return; }
        ev.preventDefault();
        this.toggleAbility(id);
    }

    hasAbility(id) {
        return Boolean(this.state.composer)
            && this.state.composer.abilities.includes(id);
    }

    /**
     * HOW WHAT IS BEING BUILT DIFFERS FROM A ROLE THAT ALREADY EXISTS.
     *
     * The question people actually ask in front of this dialog is not "what
     * have I ticked" — they can see that — but "is this not just the Payroll
     * manager role again". Two roles that grant the same things are the one
     * mistake this screen can make that nobody notices for a year, and the
     * refusal on Create says so far too late to be useful.
     *
     * So the comparison is made WHILE they tick, against the role that is
     * closest to what they have built (or against the one they started from,
     * which stays the anchor however far they wander). It is derived entirely
     * from what the builder already read — every role's ability list is in
     * `composer_options` — so it costs no call, no round trip and no new shape.
     *
     * A role with nothing in common is not offered: "compared with a role that
     * shares nothing" is noise, and the honest answer there is silence.
     */
    get comparison() {
        const comp = this.state.composer;
        const options = this.state.options;
        if (!comp || comp.id || !options || !comp.abilities.length) { return null; }
        const mine = new Set(comp.abilities);
        const names = new Map(
            (options.abilities || []).map((a) => [a.id, a.name]));
        let best = null;
        for (const role of options.roles || []) {
            const theirs = new Set(role.ability_ids || []);
            if (!theirs.size) { continue; }
            let shared = 0;
            for (const id of mine) { if (theirs.has(id)) { shared += 1; } }
            if (!shared) { continue; }
            // The one they started from wins any tie, and any comparison at
            // all: wandering away from a role is exactly when the difference
            // matters most.
            const score = (role.id === comp.fromId ? 1000 : 0)
                + shared / (mine.size + theirs.size - shared);
            if (!best || score > best.score) {
                best = { role, theirs, shared, score };
            }
        }
        if (!best) { return null; }
        const adds = [...mine].filter((id) => !best.theirs.has(id));
        const drops = [...best.theirs].filter((id) => !mine.has(id));
        return {
            name: best.role.name,
            same: !adds.length && !drops.length,
            adds: adds.map((id) => names.get(id) || "").filter(Boolean),
            drops: drops.map((id) => names.get(id) || "").filter(Boolean),
        };
    }

    /** "A, B and C" — never "A, B, C" and never a bracketed count. */
    listOf(items) {
        const parts = (items || []).filter(Boolean);
        if (parts.length <= 1) { return parts[0] || ""; }
        return parts.slice(0, -1).join(", ") + _t(" and ")
            + parts[parts.length - 1];
    }

    /** The abilities on offer, in their areas — an ungrouped list of thirty-five
     *  sentences is a list nobody reads to the bottom of. */
    get abilityAreas() {
        const options = this.state.options;
        if (!options) { return []; }
        return (options.areas || [])
            .map((ar) => Object.assign({}, ar, {
                abilities: (options.abilities || []).filter(
                    (ab) => ab.area === ar.key && (!this.state.abilitySearch ||
                        (ab.name + " " + ab.description).toLocaleLowerCase().includes(this.state.abilitySearch.toLocaleLowerCase()))),
            }))
            .filter((ar) => ar.abilities.length);
    }

    get composerRail() {
        if (this.state.preview) { return this.state.preview.sections || []; }
        return (this.state.options && this.state.options.rail) || [];
    }

    get composerArea() {
        const c = this.state.composer;
        if (c && c.area) { return c.area; }
        return (this.state.preview && this.state.preview.area) || "";
    }

    async refreshPreview() {
        const seq = ++this.previewSeq;
        try {
            const res = await this.orm.call(
                "pb.access", "preview_rail",
                [this.state.composer ? this.state.composer.abilities : []]);
            if (seq !== this.previewSeq) { return; }
            this.state.preview = res;
            if (this.state.composer?.id) {
                const impact = await this.orm.call("pb.access", "preview_role_change", [this.state.composer.id, this.state.composer.abilities]);
                if (seq === this.previewSeq) this.state.editorImpact = impact;
            }
        } catch (e) {
            this.state.preview = null;
            this.state.editorImpact = null;
            // The last good picture stays on screen. A preview that blanks
            // itself on one slow answer reads as "this role opens nothing".
        }
    }

    /**
     * "2 abilities ticked, unlocking 3 menu entries. 4 people can already do
     * all of it."
     *
     * The last sentence is not decoration. A role built out of permissions
     * people already have is held by them the moment it is written down, and a
     * dialog promising "nobody holds it yet" would be contradicted by its own
     * board one second later.
     */
    countLine() {
        const p = this.state.preview;
        const n = this.state.composer ? this.state.composer.abilities.length : 0;
        if (!n) { return _t("Nothing ticked yet."); }
        const ticked = n === 1 ? _t("1 ability") : _t("%s abilities", n);
        const held = (p && p.already_held_by) || 0;
        const who = !held
            ? _t("Nobody holds it yet.")
            : (held === 1
                ? _t("1 person can already do all of it.")
                : _t("%s people can already do all of it.", held));
        if (!p || !p.any_gated) {
            return _t("%s ticked. %s", ticked, who);
        }
        const entries = p.lit === 1 ? _t("1 menu entry")
                                    : _t("%s menu entries", p.lit);
        return _t("%s ticked, unlocking %s. %s", ticked, entries, who);
    }

    async createRole() {
        const c = this.state.composer;
        if (!c || !c.abilities.length) { return; }
        this.state.creating = true;
        try {
            const res = await this.orm.call("pb.access", "create_role", [
                c.name, c.description, c.area || false, c.abilities]);
            this.state.composer = null;
            // The new role belongs in "start from an existing role" next time.
            this.state.options = null;
            this.notif.add(res.message, { type: "success", sticky: true });
            this.state.lens = "roles";
            this.state.area = "";
            this.state.open = res.id;
            await this.reload();
        } catch (e) {
            this.notif.add(
                this._msg(e, _t("That role could not be written down.")),
                { type: "danger" });
        } finally {
            this.state.creating = false;
        }
    }

    // ------------------------------------------------------------- the keyboard
    /** Escape closes whatever is on top, innermost first. */
    onKeyDown(ev) {
        if (ev.key !== "Escape") { return; }
        if (this.state.addingPerson) { this.closeAddPerson(); return; }
        if (this.state.switching) { this.closeSwitch(); return; }
        if (this.state.composer) { this.closeComposer(); return; }
        if (this.state.granting) { this.state.granting = null; return; }
        if (this.state.delegating) { this.state.delegating = false; return; }
        if (this.state.simOpen) { this.state.simOpen = false; return; }
        if (this.state.picking) { this.state.picking = false; return; }
        // Escape puts the spectacles down. It is the way back from "somebody
        // else's reality" that needs no button to be found first.
        if (this.state.seeing) { this.seeAsMe(); }
    }

    // ---------------------------------------------------------------- exports
    async exportFile(kind) {
        this.state.busy = true;
        try {
            const res = await this.orm.call(
                "pb.access",
                kind === "roles" ? "export_roles" : "export_delegations", []);
            this.download(res);
            this.notif.add(_t("The spreadsheet has been downloaded."),
                           { type: "success" });
        } catch (e) {
            this.notif.add(this._msg(e, _t("That could not be built.")),
                           { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    download(res) {
        const binary = window.atob(res.file_b64);
        const bytes = new Uint8Array(binary.length);
        for (let i = 0; i < binary.length; i++) {
            bytes[i] = binary.charCodeAt(i);
        }
        const blob = new Blob([bytes], { type: res.mimetype });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = res.filename;
        link.click();
        URL.revokeObjectURL(url);
    }

    openHistory() {
        this.action.doAction("biz_access.action_pb_access_delegation");
    }

    openRoleList() {
        this.state.lens = "roles"; this.state.area = ""; this.state.search = "";
        this.reload();
        this.notif.add(_t("Open a role, then choose Edit role to change its access."), {type:"info"});
    }

    // ----------------------------------------------------------------- errors
    _msg(e, fallback) {
        if (e && e.message && e.message.data && e.message.data.message) {
            return e.message.data.message;
        }
        if (e && e.data && e.data.message) { return e.data.message; }
        return fallback;
    }
}

registry.category("actions").add("pb_access_board", PbAccessBoard);
