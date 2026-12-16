/** @odoo-module **/
/**
 * RFIT F2 — Hiring set-up › Countries and Who sees what; the three F1
 * leftovers on the board (RF-D12, REC-008, handover §6).
 *
 * THE HERO IS THE MARK THAT TURNS GREEN. A country row says who recruits and
 * who leads there, with a mark: "Ready", or "2 to fill". Opening the row
 * shows one decision per line — Recruiter, Talent lead, the stand-in, who is
 * told when over budget, who signs offers, how long candidate data is kept,
 * the stage set, the office clock. Every line saves when it changes, the
 * toast offers Undo, and the mark answers at once.
 *
 * Keyboard: Enter or Space opens a row; in a people picker ↑/↓ move, Enter
 * picks, Esc closes the picker, then the row.
 *
 * A PATCH like every phase since P3. Nothing here decides who may do what:
 * the server refuses what it should and says why; this file draws and asks.
 */
import { patch } from "@web/core/utils/patch";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { onMounted, onWillUnmount, useEffect, useRef, useExternalListener } from "@odoo/owl";
import { PbHiringBoard } from "./hiring_board";
import { PbHiringSetup } from "./hiring_setup";

const SEARCH_MS = 200;

// =========================================================================
//  Hiring set-up → Countries, Who sees what
// =========================================================================
patch(PbHiringSetup.prototype, {
    get f2InterviewerColumn() {
        const label = _t("Interviewer");
        // These syllable breaks let the Indonesian heading wrap on small screens.
        const text = label === "Pewawancara" ? "Pewa\u00adwan\u00adcara" : label;
        return { label, text };
    },

    setup() {
        super.setup(...arguments);
        Object.assign(this.state, {
            f2Open: null,       // the rule id whose editor is open
            f2Pick: null,       // { rowId, field, q, rows, focus }
            f2Add: null,        // { q, country, recruiter }
        });
        useExternalListener(window, "keydown", (ev) => this.f2Key(ev), { capture: true });
        onMounted(() => this.f2Arrive());
        onWillUnmount(() => clearTimeout(this._f2Timer));
    },

    get f2() { return (this.state.data && this.state.data.countries) || null; },
    get f2Rows() { return (this.f2 && this.f2.rows) || []; },
    get f2Vis() { return (this.state.data && this.state.data.visibility) || null; },

    /** A door (the board, the offer, ⌘K) may open the page on Countries. */
    f2Arrive() {
        const props = this.props || {};
        if (props.setupFocus !== "countries") { return; }
        const row = this.f2Rows.find((r) => r.country_id && r.country_id === props.setupCountry);
        if (row) { this.state.f2Open = row.id; }
        setTimeout(() => {
            const el = document.querySelector(row ? `.pbhr-f2-row[data-id="${row.id}"]` : ".pbhr-f2-countries");
            if (el && el.scrollIntoView) { el.scrollIntoView({ behavior: "smooth", block: "start" }); }
        }, 60);
    },

    async openCard(card) {
        const where = { countries: ".pbhr-f2-countries", visibility: ".pbhr-f2-vis" }[card.key];
        if (where) {
            const el = document.querySelector(where);
            if (el && el.scrollIntoView) { el.scrollIntoView({ behavior: "smooth", block: "start" }); }
            return;
        }
        return super.openCard(card);
    },

    // ------------------------------------------------------------ the rows
    f2Toggle(row) {
        this.state.f2Pick = null;
        this.state.f2Open = this.state.f2Open === row.id ? null : row.id;
    },

    f2StatusIcon(row) {
        return row.status === "ready" ? "checkCircle" : (row.status === "almost" ? "circleDot" : "alert");
    },

    f2Item(row, key) { return (row.readiness || []).find((r) => r.key === key) || { ok: true, hint: "" }; },

    f2Hint(row, key) {
        const it = this.f2Item(row, key);
        return it.ok && it.state !== "warn" ? "" : it.hint;
    },

    async f2Save(row, field, value) {
        this.state.f2Pick = null;
        const id = row.id;
        return this.call("country_save", { id, field, value }, {
            undo: (res) => this.call("country_save", { id, field, value: res.before }),
        });
    },

    /**
     * RFIT F3 C4(a): the line shows the change AT ONCE (optimistic), then the
     * server's answer reconciles it — no pause while the page reloads. A
     * refusal reloads the page, so a wrong guess never stays on screen.
     */
    f2Patch(row, field, value) {
        if (!row) { return; }
        if (field === "budget") { row.budget = value; }
        else { row[field] = value; }
    },

    f2Clear(row, field) {
        this.f2Patch(row, field, null);
        return this.f2Save(row, field, false);
    },

    f2SavePreset(row, value) { return this.f2Save(row, "preset", parseInt(value, 10) || false); },

    f2BudgetRemove(row, person) {
        const keep = row.budget.filter((p) => p.id !== person.id);
        this.f2Patch(row, "budget", keep);
        return this.f2Save(row, "budget", keep.map((p) => p.id));
    },

    f2Away(row, which, value) {
        const next = { from: row.away_from || "", until: row.away_until || "", [which]: value || "" };
        // Save once both dates are given, or both are cleared.
        if (!!next.from !== !!next.until) {
            row[which === "from" ? "away_from" : "away_until"] = value || "";
            return;
        }
        return this.f2Save(row, "away", next.from ? next : false);
    },

    f2Months(row, value) {
        const raw = String(value || "").trim();
        if (!raw) { return row.fallback ? null : this.f2Save(row, "months", false); }
        const n = parseInt(raw, 10);
        if (!n || n === row.months) { return null; }
        return this.f2Save(row, "months", n);
    },

    async f2Remove(row) {
        const id = row.id;
        this.state.f2Open = null;
        await this.call("country_remove", { id }, {
            undo: () => this.call("country_restore", { id }),
        });
    },

    // ---------------------------------------------------- the people picker
    f2PickStart(row, field) {
        this.state.f2Pick = { rowId: row ? row.id : "add", field, q: "", rows: [], focus: 0 };
        this.f2Search();
        setTimeout(() => {
            const el = document.querySelector(".pbhr-f2-pick input");
            if (el) { el.focus(); }
        }, 30);
    },

    f2Picking(row, field) {
        const p = this.state.f2Pick;
        return !!p && p.rowId === (row ? row.id : "add") && p.field === field;
    },

    f2Query(ev) {
        const p = this.state.f2Pick;
        if (!p) { return; }
        p.q = ev.target.value;
        clearTimeout(this._f2Timer);
        this._f2Timer = setTimeout(() => this.f2Search(), SEARCH_MS);
    },

    async f2Search() {
        const p = this.state.f2Pick;
        if (!p) { return; }
        try {
            const res = await this.orm.call("pb.hiring", "act", ["country_people", { q: p.q || "" }]);
            if (this.state.f2Pick === p) {
                p.rows = (res && res.rows) || [];
                p.focus = 0;
            }
        } catch (e) {
            if (this.state.f2Pick === p) { p.rows = []; }
        }
    },

    async f2Choose(person) {
        const p = this.state.f2Pick;
        if (!p || !person) { return; }
        if (p.rowId === "add") {
            this.state.f2Add.recruiter = person;
            this.state.f2Pick = null;
            return;
        }
        const row = this.f2Rows.find((r) => r.id === p.rowId);
        if (!row) { this.state.f2Pick = null; return; }
        const shown = { id: person.id, name: person.name, initials: person.initials };
        if (p.field === "budget") {
            const ids = row.budget.map((b) => b.id);
            if (ids.includes(person.id)) { this.state.f2Pick = null; return; }
            this.f2Patch(row, "budget", [...row.budget, shown]);
            return this.f2Save(row, "budget", [...ids, person.id]);
        }
        this.f2Patch(row, p.field, shown);
        return this.f2Save(row, p.field, person.id);
    },

    f2PickKey(ev) {
        const p = this.state.f2Pick;
        if (!p) { return; }
        const n = p.rows.length;
        if (ev.key === "ArrowDown" && n) { ev.preventDefault(); p.focus = (p.focus + 1) % n; }
        else if (ev.key === "ArrowUp" && n) { ev.preventDefault(); p.focus = (p.focus + n - 1) % n; }
        else if (ev.key === "Enter") { ev.preventDefault(); this.f2Choose(p.rows[p.focus]); }
    },

    /** Esc closes the innermost thing first: the picker, the add panel, the row. */
    f2Key(ev) {
        if (ev.key !== "Escape") { return; }
        const s = this.state;
        if (s.f2Pick) { s.f2Pick = null; }
        else if (s.f2Add) { s.f2Add = null; }
        else if (s.f2Open) { s.f2Open = null; }
        else { return; }
        ev.preventDefault();
        ev.stopPropagation();
    },

    // ------------------------------------------------------- add a country
    f2AddStart(countryId = false) {
        const f2 = this.f2 || {};
        const country = countryId ? (f2.add_choices || []).find((c) => c.id === countryId) || null : null;
        this.state.f2Pick = null;
        this.state.f2Add = { q: "", country, fallback: false, recruiter: f2.me || null };
        if (!country) {
            setTimeout(() => {
                const el = document.querySelector(".pbhr-f2-add input");
                if (el) { el.focus(); }
            }, 30);
        }
    },

    f2AddPickCountry(country) { if (this.state.f2Add) { this.state.f2Add.country = country; } },

    f2AddCancel() { this.state.f2Add = null; this.state.f2Pick = null; },

    f2AddFallback() {
        const f2 = this.f2 || {};
        this.state.f2Pick = null;
        this.state.f2Add = { q: "", country: null, fallback: true, recruiter: f2.me || null };
    },

    get f2AddMatches() {
        const a = this.state.f2Add;
        if (!a || a.country || a.fallback) { return []; }
        const q = (a.q || "").trim().toLowerCase();
        const all = (this.f2 && this.f2.add_choices) || [];
        const hits = q ? all.filter((c) => c.name.toLowerCase().includes(q) || c.code.toLowerCase() === q)
            : all.filter((c) => c.suggested);
        return hits.slice(0, 8);
    },

    f2AddCountryKey(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            const first = this.f2AddMatches[0];
            if (first) { this.state.f2Add.country = first; }
        }
    },

    async f2AddSave() {
        const a = this.state.f2Add;
        if (!a || (!a.country && !a.fallback) || !a.recruiter) { return; }
        const res = await this.call("country_add", {
            country_id: a.country ? a.country.id : false,
            fallback: !!a.fallback,
            recruiter_id: a.recruiter.id,
        });
        if (res) {
            this.state.f2Add = null;
            this.state.f2Open = res.id;
        }
    },

    // ------------------------------------------------------- who sees what
    f2Has(cell, key) { return !!cell && cell.includes(key); },

    f2CellTitle(stageName, cell, who) {
        if (!cell) { return _t("%(who)s at %(stage)s: what you share decides", { who, stage: stageName }); }
        const words = (this.f2Vis.parts || []).filter((p) => cell.includes(p.key)).map((p) => p.label);
        return _t("%(who)s at %(stage)s: %(parts)s", {
            who, stage: stageName, parts: words.length ? words.join(", ") : _t("nothing"),
        });
    },

    async f2UseRecommended() {
        await this.call("visibility_recommended", {}, {
            undo: (res) => this.call("visibility_undo", { ids: res.ids || [] }),
        });
    },

    f2OpenPolicies() { this.action.doAction("pb_hiring.action_visibility_policy"); },
});

