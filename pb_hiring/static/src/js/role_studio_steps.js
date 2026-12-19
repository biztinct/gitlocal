/** @odoo-module **/
/**
 * OPENROLE P1 — the steps and side cards of "Open a role".
 *
 * One component per step, each handed ONE `api` object by the root
 * (`role_studio.js`) — the Add employee pattern, without importing from it
 * (pb_new_hire depends on this module). Every component subscribes itself to
 * the root's reactive state with `useState(api.state)`, so a change to a value
 * re-draws the step that shows it.
 *
 * Nothing here talks to the server except the people picker's search and the
 * root's own calls through `api`; nothing here decides who may do what.
 */
import { formatFloat, roundPrecision } from "@web/core/utils/numbers";
import { Component, onWillUnmount, useRef, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { GsChoiceTiles, GsSwitchRow, GsBigNumber, GsChecklist, GsExample, GsSplitBar } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { kindLines, roleTypeTitles, signoffTiles, words, seatsWord, goToStep, overBy, remindEvery, leadTold, noLead,
    tileLine, templateLine, changedLine, fromTemplate, fromTemplateChanged, kindMoved, removeStage, addStage, aboutDays,
    aboutToOffer, roundsWord, staffedWord, peopleWord, minutesWord, usualLength, usualCard, planBig, removePerson,
    suggestLine, planDiffers, modeShort, wordsWord, advertLine, readMinutes, shareTo, sharedOn, commentsWord,
    questionsWord, requiredWord, formLine, formChanged, fromForm, fromFormChanged, takeOut, putBackOne, requiredFor,
    offeredIn, notReadyWord, placesBig, placesRail, placeSwitch, checksLine, docsLine, itemsWord,
    andMore, waitsOn, fromPlan, removeFile, discussionWord, discussionsWord, removeDiscussion,
    takeOutFile } from "./role_studio_words";

/** OPENROLE P3: the interview rounds (`hiring_common.ROUND_KEYS`), for the plan
 *  preview before the first save. */
const ROUND_KEYS = ["phone", "discussion_1", "discussion_2", "discussion_3"];
const MODE_ICONS = {in_person: "users", video: "video", phone: "smartphone"};

/** OPENROLE P2: the reduced-motion question, asked once per draw. */
function reducedMotion() {
    try {
        return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch {
        return false;
    }
}

/** The working stages a role (or a plan) goes through, in board order. */
export function journeyRows(block) {
    return (block?.library || []).filter(row => row.on);
}

/** "About N days from applying to an offer" — only when typical days are known
 *  for EVERY working stage before the offer (GS-15: never an invented number). */
export function daysToOffer(block) {
    const rows = journeyRows(block);
    const at = rows.findIndex(row => row.key === "offer");
    const before = at < 0 ? rows : rows.slice(0, at);
    if (!before.length || before.some(row => !row.days)) return 0;
    return Math.max(1, Math.round(before.reduce((sum, row) => sum + Number(row.days), 0)));
}

/** The one-line summary of a role's stages: "<template> · 8 stages" or
 *  "<template> · changed for this role". */
export function stagesSummary(block) {
    if (!block || !block.preset_name) return "";
    return block.changed ? changedLine(block.preset_name) : templateLine(block.preset_name, block.count);
}

/** OPENROLE P3: "3 rounds · 2 have interviewers" — the rail and the Check row. */
export function interviewsSummary(block, noRounds) {
    const rounds = block?.rounds || [];
    if (!rounds.length) return noRounds;
    return `${roundsWord(rounds.length)} · ${staffedWord(rounds.filter(rd => rd.people.length).length)}`;
}

/** OPENROLE P4: "<template> · 320 words" / "Not written yet" — the rail and side card 1. */
export function advertSummary(block, notWritten) {
    const d = block?.draft;
    return d && d.words ? advertLine(d.template_name, d.words) : notWritten;
}

/** OPENROLE P4: "<form> · 9 questions" / "<form> · changed for this role". */
export function formSummary(block) {
    const mine = block?.mine;
    if (!mine) return "";
    return mine.changed ? formChanged(mine.name) : formLine(mine.name, mine.fields.length);
}

/** OPENROLE P5: "Careers page + 1 more" / "Not advertised" — the rail and side card 1. */
export function placesSummary(block, notAdvertised) {
    const names = block?.planned || [];
    if (!block || block.confidential || !names.length) return notAdvertised;
    return placesRail(names[0], names.length - 1);
}

/** OPENROLE P6: on an open or ended role, where it is now (the publishing panel's
 *  live rows), in the same "Careers page + 1 more" form. */
export function nowSummary(rows, notAdvertised) {
    const live = (rows || []).filter(row => row.live).map(row => row.name);
    return live.length ? placesRail(live[0], live.length - 1) : notAdvertised;
}

/** Minutes a round takes: its own length, else the company's usual one. */
export function roundMinutes(rd) {
    return Number(rd.minutes) || Number(rd.minutes_usual) || 0;
}

let pickerSeq = 0;

/** A money amount as a person reads it, with ONE currency symbol (the old
 *  screen printed "0 ₫ ₫"). */
export function money(amount, cur) {
    const digits = cur && Number.isInteger(cur.digits) ? cur.digits : 0;
    const text = new Intl.NumberFormat(undefined, {minimumFractionDigits: 0, maximumFractionDigits: digits})
        .format(Number(amount) || 0);
    if (!cur || !cur.symbol) return text;
    return cur.position === "before" ? `${cur.symbol}${text}` : `${text} ${cur.symbol}`;
}

/** OPENROLE P6b: a date as a person reads it ("13 Dec 2026"), never "2026-12-13". */
export function dayWord(iso) {
    try {
        return new Intl.DateTimeFormat(undefined, {dateStyle: "medium"}).format(new Date(`${iso}T00:00:00`));
    } catch {
        return String(iso || "");
    }
}

/** A field id the shell can focus after a refusal (`studio.select(key, {focus})`). */
export function fieldId(name) { return name ? `pbor-f-${name}` : ""; }

/** Pick a person by typing a name — never a select of every member of staff. */
export class OrPeople extends Component {
    static template = "pb_hiring.RoleStudioPeople";
    static props = ["label", "person", "onPick", "find", "field", "required?", "error?", "line?", "disabled?"];
    setup() {
        this.state = useState({q: "", open: false, rows: [], active: -1, editing: false, busy: false});
        this.input = useRef("input");
        this.listId = `pbor-people-${++pickerSeq}`;
        this.seq = 0;
        this.timer = null;
        this.words = words();
    }
    icon = gsIcon;
    get id() { return fieldId(this.props.field); }
    get showInput() { return !this.props.person || this.state.editing; }
    change() {
        this.state.editing = true;
        this.state.q = "";
        this.search("");
        requestAnimationFrame(() => this.input.el?.focus());
    }
    onInput(ev) {
        this.state.q = ev.target.value;
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.search(this.state.q), 250);
    }
    onFocus() { if (!this.state.rows.length) this.search(this.state.q); }
    async search(q) {
        const mine = ++this.seq;
        this.state.busy = true;
        try {
            const rows = await this.props.find(q);
            if (mine !== this.seq) return;
            this.state.rows = rows || [];
            this.state.active = this.state.rows.length ? 0 : -1;
            this.state.open = true;
        } catch {
            if (mine === this.seq) this.state.rows = [];
        } finally {
            if (mine === this.seq) this.state.busy = false;
        }
    }
    pick(row) {
        this.state.open = false;
        this.state.editing = false;
        this.state.q = "";
        this.props.onPick(row);
    }
    clear() {
        this.state.open = false;
        this.state.editing = false;
        this.props.onPick(false);
    }
    onKey(ev) {
        const rows = this.state.rows;
        if (ev.key === "ArrowDown" && !ev.altKey) {
            ev.preventDefault();
            this.state.open = true;
            this.state.active = Math.min(rows.length - 1, this.state.active + 1);
        } else if (ev.key === "ArrowUp" && !ev.altKey) {
            ev.preventDefault();
            this.state.active = Math.max(0, this.state.active - 1);
        } else if (ev.key === "Enter" && !ev.ctrlKey && !ev.metaKey) {
            if (this.state.open && rows[this.state.active]) {
                ev.preventDefault();
                this.pick(rows[this.state.active]);
            }
        } else if (ev.key === "Escape") {
            if (this.state.open || this.state.editing) {
                ev.preventDefault();
                ev.stopPropagation();
                this.state.open = false;
                if (this.props.person) this.state.editing = false;
            }
        }
    }
    onBlur() { setTimeout(() => { this.state.open = false; }, 150); }
    optionId(index) { return `${this.listId}-${index}`; }
}

class StepBase extends Component {
    static props = {api: Object};
    /** OPENROLE P6: the step key whose lock (`_edit_rule` on the server) this step reads. */
    static stepKey = "";
    setup() {
        this.s = useState(this.props.api.state);
        this.words = words();
    }
    icon = gsIcon;
    get api() { return this.props.api; }
    get r() { return this.s.r; }
    get data() { return this.s.data; }
    get opts() { return this.s.data.options; }
    get pickedCountries() {
        const picked = new Set(this.r.pb_reach_country_ids);
        return this.opts.countries.filter(c => picked.has(c.id)).sort((a, b) => a.rank - b.rank);
    }
    get roleRates() {
        const dept = this.opts.departments.find(d => d.id === this.r.department_id);
        const company = dept?.company_id || this.data.me.company_id;
        if (this.request) return this.s.budget?.company_id === company ? this.s.budget.rates : null;
        return this.opts.money?.[company]?.rates;
    }
    get costAbout() {
        const r = this.r, rates = this.roleRates;
        const local = this.opts.countries.find(c => c.id === r.country_id)?.currency_id;
        if (!rates || !local || local === r.currency_id || !(r.budget_cost > 0)) return "";
        const src = rates[r.currency_id], dst = rates[local];
        if (!src || !dst) return "";
        const value = r.budget_cost / src.units * dst.units;
        if (!Number.isFinite(value)) return "";
        const rounded = roundPrecision(value, dst.rounding);
        const quote = src.date && (!dst.date || src.date <= dst.date) ? src : dst;
        const number = formatFloat(rounded, {digits: [16, Number.isInteger(rounded) ? 0 : dst.digits]});
        const amount = dst.position === "before" ? `${dst.symbol}${number}` : `${number}\u00a0${dst.symbol}`;
        return _t("About %(amount)s (rate of %(date)s)", {amount, date: quote.date_label});
    }
    // ---- OPENROLE P6: edit mode — the server's lock for this step, and for one field
    get editing() { return Boolean(this.r.id) && (this.data.mode || "setup") !== "setup"; }
    /** OPENROLE P6b: a team head's request (four steps, nothing saved until sent). */
    get request() { return this.data?.mode === "request"; }
    get rw() { return this.api.reqWords; }
    get live() { return Boolean(this.r.id) && this.data.mode === "live"; }
    get lk() { return this.api.lockOf(this.constructor.stepKey); }
    get ro() { return Boolean(this.lk.locked); }
    fro(field) { return this.ro || Boolean(this.lk.fields?.[field]); }
    fwhy(field) { return this.lk.locked ? "" : this.lk.fields?.[field] || ""; }
    err(field) { return this.s.err && this.s.err.field === field ? this.s.err.message : ""; }
    fid(field) { return fieldId(field); }
    set(key, value) { this.api.change(key, value); }
    onText(key, ev) { this.api.change(key, ev.target.value); }
    onSelect(key, ev) {
        const raw = ev.target.value;
        this.api.change(key, raw === "" ? false : (isNaN(Number(raw)) ? raw : Number(raw)));
    }
    person(key) { return this.s.people[key] || false; }
    pickPerson(key, row) { this.api.pickPerson(key, row); }
}

export class StepRole extends StepBase {
    static template = "pb_hiring.RoleStudioStepRole";
    static components = {GsChoiceTiles, GsSwitchRow, OrPeople};
    static stepKey = "role";
    // ---- OPENROLE P6b: a team head's request asks who they report to, the level and
    // what the person must be able to do on step 1 (or a job description file instead)
    get jdFile() { return this.s.files?.jd || false; }
    pickJd(ev) {
        const file = ev.target.files && ev.target.files[0];
        ev.target.value = "";
        if (file) this.api.fileSave("jd", file);
    }
    get jdIcon() { return this.s.fileBusy === "jd" ? "loader" : "paperclip"; }
    removeJdLabel() { return takeOutFile(this.jdFile ? this.jdFile.name : ""); }
    get planLine() { return this.data.plan_name ? fromPlan(this.data.plan_name) : ""; }
    get usualCountries() { return this.opts.countries.filter(c => c.usual); }
    get otherCountries() { return this.opts.countries.filter(c => !c.usual); }
    get reachProps() {
        return {options: [
            {value: "one", title: _t("One country")},
            {value: "several", title: _t("Several countries")},
            {value: "anywhere", title: _t("Anywhere")},
        ], value: this.r.pb_reach || "one", disabled: this.fro("country_id") || this.fro("pb_reach"),
        onChange: value => this.set("pb_reach", value)};
    }
    get availableCountries() {
        return this.opts.countries.filter(c => !this.r.pb_reach_country_ids.includes(c.id));
    }
    addCountry(ev) {
        const id = Number(ev.target.value);
        ev.target.value = "";
        if (id) this.set("pb_reach_country_ids", [...this.r.pb_reach_country_ids, id]);
    }
    removeCountry(id, ev) {
        // The next keyed chip survives the patch. Move focus before removing this one.
        const next = ev.currentTarget.parentElement.nextElementSibling?.querySelector("button");
        (next || document.getElementById(this.fid("pb_reach_country_ids")))?.focus();
        this.set("pb_reach_country_ids", this.r.pb_reach_country_ids.filter(i => i !== id));
    }
    removeCountryLabel(co) { return removePerson(co.name); }
    get typeTiles() {
        const titles = roleTypeTitles();
        return this.opts.role_types.map(o => ({value: o.value, title: titles[o.value] || o.label, line: o.label}));
    }
    get kindTiles() {
        const lines = kindLines();
        return this.opts.kinds.map(o => ({value: o.value, title: o.label, line: lines[o.value] || ""}));
    }
    get typeProps() {
        return {options: this.typeTiles, value: this.r.role_type, usual: "new_role", onChange: v => this.set("role_type", v),
                disabled: this.fro("role_type")};
    }
    get kindProps() {
        return {options: this.kindTiles, value: this.r.scorecard_family, usual: this.s.team?.kind || undefined,
                onChange: v => this.set("scorecard_family", v), disabled: this.fro("scorecard_family")};
    }
    get confidentialProps() {
        return {label: _t("Confidential"), line: this.fwhy("is_confidential") || this.words.confidentialLine,
                value: Boolean(this.r.is_confidential), onChange: v => this.set("is_confidential", v),
                disabled: this.fro("is_confidential")};
    }
    seats(delta) {
        const n = Math.max(1, Math.min(500, (Number(this.r.headcount) || 1) + delta));
        this.set("headcount", n);
    }
    onSeats(ev) {
        const raw = ev.target.value;
        this.set("headcount", raw === "" ? "" : Number(raw));
    }
    get paused() { return this.s.team?.paused || ""; }
    get postingProps() {
        return (this.opts.staff_posting || []).map(o => ({value: o.value, title: o.label, line: ""}));
    }
}

export class StepSignoff extends StepBase {
    static template = "pb_hiring.RoleStudioStepSignoff";
    static components = {OrPeople, GsBigNumber};
    static stepKey = "signoff";
    /** OPENROLE P6: an open role's request, read-only, with one door to it. */
    get card() { return this.data.request_card || null; }
    get waitsLine() { return this.card && this.card.waits ? waitsOn(this.card.waits) : ""; }
    /** OPENROLE P6 (§4): the figures each way of agreeing does not already ask for,
     *  in one fold — so every way can still give them. */
    get moneyFold() {
        const path = this.r.pb_signoff_path;
        if (this.editing) return {cost: true, currency: true, dates: true};
        if (path === "figures") return null;
        return {cost: path !== "agreed", currency: true, dates: true};
    }
    get tiles() { return signoffTiles(); }
    get replacement() { return ["replacement", "sensitive_replacement"].includes(this.r.role_type); }
    get inMotion() { return this.r.request_state && this.r.request_state !== "none"; }
    tileOff(value) { return value === "none" && !this.replacement; }
    pick(value) { if (!this.tileOff(value)) this.set("pb_signoff_path", value); }
    get facts() { return this.data.signoff_facts || {}; }
    get costProps() {
        const cur = this.opts.currencies.find(c => c.id === this.r.currency_id);
        return {label: _t("Expected yearly cost"), value: this.r.budget_cost || "", step: 1,
                suffix: cur ? cur.symbol || cur.name : "", error: this.err("budget_cost"),
                onChange: v => this.set("budget_cost", v === "" ? 0 : Number(v)), disabled: this.fro("budget_cost")};
    }
    get remindOptions() { return [1, 2, 3, 5, 7].map(n => ({value: n, label: remindEvery(n)})); }
    get canConfirm() {
        return this.data.can_template && this.r.id && this.r.pb_signoff_path === "agreed"
            && this.r.request_state === "none" && this.r.pb_outside_agreed_by_id && this.r.pb_outside_agreed_on;
    }
    get today() { return this.data.today; }
    get requestLabel() { return this.data.status?.request_label || ""; }
    /** OPENROLE P6b: a request already under way (a team head's, say) shows the
     *  figures it carries, read-only — the request itself is handled on its page. */
    get motionFacts() {
        const r = this.r, out = [];
        const cur = this.data.currency && this.data.currency.id === r.currency_id ? this.data.currency
            : {symbol: (this.opts.currencies || []).find(c => c.id === r.currency_id)?.name || "", position: "after"};
        if (Number(r.budget_cost) > 0) out.push([_t("Expected yearly cost"), money(r.budget_cost, cur), this.costAbout]);
        if (r.pb_target_close_date) out.push([this.rw.neededBy, dayWord(r.pb_target_close_date)]);
        if (r.requirements) out.push([_t("What the person needs to be able to do"), r.requirements]);
        return out;
    }
}

export class StepTeam extends StepBase {
    static template = "pb_hiring.RoleStudioStepTeam";
    static components = {OrPeople};
    static stepKey = "team";
    /** OPENROLE P6 (§4): the recruiter's manager — anyone on the hiring team, plus
     *  whoever is set already. */
    get managerOptions() {
        const list = this.opts.recruiters || [];
        const id = this.r.recruiter_manager_id;
        return !id || list.some(u => u.id === id) ? list : [...list, {id, name: this.words.notSet}];
    }
    get leadLine() {
        const team = this.s.team || {};
        return team.lead_name ? leadTold(team.lead_name) : noLead(team.country_name);
    }
    get hasLead() { return Boolean(this.s.team?.lead_name); }
}

/** Step 4 — which stages candidates go through (OPENROLE P2). A template is
 *  where a role starts; per role a stage is removed or added back. Order and
 *  names are the company's (DR5), so there is nothing to drag or rename here. */
export class StepStages extends StepBase {
    static template = "pb_hiring.RoleStudioStepStages";
    static components = {GsChoiceTiles};
    static stepKey = "stages";
    setup() {
        super.setup();
        this.form = useState({open: false, name: "", kind: ""});
    }
    get st() { return this.data.stages || {}; }
    get canShape() { return Boolean(this.st.can_shape) && !this.ro && !this.s.stagesBusy; }
    get tileProps() {
        return {
            options: (this.st.templates || []).map(t => ({value: t.id, title: t.name, line: tileLine(t.count, t.kind_label)})),
            value: this.st.preset_id, usual: this.st.usual_id || undefined,
            onChange: (id) => this.api.pickTemplate(id), disabled: !this.canShape,
        };
    }
    get rows() { return journeyRows(this.st); }
    get hidden() { return (this.st.library || []).filter(row => row.optional && !row.on); }
    get sourceLine() {
        const name = this.st.preset_name || "";
        return this.st.changed ? fromTemplateChanged(name) : fromTemplate(name);
    }
    get movedLine() { return this.st.kind_moved ? kindMoved(this.st.usual_name) : ""; }
    days(row) { return row.days ? aboutDays(Math.round(row.days)) : ""; }
    removeLabel(row) { return removeStage(row.name); }
    addLabel(row) { return addStage(row.name); }
    get kinds() { return this.opts.kinds || []; }
    openForm() {
        this.form.open = true;
        this.form.name = "";
        this.form.kind = this.r.scorecard_family || "";
    }
    closeForm() { this.form.open = false; }
    onName(ev) { this.form.name = ev.target.value; }
    onKind(ev) { this.form.kind = ev.target.value; }
    async saveTemplate() {
        const ok = await this.api.saveTemplate(this.form.name, this.form.kind || false);
        if (ok) this.form.open = false;
    }
    onTemplateKey(ev) {
        if (ev.key === "Enter" && !ev.ctrlKey && !ev.metaKey) {
            ev.preventDefault();
            this.saveTemplate();
        } else if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.closeForm();
        }
    }
}

