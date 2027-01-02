/** @odoo-module **/
/**
 * OPENROLE P1 — "Open a role", the guided screen (client action
 * `pb_hiring_role_studio`, action `pb_hiring.action_pb_hiring_role_studio`).
 *
 * The root of the client action: it calls `useGuidedStudio` itself (G-1),
 * keeps the role being set up in ONE reactive state, saves it when a step is
 * left (Leave policies' save model: one save in flight, a revision counter,
 * `studio.state.saved` on show, a refusal keeps the person on the step that
 * caused it), and hands every step one `api` object.
 *
 * The draft is a real role in `state='setup'` (DR2), created by the server
 * when step 1 is first left. Until then the step-1 answers are mirrored to
 * sessionStorage (`pb_or_new:<company>:<user>`), so a reload loses nothing.
 *
 * OPENROLE P6b — REQUEST MODE. A team head (may raise a hiring request, is not
 * on the hiring team) gets the same screen in four steps (`requestSteps()`:
 * The role · What it will cost · Interviews · Check and send). The server
 * decides the mode (`blank()` answers `mode: "request"`); a door that knows it
 * already passes `pb_mode: "request"` so the rail never flashes nine steps.
 * Nothing exists on the server until "Send the request": the answers live in
 * this state and in sessionStorage (`pb_or_req:<company>:<user>`, files are not
 * kept), the server checks them (`request_check`) and `send_request` makes the
 * request through the old wizard's own verb.
 */