// =========================================================================
//  The board: the Countries door, the offer's signer, the credit sheet,
//  the interview steps, the fresh card after a move, the office clock.
// =========================================================================
patch(PbHiringBoard.prototype, {
    setup() {
        super.setup(...arguments);
        this.state.f2Credit = null;
        this.state.f2Steps = null;
        this.f2StepsRef = useRef("f2steps");
        // §6b: the steps box takes the focus the moment it appears for a role.
        useEffect((key) => {
            if (!key) { return; }
            const el = this.f2StepsRef.el;
            if (el) { el.focus(); }
        }, () => [this.f2StepsKey]);
    },

    get anyDialog() {
        return super.anyDialog || !!this.state.f2Credit;
    },

    /** Client actions too (Countries is one): the board's `act` only knew
     *  window actions. */
    async act(verb, payload, opts = {}) {
        const res = await super.act(verb, payload, opts);
        if (res && res.type === "ir.actions.client") { await this.action.doAction(res); }
        return res;
    },

    f2OpenCountries(countryId = false) {
        return this.action.doAction({
            type: "ir.actions.client",
            tag: "pb_hiring_setup",
            name: _t("Hiring set-up"),
            context: { pb_setup_focus: "countries", pb_setup_country: countryId || false },
        });
    },

    // ------------------------------------------- §6c: the fresh card first
    showToast(res) {
        if (res && res.cards) {
            for (const [id, card] of Object.entries(res.cards)) {
                const local = this.cardById(Number(id));
                if (local && card) {
                    const keep = { role_id: local.role_id, role: local.role, recruiter: local.recruiter,
                                   recruiter_id: local.recruiter_id, can_move: local.can_move };
                    Object.assign(local, card);
                    for (const [k, v] of Object.entries(keep)) {
                        if (v !== undefined) { local[k] = v; }
                    }
                }
            }
        }
        return super.showToast(res);
    },

    // ---------------------------------- §6a: who gets the referral credit
    f2CreditStart(cand) {
        const claims = (cand.referral_claims || []).map((c) => ({ ...c }));
        const current = claims.find((c) => c.credit);
        this.state.f2Credit = {
            applicant_id: cand.id, claims, pick: current ? current.id : false,
            was: current ? current.id : false, reason: "", busy: false,
        };
        setTimeout(() => {
            const el = document.querySelector(".pbhr-f2-credit textarea");
            if (el) { el.focus(); }
        }, 30);
    },

    f2CreditClose() { this.state.f2Credit = null; },

    f2CreditPick(claim) { if (this.state.f2Credit) { this.state.f2Credit.pick = claim.id; } },

    f2CreditDay(claim) { return claim.on ? this.dayShort(String(claim.on).slice(0, 10)) : ""; },

    get f2CreditReady() {
        const f = this.state.f2Credit;
        return !!(f && f.pick && f.pick !== f.was && (f.reason || "").trim() && !f.busy);
    },

    async f2CreditSave() {
        const f = this.state.f2Credit;
        if (!this.f2CreditReady) { return; }
        f.busy = true;
        const was = f.was;
        const appId = f.applicant_id;
        const res = await this.act("referral_credit", { referral_id: f.pick, reason: f.reason.trim() },
            { reload: false, silent: true });
        f.busy = false;
        if (!res) { return; }
        this.state.f2Credit = null;
        await this.openCand(appId, { quiet: true });
        this.undoableToast(res.note, was ? async () => {
            await this.act("referral_credit", { referral_id: was, reason: _t("Undone straight away") },
                { reload: false, silent: true });
            await this.openCand(appId, { quiet: true });
        } : null);
    },

    f2CreditKey(ev) {
        if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); this.state.f2Credit = null; }
        if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey)) { ev.preventDefault(); this.f2CreditSave(); }
    },

    // ------------------------------------ §6b: interview steps on Details
    get f2StepsKey() {
        const d = this.state.drawer;
        const r = d && d.request;
        if (!r || !r.missing_steps || !r.can_steps || r.state === "none"
            || this.state.drawerSection !== "request") { return ""; }
        return `${d.id}`;
    },

    /** The three lines, as typed (kept outside the reactive state so typing
     *  never re-renders the drawer). */
    f2StepSet(n, value) {
        const id = this.state.drawer && this.state.drawer.id;
        if (!id) { return; }
        this._f2Draft = this._f2Draft || {};
        this._f2Draft[id] = { ...(this._f2Draft[id] || {}), [`focus_${n}`]: value };
    },

    async f2StepsSave() {
        const d = this.state.drawer;
        if (!d || this.state.f2Steps) { return; }
        const draft = { ...((d.request && d.request.focus) || {}), ...((this._f2Draft || {})[d.id] || {}) };
        if (!(draft.focus_1 || "").trim()) {
            this.notif.add(_t("Write what the first discussion should find out."), { type: "warning" });
            return;
        }
        this.state.f2Steps = d.id;      // busy
        const res = await this.act("request_steps", {
            requisition_id: d.id,
            focus_1: draft.focus_1 || "", focus_2: draft.focus_2 || "", focus_3: draft.focus_3 || "",
        }, { reload: false });
        this.state.f2Steps = null;
        if (res) {
            if (this._f2Draft) { delete this._f2Draft[d.id]; }
            await this.reloadRole();
        }
    },

    f2StepsKeyDown(ev) {
        if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey)) { ev.preventDefault(); this.f2StepsSave(); }
    },

    // ---------------------------------- the scheduling sheet's office clock
    get f2TzLine() {
        const form = this.state.scheduling;
        const office = form && form.office;
        if (!office || !office.tz || !form.start) { return ""; }
        try {
            const when = luxon.DateTime.fromISO(form.start, { zone: user.tz || "UTC", locale: user.lang });
            const there = when.setZone(office.tz);
            if (!when.isValid || !there.isValid || when.offset === there.offset) { return ""; }
            const mine = when.toFormat("HH:mm");
            const theirs = there.toFormat("HH:mm");
            return _t("%(mine)s your time · %(theirs)s in %(country)s", {
                mine, theirs, country: office.country || office.tz,
            });
        } catch {
            return "";
        }
    },
});