/** Step 5 — who interviews, and how (OPENROLE P3). One card per round of
 *  this role; every change saves at once through the root (`interviewSave`). */
export class StepInterviews extends StepBase {
    static template = "pb_hiring.RoleStudioStepInterviews";
    static components = {OrPeople, GsSwitchRow};
    static stepKey = "interviews";
    setup() {
        super.setup();
        this.other = useState({});
    }
    get iv() { return this.data.interviews || {}; }
    get rounds() { return this.iv.rounds || []; }
    get canShape() { return Boolean(this.iv.can_shape) && !this.ro; }
    get lengths() { return this.iv.lengths || []; }
    // ---- OPENROLE P6 (§4): the assignment after the recruiter review, and its brief
    get assignmentProps() {
        return {label: this.words.includeAssignment, line: this.words.assignmentLine,
                value: Boolean(this.r.pb_assignment), onChange: v => this.set("pb_assignment", v),
                disabled: this.fro("pb_assignment")};
    }
    get brief() { return (this.request ? this.s.files?.assignment : this.data.files?.assignment) || false; }
    pickBrief(ev) {
        const file = ev.target.files && ev.target.files[0];
        ev.target.value = "";
        if (file) this.api.fileSave("assignment", file);
    }
    get briefIcon() { return this.s.fileBusy === "assignment" ? "loader" : "paperclip"; }
    removeBriefLabel() {
        const name = this.brief ? this.brief.name : "";
        return this.request ? takeOutFile(name) : removeFile(name);
    }
    // ---- OPENROLE P6b: a request's discussions — up to three, who interviews and what to look for
    get talks() { return this.r.interviews || []; }
    get canAddTalk() { return this.talks.length < (this.data.rounds_max || 3); }
    talkLabel(index) { return discussionWord(index + 1); }
    removeTalkLabel(index) { return removeDiscussion(index + 1); }
    talker(rd) { return rd.employee_id ? {id: rd.employee_id, name: rd.name, has_email: rd.has_email} : false; }
    pickTalker(index, row) {
        this.api.reqRound(index, row ? {employee_id: row.id, name: row.name, has_email: row.has_email}
            : {employee_id: false, name: "", has_email: true});
    }
    onTalkFocus(index, ev) { this.api.reqRound(index, {focus: ev.target.value}); }
    get modeTiles() {
        return (this.iv.modes || []).map(([value, label]) => ({value, label, icon: MODE_ICONS[value] || "circle"}));
    }
    errFor(rd, field) {
        const e = this.s.err;
        if (!e || e.step !== "interviews" || e.stage_id !== rd.stage_id) return "";
        return !field || e.field === field ? e.message : "";
    }
    /** A refusal for this round that no field below shows by itself. */
    generalErr(rd) {
        const e = this.s.err;
        return e && e.step === "interviews" && e.stage_id === rd.stage_id
            && !["people", "minutes", "scorecard_id"].includes(e.field) ? e.message : "";
    }
    pid(rd, what) { return fieldId(`iv_${what}_${rd.stage_id}`); }
    save(rd, vals) { return this.api.interviewSave(rd, vals); }
    // ---- interviewers
    finder(rd) {
        return async (q) => {
            const rows = await this.api.findInterviewer(q);
            return (rows || []).filter(row => !rd.people.some(p => p.id === row.id))
                .map(row => ({id: row.id, name: row.name, job: row.role, department: "", has_email: true}));
        };
    }
    addPerson(rd, row) {
        if (!row || rd.people.some(p => p.id === row.id)) return;
        this.save(rd, {people: [...rd.people, {id: row.id, name: row.name, role: row.role || row.job || ""}]});
    }
    removeOne(rd, person) { this.save(rd, {people: rd.people.filter(p => p.id !== person.id)}); }
    removeLabel(person) { return removePerson(person.name); }
    suggestions(rd) { return (this.iv.suggest || []).filter(row => !rd.people.some(p => p.id === row.id)); }
    suggestLabel(row) { return suggestLine(row.name, row.why); }
    // ---- format and length (press the chosen one again to clear it)
    pickMode(rd, value) { this.save(rd, {mode: rd.mode === value ? false : value}); }
    isOther(rd) { return Boolean(this.other[rd.stage_id]) || Boolean(rd.minutes && !this.lengths.includes(rd.minutes)); }
    pickLength(rd, n) {
        this.other[rd.stage_id] = false;
        this.save(rd, {minutes: rd.minutes === n ? 0 : n});
    }
    openOther(rd) {
        this.other[rd.stage_id] = true;
        requestAnimationFrame(() => document.getElementById(this.pid(rd, "minutes"))?.focus());
    }
    onOther(rd, ev) {
        const raw = String(ev.target.value || "").trim();
        this.save(rd, {minutes: raw === "" ? 0 : Math.round(Number(raw))});
    }
    minutesLabel(n) { return minutesWord(n); }
    usualLine(rd) { return usualLength(rd.minutes_usual); }
    // ---- scorecard and focus
    usualCardLabel(rd) { return rd.scorecard_usual ? usualCard(rd.scorecard_usual.name) : this.words.notSet; }
    onCard(rd, ev) { this.save(rd, {scorecard_id: Number(ev.target.value) || false}); }
    onFocus(rd, ev) {
        const value = String(ev.target.value || "");
        if (value.trim() !== String(rd.focus || "").trim()) this.save(rd, {focus: value});
    }
    get differsLine() { return planDiffers(this.iv.template_name || ""); }
}