import { Component, markup, onMounted, useState } from "@odoo/owl";
import { useSetupAction } from "@web/search/action_hook";
import { registry } from "@web/core/registry";
import { router } from "@web/core/browser/router";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { GuidedStudio, useGuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { GsDone } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { StepRole, StepSignoff, StepTeam, StepStages, StepInterviews, StepAdvert, StepForm, StepPlaces, StepCheck,
    RoleSoFar, RoleExample, fieldId, stagesSummary, interviewsSummary, advertSummary, formSummary,
    placesSummary, nowSummary } from "./role_studio_steps";
import { roleSteps, railGroups, words, labels, issuesWord, isOpen, removedNote, useTemplate, planConfirm,
    planConfirmTitle, replaceTitle, shareTitle, sentNote, noEmailNote, takenOut, lastStepWords, editStepWords,
    requestSteps, requestWords, discussionsWord } from "./role_studio_words";
import { money } from "./role_studio_steps";

const MODEL = "pb.hiring.role.studio";
const HUB = "pb_hiring.action_pb_hiring_hub";
const KEYS = ["title", "department_id", "country_id", "pb_reach", "pb_reach_country_ids", "location", "headcount", "role_type", "scorecard_family",
    "is_confidential", "pb_role_level", "pb_staff_posting", "budget_cost", "currency_id", "pb_target_close_date",
    "requirements", "requested_by_id", "recruiter_id", "reporting_manager_id", "ask_message", "remind_every_days",
    "pb_signoff_path", "pb_outside_agreed_by_id", "pb_outside_agreed_on",
    // OPENROLE P6 (§4)
    "remarks", "target_start_date", "recruiter_manager_id", "pb_assignment"];
const KEPT_NEW = ["title", "department_id", "country_id", "pb_reach", "pb_reach_country_ids", "location", "headcount", "role_type", "scorecard_family",
    "is_confidential"];
const REPLACEMENTS = ["replacement", "sensitive_replacement"];
/** OPENROLE P6b: what request mode sends (the server keeps only the old wizard's
 *  fields, `REQUEST_FIELD_STEP`), plus `interviews` and the files' names. */
const REQ_KEYS = ["title", "department_id", "country_id", "pb_reach", "pb_reach_country_ids", "role_type", "headcount", "location",
    "reporting_manager_id", "pb_role_level", "requirements", "budget_cost", "currency_id",
    "pb_target_close_date", "pb_assignment"];
/** The first bytes of a PDF, an old Word file and a new one (the server checks again). */
const FILE_MAGIC = ["%PDF", "\xd0\xcf\x11\xe0", "PK\x03\x04"];
const BLANK_ROUND = () => ({employee_id: false, name: "", has_email: true, focus: ""});

function isAccess(error) {
    return Boolean(error?.data?.name?.endsWith("AccessError"));
}

export class PbRoleStudio extends Component {
    static template = "pb_hiring.RoleStudio";
    static props = {"*": true};
    static components = {GuidedStudio, GsDone, StepRole, StepSignoff, StepTeam, StepStages, StepInterviews, StepAdvert,
        StepForm, StepPlaces, StepCheck, RoleSoFar, RoleExample};

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.words = words();
        this.reqWords = requestWords();
        const ctx = this.props.action?.context || {};
        // OPENROLE P6b: a door that knows it is a team head's request says so (the server decides)
        this.steps = ctx.pb_mode === "request" ? requestSteps() : roleSteps();
        this.groups = railGroups();
        this.state = useState({id: false, data: null, r: {}, people: {}, team: null, touched: {}, loading: true,
            failed: false, denied: false, reopened: false, err: null, band: "", dirty: false, busy: false, done: null,
            budget: null, budgetBusy: false, budgetFailed: false, tryCost: null,
            // OPENROLE P2: step 4 — a stage call in flight; the template step 1 would give
            plan: null, stagesBusy: false,
            // OPENROLE P3: the screen is on its way back to Hiring (§6)
            closing: false,
            // OPENROLE P4: an advert or form call in flight
            sideBusy: false,
            // OPENROLE P5: the "After the offer" card on step 9 ({busy, failed, data})
            after: null,
            // OPENROLE P6: a file on its way up ("jd" / "assignment"); the close question
            fileBusy: "", closeAsk: null,
            // OPENROLE P6b: request mode — step 1 passed the server's check; the files held here
            request: ctx.pb_mode === "request", reqOk: false, files: {jd: null, assignment: null}});
        // OD3: the shell's own "Skip to the end" is hidden; the footer offers
        // "Open with the usual set-up" instead, so there are never two.
        this.noSkip = {show: false};
        this.pendingSave = {revision: 0, promise: null};
        // OPENROLE P3: step 5 saves go one after another, in the order pressed
        this.ivQueue = Promise.resolve();
        this.ivPending = 0;
        // OPENROLE P4: advert and form calls go one after another too; the advert's
        // body is turned into markup ONCE per new body from the server (LP12)
        this.sideQueue = Promise.resolve();
        this.bodyCache = {raw: null, html: markup("")};
        // OPENROLE P5: step 8 switches waiting in that queue (only the last reply redraws)
        this.placesPending = 0;
        this.state.id = Number(ctx.pb_role_id || this.props.state?.role || router.current.role) || false;
        this.startStep = this.props.state?.step || ctx.pb_role_step || false;
        this.studio = useGuidedStudio({
            steps: this.steps, status: (key) => this.status(key), backXmlid: HUB,
            locked: (key) => (this.state.request ? !this.state.reqOk : !this.id) && key !== "role",
            onLeaveStep: (from) => this.leaveStep(from),
            onSelect: (key) => {
                if (key === "signoff") this.refreshBudget();
                if (key === "check" && !this.state.request) this.loadAfter();      // OPENROLE P5
            },
            primary: () => this.primary(),
            beforeLeave: () => this.beforeLeave(),
            // OPENROLE P6b: a request's answers stay in this tab; nothing on the server to lose
            dirty: () => !this.state.request && this.state.dirty,
            inactive: () => !this.state.data || Boolean(this.state.done) || this.state.busy || this.state.closing,
        });
        useSetupAction({getLocalState: () => ({role: this.id, step: this.studio.state.step})});
        // the shell already honoured `?step=` for this action (D5): a reopened draft keeps it
        const urlStep = router.current.step;
        if (!this.startStep && urlStep && this.studio.state.step === urlStep) this.startStep = urlStep;
        const self = this;
        this.api = {
            get state() { return self.state; },
            steps: this.steps,
            studio: this.studio,
            labels: labels(),
            change: (key, value) => this.change(key, value),
            pickPerson: (key, row) => this.pickPerson(key, row),
            find: (q) => this.orm.silent.call(MODEL, "find_people", [q || "", 8, this.state.r.department_id || false]),
            jump: (key) => key === "countries"
                ? this.openSetup(this.state.data.checks.rows.find(row => row.setup === key))
                : this.studio.go(key),
            open: () => this.openRole(),
            discard: () => this.discard(),
            confirmAgreed: () => this.confirmAgreed(),
            openCountries: () => this.action.doAction("pb_hiring.action_pb_hiring_countries"),
            refreshBudget: (now) => this.refreshBudget(now),
            // OPENROLE P2 — step 4
            pickTemplate: (id) => this.pickTemplate(id),
            removeStage: (row) => this.removeStage(row),
            addStage: (row) => this.addStage(row),
            resetStages: () => this.resetStages(),
            useUsual: () => this.pickTemplate(this.state.data?.stages?.usual_id, true),
            saveTemplate: (name, kind) => this.saveTemplate(name, kind),
            manageTemplates: () => this.action.doAction("pb_hiring.action_pb_hiring_setup"),
            // OPENROLE P3 — step 5
            interviewSave: (rd, vals) => this.interviewSave(rd, vals),
            findInterviewer: (q) => this.orm.silent.call(MODEL, "interview_people", [this.id, q || ""]),
            savePlanToTemplate: () => this.savePlanToTemplate(),
            // OPENROLE P4 — step 6
            advertMarkup: (body) => this.advertMarkup(body),
            pickAdvert: (id) => this.pickAdvert(id),
            advertSave: (vals) => this.advertSave(vals),
            editAdvert: () => this.editAdvert(),
            shareAdvert: () => this.shareAdvert(),
            // OPENROLE P4 — step 7
            pickForm: (id) => this.pickForm(id),
            questionOff: (row) => this.questionOff(row),
            questionOn: (row) => this.questionOn(row),
            questionRequired: (row, value) => this.sideCall("form_field_required", [this.id, row.id, Boolean(value)],
                this.words.readOnlyForm),
            resetForm: () => this.sideCall("form_reset", [this.id], this.words.readOnlyForm),
            openBuilder: () => this.openBuilder(),
            // OPENROLE P5 — step 8 and the After the offer card
            placeToggle: (row, on) => this.placeToggle(row, on),
            placesReset: () => this.sideCall("places_reset", [this.id], this.words.readOnlyPlaces),
            setUpPlaces: () => this.openSetup({setup: "channels"}),
            afterLink: (link) => this.openSetup(link),
            reloadAfter: () => this.loadAfter(),
            tryCost: (value) => {
                this.state.tryCost = value === "" ? null : Number(value);
                this.refreshBudget();
            },
            // OPENROLE P6 — edit mode
            lockOf: (key) => this.lockOf(key),
            fileSave: (kind, file) => this.fileSave(kind, file),
            fileRemove: (kind) => this.fileRemove(kind),
            makeFinal: () => this.sideCall("advert_make_final", [this.id], this.words.readOnlyAdvert),
            republish: () => this.sideCall("advert_republish", [this.id], this.words.readOnlyAdvert),
            goRequest: () => this.goRole(this.id, false, {pb_role_tab: "details", pb_role_section: "request"}),
            designPage: () => this.designPage(),
            goPublishing: () => this.goRole(this.id, false, {pb_publish: true}),
            askClose: () => this.askClose(),
            closeReason: (value) => { if (this.state.closeAsk) this.state.closeAsk.reason = value; },
            keepOpen: () => { this.state.closeAsk = null; },
            closeRole: () => this.closeRole(),
            reopenRole: () => this.reopenRole(),
            // OPENROLE P6b — request mode
            reqWords: this.reqWords,
            send: () => this.sendRequest(),
            reqRound: (index, patch) => this.reqRound(index, patch),
            addRound: () => this.addRound(),
            removeRound: (index) => this.removeRound(index),
        };
        onMounted(() => this.load());
    }
    icon = gsIcon;
    get id() { return this.state.id; }
    set id(value) { this.state.id = value; }

    // ------------------------------------------------------------------ header
    get crumbs() {
        const none = this.state.request ? this.reqWords.newRequest : this.words.newRole;
        return [this.words.crumbHiring, this.state.r.title || none];
    }
    get chip() {
        if (this.state.request) return {tone: "", label: this.reqWords.notSent};
        if (!this.id) return null;
        // OPENROLE P6: an open, filled or closed role says so
        if (this.mode === "live") return {tone: "ok", label: this.words.liveChip};
        if (this.mode === "ended") {
            return {tone: "", label: this.state.r.state === "filled" ? this.words.filledChip : this.words.closedChip};
        }
        return {tone: "primary", label: this.words.draftChip};
    }

    // ------------------------------------------------------------ edit mode
    /** OPENROLE P6: `setup` (being set up), `live` (open — changes apply at once) or
     *  `ended` (filled or closed — read-only). The server decides (`load`). */
    get mode() { return this.state.data?.mode || "setup"; }
    get editing() { return Boolean(this.id) && this.mode !== "setup"; }
    lockOf(key) { return this.state.data?.locks?.[key] || {locked: false, why: "", fields: {}}; }
    /** The quiet band under the title on an open or ended role (GS-8). */
    get modeBand() {
        if (this.mode === "live") return this.words.liveBand;
        if (this.mode === "ended") return this.state.r.state === "filled" ? this.words.filledBand : this.words.closedBand;
        return "";
    }
    get bandIcon() { return this.mode === "live" ? "info" : "lock"; }
    /** The last step is "Check and open" while a role is set up, "Summary" after. */
    applyMode() {
        // the set-up questions on an open or ended role ("What role are you opening?" no longer fits)
        if (!this.setupWords) this.setupWords = this.steps.map(st => ({heading: st.heading, lead: st.lead}));
        const edit = this.editing ? editStepWords() : {};
        this.steps.forEach((st, i) => Object.assign(st, this.setupWords[i], edit[st.key] || {}));
        Object.assign(this.steps.at(-1), lastStepWords(this.mode));
    }
    /** "Back to Hiring": a role being set up goes back the way it came; an open or
     *  ended role goes back to its own page (OR17: the role travels in the context). */
    backToHiring() {
        if (!this.editing) return this.studio.exit();
        return this.closeTo(() => this.action.doAction(HUB, {additionalContext: {pb_role_id: this.id},
            clearBreadcrumbs: true}));
    }

    // ------------------------------------------------------------------ loading
    async load() {
        this.state.loading = true;
        this.state.failed = false;
        this.state.denied = false;
        try {
            const data = await this.orm.silent.call(MODEL, this.id ? "load" : "blank", this.id ? [this.id] : []);
            if (data.ok === false && data.moved) {
                this.state.loading = false;
                return this.goRole(data.id, true);
            }
            this.setRequest(data.mode === "request");
            this.accept(data);
            if (this.state.request) {
                this.startRequest();
                return;
            }
            this.applyMode();
            if (!this.id) {
                this.restoreNew();
                this.studio.state.saved = "unsaved";       // G-3
                this.studio.select("role");
            } else {
                // a saved draft keeps its choices: nothing is pre-filled over them
                for (const key of ["requested_by_id", "reporting_manager_id", "recruiter_id", "scorecard_family"]) {
                    this.state.touched[key] = true;
                }
                this.studio.state.saved = "saved";
                this.state.reopened = true;
                const rows = data.checks?.rows || [];
                const first = this.steps.find(s => s.key !== "check" && rows.some(r => r.kind === "bad" && r.step === s.key));
                const asked = this.steps.some(s => s.key === this.startStep) && this.startStep;
                // OPENROLE P6: an open or ended role opens on the step asked for, else on step 1
                this.studio.select(asked || (this.editing ? "role" : first?.key || "check"));
                if (this.studio.current?.key === "check") this.loadAfter();     // OPENROLE P5
                this.props.updateActionState?.({role: this.id});
            }
        } catch (error) {
            this.state.failed = true;
            this.state.denied = isAccess(error);
        } finally {
            this.state.loading = false;
        }
    }
    accept(data) {
        this.state.data = data;
        this.state.plan = null;     // the saved role's own stages are the truth now
        this.state.r = {...data.role};
        this.state.people = {...(data.people || {})};
        this.state.team = data.team || null;
    }

    // ------------------------------------------------------ request mode (P6b)
    /** The rail's four or nine steps, changed in place (the shell holds this array). */
    setRequest(on) {
        if (on === this.state.request && this.steps.length === (on ? 4 : 9)) return;
        this.state.request = on;
        this.setupWords = null;
        this.steps.splice(0, this.steps.length, ...(on ? requestSteps() : roleSteps()));
        if (!this.steps.some(st => st.key === this.studio.state.step)) this.studio.select(this.steps[0].key);
    }
    startRequest() {
        this.state.reopened = false;
        this.state.r.interviews = [BLANK_ROUND()];
        this.state.files = {jd: null, assignment: null};
        this.state.reqOk = false;
        this.studio.state.saved = "saved";
        this.restoreRequest();
        this.studio.select("role");
        this.refreshCheck(true);
        this.refreshBudget(true);
    }
    get reqKey() {
        const me = this.state.data?.me;
        return me ? `pb_or_req:${me.company_id}:${me.uid}` : "";
    }
    rememberRequest() {
        if (!this.reqKey) return;
        try {
            const r = Object.fromEntries(REQ_KEYS.map(k => [k, this.state.r[k]]));
            r.interviews = this.state.r.interviews;
            const people = {reporting_manager_id: this.state.people.reporting_manager_id || false};
            sessionStorage.setItem(this.reqKey, JSON.stringify({r, people}));
        } catch { /* storage may be off */ }
    }
    forgetRequest() {
        try { if (this.reqKey) sessionStorage.removeItem(this.reqKey); } catch { /* storage may be off */ }
    }
    restoreRequest() {
        let kept = null;
        try { kept = JSON.parse(sessionStorage.getItem(this.reqKey) || "null"); } catch { kept = null; }
        const r = kept && typeof kept === "object" ? kept.r : null;
        if (!r || typeof r !== "object" || !String(r.title || "").trim()) return;
        for (const key of REQ_KEYS) {
            if (Object.hasOwn(r, key)) this.state.r[key] = r[key];
        }
        const rounds = Array.isArray(r.interviews) ? r.interviews.filter(x => x && typeof x === "object") : [];
        this.state.r.interviews = rounds.length
            ? rounds.slice(0, this.state.data.rounds_max || 3).map(x => ({...BLANK_ROUND(), ...x}))
            : [BLANK_ROUND()];
        const boss = kept.people?.reporting_manager_id;
        if (boss && boss.id === this.state.r.reporting_manager_id) this.state.people.reporting_manager_id = boss;
        else if (!this.state.r.reporting_manager_id) delete this.state.people.reporting_manager_id;
        this.state.reqOk = Boolean(String(this.state.r.title || "").trim() && this.state.r.department_id
            && this.state.r.country_id && (r.pb_reach !== "several" || r.pb_reach_country_ids?.length >= 2));
        this.state.dirty = true;
        this.state.reopened = true;     // the steps answered before count as looked at
        this.studio.toast(this.words.restored, {kind: "info", action: {label: this.words.startAgain,
            run: () => { this.forgetRequest(); this.startAgain(); }}});
    }
    /** What the request still needs and what will happen (the server's own list). */
    refreshCheck(now = false) {
        if (!this.state.data) return;
        this.studio.later("reqcheck", now ? 0 : 300, async () => {
            try {
                await this.studio.ask("reqcheck", (v) => this.orm.silent.call(MODEL, "request_check", [v, false]),
                    [this.vals()], (res) => { if (res && res.checks) this.state.data.checks = res.checks; });
            } catch { /* the step's own check says what is wrong */ }
        });
    }
    /** Leaving a step: the server checks it; step 1 needs a name, department and country. */
    async checkStep(from) {
        let res;
        try {
            res = await this.orm.silent.call(MODEL, "request_check", [this.vals(), from || false]);
        } catch (error) {
            this.studio.toast(isAccess(error) ? this.reqWords.noAccess : this.words.saveFailed, {kind: "error"});
            return false;
        }
        if (res.checks) this.state.data.checks = res.checks;
        if (res.ok === false) {
            this.refuse(res);
            return false;
        }
        if (this.state.err && (this.state.err.step === from || !this.state.err.step)) this.state.err = null;
        if (from === "role") this.state.reqOk = true;
        return true;
    }
    reqRound(index, patch) {
        const row = (this.state.r.interviews || [])[index];
        if (!row) return;
        Object.assign(row, patch);
        if (this.state.err?.step === "interviews") this.state.err = null;
        this.markDirty();
    }
    addRound() {
        const list = this.state.r.interviews;
        if (!list || list.length >= (this.state.data?.rounds_max || 3)) return;
        list.push(BLANK_ROUND());
        this.markDirty();
    }
    removeRound(index) {
        const list = this.state.r.interviews;
        if (!list || !list[index]) return;
        list.splice(index, 1);
        if (!list.length) list.push(BLANK_ROUND());
        if (this.state.err?.step === "interviews") this.state.err = null;
        this.markDirty();
    }
    /** A file is held in the browser until "Send the request" (the server checks it again). */
    async holdFile(kind, file) {
        const step = kind === "jd" ? "role" : "interviews";
        const field = kind === "jd" ? "pb_jd_file" : "pb_assignment_file";
        const refuse = () => { this.state.err = {ok: false, step, field, message: this.reqWords.badFile}; };
        if (!file || this.state.fileBusy) return;
        if (file.size > 10 * 1024 * 1024 || !/\.(pdf|docx?)$/i.test(file.name)) return refuse();
        this.state.fileBusy = kind;
        try {
            const data = await new Promise((resolve, reject) => {
                const reader = new FileReader();
                reader.onload = () => resolve(String(reader.result || "").split(",").pop());
                reader.onerror = () => reject(reader.error);
                reader.readAsDataURL(file);
            });
            const head = atob(data.slice(0, 8));
            if (!FILE_MAGIC.some(magic => head.startsWith(magic))) return refuse();
            this.state.files[kind] = {name: file.name, data};
            if (this.state.err?.field === field) this.state.err = null;
            this.markDirty();
        } catch {
            refuse();
        } finally {
            this.state.fileBusy = "";
        }
    }
    async sendRequest() {
        if (this.state.busy || !this.state.request || this.state.closing) return;
        this.state.busy = true;
        try {
            let result;
            try {
                result = await this.orm.silent.call(MODEL, "send_request", [this.vals(true)]);
            } catch (error) {
                this.studio.toast(isAccess(error) ? this.reqWords.noAccess : this.words.saveFailed, {kind: "error"});
                return;
            }
            if (result.ok === false) {
                if (result.checks) this.state.data.checks = result.checks;
                this.refuse(result);
                return;
            }
            this.forgetRequest();
            this.state.dirty = false;
            this.state.done = {...result, request: true};
        } finally {
            this.state.busy = false;
        }
    }
    requestStatus(key) {
        const data = this.state.data, r = this.state.r, rw = this.reqWords;
        const rows = data.checks?.rows || [];
        const bad = (k) => rows.some(x => x.kind === "bad" && x.step === k);
        const seen = this.studio.state.seen;
        let text = "", done = false;
        if (key === "role") {
            const dept = (data.options.departments || []).find(x => x.id === r.department_id)?.name || "";
            text = r.title ? [r.title, dept].filter(Boolean).join(" · ") : _t("Name the role");
            done = this.state.reqOk && !bad("role");
        } else if (key === "signoff") {
            const cur = data.currency && data.currency.id === r.currency_id ? data.currency
                : {symbol: (data.options.currencies || []).find(c => c.id === r.currency_id)?.name || "", position: "after"};
            text = Number(r.budget_cost) > 0 ? money(r.budget_cost, cur) : rw.addCost;
            done = Boolean(seen.signoff || this.state.reopened) && !bad("signoff");
        } else if (key === "interviews") {
            const n = (r.interviews || []).filter(x => x.employee_id && String(x.focus || "").trim()).length;
            text = n ? discussionsWord(n) : rw.addInterviewer;
            done = n > 0 && !bad("interviews");
        } else {
            const n = rows.filter(x => x.kind === "bad").length;
            text = n ? issuesWord(n) : rw.readyToSend;
        }
        let state = done ? "done" : "todo";
        if (!done && key !== "check" && seen[key]) state = "warn";
        if (this.state.err?.step === key) state = "warn";
        return {state, text};
    }

    // ------------------------------------------------------------- the draft
    get storageKey() {
        const me = this.state.data?.me;
        return me ? `pb_or_new:${me.company_id}:${me.uid}` : "";
    }
    rememberNew() {
        if (this.id || !this.storageKey) return;
        try {
            const kept = Object.fromEntries(KEPT_NEW.map(k => [k, this.state.r[k]]));
            sessionStorage.setItem(this.storageKey, JSON.stringify(kept));
        } catch { /* storage may be off */ }
    }
    forgetNew() {
        try { if (this.storageKey) sessionStorage.removeItem(this.storageKey); } catch { /* storage may be off */ }
    }
    restoreNew() {
        let kept = null;
        try { kept = JSON.parse(sessionStorage.getItem(this.storageKey) || "null"); } catch { kept = null; }
        if (!kept || typeof kept !== "object" || !String(kept.title || "").trim()) return;
        for (const key of KEPT_NEW) {
            if (Object.hasOwn(kept, key)) this.state.r[key] = kept[key];
        }
        this.state.dirty = true;
        if (this.state.r.department_id) this.refreshTeam();
        this.studio.toast(this.words.restored, {kind: "info", action: {label: this.words.startAgain, run: () => this.startAgain()}});
    }
    startAgain() {
        this.forgetNew();
        this.state.dirty = false;
        this.state.touched = {};
        this.state.err = null;
        this.load();
    }

    // ------------------------------------------------------------- changing
    markDirty() {
        this.pendingSave.revision++;
        this.state.dirty = true;
        this.state.err = null;
        if (this.state.request) {
            // OPENROLE P6b: kept in this tab, checked by the server, never saved there
            this.rememberRequest();
            this.refreshCheck();
            return;
        }
        const retry = this.studio.state.saved === "failed";
        this.studio.state.saved = "unsaved";
        this.rememberNew();
        if (retry) this.studio.later("save", 250, () => this.save());
    }
    change(key, value) {
        const r = this.state.r;
        if (key === "headcount" && value !== "") value = Math.round(Number(value));
        if (key === "budget_cost") value = Number(value) || 0;
        if (["pb_target_close_date", "pb_outside_agreed_on"].includes(key)) value = value || false;
        if (key === "pb_reach" && value !== "several") r.pb_reach_country_ids = [];
        r[key] = value;
        if (key === "department_id" && !r.id && !this.state.touched.currency_id && !r.budget_cost) {
            const opts = this.state.data.options;
            const company = opts.departments.find(d => d.id === value)?.company_id;
            r.currency_id = opts.money?.[company]?.base || r.currency_id;
        }
        this.state.touched[key] = true;
        this.state.band = "";
        if (this.state.request) {
            if (key === "budget_cost") this.state.tryCost = null;
            if (["budget_cost", "currency_id", "department_id", "country_id"].includes(key)) this.refreshBudget();
            return this.markDirty();
        }
        if (key === "role_type" && r.pb_signoff_path === "none" && !REPLACEMENTS.includes(value)) {
            // OD1: "No sign-off needed" is for replacements only.
            r.pb_signoff_path = false;
            this.state.band = _t("No sign-off needed is only for replacements, so step 2 needs another choice.");
        }
        if (key === "department_id" || key === "country_id") this.refreshTeam();
        if (["department_id", "country_id", "scorecard_family"].includes(key)) this.refreshPlan();
        if (key === "budget_cost") this.state.tryCost = null;
        if (["budget_cost", "currency_id", "department_id"].includes(key)) this.refreshBudget();
        this.markDirty();
    }
    pickPerson(key, row) {
        const r = this.state.r;
        r[key] = row ? row.id : false;
        if (row) this.state.people[key] = {id: row.id, name: row.name, has_email: row.has_email};
        else delete this.state.people[key];
        this.state.touched[key] = true;
        if (key === "requested_by_id" && !this.state.touched.reporting_manager_id) {
            r.reporting_manager_id = r.requested_by_id;
            if (row) this.state.people.reporting_manager_id = this.state.people[key];
            else delete this.state.people.reporting_manager_id;
        }
        this.markDirty();
    }
    /** Department or country changed: the server's defaults fill ONLY what the
     *  person has not touched (handover §3.4). */
    refreshTeam() {
        this.studio.later("team", 150, async () => {
            const r = this.state.r;
            try {
                await this.studio.ask("team", (d, c) => this.orm.silent.call(MODEL, "team_defaults", [d, c]),
                    [r.department_id || false, r.country_id || false], (team) => this.applyTeam(team));
            } catch { /* the defaults are a convenience; the save says what is wrong */ }
        });
    }
    applyTeam(team) {
        const r = this.state.r, touched = this.state.touched, people = this.state.people;
        this.state.team = team;
        if (this.id) return;
        if (!touched.requested_by_id) {
            r.requested_by_id = team.manager ? team.manager.id : false;
            if (team.manager) people.requested_by_id = team.manager; else delete people.requested_by_id;
        }
        if (!touched.reporting_manager_id) {
            r.reporting_manager_id = r.requested_by_id;
            if (people.requested_by_id) people.reporting_manager_id = people.requested_by_id;
            else delete people.reporting_manager_id;
        }
        const recruiters = this.state.data?.options?.recruiters || [];
        if (!touched.recruiter_id && team.recruiter && recruiters.some(u => u.id === team.recruiter.id)) {
            r.recruiter_id = team.recruiter.id;
        }
        if (!touched.scorecard_family && team.kind) r.scorecard_family = team.kind;
    }
    refreshBudget(now = false) {
        if (!this.state.data) return;
        this.studio.later("budget", now ? 0 : 250, async () => {
            const r = this.state.r;
            const cost = this.state.tryCost ?? r.budget_cost;
            const vals = {id: this.id || false, department_id: r.department_id || false, currency_id: r.currency_id || false,
                budget_cost: Number(cost) || 0, country_id: r.country_id || false,
                requested_by_id: r.requested_by_id || false, title: r.title || ""};
            this.state.budgetBusy = true;
            try {
                await this.studio.ask("budget", (v) => this.orm.silent.call(MODEL, "budget_check", [v]), [vals], (answer) => {
                    this.state.budget = answer;
                    this.state.budgetFailed = false;
                    this.state.budgetBusy = false;
                });
            } catch {
                this.state.budgetFailed = true;
                this.state.budgetBusy = false;
            }
        });
    }

    /** OPENROLE P2: the template step 1's answers would give (saves nothing). */
    refreshPlan() {
        if (!this.state.data) return;
        this.studio.later("plan", 200, async () => {
            const r = this.state.r;
            try {
                await this.studio.ask("plan", (v) => this.orm.silent.call(MODEL, "stage_plan", [v]),
                    [{department_id: r.department_id || false, country_id: r.country_id || false,
                      scorecard_family: r.scorecard_family || false}], (plan) => { this.state.plan = plan; });
            } catch { /* a preview only; the save decides */ }
        });
    }

    // --------------------------------------------------------------- stages
    get stagesBlock() { return this.state.data?.stages || null; }
    get optionalOn() { return (this.stagesBlock?.library || []).filter(row => row.optional && row.on).map(row => row.id); }
    /** One stage call at a time, after any pending save of the other steps. */
    async stageCall(method, args) {
        if (!this.id || this.state.stagesBusy || !this.stagesBlock?.can_shape) return false;
        if (this.state.dirty && !await this.save()) return false;
        if (this.pendingSave.promise) await this.pendingSave.promise;
        this.state.stagesBusy = true;
        this.studio.state.saved = "saving";
        let result;
        try {
            result = await this.orm.silent.call(MODEL, method, args);
        } catch (error) {
            this.studio.state.saved = "failed";
            this.studio.toast(isAccess(error) ? this.words.readOnlyStages : this.words.saveFailed, {kind: "error"});
            return false;
        } finally {
            this.state.stagesBusy = false;
        }
        if (result.ok === false) {
            this.studio.state.saved = "saved";      // nothing was written
            if (result.moved && result.id) {
                this.goRole(result.id, true);
                return false;
            }
            this.state.err = result;
            return false;
        }
        this.state.err = null;
        this.state.data.stages = result.stages;
        // OPENROLE P3: the rounds follow the stages (and a new template's plan)
        if (result.interviews) this.state.data.interviews = result.interviews;
        if (result.checks) this.state.data.checks = result.checks;
        this.studio.state.saved = "saved";
        return result;
    }
    async setStages(ids, presetId = false) {
        return this.stageCall("stages_save", [this.id, ids, presetId || false]);
    }
    async pickTemplate(id, ask = false) {
        const st = this.stagesBlock;
        const tpl = (st?.templates || []).find(t => t.id === id);
        if (!tpl || (id === st.preset_id && !st.changed)) return;
        if (st.changed || ask) {
            const ok = await this.studio.confirm({title: useTemplate(tpl.name), line: this.words.pickTemplateLine,
                ok: this.words.pickTemplateOk, cancel: this.words.keepStages, safe: "cancel", align: "end"});
            if (!ok) return;
        }
        await this.setStages(tpl.stage_ids, tpl.id);
    }
    async removeStage(row) {
        const before = this.optionalOn, preset = this.stagesBlock.preset_id;
        const done = await this.setStages(before.filter(id => id !== row.id), preset);
        if (done) {
            this.studio.toast(removedNote(row.name), {kind: "ok", action: {label: this.words.undo, icon: "undo",
                run: () => this.setStages(before, preset)}});
        }
    }
    async addStage(row) {
        await this.setStages([...this.optionalOn, row.id], this.stagesBlock.preset_id);
    }
    async resetStages() {
        await this.stageCall("stages_reset", [this.id]);
    }
    async saveTemplate(name, kind) {
        if (!String(name || "").trim()) {
            this.state.err = {ok: false, step: "stages", field: "template_name", message: _t("Give the template a name.")};
            return false;
        }
        const done = await this.stageCall("template_from_role", [this.id, String(name).trim(), kind || false]);
        if (done) this.studio.toast(this.words.templateSaved, {kind: "ok"});
        return Boolean(done);
    }

    // ----------------------------------------------------------- interviews
    get ivBlock() { return this.state.data?.interviews || null; }
    /** One round of step 5 changed: it shows at once, and the save joins the queue
     *  (one call at a time, after any pending save of the other steps). The LAST
     *  reply redraws the step with what the server kept. */
    interviewSave(rd, vals) {
        if (!this.id || !this.ivBlock?.can_shape || this.state.closing) return this.ivQueue;
        const round = this.ivBlock.rounds.find(x => x.stage_id === rd.stage_id);
        const send = {...vals};
        if ("people" in vals) send.people = vals.people.map(p => p.id);
        if (round) Object.assign(round, vals);
        this.ivPending++;
        this.ivQueue = this.ivQueue.then(() => this.interviewCall(rd.stage_id, send));
        return this.ivQueue;
    }
    async interviewCall(stageId, vals) {
        try {
            if (this.state.dirty && !await this.save()) return false;
            if (this.pendingSave.promise) await this.pendingSave.promise;
            this.studio.state.saved = "saving";
            let result;
            try {
                result = await this.orm.silent.call(MODEL, "interview_save", [this.id, stageId, vals]);
            } catch (error) {
                this.studio.state.saved = "failed";
                this.studio.toast(isAccess(error) ? this.words.readOnlyInterviews : this.words.saveFailed, {kind: "error"});
                if (this.ivPending === 1) await this.reloadInterviews();
                return false;
            }
            if (result.ok === false) {
                this.studio.state.saved = "saved";      // nothing was written
                if (result.moved && result.id) {
                    this.goRole(result.id, true);
                    return false;
                }
                this.state.err = result;
                if (result.interviews && this.ivPending === 1) this.state.data.interviews = result.interviews;
                return false;
            }
            if (this.state.err?.step === "interviews") this.state.err = null;
            if (this.ivPending === 1) this.state.data.interviews = result.interviews;
            if (result.checks) this.state.data.checks = result.checks;
            this.studio.state.saved = "saved";
            return result;
        } finally {
            this.ivPending--;
        }
    }
    async reloadInterviews() {
        try {
            const data = await this.orm.silent.call(MODEL, "load", [this.id]);
            if (data.ok !== false) this.state.data.interviews = data.interviews;
        } catch { /* the next change tries again */ }
    }
    async savePlanToTemplate() {
        const name = this.ivBlock?.template_name;
        if (!name || this.state.busy) return;
        const ok = await this.studio.confirm({title: planConfirmTitle(name), line: planConfirm(name),
            ok: this.words.saveToTemplate, cancel: this.words.keepTemplate, safe: "cancel", align: "end"});
        if (!ok) return;
        await this.ivQueue;
        if (this.state.dirty && !await this.save()) return;
        this.studio.state.saved = "saving";
        let result;
        try {
            result = await this.orm.silent.call(MODEL, "template_plan_save", [this.id]);
        } catch (error) {
            this.studio.state.saved = "failed";
            this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
            return;
        }
        this.studio.state.saved = "saved";
        if (result.ok === false) {
            if (result.moved && result.id) return this.goRole(result.id, true);
            this.state.err = result;
            if (result.interviews) this.state.data.interviews = result.interviews;
            return;
        }
        this.state.data.interviews = result.interviews;
        this.studio.toast(this.words.planSaved, {kind: "ok"});
    }

    // ------------------------------------------------- advert and form (P4)
    /** One advert or form call at a time, in the order pressed, after any pending
     *  save of the other steps. The reply redraws the block with what the server
     *  kept; a refusal keeps the person on the step. */
    sideCall(method, args, denied) {
        const run = () => this.sideRun(method, args, denied);
        const done = this.sideQueue.then(run, run);
        this.sideQueue = done.catch(() => false);
        return done;
    }
    async sideRun(method, args, denied) {
        if (!this.id || this.state.closing) return false;
        if (this.state.dirty && !await this.save()) return false;
        if (this.pendingSave.promise) await this.pendingSave.promise;
        this.state.sideBusy = true;
        this.studio.state.saved = "saving";
        let result;
        try {
            result = await this.orm.silent.call(MODEL, method, args);
        } catch (error) {
            this.studio.state.saved = "failed";
            this.studio.toast(isAccess(error) ? denied : this.words.saveFailed, {kind: "error"});
            return false;
        } finally {
            this.state.sideBusy = false;
        }
        if (result.ok === false) {
            this.studio.state.saved = "saved";      // nothing was written
            if (result.moved && result.id) {
                this.goRole(result.id, true);
                return false;
            }
            this.state.err = result;
            if (result.form) this.state.data.form = result.form;
            if (result.places && this.placesPending <= 1) this.state.data.places = result.places;
            return false;
        }
        if (["advert", "form", "places"].includes(this.state.err?.step)) this.state.err = null;
        if (result.advert) this.state.data.advert = result.advert;
        if (result.form) this.state.data.form = result.form;
        // OPENROLE P5: a switch still waiting behind this one redraws the step itself
        if (result.places && !(method === "places_save" && this.placesPending > 1)) {
            this.state.data.places = result.places;
        }
        if (result.checks) this.state.data.checks = result.checks;
        this.studio.state.saved = "saved";
        return result;
    }
    advertMarkup(body) {
        if (body !== this.bodyCache.raw) this.bodyCache = {raw: body, html: markup(body || "")};
        return this.bodyCache.html;
    }
    async pickAdvert(id) {
        const ad = this.state.data?.advert, d = ad?.draft;
        const tpl = (ad?.templates || []).find(t => t.id === id);
        if (!tpl || (d && d.template_id === id && d.state === "draft")) return;
        if (d && d.words) {
            const ok = await this.studio.confirm({title: replaceTitle(tpl.name), line: this.words.replaceLine,
                ok: this.words.replaceOk, cancel: this.words.replaceKeep, safe: "cancel", align: "end"});
            if (!ok) return;
        }
        await this.sideCall("advert_start", [this.id, id], this.words.readOnlyAdvert);
    }
    advertSave(vals) {
        const d = this.state.data?.advert?.draft;
        const key = Object.keys(vals)[0];
        if (d && String(d[key] || "") === String(vals[key] || "").trim()) {
            // back to what is saved: a refusal about this box no longer applies
            if (this.state.err?.step === "advert") this.state.err = null;
            return Promise.resolve(false);
        }
        return this.sideCall("advert_save", [this.id, vals], this.words.readOnlyAdvert);
    }
    async editAdvert() {
        const result = await this.sideCall("advert_edit_action", [this.id], this.words.readOnlyAdvert);
        if (!result || !result.action) return;
        await this.action.doAction(result.action, {onClose: () => this.reloadSide()});
    }
    /** After the advert's dialog closes (Save or Discard): the server's words again. */
    async reloadSide() {
        if (!this.id || this.state.closing) return;
        try {
            const data = await this.orm.silent.call(MODEL, "load", [this.id]);
            if (data.ok === false) return;
            this.state.data.advert = data.advert;
            this.state.data.form = data.form;
            this.state.data.checks = data.checks;
        } catch { /* the next change tries again */ }
    }
    async shareAdvert() {
        const to = this.state.data?.advert?.share_to;
        if (!to || this.state.sideBusy) return;
        const ok = await this.studio.confirm({title: shareTitle(to.name), line: this.words.shareLine,
            ok: this.words.sendIt, cancel: this.words.notNow, safe: "cancel", align: "end"});
        if (!ok) return;
        const result = await this.sideCall("advert_share", [this.id, to.id], this.words.readOnlyAdvert);
        if (result) {
            this.studio.toast(result.mailed ? sentNote(result.who) : noEmailNote(result.who),
                {kind: result.mailed ? "ok" : "info"});
        }
    }
    async pickForm(id) {
        const fm = this.state.data?.form;
        const tpl = (fm?.templates || []).find(t => t.id === id);
        if (!tpl || (tpl.current && !fm.mine?.changed)) return;
        if (fm.mine?.changed) {
            const ok = await this.studio.confirm({title: useTemplate(tpl.name), line: this.words.useFormLine,
                ok: this.words.useFormOk, cancel: this.words.keepQuestions, safe: "cancel", align: "end"});
            if (!ok) return;
        }
        await this.sideCall("form_pick", [this.id, id], this.words.readOnlyForm);
    }
    async questionOff(row) {
        const result = await this.sideCall("form_field_off", [this.id, row.id], this.words.readOnlyForm);
        if (!result) return;
        const back = (result.form?.mine?.removed || []).find(x => x.key === result.removed_key);
        const opts = {kind: "ok"};
        if (back) opts.action = {label: this.words.undo, icon: "undo", run: () => this.questionOn(back)};
        this.studio.toast(takenOut(result.removed_label || row.label), opts);
    }
    questionOn(row) {
        return this.sideCall("form_field_on", [this.id, row.origin_field_id], this.words.readOnlyForm);
    }
    async openBuilder() {
        const formId = this.state.data?.form?.mine?.id;
        if (!formId) return;
        if (this.state.dirty && !await this.save()) return;
        await this.sideQueue;
        await this.action.doAction("pb_hiring.action_pb_hiring_forms", {additionalContext: {pb_form_id: formId}});
    }

    // ------------------------------------------------- where it goes (P5)
    /** One switch of step 8: it shows at once, and the whole plan is saved behind
     *  any pending save (the queued pattern); the last reply redraws the step. */
    async placeToggle(row, on) {
        const pl = this.state.data?.places;
        if (!this.id || !pl || row.locked || !row.ready || this.state.closing) return false;
        row.on = on;
        const ids = pl.rows.filter(x => x.ready && !x.locked && x.on).map(x => x.channel_id);
        this.placesPending++;
        try {
            return await this.sideCall("places_save", [this.id, ids], this.words.readOnlyPlaces);
        } finally {
            this.placesPending--;
        }
    }
    /** Hiring set-up on one card (the talent lead's links), after the pending save,
     *  in the same tab. */
    async openSetup(link) {
        if (!link) return;
        if (this.state.dirty && !await this.save()) return;
        await this.sideQueue;
        if (link.xmlid) return this.action.doAction(link.xmlid);
        return this.action.doAction({type: "ir.actions.client", tag: "pb_hiring_setup", name: _t("Hiring set-up"),
            context: {pb_setup_focus: link.setup, pb_setup_country: link.country_id || false}});
    }
    /** "After the offer" (step 9): read after the checks; a failure shows one quiet
     *  line and never blocks Open. */
    async loadAfter() {
        if (!this.state.data || this.state.after?.busy) return;
        const r = this.state.r;
        this.state.after = {busy: true, failed: false, data: this.state.after?.data || null};
        try {
            const data = await this.orm.silent.call(MODEL, "after_offer",
                this.id ? [this.id] : [false, {country_id: r.country_id || false}]);
            this.state.after = {busy: false, failed: false, data};
        } catch {
            this.state.after = {busy: false, failed: true, data: null};
        }
    }
    /** The done card's one door: the role's page, on its publishing panel. */
    openPublishing() {
        const d = this.state.done;
        if (!d) return;
        return this.action.doAction(HUB, {additionalContext: {pb_role_id: d.id, pb_publish: true}});
    }
    get donePlaces() { return this.state.done?.places || []; }
    get doneToDo() { return this.donePlaces.some(p => !p.done); }

    // --------------------------------------------------------------- saving
    get ready() {
        const r = this.state.r;
        return Boolean(String(r.title || "").trim() && r.department_id);
    }
    validate() {
        const r = this.state.r, w = this.words;
        const fail = (step, field, message) => ({ok: false, step, field, message});
        if (!String(r.title || "").trim()) return fail("role", "title", w.needName);
        if (!r.department_id) return fail("role", "department_id", w.needDept);
        if (r.pb_reach === "several" && !(r.pb_reach_country_ids?.length >= 2)) {
            return fail("role", "pb_reach_country_ids", _t("Choose at least two countries."));
        }
        const n = Number(r.headcount);
        if (!Number.isInteger(n) || n < 1 || n > 500) return fail("role", "headcount", _t("Type how many people, from 1 to 500."));
        if (!this.id && this.state.team?.paused) return fail("role", "department_id", this.state.team.paused);
        if (r.pb_outside_agreed_on && r.pb_outside_agreed_on > this.state.data.today) {
            return fail("signoff", "pb_outside_agreed_on", _t("The day it was agreed cannot be in the future."));
        }
        return null;
    }
    vals(withFiles = false) {
        if (this.state.request) return this.requestVals(withFiles);
        const out = {};
        for (const key of KEYS) {
            if (key in this.state.r) out[key] = this.state.r[key];
        }
        return JSON.parse(JSON.stringify(out));
    }
    /** OPENROLE P6b: the request as the server reads it (files only when sending). */
    requestVals(withFiles) {
        const r = this.state.r, out = {};
        for (const key of REQ_KEYS) {
            if (key in r) out[key] = r[key];
        }
        out.interviews = (r.interviews || []).map(x => ({employee_id: x.employee_id || false, focus: x.focus || ""}));
        for (const kind of ["jd", "assignment"]) {
            const held = this.state.files?.[kind];
            out[`${kind}_filename`] = held ? held.name : "";
            if (withFiles && held) out[`${kind}_file`] = held.data;
        }
        return JSON.parse(JSON.stringify(out));
    }
    refuse(result) {
        this.state.err = result;
        this.studio.state.saved = "unsaved";
        if (result.step && this.steps.some(s => s.key === result.step)) {
            this.studio.select(result.step, {focus: fieldId(result.field)});
        }
    }
    save() {
        if (!this.pendingSave.promise) {
            this.pendingSave.promise = this.saveEdits().finally(() => { this.pendingSave.promise = null; });
        }
        return this.pendingSave.promise;
    }
    async saveEdits() {
        while (this.state.dirty) {
            const revision = this.pendingSave.revision;
            const local = this.validate();
            if (local) {
                this.refuse(local);
                return false;
            }
            this.studio.state.saved = "saving";
            let result;
            try {
                result = await this.orm.silent.call(MODEL, "save", [this.id || false, this.vals()]);
            } catch (error) {
                this.studio.state.saved = "failed";
                this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
                return false;
            }
            if (result.ok === false) {
                if (result.moved && result.id) {
                    this.state.dirty = false;
                    this.goRole(result.id, true);
                    return false;
                }
                this.refuse(result);
                return false;
            }
            const created = !this.id;
            this.id = result.role.id;
            if (created) {
                this.forgetNew();
                this.props.updateActionState?.({role: this.id});
            }
            if (revision === this.pendingSave.revision) {
                this.accept(result);
                this.state.dirty = false;
            } else {
                // newer edits are waiting: keep them, take the server's checks
                this.state.data = result;
                this.state.r.id = this.id;
                this.state.r.name = result.role.name;
            }
        }
        this.studio.state.saved = this.id ? "saved" : "unsaved";
        return true;
    }
    async designPage() {
        if (!this.state.data?.places?.can_setup || this.state.busy || this.state.closing) return;
        // A switch may still be saving even when the other fields are clean.
        await this.sideQueue;
        if (this.pendingSave.promise) await this.pendingSave.promise;
        if (!await this.leaveStep("places") || !this.id || this.studio.state.saved === "failed") return;
        return this.closeTo(() => this.action.doAction({
            type: "ir.actions.client", tag: "pb_hiring_careers", name: _t("Careers page"),
            params: {from: "studio", role: this.id, company: this.state.data.places.company_id},
        }));
    }
    async leaveStep(from) {
        if (this.state.request) return this.checkStep(from);
        if (!this.id && !this.ready) {
            this.refuse(this.validate() || {ok: false, step: "role", field: "title", message: this.words.needName});
            return false;
        }
        if (!this.state.dirty) return true;
        return this.save();
    }
    async primary() {
        if (this.studio.state.moving || this.state.loading || this.state.busy || !this.state.data) return;
        if (this.state.request) {
            // OPENROLE P6b (OR2): the other steps open once step 1 passed the server's check
            if (this.studio.index < this.steps.length - 1) {
                if (!this.state.reqOk && !await this.checkStep("role")) return;
                return this.studio.next();
            }
            return this.sendRequest();
        }
        // A new role: the other steps are locked until step 1 is saved, and the shell
        // refuses a move to a locked step before it asks this screen to save (LP precedent).
        if (!this.id && (!await this.leaveStep() || !this.id)) return;
        if (this.studio.index < this.steps.length - 1) return this.studio.next();
        // OPENROLE P6: an open or ended role has no Open button on its summary
        if (this.editing) return;
        return this.openRole();
    }
    async beforeLeave() {
        // OPENROLE P6b: a request's answers stay in this tab ("Continue your request")
        if (this.state.done || !this.state.dirty || this.state.request) return true;
        if (await this.save()) return true;
        if (!await this.studio.confirm(this.words.leaveTitle, this.words.leaveLine, this.words.leaveOk)) return false;
        this.forgetNew();
        this.state.dirty = false;
        return true;
    }

    // ------------------------------------------------------------ the rail
    get signoffLine() {
        const r = this.state.r, people = this.state.people;
        if (r.request_state && r.request_state !== "none") return this.state.data?.status?.request_label || "";
        switch (r.pb_signoff_path) {
            case "ask": return people.requested_by_id ? _t("Ask %s", people.requested_by_id.name) : _t("Ask the manager");
            case "figures": return _t("You send it in");
            case "agreed": return people.pb_outside_agreed_by_id ? _t("Agreed by %s", people.pb_outside_agreed_by_id.name) : _t("Already agreed");
            case "none": return _t("No sign-off needed — replacement");
            default: return _t("Choose who agrees");
        }
    }
    /** OD3: the three required steps are answered — "Open with the usual set-up" may show. */
    get requiredAnswered() {
        const data = this.state.data, r = this.state.r;
        if (!this.id || !data) return false;
        const rows = data.checks?.rows || [];
        const bad = (k) => rows.some(x => x.kind === "bad" && x.step === k);
        const signoff = r.pb_signoff_path || (r.request_state && r.request_state !== "none");
        return Boolean(r.title && r.department_id && signoff && r.recruiter_id && r.requested_by_id)
            && !bad("role") && !bad("signoff") && !bad("team");
    }
    get showUsual() {
        if (this.editing) return false;         // OPENROLE P6: nothing to open
        const at = this.studio.index, team = this.steps.findIndex(st => st.key === "team");
        return at >= team && this.studio.current.key !== "check" && this.requiredAnswered;
    }
    async openUsual() {
        if (this.studio.state.moving || this.state.busy) return;
        await this.studio.go("check");
    }
    status(key) {
        const data = this.state.data, r = this.state.r;
        if (!data) return {state: "todo", text: ""};
        if (this.state.request) return this.requestStatus(key);
        const rows = data.checks?.rows || [];
        const bad = (k) => rows.some(x => x.kind === "bad" && x.step === k);
        const name = (list, id) => (list || []).find(x => x.id === id)?.name || "";
        let text = "", done = false;
        if (this.editing && key === "check") {
            // OPENROLE P6: the summary of an open, filled or closed role
            const label = this.mode === "live" ? this.words.liveChip
                : r.state === "filled" ? this.words.filledChip : this.words.closedChip;
            return {state: this.state.err?.step === key ? "warn" : "todo", text: label};
        }
        if (key === "role") {
            text = r.title ? [r.title, name(data.options.departments, r.department_id),
                r.headcount > 1 ? _t("%s seats", r.headcount) : ""].filter(Boolean).join(" · ") : _t("Name the role");
            done = Boolean(this.id && r.title && r.department_id) && !bad("role");
        } else if (key === "signoff") {
            text = this.signoffLine;
            done = Boolean(this.id && (r.pb_signoff_path || (r.request_state && r.request_state !== "none"))) && !bad("signoff");
        } else if (key === "team") {
            const who = name(data.options.recruiters, r.recruiter_id);
            text = who ? _t("%s recruits", who) : _t("Choose a recruiter");
            // defaults fill this step: it is done once looked at (or reopened from a saved draft)
            done = Boolean(this.id && r.recruiter_id && r.requested_by_id && (this.studio.state.seen.team || this.state.reopened)) && !bad("team");
        } else if (key === "stages") {
            // OPENROLE P2: it arrives filled from a template, so it ticks only once looked at
            const seen = this.studio.state.seen.stages || this.state.reopened;
            text = !this.id ? this.words.finishFirst : seen ? stagesSummary(data.stages) : this.words.suggested;
            done = Boolean(this.id && seen) && !bad("stages");
        } else if (key === "interviews") {
            // OPENROLE P3: filled from the template too — it ticks once looked at
            const seen = this.studio.state.seen.interviews || this.state.reopened;
            text = !this.id ? this.words.finishFirst : seen ? interviewsSummary(data.interviews, this.words.noRounds)
                : this.words.suggested;
            done = Boolean(this.id && seen) && !bad("interviews");
        } else if (key === "places") {
            // OPENROLE P5: the usual places arrive chosen — it ticks once looked at
            const seen = this.studio.state.seen.places || this.state.reopened;
            text = !this.id ? this.words.finishFirst : this.editing ? nowSummary(data.where_now, this.words.notAdvertised)
                : seen ? placesSummary(data.places, this.words.notAdvertised)
                : this.words.suggested;
            done = Boolean(this.id && seen) && !bad("places");
        } else if (key === "advert" || key === "form") {
            // OPENROLE P4: suggested from a template too — it ticks once looked at
            const seen = this.studio.state.seen[key] || this.state.reopened;
            const summary = key === "advert" ? advertSummary(data.advert, this.words.notWritten) : formSummary(data.form);
            text = !this.id ? this.words.finishFirst : seen ? summary : this.words.suggested;
            done = Boolean(this.id && seen) && !bad(key);
        } else {
            const n = rows.filter(x => x.kind === "bad").length;
            text = !this.id ? this.words.finishFirst : n ? issuesWord(n) : _t("Ready to open");
        }
        // OPENROLE P6: on an open or ended role every step holds what the role has
        if (this.editing && key !== "check") done = !bad(key);
        let state = done ? "done" : "todo";
        if (!done && this.id && key !== "check" && this.studio.state.seen[key]) state = "warn";
        if (this.state.err?.step === key) state = "warn";
        return {state, text};
    }

    // ------------------------------------------------------- check and open
    goRole(id, replace = false, extra = {}) {
        const opts = {additionalContext: {pb_role_id: id, ...extra}};
        if (replace) opts.stackPosition = "replaceCurrentAction";
        return this.action.doAction(HUB, opts);
    }
    async openRole() {
        if (this.state.busy || !this.id) return;
        this.state.busy = true;
        try {
            if (!await this.save()) return;
            if (!this.state.data.checks?.can_open) return;
            let result;
            try {
                result = await this.orm.silent.call(MODEL, "open", [this.id]);
            } catch (error) {
                this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
                return;
            }
            if (!result.ok) {
                if (result.moved) return this.goRole(result.id, true);
                if (result.checks) this.state.data.checks = result.checks;
                // OPENROLE P5: a careers-page failure is shown here, step 8 marked on the rail
                if (result.message) this.state.err = {step: result.step || "check", field: "", message: result.message};
                return;
            }
            this.forgetNew();
            this.state.dirty = false;
            this.state.done = result;
        } finally {
            this.state.busy = false;
        }
    }
    get doneProps() {
        const d = this.state.done;
        if (d.request) {
            // OPENROLE P6b: the request's page, on Details › Request (where the old wizard landed).
            // OPENROLE P8 (D1): Send also sent it in — the line is the server's true sentence
            // ("Sent for sign-off to …" / "Agreed — no sign-off is needed for …").
            return {
                title: this.reqWords.doneTitle,
                line: d.headline || d.request_label || "",
                backLabel: this.words.backLabel, onBack: () => this.closeTo(() => this.studio.exit()),
                openLabel: this.reqWords.seeRequest,
                onOpen: () => this.goRole(d.id, false, {pb_role_tab: "details", pb_role_section: "request"}),
            };
        }
        return {
            title: isOpen(d.title || this.state.r.title || ""),
            line: d.request_label ? _t("The request: %s", d.request_label) : "",
            backLabel: this.words.backLabel, onBack: () => this.closeTo(() => this.studio.exit()),
            openLabel: this.words.goRole, onOpen: () => this.goRole(d.id),
        };
    }
    async discard() {
        if (this.state.request) return this.discardRequest();
        if (!this.id || this.state.busy) return;
        const ok = await this.studio.confirm({title: this.words.cancelTitle, line: this.words.cancelLine,
            ok: this.words.cancelOk, cancel: this.words.keep, safe: "cancel", align: "end"});
        if (!ok) return;
        this.state.busy = true;
        try {
            const result = await this.orm.silent.call(MODEL, "discard", [this.id]);
            if (result.ok) {
                this.state.dirty = false;
                this.forgetNew();
                // OPENROLE P3 (§6): the Hiring page can take a few seconds to draw;
                // the screen stays busy ("Closing…") until it has replaced this one.
                return await this.closeTo(() => this.studio.exit());
            }
            this.studio.toast(result.message, {kind: "error"});
        } catch (error) {
            this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
        } finally {
            this.state.busy = false;
        }
    }
    /** OPENROLE P6b: nothing was sent — the answers are cleared and the screen closes. */
    async discardRequest() {
        if (this.state.busy || this.state.closing) return;
        const w = this.reqWords;
        const ok = await this.studio.confirm({title: w.cancelTitle, line: w.cancelLine, ok: w.cancelOk,
            cancel: w.keepWriting, safe: "cancel", align: "end"});
        if (!ok) return;
        this.forgetRequest();
        this.state.dirty = false;
        return this.closeTo(() => this.studio.exit());
    }
    /** Leave for Hiring with every button dimmed until the next screen is drawn. */
    async closeTo(go) {
        if (this.state.closing) return;
        this.state.closing = true;
        try {
            await go();
        } catch (error) {
            this.state.closing = false;
            throw error;
        }
    }
    // ------------------------------------------------- files (OPENROLE P6)
    /** A PDF or Word document under 10 MB, read in the browser and checked again
     *  by the server (type, size, first bytes). */
    async fileSave(kind, file) {
        if (this.state.request) return this.holdFile(kind, file);
        if (!this.id || !file || this.state.fileBusy) return;
        const step = kind === "jd" ? "advert" : "interviews";
        const field = kind === "jd" ? "pb_jd_file" : "pb_assignment_file";
        if (file.size > 10 * 1024 * 1024 || !/\.(pdf|docx?)$/i.test(file.name)) {
            this.state.err = {ok: false, step, field, message: _t("Use a PDF or Word document smaller than 10 MB.")};
            return;
        }
        if (this.state.dirty && !await this.save()) return;
        this.state.fileBusy = kind;
        this.studio.state.saved = "saving";
        try {
            const data = await new Promise((resolve, reject) => {
                const reader = new FileReader();
                reader.onload = () => resolve(String(reader.result || "").split(",").pop());
                reader.onerror = () => reject(reader.error);
                reader.readAsDataURL(file);
            });
            const result = await this.orm.silent.call(MODEL, "file_save", [this.id, kind, file.name, data]);
            this.takeEdit(result);
        } catch (error) {
            this.studio.state.saved = "failed";
            this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
        } finally {
            this.state.fileBusy = "";
        }
    }
    async fileRemove(kind) {
        if (this.state.request) {
            this.state.files[kind] = null;
            return this.markDirty();
        }
        if (!this.id || this.state.fileBusy) return;
        if (this.state.dirty && !await this.save()) return;
        this.state.fileBusy = kind;
        this.studio.state.saved = "saving";
        try {
            this.takeEdit(await this.orm.silent.call(MODEL, "file_remove", [this.id, kind]));
        } catch (error) {
            this.studio.state.saved = "failed";
            this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
        } finally {
            this.state.fileBusy = "";
        }
    }
    /** A whole payload back from an edit-mode verb, or its refusal. */
    takeEdit(result) {
        this.studio.state.saved = "saved";
        if (!result || result.ok === false) {
            if (result) this.state.err = result;
            return false;
        }
        this.state.err = null;
        this.accept(result);
        this.applyMode();
        return true;
    }

    // ---------------------------------- close it / open it again (OPENROLE P6)
    askClose() {
        if (!this.id || this.state.busy) return;
        this.state.closeAsk = {reason: "", busy: false};
        // the question draws on the next render: focus its reason box once it is there
        const focus = (tries) => {
            const box = document.getElementById("pbor-f-closing_note");
            if (box) box.focus();
            else if (tries) requestAnimationFrame(() => focus(tries - 1));
        };
        focus(20);
    }
    async closeRole() {
        const ask = this.state.closeAsk;
        if (!ask || ask.busy) return;
        if (!String(ask.reason || "").trim()) {
            this.state.err = {ok: false, step: "check", field: "closing_note", message: this.words.closeWhy};
            return;
        }
        if (this.state.dirty && !await this.save()) return;
        ask.busy = true;
        this.state.busy = true;
        try {
            const result = await this.orm.silent.call(MODEL, "close", [this.id, ask.reason]);
            if (this.takeEdit(result)) {
                this.state.closeAsk = null;
                this.studio.toast(this.words.closedNote, {kind: "ok"});
            }
        } catch (error) {
            this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
        } finally {
            if (this.state.closeAsk) this.state.closeAsk.busy = false;
            this.state.busy = false;
        }
    }
    async reopenRole() {
        if (!this.id || this.state.busy) return;
        const ok = await this.studio.confirm({title: this.words.reopenTitle, line: this.words.reopenLine,
            ok: this.words.reopenOk, cancel: this.words.keepClosed, safe: "cancel", align: "end"});
        if (!ok) return;
        this.state.busy = true;
        try {
            if (this.takeEdit(await this.orm.silent.call(MODEL, "reopen", [this.id]))) {
                this.studio.toast(this.words.reopenedNote, {kind: "ok"});
            }
        } catch (error) {
            this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
        } finally {
            this.state.busy = false;
        }
    }

    async confirmAgreed() {
        if (!this.id || this.state.busy) return;
        if (this.state.dirty && !await this.save()) return;
        this.state.busy = true;
        try {
            const result = await this.orm.silent.call(MODEL, "confirm_agreed", [this.id]);
            if (result.ok === false) {
                this.refuse(result);
                return;
            }
            const data = await this.orm.silent.call(MODEL, "load", [this.id]);
            if (data.ok !== false) this.accept(data);
            this.studio.toast(this.words.confirmed, {kind: "ok"});
        } catch (error) {
            this.studio.toast(isAccess(error) ? this.words.accessDenied : this.words.saveFailed, {kind: "error"});
        } finally {
            this.state.busy = false;
        }
    }
}
registry.category("actions").add("pb_hiring_role_studio", PbRoleStudio);