/** Step 6 — the advert (OPENROLE P4). Templates as tiles, the text read as it
 *  will look (rendered once per change, LP12), the body edited in the advert's
 *  own form in a dialog, and a press that sends it to the hiring manager. */
export class StepAdvert extends StepBase {
    static template = "pb_hiring.RoleStudioStepAdvert";
    static components = {GsChoiceTiles};
    static stepKey = "advert";
    get ad() { return this.data.advert || {}; }
    get draft() { return this.ad.draft || false; }
    get canEdit() { return Boolean(this.ad.can_edit) && !this.ro && !this.s.sideBusy; }
    // ---- OPENROLE P6 (§4): a job description file, as the team head's request takes one
    get jdFile() { return this.data.files?.jd || false; }
    pickJd(ev) {
        const file = ev.target.files && ev.target.files[0];
        ev.target.value = "";
        if (file) this.api.fileSave("jd", file);
    }
    get jdIcon() { return this.s.fileBusy === "jd" ? "loader" : "paperclip"; }
    removeJdLabel() { return removeFile(this.jdFile ? this.jdFile.name : ""); }
    get tileProps() {
        const usual = (this.ad.templates || []).find(t => t.usual);
        return {
            options: (this.ad.templates || []).map(t => ({value: t.id, title: t.name, line: t.family || ""})),
            value: this.draft ? this.draft.template_id : false, usual: usual ? usual.id : undefined,
            onChange: (id) => this.api.pickAdvert(id), disabled: !this.canEdit,
        };
    }
    get bodyHtml() { return this.api.advertMarkup(this.draft ? this.draft.body : ""); }
    get written() { return Boolean(this.draft && this.draft.words); }
    get isFinal() { return this.draft && this.draft.state === "final"; }
    onTitle(ev) { this.api.advertSave({title: ev.target.value}); }
    /** Typing again: a refusal about the title no longer applies (the box shows the
     *  saved title again after a refusal, so no change event may follow). */
    onTitleInput() { if (this.s.err?.field === "advert_title") this.s.err = null; }
    onSummary(ev) { this.api.advertSave({summary: ev.target.value}); }
    get shareLabel() { return this.ad.share_to ? shareTo(this.ad.share_to.name) : ""; }
    get sharedLine() { return this.ad.shared ? sharedOn(this.ad.shared.name, this.ad.shared.on) : ""; }
    get moreComments() { return this.ad.comments_n > (this.ad.comments || []).length; }
    get commentsLine() { return commentsWord(this.ad.comments_n || 0); }
}

/** Step 7 — the application form (OPENROLE P4). The role's own copy of a form
 *  template: swap it, take a question out or put it back, required or not. */
export class StepForm extends StepBase {
    static template = "pb_hiring.RoleStudioStepForm";
    static components = {GsChoiceTiles};
    static stepKey = "form";
    get fm() { return this.data.form || {}; }
    get mine() { return this.fm.mine || false; }
    get canShape() { return Boolean(this.fm.can_shape) && !this.fm.answered && !this.ro && !this.s.sideBusy; }
    get tileProps() {
        const usual = (this.fm.templates || []).find(t => t.usual);
        const current = (this.fm.templates || []).find(t => t.current);
        return {
            options: (this.fm.templates || []).map(t => ({value: t.id, title: t.name, line: questionsWord(t.n_fields)})),
            value: current ? current.id : false, usual: usual ? usual.id : undefined,
            onChange: (id) => this.api.pickForm(id), disabled: !this.canShape,
        };
    }
    get rows() { return this.mine ? this.mine.fields : []; }
    get removed() { return this.mine ? this.mine.removed : []; }
    get sourceLine() {
        const name = this.mine.origin_name || this.mine.name || "";
        return this.mine.changed ? fromFormChanged(name) : fromForm(name);
    }
    takeOutLabel(row) { return takeOut(row.label); }
    putBackLabel(row) { return putBackOne(row.label); }
    requiredLabel(row) { return requiredFor(row.label); }
}

/** Step 8 — where it goes (OPENROLE P5). The places this role will be seen,
 *  kept as a plan on the draft and acted on only by Open. Ready places first;
 *  the rest folded, each with one plain line (never a set-up link but one quiet
 *  "Set up places" for the talent lead). */
export class StepPlaces extends StepBase {
    static template = "pb_hiring.RoleStudioStepPlaces";
    static stepKey = "places";
    /** OPENROLE P6: an open or ended role shows where it is now (the publishing
     *  panel's own rows), not the plan. */
    get nowRows() { return this.data.where_now || []; }
    get pl() { return this.data.places || {rows: []}; }
    get readyRows() { return this.pl.rows.filter(row => row.ready); }
    get notReady() { return this.pl.rows.filter(row => !row.ready); }
    get canEdit() { return Boolean(this.r.id && this.pl.can_edit) && !this.s.sideBusy; }
    get foldTitle() { return notReadyWord(this.notReady.length); }
    get sourceLine() { return this.pl.usual ? this.words.usualPlaces : this.words.changedPlaces; }
    switchLabel(row) { return placeSwitch(row.name); }
    toggle(row) {
        if (row.locked || !row.ready || !this.canEdit) return;
        this.api.placeToggle(row, !row.on);
    }
}

/** Step 9's read-only card "After the offer" (OPENROLE P5, DR1): what happens
 *  after an offer, set once for the company or country. */
export class AfterOffer extends StepBase {
    static template = "pb_hiring.RoleStudioAfterOffer";
    get after() { return this.s.after || {}; }
    get rows() {
        const d = this.after.data, w = this.words;
        if (!d) return [];
        const links = d.links || {};
        const row = (key, icon, title, value, empty, line) => ({key, icon, title, value, empty, line: line || "",
            link: links[key] || false});
        return [
            row("letter", "fileText", w.afterLetter, d.letter ? d.letter.name : w.noLetter, !d.letter),
            row("signer", "userCheck", w.afterSigner, d.signer ? d.signer.name : w.noSigner, !d.signer,
                d.sign && d.sign.ready ? w.signOnline : w.signNotReady),
            row("checks", "shieldCheck", w.afterChecks,
                d.checks.n ? checksLine(d.checks.n, d.checks.required_n) : w.noChecks, !d.checks.n,
                andMore(d.checks.names, d.checks.n)),
            row("documents", "fileCheck", w.afterDocs,
                d.documents.n ? docsLine(d.documents.n, d.documents.when_label) : w.noDocs, !d.documents.n,
                andMore(d.documents.names, d.documents.n)),
            row("prejoin", "listChecks", w.afterPrejoin, d.prejoin.n ? itemsWord(d.prejoin.n) : w.noPrejoin,
                !d.prejoin.n, andMore(d.prejoin.names, d.prejoin.n)),
        ];
    }
    changeLabel(row) { return `${this.words.change} · ${row.title}`; }
}

export class StepCheck extends StepBase {
    static template = "pb_hiring.RoleStudioStepCheck";
    static components = {GsChecklist, AfterOffer};
    static stepKey = "check";
    // ---- OPENROLE P6 (§3.4): close it with a reason / open it again
    onReason(ev) { this.api.closeReason(ev.target.value); }
    onCloseKey(ev) {
        if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.api.keepOpen();
        } else if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) {
            ev.preventDefault();
            ev.stopPropagation();
            this.api.closeRole();
        }
    }
    get showCancel() { return Boolean(this.r.id) && !this.editing && Boolean(this.data.can_discard); }
    get showClose() { return Boolean(this.r.id) && this.data.can_close && !this.showCancel && !this.s.closeAsk; }
    /** OPENROLE P5: "Open and publish" when the plan has the careers page. */
    get openLabel() { return this.data.places?.has_careers ? this.words.openPublish : this.words.openRole; }
    get stepNumber() {
        return Object.fromEntries(this.api.steps.map((st, i) => [st.key, i + 1]));
    }
    get rows() {
        const n = this.stepNumber;
        // OPENROLE P3: the Interviews row is never a problem, but when it carries a
        // hint (a round with nobody on it) it offers the way back to step 5.
        // (P6b: a request's own Interviews row names its interviewers — no jump needed)
        const jumps = (row) => row.kind !== "ok" || (row.step === "interviews" && row.line && !this.request);
        return (this.data.checks?.rows || []).map(row => ({...row,
            step: row.setup || row.step,
            jump: row.setup === "countries" ? _t("Open Countries") : jumps(row) && row.step && row.step !== "check" ? goToStep(n[row.step]) : false}));
    }
    get blocked() { return !this.r.id || !this.data.checks?.can_open; }
    /** OPENROLE P6b: "Send the request" waits for every required answer. */
    get reqBlocked() { return !this.data.checks?.can_send; }
    get next() { return this.data.checks?.next || []; }
}

/** Side card 1 — THE ROLE SO FAR (GS-13). */
export class RoleSoFar extends StepBase {
    static template = "pb_hiring.RoleStudioSoFar";
    static props = {api: Object, count: Number};
    static components = {GsChecklist};
    get ringDash() {
        const total = Math.max(1, this.api.steps.length - 1);
        return `${Math.round(Math.min(total, this.props.count) / total * 100)} 100`;
    }
    get initials() {
        const parts = String(this.r.title || "").trim().split(/\s+/).filter(Boolean);
        return parts.length ? parts.slice(0, 2).map(p => p[0].toUpperCase()).join("") : "··";
    }
    name(list, id) { return (list || []).find(x => x.id === id)?.name || ""; }
    get whereFacts() {
        const r = this.r, o = this.opts;
        const handling = this.name(o.countries, r.country_id);
        let places = handling;
        if (r.pb_reach === "anywhere") places = _t("Anywhere in the world");
        if (r.pb_reach === "several") {
            const names = this.pickedCountries.map(c => c.name);
            places = names.length > 4 ? _t("%(places)s and %(count)s more",
                {places: names.slice(0, 3).join(", "), count: names.length - 3})
                : names.length < 2 ? names.join("") : _t("%(places)s or %(last)s",
                    {places: names.slice(0, -1).join(", "), last: names[names.length - 1]});
        }
        const where = [this.name(o.departments, r.department_id), places].filter(Boolean).join(" · ");
        const rows = [[_t("Where"), where || this.words.notSet, !where]];
        if (r.pb_reach !== "one") rows.push([_t("Team handling the role"), handling || this.words.notSet, !handling]);
        return rows;
    }
    get facts() {
        if (this.request) return this.requestFacts;
        const o = this.opts, r = this.r, none = this.words.notSet;
        const type = o.role_types.find(t => t.value === r.role_type);
        const path = signoffTiles().find(t => t.value === r.pb_signoff_path);
        const estimate = this.costAbout;
        const signoff = r.request_state && r.request_state !== "none" ? this.data.status?.request_label : path?.title;
        return [
            ...this.whereFacts,
            [_t("Seats"), r.headcount ? seatsWord(Number(r.headcount)) : none, !r.headcount],
            [_t("Why"), type ? roleTypeTitles()[type.value] : none, !type],
            [_t("Sign-off"), signoff || none, !signoff],
            ...(estimate ? [[_t("Expected yearly cost"), money(r.budget_cost, this.roleRates[r.currency_id]),
                false, estimate]] : []),
            [_t("Hiring manager"), this.person("requested_by_id").name || none, !this.person("requested_by_id")],
            [_t("Recruiter"), this.name(o.recruiters, r.recruiter_id) || none, !r.recruiter_id],
            [this.words.stagesFact, this.stagesFact || none, !this.stagesFact],
            [this.words.interviewsFact, this.interviewsFact || none, !this.interviewsFact],
            // OPENROLE P4
            [this.words.advertFact, this.advertFact, !this.r.id || !this.data.advert?.draft?.words],
            [this.words.formFact, formSummary(this.data.form) || none, !this.data.form?.mine],
            // OPENROLE P5
            this.editing
                ? [this.words.placesFact, nowSummary(this.data.where_now, this.words.notAdvertised),
                   !(this.data.where_now || []).some(row => row.live)]
                : [this.words.placesFact, placesSummary(this.data.places, this.words.notAdvertised),
                   !this.data.places?.planned_n],
        ];
    }
    /** OPENROLE P6b: what a team head's request says so far. */
    get requestFacts() {
        const o = this.opts, r = this.r, none = this.words.notSet, rw = this.rw;
        const type = o.role_types.find(t => t.value === r.role_type);
        const cur = this.data.currency && this.data.currency.id === r.currency_id ? this.data.currency
            : {symbol: this.name(o.currencies, r.currency_id), position: "after"};
        const talks = (r.interviews || []).filter(x => x.employee_id && String(x.focus || "").trim()).length;
        return [
            ...this.whereFacts,
            [_t("Seats"), r.headcount ? seatsWord(Number(r.headcount)) : none, !r.headcount],
            [_t("Why"), type ? roleTypeTitles()[type.value] : none, !type],
            [rw.reportsTo, this.person("reporting_manager_id").name || none, !this.person("reporting_manager_id")],
            [rw.level, r.pb_role_level || none, !r.pb_role_level],
            [rw.cost, Number(r.budget_cost) > 0 ? money(r.budget_cost, cur) : none, !(Number(r.budget_cost) > 0), this.costAbout],
            [rw.neededBy, r.pb_target_close_date ? dayWord(r.pb_target_close_date) : none, !r.pb_target_close_date],
            [rw.interviews, talks ? discussionsWord(talks) : none, !talks],
        ];
    }
    get advertFact() {
        return this.r.id ? advertSummary(this.data.advert, this.words.notWritten) : this.words.notWritten;
    }
    /** OPENROLE P3: "3 rounds · 4 people" (distinct people over the rounds). Before
     *  the first save, the rounds of the stages step 1 would give. */
    get interviewsFact() {
        const plan = this.s.plan;
        if (!this.r.id && plan) {
            const n = (plan.library || []).filter(row => row.on && ROUND_KEYS.includes(row.key)).length;
            return n ? roundsWord(n) : this.words.noRounds;
        }
        const rounds = this.data.interviews?.rounds;
        if (!rounds) return "";
        if (!rounds.length) return this.words.noRounds;
        const people = new Set(rounds.flatMap(rd => rd.people.map(p => p.id))).size;
        return people ? `${roundsWord(rounds.length)} · ${peopleWord(people)}` : roundsWord(rounds.length);
    }
    /** The plan follows step 1 before a save; the saved role's own stages after. */
    get stagesFact() {
        const st = this.data.stages, plan = this.s.plan;
        if (plan && (!this.r.id || !st?.changed)) return stagesSummary(plan);
        return stagesSummary(st);
    }
    get readiness() {
        if (this.request) return (this.data.checks?.rows || []).map(row => ({kind: row.kind, title: row.title}));
        if (!this.r.id) return [{kind: "warn", title: this.words.finishFirst}];
        return (this.data.checks?.rows || []).map(row => ({kind: row.kind, title: row.title}));
    }
}

/** Side card 2 — the dark card. On step 2 the budget check (the product's own
 *  sums, server side, saves nothing); elsewhere "When you open it". */
export class RoleExample extends StepBase {
    static template = "pb_hiring.RoleStudioExample";
    static props = {api: Object, step: String};
    static components = {GsExample, GsSplitBar};
    setup() {
        super.setup();
        this.play = useState({at: -1});
        this.timer = null;
        onWillUnmount(() => clearInterval(this.timer));
    }
    get onSignoff() { return this.props.step === "signoff" && !this.onNow; }
    // ---- OPENROLE P6: THIS ROLE NOW (an open, filled or closed role)
    get onNow() { return this.editing && ["role", "team", "places", "check"].includes(this.props.step); }
    get nowBig() {
        if (this.data.mode === "live") return this.words.liveChip;
        return this.r.state === "filled" ? this.words.filledChip : this.words.closedChip;
    }
    get nowRows() {
        const out = [[this.words.requestTitle, this.data.status?.request_label || ""]];
        const live = (this.data.where_now || []).filter(row => row.live).map(row => row.name);
        out.push([this.words.whereNow, live.length ? live.join(", ") : this.words.notAdvertised]);
        if (this.data.closing_note && this.data.mode === "ended") out.push([this.words.whyClosed, this.data.closing_note]);
        return out;
    }
    // ---- OPENROLE P2: THE CANDIDATE'S JOURNEY (step 4)
    get onStages() { return this.props.step === "stages" && !this.request; }
    get journey() { return journeyRows(this.data.stages); }
    get toOffer() { return daysToOffer(this.data.stages); }
    get journeyBig() { return this.toOffer ? aboutToOffer(this.toOffer) : this.words.noHistory; }
    get canPlay() { return !reducedMotion() && this.journey.length > 1; }
    get playing() { return this.play.at >= 0; }
    playIt() {
        clearInterval(this.timer);
        if (this.playing) {
            this.play.at = -1;
            return;
        }
        this.play.at = 0;
        const last = this.journey.length - 1;
        this.timer = setInterval(() => {
            if (this.play.at >= last) {
                clearInterval(this.timer);
                this.timer = setTimeout(() => { this.play.at = -1; }, 900);
                return;
            }
            this.play.at += 1;
        }, 650);
    }
    stepClass(index) {
        const at = this.play.at;
        return at < 0 ? "" : index === at ? "is-here" : index < at ? "is-past" : "";
    }
    // ---- OPENROLE P3: THE INTERVIEW PLAN (step 5)
    // OPENROLE P6b: a team head's request shows "What happens next" here instead
    get onInterviews() { return this.props.step === "interviews" && !this.request; }
    get planRows() {
        const short = modeShort();
        return (this.data.interviews?.rounds || []).map(rd => ({
            id: rd.stage_id,
            line: [rd.name, minutesWord(roundMinutes(rd)), rd.mode ? short[rd.mode] : "",
                   rd.people.length ? peopleWord(rd.people.length) : ""].filter(Boolean).join(" · "),
        }));
    }
    get planTotal() {
        return (this.data.interviews?.rounds || []).reduce((sum, rd) => sum + roundMinutes(rd), 0);
    }
    get planBig() { return planBig(this.planTotal); }
    // ---- OPENROLE P4: THE ADVERT (step 6) — real counts, "about" a reading time
    get onAdvert() { return this.props.step === "advert" && !this.request; }
    get advertDraft() { return this.data.advert?.draft || false; }
    get advertBig() {
        const d = this.advertDraft;
        return d && d.words ? wordsWord(d.words) : this.words.notWritten;
    }
    get advertRows() {
        const ad = this.data.advert || {}, d = this.advertDraft, out = [];
        if (!d || !d.words) return out;
        out.push([readMinutes(Math.ceil(d.words / 200)), ""]);
        if (d.template_name) out.push([this.words.templateRow, d.template_name]);
        if (ad.shared) out.push([sharedOn(ad.shared.name, ad.shared.on), ""]);
        if (ad.comments_n) out.push([this.words.commentsRow, String(ad.comments_n)]);
        return out;
    }
    // ---- OPENROLE P4: WHAT A CANDIDATE FILLS IN (step 7)
    get onForm() { return this.props.step === "form" && !this.request; }
    get formMine() { return this.data.form?.mine || false; }
    get formBig() { return this.formMine ? questionsWord(this.formMine.fields.length) : this.words.noForm; }
    get formRows() {
        const mine = this.formMine;
        if (!mine) return [];
        return [requiredWord(mine.fields.filter(f => f.required).length),
                offeredIn((mine.languages || []).join(", "))];
    }
    // ---- OPENROLE P5: WHO WILL SEE IT (step 8) — the real count of planned places
    get onPlaces() { return this.props.step === "places" && !this.request; }
    get placesBlock() { return this.data.places || {rows: []}; }
    get placesBig() {
        const pl = this.placesBlock;
        if (pl.confidential) return this.words.keptQuiet;
        return pl.planned_n ? placesBig(pl.planned_n) : this.words.notAdvertised;
    }
    get placeRows() {
        if (this.placesBlock.confidential) return [];
        return this.placesBlock.rows.filter(row => row.on).map(row => ({id: row.channel_id, name: row.name,
            line: row.does}));
    }
    get b() { return this.s.budget; }
    get cur() { return this.b?.currency; }
    get managerFills() { return this.r.pb_signoff_path === "ask" && !(Number(this.r.budget_cost) > 0) && this.s.tryCost === null; }
    get big() {
        const b = this.b;
        if (!b) return "";
        if (b.status === "over") return overBy(money(b.over_by, this.cur));
        if (b.status === "within") return this.words.within;
        return this.words.unknown;
    }
    /** OPENROLE P6b: a team head is not told what is left in the budget (the server
     *  sends no figure), so there is no bar for them. */
    get known() { return Boolean(this.b) && this.b.remaining !== null && this.b.remaining !== undefined; }
    get showBar() { return Boolean(this.b) && this.b.status !== "unknown" && this.known; }
    get nextTitle() { return this.request ? this.rw.whatNext : this.words.nextTitle; }
    get parts() {
        const b = this.b;
        if (!b || b.status === "unknown") return [{value: 1, tone: "base"}];
        if (b.status === "over") return [{value: Math.max(0, b.remaining), tone: "base"}, {value: b.over_by, tone: "over"}];
        return [{value: b.cost, tone: "base"}, {value: Math.max(0, b.remaining - b.cost), tone: "rest"}];
    }
    get rows() {
        const b = this.b;
        if (!b) return [];
        const out = [];
        if (b.status !== "unknown" && this.known) out.push([this.words.leftIn, money(b.remaining, this.cur)]);
        out.push([this.words.thisRole, money(b.cost, this.cur)]);
        out.push([this.words.toldIfOver, b.told.length ? b.told.join(", ") : this.words.nobodyNamed]);
        return out;
    }
    get tryValue() { return this.s.tryCost ?? (this.r.budget_cost || ""); }
    onTry(ev) { this.api.tryCost(ev.target.value); }
    get next() { return this.data.checks?.next || []; }
}
