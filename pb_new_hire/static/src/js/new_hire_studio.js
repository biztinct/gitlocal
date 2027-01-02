/** @odoo-module **/
/**
 * New Hire Studio (NEWHIRE P1) — the client action `pb_new_hire_studio`.
 *
 * Three columns, as the design of record: the seven steps with live status on
 * the left, the one question being answered in the centre, "The record so
 * far" on the right. The shell mechanics are the Workforce setup studio's
 * (one `load()`, sequence-guarded replies, the `api` object handed to every
 * step, the step in the URL — WS4 — and the studio's own toast).
 *
 * The difference: NOTHING is saved before Send. The hire lives in ONE
 * reactive `draft` in this component; step status is worked out here from it
 * (the design's rules); every server reply that depends on it — what the team
 * decides, the usual answers, the pay hint, "already an employee?" — is asked
 * again when its inputs change, and a late reply never wins. The draft is
 * mirrored to sessionStorage (per company and user) so an accidental reload
 * keeps it; it is cleared on a successful Send and on "Add another person".
 */
import { Component, onMounted, onWillStart, onWillUnmount, useExternalListener, useState, useEffect } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { router } from "@web/core/browser/router";
import { HubBackChip, hubBack, goBack } from "@pb_hub/js/hub_nav";
import { GuidedStudio, useGuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { MODEL, ACTION_XMLID, icon, errorText, isAccessError, firstName, fmtDay, money, deepClone,
         weekNameOf, siteNameOf, ownMissingOf, docGapsOf, docTallyOf, docItemsOf, docChoiceOf } from "./studio_util";
import { StepWho } from "./step_who";
import { StepRole } from "./step_role";
import { StepPay } from "./step_pay";
import { StepSoon } from "./step_soon";
import { StepSched } from "./step_sched";
import { StepWelcome } from "./step_welcome";
import { StepDocs } from "./step_docs";
import { StepCheck } from "./step_check";
import { RecordPanel } from "./record_panel";

const STEP_KEYS = ["who", "role", "pay", "sched", "docs", "welcome", "check"];
const SOON = [];
/** The toast's close button as before: a 14 px cross with a "Close" tooltip. */
const TOAST_CLOSE = { size: 14, title: true };
const EMPLOYEES = { label: _t("People"), xmlid: "pb_people_hub.action_pb_people_hub", lens: "employees", context: {} };
const JOINERS_XMLID = "pb_onboarding.action_pb_onboarding_board";
const SETUP_XMLID = "pb_workforce_setup.action_setup_studio";

/**
 * P2: every draft key added since P1, declared ONCE — its blank value and how
 * it is sent (`null` = kept on the screen only). The server lists the same
 * keys in `DRAFT_KEYS` (studio.py); one table per language is as far as a
 * single declaration goes.
 */
const P2_KEYS = {
    type_id: [false, (d) => d.type_id || false],
    week_id: [false, (d) => d.week_id || false],
    late_group: ["worker", (d) => d.late_group || "worker"],
    clock_on: [false, (d) => Boolean(d.clock_on)],
    clock_code: ["", (d) => (d.clock_on ? String(d.clock_code || "").trim() : "")],
    login_mode: ["", (d) => d.login_mode || ""],
    buddy_id: [false, (d) => (d.open_case !== false ? d.buddy_id || false : false)],
    buddy_name: ["", null],
    equipment: [null, (d) => (d.open_case !== false && Array.isArray(d.equipment) ? [...d.equipment] : null)],
    letter: [true, (d) => d.letter !== false],
    open_case: [true, (d) => d.open_case !== false],
    sg_offer: [{}, (d) => ({ ...(d.sg_offer || {}) })],
    own: [{}, (d) => ({ ...(d.own || {}) })],
    // P3a — step 5: the answer per item, what was typed, and the names and
    // dates of the files (their content lives in `nh.files`, memory only)
    items: [{}, (d) => ({ ...(d.items || {}) })],
    have: [{}, (d) => ({ ...(d.have || {}) })],
    file_meta: [{}, null],
    // P3b — step 5's reminders switch
    remind: [true, (d) => d.remind !== false],
    // P4 — the signed offer brought across from Hiring
    offer_id: [false, (d) => d.offer_id || false],
    // P5a — the date the identity card from Hiring is valid until (optional)
    hiring_valid_until: ["", (d) => (d.offer_id ? String(d.hiring_valid_until || "") : "")],
};
/** P4: changing one of these works the payslip example out again (500 ms
 *  after the last change). */
const EXAMPLE_INPUTS = ["sg_offer", "name", "date_start", "department_id", "job_id", "job_title", "payroll_country", "country_id",
    "wage", "contract_kind", "date_end", "usual", "type_id", "scheme_id", "advance_scheme_id"];
const EXAMPLE_MS = 500;
/** PSCHEME P1 E.3 — the advance choice as the server reads it: null (the
 *  default: the one paired advance), false (switched off) or an id. */
function advanceArg(d) {
    const v = d.advance_scheme_id;
    return v === undefined || v === null || v === "" ? null : (v || false);
}
/** P8: the Mapping screen ("Who is paid by what" is its scheme board). */
const MAPPING_XMLID = "pb_formula_studio.action_pb_mapping_studio";
const EXAMPLE_RETRY_MS = 600;
const EXAMPLE_TRIES = 8;
/** Changing one of these re-builds step 6's options and its timeline. */
const WELCOME_INPUTS = ["name", "date_start", "work_email", "personal", "department_id", "payroll_country", "parent_id",
    "country_id", "contract_kind", "trial_on", "clock_on", "clock_code", "login_mode", "buddy_id",
    "equipment", "open_case"];

function stepList() {
    return [
        { key: "who", n: 1, req: true, group: "required", title: _t("Who is joining"), next: _t("Next: role and place") },
        { key: "role", n: 2, req: true, group: "required", title: _t("Role and place"), next: _t("Next: contract and pay") },
        { key: "pay", n: 3, req: true, group: "required", title: _t("Contract and pay"), next: _t("Next: schedule and time off") },
        { key: "sched", n: 4, group: "optional", title: _t("Schedule and time off"), next: _t("Next: details and documents") },
        { key: "docs", n: 5, group: "optional", title: _t("Details and documents"), next: _t("Next: welcome and first day") },
        { key: "welcome", n: 6, group: "optional", title: _t("Welcome and first day"), next: _t("Next: check and add") },
        { key: "check", n: 7, group: "finish", title: _t("Check and add"), next: "" },
    ];
}

function blankDraft(today) {
    return {
        name: "", date_start: today || "", work_email: "", personal: "",
        department_id: false, job_id: false, job_title: "", newJob: false,
        payroll_country: "", parent_id: false, parent_name: "", work_location_id: false,
        country_id: false, wage: null, contract_kind: "permanent", date_end: "", trial_on: true,
        usual: {}, pb_scale_pin_reason: "", fill_job_id: false,
        scheme_id: false,       // P8: the pay scheme picked by hand (several for the country)
        advance_scheme_id: null, // PSCHEME P1 E.3: null = the default, false = none, an id
        ...Object.fromEntries(Object.entries(P2_KEYS).map(([k, [blank]]) => [k, deepClone(blank)])),
    };
}

export class NewHireStudio extends Component {
    static template = "pb_new_hire.Studio";
    static components = { GuidedStudio, HubBackChip, StepWho, StepRole, StepPay, StepSoon, StepSched, StepDocs, StepWelcome, StepCheck, RecordPanel };
    static props = { "*": true };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.icon = icon;
        this.steps = stepList();
        this.back = hubBack(this.props);
        const asked = this.initialStep();
        this.nh = useState({
            loading: true, error: "", denied: "", data: null,
            step: asked || "who", moving: false,
            draft: blankDraft(""),
            auto: {},           // field -> true while it holds the team's suggestion
            touched: {},        // field -> true once the person chose it (never overwritten)
            seen: { who: true },
            fieldErr: {},       // field -> sentence (from Send, or a quick check)
            decides: null, decidesBusy: false,
            teamScheme: null,
            places: null,       // P7: step 2's lists for the Country of work (`places()`)
            placeNotice: null,  // P7: "Team cleared — …" with Undo
            countryWhy: "",     // P7: where the starting country came from
            paySchemeId: 0, payAnswer: null, payTries: {}, fromOffer: {},
            hint: null,
            dup: null,
            cats: null,         // step 3: contract categories
            sched: null,        // step 4: schedule_options()
            clockCheck: null,   // step 4: check_clock()
            welcome: null,      // step 6: welcome_options() (and its timeline)
            docs: null,         // step 5: details_options()
            files: {},          // step 5: {item key: {name, mime, size, data}} — memory only
            source: "type",     // P4: step 1's tile — type | hire
            offers: null,       // P4: hiring_offers() rows
            offersBusy: false,
            offer: null,        // P4: the offer brought across (its row)
            example: null,      // P4: the payslip example's last answer
            exampleBusy: false, // P4: a newer answer is being worked out
            sending: false, result: null, refusal: null,
        });
        this.seq = {};
        this.timers = {};
        const studio = this;
        this.api = {
            get nh() { return studio.nh; },
            set: (key, value, opts) => this.set(key, value, opts),
            patch: (values, opts) => this.patch(values, opts),
            go: (key, field) => this.go(key, field),
            next: () => this.next(),
            pickTeam: (id) => this.pickTeam(id),
            pickCountry: (code) => this.pickCountry(code),
            undoPlace: () => this.undoPlace(),
            pickScheme: (id) => this.pickScheme(id),
            pickAdvance: (id) => this.pickAdvance(id),
            openMapping: (focus) => this.openMapping(focus),
            setUsual: (code, amount) => this.setUsual(code, amount),
            acceptPay: (answer) => this.acceptPay(answer),
            findPeople: (q) => this.orm.call(MODEL, "find_people", [q, 20]),
            findBuddies: (q) => this.orm.call(MODEL, "find_buddies", [q, 12]),
            setOwn: (name, value) => this.setOwn(name, value),
            initEquipment: () => this.initEquipment(),
            openWorkforceSetup: () => this.openWorkforceSetup(),
            seeJoiners: () => this.seeJoiners(),
            orm: this.orm,
            // P3b — the welcome link of an added person
            inviteCard: (employeeId) => this.orm.call("pb.new.hire.invite", "card", [employeeId]),
            copyLink: (employeeId) => this.orm.call("pb.new.hire.invite", "copy_link", [employeeId]),
            setChoice: (key, choice) => this.setChoices({ [key]: choice }),
            setChoices: (map) => this.setChoices(map),
            setHave: (name, value) => this.setHave(name, value),
            setFile: (key, file) => this.setFile(key, file),
            setFileDate: (key, which, value) => this.setFileDate(key, which, value),
            refreshDocs: () => this.refreshDocs(),
            refreshDecides: () => this.refreshDecides(),
            send: () => this.send(),
            withdraw: () => this.withdraw(),
            again: () => this.again(),
            openRecord: () => this.openRecord(),
            backToEmployees: () => this.backToEmployees(),
            toast: (msg, opts) => this.toast(msg, opts),
            status: (key) => this.status(key),
            stepMeta: (key) => this.steps.find((s) => s.key === key),
            get ready() { return studio.ready; },
            get sendable() { return studio.sendable; },
            get currency() { return studio.currency; },
            get first() { return studio.first; },
            get teamName() { return studio.teamName; },
            get jobName() { return studio.jobName; },
            get countryName() { return studio.countryName; },
            get scaleFound() { return studio.scaleFound; },
            get sendFiles() { return studio.sendFiles; },
            get exampleReady() { return studio.exampleReady; },
            get singaporeProfile() { return studio.singaporeProfile; },
            get payTaxStatus() { return studio.payTaxStatus; },
            // P4 — step 1's tiles
            setSource: (src) => this.setSource(src),
            loadOffers: () => this.loadOffers(),
            bringAcross: (id) => this.bringAcross(id),
            dropOffer: () => this.dropOffer(),
            manyAtOnce: () => this.manyAtOnce(),
        };
        // SHELLMOVE P2: the shared shell draws the chrome and owns the current
        // step, Ctrl/Cmd+Enter, Alt+arrows, the dialog and the toast. Add
        // employee keeps its own status, `nh.seen` ("seen on arrival"), the
        // stored draft and the URL rule; `nh.step` mirrors the shell's step in
        // the same tick (`onSelect`).
        this.studio = useGuidedStudio({
            steps: this.steps,
            status: (key) => this.status(key),
            initialStep: () => asked,
            scroll: "smooth",
            capture: true,
            onSelect: (key, from) => this.onStepSelect(key, from),
            primary: () => this.primary(),
            beforeLeave: (opts) => this.beforeLeave(opts),
            dirty: () => false,
            inactive: () => this.keysOff(),
        });
        this.nh.step = this.studio.state.step;
        this.toastClose = TOAST_CLOSE;
        if (asked) {
            this.props.updateActionState?.({ step: this.nh.step });
        }
        onWillStart(() => this.load());
        onMounted(() => this.askPrefill().then(() => this.openOfferDoor()));

        // Enter moves to the next field (the shell takes Ctrl/Cmd+Enter)
        useExternalListener(window, "keydown", (ev) => this.onKey(ev), { capture: true });
        // first run (mount): the first empty field; after Send (or Withdraw)
        // the new heading. A step change is focused by the shell.
        useEffect((turn) => {
            const moved = turn !== this.focusTurn;
            this.focusTurn = turn;
            if (!this.mounted) {
                this.mounted = true;
                this.focusHeading(false);
            } else if (!moved) {
                this.focusHeading(true);
            }
        }, () => [this.studio.state.turn, !!this.nh.result]);
        onWillUnmount(() => {
            Object.values(this.timers).forEach((t) => clearTimeout(t));
        });
    }

    // ------------------------------------------------------------ the URL
    initialStep() {
        const cur = router.current || {};
        const mine = [this.props.action?.id, this.props.action?.xml_id, this.props.action?.path, ACTION_XMLID]
            .filter(Boolean).map(String);
        if (cur.step && STEP_KEYS.includes(cur.step) && mine.includes(String(cur.action))) {
            return cur.step;
        }
        const ctx = this.props.action?.context || {};
        return STEP_KEYS.includes(ctx.pb_nh_step) ? ctx.pb_nh_step : null;
    }

    get prefill() {
        const a = this.props.action || {};
        return (a.params && a.params.prefill) || (a.context && a.context.pb_nh_prefill) || null;
    }
    /** P4: Hiring's "Confirm they joined" opens the studio with its offer. */
    get offerDoor() {
        const a = this.props.action || {};
        const id = (a.params && a.params.offer_id) || (a.context && a.context.pb_nh_offer_id);
        return Number(id) || 0;
    }

    // ------------------------------------------------------------ storage
    get storeKey() {
        const d = this.nh.data;
        return d ? `pb_nh_draft:${d.company.id}:${d.user.id}` : "";
    }
    persist() {
        if (!this.storeKey || this.nh.result) {
            return;
        }
        try {
            const nh = this.nh;
            sessionStorage.setItem(this.storeKey, JSON.stringify({
                draft: nh.draft, auto: nh.auto, touched: nh.touched, seen: nh.seen, step: nh.step,
                fromOffer: nh.fromOffer,
            }));
        } catch {
            // private window or blocked storage: the draft simply lives in memory
        }
    }
    readStore() {
        try {
            const raw = sessionStorage.getItem(this.storeKey);
            return raw ? JSON.parse(raw) : null;
        } catch {
            return null;
        }
    }
    clearStore() {
        try {
            sessionStorage.removeItem(this.storeKey);
        } catch {
            // nothing kept, nothing to clear
        }
    }
    /** P7 §1.2: the Country of work this user last picked, in this browser
     *  session (it survives "Add another person" and a new hire). */
    get countryKey() {
        const d = this.nh.data;
        return d ? `pb_nh_country:${d.company.id}:${d.user.id}` : "";
    }
    lastCountry() {
        try {
            return this.countryKey ? sessionStorage.getItem(this.countryKey) || "" : "";
        } catch {
            return "";
        }
    }
    keepCountry(code) {
        try {
            if (this.countryKey && code) {
                sessionStorage.setItem(this.countryKey, code);
            }
        } catch {
            // private window: the company's usual country next time
        }
    }

    // ------------------------------------------------------------ data
    async load() {
        const nh = this.nh;
        nh.loading = true;
        nh.error = "";
        nh.denied = "";
        try {
            const data = await this.orm.call(MODEL, "load", [this.prefill || false]);
            nh.data = data;
            nh.places = data.places || null;
            let draft = Object.assign(blankDraft(data.today), data.draft || {});
            let kept = this.readStore();
            if (this.prefill && kept && kept.draft && String(kept.draft.name || "").trim()) {
                // P2 (fix c): an unsent hire is never replaced without asking.
                // Carry on is the safe answer, so the kept hire shows first;
                // the question is asked once the screen is up (onMounted).
                this.prefillChoice = { data: deepClone(data.draft || {}), name: String(kept.draft.name).trim(),
                                       role: this.prefillRole(data) };
                draft = blankDraft(data.today);
                data.draft = { date_start: data.today, payroll_country: (data.draft || {}).payroll_country || "" };
            } else if (this.prefill) {
                kept = null;
                this.clearStore();
            }
            if (kept && kept.draft && kept.draft.name !== undefined) {
                Object.assign(draft, kept.draft);
                nh.fromOffer = draft.offer_id ? kept.fromOffer || {} : {};
                nh.auto = kept.auto || {};
                nh.touched = kept.touched || {};
                nh.seen = kept.seen || { who: true };
                if (!this.initialStep() && STEP_KEYS.includes(kept.step)) {
                    this.syncStep(kept.step);
                }
                if (draft.name && !this.prefillChoice) {
                    this.toast(_t("Your unsent hire was kept, so you can carry on where you left off."), {
                        kind: "info",
                        action: { label: _t("Start again"), run: () => this.again(true) },
                    });
                }
            }
            if (!kept || !kept.draft || kept.draft.name === undefined) {
                // P7 §1.2: the starting country — the user's last pick in this
                // browser session wins over the company's usual one (never over
                // the country of a team the org chart sent)
                const why = (data.default_country || {}).why || "";
                const last = this.lastCountry();
                if (last && !(data.draft || {}).department_id
                        && (data.countries || []).some((c) => c.code === last)) {
                    draft.payroll_country = last;
                    nh.countryWhy = last === (data.draft || {}).payroll_country ? why : "last";
                } else {
                    nh.countryWhy = why;
                }
                if (draft.payroll_country) {
                    nh.auto.payroll_country = true;
                }
            }
            nh.draft = draft;
            if (!kept) {
                // what the org chart sent is the person's choice, never overwritten
                for (const k of ["department_id", "job_id", "job_title", "parent_id"]) {
                    if ((data.draft || {})[k]) {
                        nh.touched[k] = true;
                    }
                }
            }
            if (draft.payroll_country && (!nh.places || nh.places.country !== draft.payroll_country)) {
                this.refreshPlaces();
            }
            if (!nh.step || nh.step === "who") {
                this.focusAfter = draft.name ? null : "name";
            }
            if (draft.department_id && !kept) {
                // the org chart sent a team: suggest from it as a pick would
                await this.pickTeam(draft.department_id, { initial: true });
            } else {
                this.refreshAll();
            }
            this.refreshCats();
            this.refreshSched();
            this.checkClock();
            this.refreshDocs();
            if (draft.offer_id && !this.offerDoor) {
                nh.source = "hire";
                this.restoreOffer(draft.offer_id);
            }
        } catch (e) {
            if (isAccessError(e)) {
                nh.denied = errorText(e);
            } else {
                nh.error = errorText(e);
            }
        } finally {
            nh.loading = false;
        }
    }

    retry() {
        this.nh.data = null;
        this.load();
    }

    /** Ask the server again, and let only the newest reply land. */
    async ask(key, method, args, apply) {
        const seq = (this.seq[key] = (this.seq[key] || 0) + 1);
        try {
            const res = await this.orm.silent.call(MODEL, method, args);
            if (seq === this.seq[key]) {
                apply(res);
            }
        } catch (e) {
            if (seq === this.seq[key]) {
                apply(null, e);
            }
        }
    }
    later(key, ms, fn) {
        clearTimeout(this.timers[key]);
        this.timers[key] = setTimeout(fn, ms);
    }

    refreshAll() {
        this.refreshDecides();
        this.refreshHint();
        this.checkPerson();
        this.refreshWelcome();
        this.refreshExample(0);
    }

    // ------------------------------------------------------------ P4: the payslip example
    /** Name, team, country of work and a wage (typed, or the pay scale's). */
    get exampleReady() {
        const d = this.nh.draft;
        return Boolean(String(d.name || "").trim() && d.date_start && d.department_id && d.payroll_country
            && this.headlineReady
            && (d.contract_kind !== "fixed" || (d.date_end && d.date_end > d.date_start)));
    }
    get payTaxStatus() {
        const d = this.nh.draft;
        return d.payroll_country === "ID" && d.items?.tax_status === "have" ? d.have?.pb_id_ptkp_status || "" : "";
    }
    get singaporeProfile() {
        const d = this.nh.draft;
        return { ...d.sg_offer, birthday: d.have?.birthday || "",
            fund: d.items?.tax_fund === "have" ? d.have?.pb_sg_shg_fund || "" : "" };
    }
    get exampleDraft() {
        const s = this.sendDraft;
        const keys = ["name", "date_start", "department_id", "job_id", "job_title", "payroll_country", "country_id",
            "wage", "contract_kind", "date_end", "trial_on", "usual", "type_id", "late_group", "work_location_id",
            "pb_scale_pin_reason", "scheme_id", "advance_scheme_id"];
        const draft = Object.fromEntries(keys.map((k) => [k, s[k]]));
        if (s.payroll_country === "ID") draft.preview_ptkp = this.payTaxStatus;
        if (s.payroll_country === "SG") draft.sg_offer = this.singaporeProfile;
        return draft;
    }
    /** Ask again 500 ms after the last change. ONE request at a time from
     *  this screen: a change made while one is on its way is sent when it
     *  comes back, and an answer for a draft that has changed since is never
     *  shown (the old numbers stay, dimmed, until the right ones land). A
     *  "busy" answer (somebody else's example holds the calendar lock) is
     *  retried quietly. */
    refreshExample(delay = EXAMPLE_MS) {
        const nh = this.nh;
        clearTimeout(this.timers.example);
        if (!this.exampleReady) {
            this.exampleToken = (this.exampleToken || 0) + 1;   // drop a reply in flight
            this.exampleKey = "";
            nh.example = null;
            nh.exampleBusy = false;
            return;
        }
        nh.exampleBusy = true;
        this.later("example", delay, () => this.runExample(1));
    }
    async runExample(tries) {
        const nh = this.nh;
        if (this.exampleInFlight) {
            this.examplePending = true;
            return;
        }
        if (!this.exampleReady) {
            return;
        }
        const draft = this.exampleDraft;
        const key = JSON.stringify(draft);
        if (key === this.exampleKey && nh.example && tries === 1) {
            nh.exampleBusy = false;                             // nothing changed
            return;
        }
        const token = (this.exampleToken = (this.exampleToken || 0) + 1);
        this.exampleInFlight = true;
        this.examplePending = false;
        let res = null;
        let err = null;
        try {
            res = await this.orm.silent.call(MODEL, "payslip_example", [draft]);
        } catch (e) {
            err = e;
        }
        this.exampleInFlight = false;
        if (token !== this.exampleToken) {
            return;                                             // started again meanwhile
        }
        if (this.examplePending || key !== JSON.stringify(this.exampleDraft)) {
            this.examplePending = false;
            return this.runExample(1);                          // the draft moved on
        }
        if (res && res.busy && tries < EXAMPLE_TRIES) {
            this.later("example", EXAMPLE_RETRY_MS, () => this.runExample(tries + 1));
            return;
        }
        this.exampleKey = key;
        nh.exampleBusy = false;
        nh.example = err ? { ok: false, reason: errorText(err), fix: _t("The hire is not affected. Try again in a moment.") }
            : (res && res.busy ? { ok: false, reason: _t("The example is busy for a moment."),
                                   fix: _t("Change any answer to try again.") } : res);
    }

    // ------------------------------------------------------------ P4: From Hiring
    setSource(src) {
        const nh = this.nh;
        nh.source = src === "hire" ? "hire" : "type";
        if (nh.source === "hire" && nh.offers === null) {
            this.loadOffers();
        }
    }
    async loadOffers() {
        const nh = this.nh;
        nh.offersBusy = true;
        try {
            const res = await this.orm.call(MODEL, "hiring_offers", []);
            nh.offers = (res && res.rows) || [];
            if (nh.data && nh.data.hiring) {
                nh.data.hiring.count = nh.offers.length;
            }
        } catch (e) {
            nh.offers = [];
            this.toast(errorText(e), { kind: "error" });
        } finally {
            nh.offersBusy = false;
        }
        return nh.offers;
    }
    /** After a reload: the offer row of a draft that was brought across. */
    async restoreOffer(id) {
        const rows = await this.loadOffers();
        const row = rows.find((r) => r.offer_id === id);
        if (row) {
            this.nh.offer = row;
        } else {
            this.patch({ offer_id: false });
            this.toast(_t("The offer you brought across is no longer waiting to join, so it was let go. The rest is kept."), { kind: "info" });
        }
    }
    /** "Bring across": the offer fills the draft as if the person typed it
     *  (touched — never overwritten by a team's suggestion). */
    async bringAcross(id) {
        const nh = this.nh;
        let res;
        try {
            res = await this.orm.call(MODEL, "offer_draft", [id]);
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
            return false;
        }
        if (!res || !res.ok) {
            this.toast((res && res.message) || _t("That offer could not be brought across."), { kind: "error" });
            this.loadOffers();
            return false;
        }
        const take = { ...res.draft };
        const name = take.parent_name;
        delete take.parent_name;
        const buddyName = take.buddy_name;
        delete take.buddy_name;
        if (!("wage" in take)) {
            take.wage = null;
        }
        this.setSource("hire");
        nh.offer = res.offer;
        this.applyOfferPay(take);
        this.patch(take);
        if (name) {
            nh.draft.parent_name = name;
        }
        if (buddyName) {
            nh.draft.buddy_name = buddyName;
        }
        this.persist();
        if (take.department_id) {
            await this.pickTeam(take.department_id, { initial: true });
        }
        this.toast(res.wage_note || _t("%s was brought across from Hiring. Check each step, then send.", res.offer.name),
                   { kind: res.wage_note ? "info" : "ok" });
        return true;
    }
    applyOfferPay(draft) {
        this.nh.fromOffer = draft.from_offer || {};
        delete draft.from_offer;
        if (draft.scheme_id) {
            this.nh.paySchemeId = draft.scheme_id;
            this.nh.payAnswer = null;
            this.nh.payTries = {};
        }
    }
    dropOffer() {
        this.nh.fromOffer = {};
        this.nh.offer = null;
        this.patch({ offer_id: false });
    }
    /** The Hiring door: bring its offer across once the screen is up. */
    async openOfferDoor() {
        const id = this.offerDoor;
        if (!id || this.offerDoorDone || !this.nh.data) {
            return;
        }
        this.offerDoorDone = true;
        const kept = String(this.nh.draft.name || "").trim();
        if (kept && this.nh.draft.offer_id !== id) {
            const start = await this.ask_({
                title: _t("Carry on with %s?", kept),
                body: _t("You have an unsent hire for %s. Carry on with it, or start the person from Hiring instead.", kept),
                ok: _t("Start from Hiring"),
                cancel: _t("Carry on with %s", kept),
            });
            if (!start) {
                return;
            }
            this.again();
        }
        if (this.nh.draft.offer_id !== id) {
            await this.bringAcross(id);
        }
        this.setSource("hire");
    }
    async manyAtOnce() {
        try {
            const res = await this.orm.call(MODEL, "many_at_once", []);
            if (!res.ok) {
                this.toast(res.message, { kind: "info", ms: 10000 });
                return;
            }
            await this.action.doAction(res.action, { additionalContext: res.context || {} });
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
        }
    }

    /** P2 (fix c): the org chart sent a new role while an unsent hire was
     *  kept. Ask; "Carry on" (the safe answer, Esc) keeps what is there. */
    async askPrefill() {
        const choice = this.prefillChoice;
        if (!choice) {
            return;
        }
        this.prefillChoice = null;
        const start = await this.ask_({
            title: _t("Carry on with %s?", choice.name),
            body: _t("You have an unsent hire for %(name)s. Carry on with it, or start %(role)s from the org chart instead.",
                     { name: choice.name, role: choice.role }),
            ok: _t("Start %s", choice.role),
            cancel: _t("Carry on with %s", choice.name),
        });
        if (!start) {
            return;
        }
        const nh = this.nh;
        this.clearStore();
        nh.auto = {};
        nh.touched = {};
        nh.seen = { who: true };
        nh.fieldErr = {};
        nh.decides = null;
        nh.paySchemeId = 0;
        nh.payAnswer = null;
        nh.payTries = {};
        nh.fromOffer = {};
        nh.draft = Object.assign(blankDraft(nh.data.today), choice.data);
        for (const k of ["department_id", "job_id", "job_title", "parent_id"]) {
            if (choice.data[k]) {
                nh.touched[k] = true;
            }
        }
        nh.data.draft = choice.data;
        nh.placeNotice = null;
        if (nh.draft.payroll_country) {
            nh.auto.payroll_country = true;
            nh.countryWhy = nh.draft.department_id ? "team" : "";
        }
        this.refreshPlaces();
        if (nh.step !== "who") {
            this.go("who", "name");
        } else {
            this.focusAfter = "name";
            this.focusHeading(false);
        }
        if (nh.draft.department_id) {
            await this.pickTeam(nh.draft.department_id, { initial: true });
        } else {
            this.refreshAll();
        }
        this.refreshCats();
        this.refreshSched();
        this.refreshDocs();
    }

    /** The org chart's role, in words, for the "carry on?" question. */
    prefillRole(data) {
        const pre = this.prefill || {};
        const job = (data.jobs || []).find((j) => j.id === pre.job_id);
        const team = (data.teams || []).find((t) => t.id === pre.department_id);
        return (job && job.name) || pre.job_title || (team && team.name) || _t("the new role");
    }

    // ------------------------------------------------------------ P2: steps 3, 4, 6
    refreshCats() {
        const d = this.nh.draft;
        if (!d.payroll_country) {
            this.nh.cats = null;
            return;
        }
        return this.ask("cats", "contract_categories", [d.payroll_country, d.contract_kind], (rows) => {
            const cats = rows || [];
            this.nh.cats = cats;
            if (!this.nh.touched.type_id || !cats.some((c) => c.id === this.nh.draft.type_id)) {
                const pick = cats.length === 1 ? cats[0] : cats.find((c) => c.suggested);
                this.patch({ type_id: pick ? pick.id : false }, { auto: true });
            }
        });
    }

    refreshSched() {
        const d = this.nh.draft;
        return this.ask("sched", "schedule_options", [d.department_id || false, d.payroll_country || false,
                                                       d.date_start || false, d.name || ""], (res) => {
            if (!res) {
                return;
            }
            const nh = this.nh;
            nh.sched = res;
            const take = {};
            const weeks = res.weeks || [];
            if (!nh.touched.week_id || !weeks.some((w) => w.id === nh.draft.week_id)) {
                const team = weeks.find((w) => w.team_default);
                take.week_id = team ? team.id : false;
            }
            if (!nh.touched.clock_on) {
                take.clock_on = Boolean(res.clock && res.clock_usual);
            }
            this.patch(take, { auto: true });
        });
    }

    refreshWelcome() {
        this.later("welcome", 120, () => {
            const d = this.nh.draft;
            if (!d.department_id && !d.payroll_country) {
                return;
            }
            // a sign-in the screen picked by itself is re-picked by the server
            // (a work email typed later makes the invitation the default)
            const draft = { ...this.sendDraft, login_mode: this.nh.touched.login_mode ? d.login_mode : "" };
            return this.ask("welcome", "welcome_options", [draft], (res) => {
                if (!res) {
                    return;
                }
                const nh = this.nh;
                nh.welcome = res;
                const chosen = res.login && res.login.chosen;
                if (chosen && chosen !== nh.draft.login_mode
                        && (!nh.touched.login_mode || !res.login.modes.some((m) => m.key === nh.draft.login_mode && m.available))) {
                    this.patch({ login_mode: chosen }, { auto: true });
                }
                if (res.letter && !res.letter.available && nh.draft.letter !== false && !nh.touched.letter) {
                    nh.draft.letter = true;   // shown off, sent as "not available" by the server
                }
            });
        });
    }

    /** P3a: step 5's list for the country of work. */
    refreshDocs() {
        const d = this.nh.draft;
        if (!d.payroll_country) {
            this.nh.docs = null;
            return;
        }
        this.later("docs", 150, () => this.ask("docs", "details_options",
            [{ payroll_country: d.payroll_country, name: d.name || "", offer_id: d.offer_id || false }], (res) => {
                if (res) {
                    this.nh.docs = res;
                }
            }));
    }
    setChoices(map) {
        const items = { ...(this.nh.draft.items || {}) };
        for (const [key, choice] of Object.entries(map)) {
            items[key] = choice;
            delete this.nh.fieldErr[`doc-${key}`];
        }
        this.patch({ items });
    }
    setHave(name, value) {
        const have = { ...(this.nh.draft.have || {}) };
        if (value === "" || value === null || value === undefined) {
            delete have[name];
        } else {
            have[name] = value;
        }
        delete this.nh.fieldErr[`have-${name}`];
        this.patch({ have });
    }
    setFile(key, file) {
        const nh = this.nh;
        const meta = { ...(nh.draft.file_meta || {}) };
        if (file) {
            nh.files[key] = file;
            meta[key] = { ...(meta[key] || {}), name: file.name, size: file.size };
        } else {
            // the dates typed for the paper stay; only the file goes
            delete nh.files[key];
            const { name, size, ...dates } = meta[key] || {};
            meta[key] = dates;
        }
        delete nh.fieldErr[`file-${key}`];
        this.patch({ file_meta: meta });
    }
    setFileDate(key, which, value) {
        const meta = { ...(this.nh.draft.file_meta || {}) };
        meta[key] = { ...(meta[key] || {}), [which]: value || "" };
        delete this.nh.fieldErr[`file-${key}`];
        this.patch({ file_meta: meta });
    }
    /** The files of rows answered "I have it", as `send` takes them. */
    get sendFiles() {
        const nh = this.nh;
        const out = [];
        for (const item of docItemsOf(nh)) {
            const f = nh.files[item.key];
            if (!item.upload || !f || docChoiceOf(nh, item) !== "have") {
                continue;
            }
            const meta = (nh.draft.file_meta || {})[item.key] || {};
            out.push({ key: item.key, name: f.name, mime: f.mime, data: f.data,
                       issue_date: meta.issue_date || false, expiry_date: meta.expiry_date || false });
        }
        return out;
    }
    get docGaps() { return docGapsOf(this.nh); }

    checkClock() {
        const d = this.nh.draft;
        const code = String(d.clock_code || "").trim();
        if (!d.clock_on || !code) {
            this.nh.clockCheck = null;
            return;
        }
        this.later("clock", 350, () => this.ask("clock", "check_clock", [code], (res) => {
            this.nh.clockCheck = res || null;
        }));
    }

    /** The first time step 6 shows, the chips stand for what will be asked:
     *  the categories every joiner gets. */
    initEquipment() {
        const nh = this.nh;
        if (nh.step !== "welcome" || nh.draft.equipment !== null || !nh.welcome) {
            return;
        }
        const usual = (nh.welcome.equipment || []).filter((c) => c.usual).map((c) => c.id);
        this.patch({ equipment: usual }, { auto: true });
    }

    setOwn(name, value) {
        const own = { ...(this.nh.draft.own || {}) };
        if (value === "" || value === null || value === undefined) {
            delete own[name];
        } else {
            own[name] = value;
        }
        delete this.nh.fieldErr[`own-${name}`];
        this.patch({ own });
    }

    /** Required own fields of this country still empty (they block Send). */
    get ownMissing() { return ownMissingOf(this.nh); }
    get weekName() { return weekNameOf(this.nh); }
    async openWorkforceSetup() {
        try {
            await this.action.doAction(SETUP_XMLID);
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
        }
    }
    /** P8: Mapping's "Who is paid by what" board, with a drawer open
     *  ("country": Suggest who pays each team). */
    async openMapping(focus = "country") {
        try {
            await this.action.doAction(MAPPING_XMLID, {
                additionalContext: { pb_focus: `scheme:${focus}` },
            });
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
        }
    }
    async seeJoiners() {
        try {
            await this.action.doAction(JOINERS_XMLID);
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
        }
    }

    refreshDecides() {
        const d = this.nh.draft;
        if (!d.department_id && !d.payroll_country) {
            this.nh.decides = null;
            return;
        }
        this.nh.decidesBusy = true;
        // P7: `places()` answers "What this decides" too; only the newest of
        // the two kinds of request may land
        const gen = (this.decGen = (this.decGen || 0) + 1);
        return this.ask("decides", "decides", [d.department_id || false, d.payroll_country || false,
                                                 d.date_start || false, d.contract_kind,
                                                 d.scheme_id || false, d.job_id || false,
                                                 advanceArg(d), d.name || false], (res, err) => {
            if (gen !== this.decGen) {
                return;
            }
            this.nh.decidesBusy = false;
            if (err) {
                this.toast(errorText(err), { kind: "error" });
                return;
            }
            this.nh.decides = res;
            const scheme = res && res.scheme;
            this.syncPayScheme(scheme ? scheme.id : 0);
        });
    }

    /** P7: step 2's lists for the Country of work, and "What this decides",
     *  in ONE call. `change`: the person just changed the country — a team
     *  of another country is cleared (with Undo), never kept silently. */
    refreshPlaces({ change = false } = {}) {
        const nh = this.nh;
        const d = nh.draft;
        if (!d.payroll_country) {
            nh.places = null;
            this.refreshDecides();
            return;
        }
        const team = d.department_id || false;
        const gen = (this.decGen = (this.decGen || 0) + 1);
        nh.decidesBusy = true;
        return this.ask("places", "places", [d.payroll_country, team, d.job_id || false,
                                               d.date_start || false, d.contract_kind, change,
                                               d.scheme_id || false, advanceArg(d), d.name || false], (res, err) => {
            if (err || !res) {
                if (gen === this.decGen) {
                    nh.decidesBusy = false;
                }
                if (err) {
                    this.toast(errorText(err), { kind: "error" });
                }
                return;
            }
            nh.places = res;
            if (change && team && res.team_fits === false && nh.draft.department_id === team) {
                const undo = { department_id: team, job_id: nh.draft.job_id || false,
                               job_title: nh.draft.job_title || "", newJob: Boolean(nh.draft.newJob) };
                const take = { department_id: false };
                if (res.job_fits === false) {
                    take.job_id = false;
                }
                nh.placeNotice = { text: res.team_reason, undo, cleared_job: res.job_fits === false };
                nh.teamScheme = null;
                this.patch(take, { decided: true });
            }
            if (gen === this.decGen) {
                nh.decidesBusy = false;
                nh.decides = res.decides || null;
                const scheme = res.decides && res.decides.scheme;
                this.syncPayScheme(scheme ? scheme.id : 0);
            }
        });
    }
    /** The person picks the Country of work (it leads step 2). */
    pickCountry(code) {
        const nh = this.nh;
        nh.placeNotice = null;
        nh.countryWhy = "";
        if (code) {
            this.keepCountry(code);
        }
        // P8: a scheme picked by hand belongs to the old country
        this.patch({ payroll_country: code || "", scheme_id: false, advance_scheme_id: null });
    }
    /** "Undo": the team (and job) the country change cleared come back; the
     *  mismatch warning then says what to do. */
    undoPlace() {
        const notice = this.nh.placeNotice;
        if (!notice) {
            return;
        }
        this.nh.placeNotice = null;
        this.patch(notice.undo);
        this.pickTeam(notice.undo.department_id, { initial: true, keepCountry: true });
    }

    async syncPayScheme(configId) {
        const nh = this.nh;
        if (configId === nh.paySchemeId) return;
        if (nh.paySchemeId) {
            nh.draft.usual = {};
            nh.payTries = {};
            nh.fromOffer = {};
        }
        nh.paySchemeId = configId;
        nh.payAnswer = null;
        if (!configId || nh.step === "pay") return;
        const d = nh.draft;
        try {
            const answer = await this.orm.call("pb.pay.builder", "work_out", ["studio",
                { scheme_id: configId, country:d.payroll_country, date_start:d.date_start, name:d.name },
                { ...d.usual, wage:d.wage, ptkp:this.payTaxStatus, sg_offer:this.singaporeProfile }]);
            if (nh.paySchemeId === configId && !nh.payAnswer && answer.ok) this.acceptPay(answer);
        } catch { /* The pay step has a retry door. */ }
    }
    acceptPay(answer) {
        if ((answer.scheme?.id || 0) !== this.nh.paySchemeId) return;
        const wasReady = this.exampleReady;
        this.nh.payAnswer = answer;
        if (!wasReady && this.exampleReady) this.refreshExample();
    }
    get headlineReady() {
        const head = this.nh.payAnswer?.head;
        if (head && !head.is_wage) return (this.nh.draft.usual?.[head.code] ?? head.usual ?? 0) > 0;
        return (this.nh.draft.wage > 0 || this.scaleFound);
    }

    refreshHint() {
        const d = this.nh.draft;
        if (!d.job_id) {
            this.nh.hint = null;
            return;
        }
        return this.ask("hint", "pay_hint", [d.job_id, d.date_start || false,
                                              d.wage === null ? false : d.wage, d.payroll_country || false],
            (res) => {
                const had = this.scaleFound;
                this.nh.hint = res || null;
                if (had !== this.scaleFound && !(this.nh.draft.wage > 0)) {
                    this.refreshExample();          // P4: the pay scale's wage arrived or left
                }
            });
    }

    checkPerson() {
        const d = this.nh.draft;
        if (String(d.name || "").trim().length < 3 && !d.work_email) {
            this.nh.dup = null;
            return;
        }
        this.later("dup", 400, () => this.ask("dup", "check_person", [d.name || "", d.work_email || ""],
            (res) => { this.nh.dup = res || null; }));
    }

    // ------------------------------------------------------------ editing
    set(key, value, opts = {}) {
        this.patch({ [key]: value }, opts);
    }

    patch(values, { auto = false, decided = false } = {}) {
        const nh = this.nh;
        const d = nh.draft;
        const changed = [];
        for (const [key, value] of Object.entries(values)) {
            if (d[key] !== value) {
                d[key] = value;
                changed.push(key);
            }
            if (auto) {
                if (value) {
                    nh.auto[key] = true;
                } else {
                    delete nh.auto[key];
                }
            } else {
                delete nh.auto[key];
                nh.touched[key] = true;
            }
            delete nh.fieldErr[key];
        }
        if (!changed.length) {
            return;
        }
        nh.refusal = null;
        this.persist();
        const has = (...keys) => keys.some((k) => changed.includes(k));
        if (has("payroll_country")) {
            // P7: the lists AND "What this decides" for the new country, in one call
            this.refreshPlaces({ change: !auto });
        } else if (!decided && has("department_id", "date_start", "contract_kind", "scheme_id", "job_id",
                                   "advance_scheme_id")) {
            this.refreshDecides();
        }
        if (has("job_id", "date_start", "payroll_country")) {
            this.refreshHint();
        } else if (has("wage")) {
            this.later("hint", 350, () => this.refreshHint());
        }
        if (has("name", "work_email")) {
            this.checkPerson();
        }
        if (has("payroll_country", "contract_kind")) {
            this.refreshCats();
        }
        if (has("department_id", "payroll_country", "date_start", "name")) {
            this.refreshSched();
        }
        if (has("payroll_country", "name", "offer_id")) {
            this.refreshDocs();
        }
        if (has("clock_on", "clock_code")) {
            this.checkClock();
        }
        if (has(...WELCOME_INPUTS)) {
            this.refreshWelcome();
        }
        if (has(...EXAMPLE_INPUTS) || (["ID","SG"].includes(nh.draft.payroll_country) && has("items", "have"))) {
            this.refreshExample();
        }
    }

    /** The hero moment: a team suggests its manager, site and country —
     *  only where the person has not typed their own — and the tiles of
     *  "What this decides" fill in. */
    async pickTeam(id, { initial = false, keepCountry = false } = {}) {
        const nh = this.nh;
        const d = nh.draft;
        if (!initial) {
            nh.placeNotice = null;
            this.patch({ department_id: id || false });
            // a job of another team no longer fits
            const job = (nh.data.jobs || []).find((j) => j.id === d.job_id);
            if (job && job.department_id && job.department_id !== id) {
                this.patch({ job_id: false });
            }
        }
        if (!id) {
            return;
        }
        const seq = (this.seq.team = (this.seq.team || 0) + 1);
        let res;
        try {
            res = await this.orm.silent.call(MODEL, "team_defaults", [id]);
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
            return;
        }
        if (seq !== this.seq.team || nh.draft.department_id !== id) {
            return;
        }
        nh.teamScheme = res.scheme || null;
        const take = {};
        if (!nh.touched.parent_id) {
            take.parent_id = res.manager_id || false;
            take.parent_name = res.manager_name || "";
        }
        if (!nh.touched.work_location_id) {
            take.work_location_id = res.site_id || false;
        }
        if (initial && !keepCountry && res.country_code && !nh.touched.payroll_country) {
            // P7 §1.7: a team SENT here (org chart, Hiring) brings its country;
            // a team picked by hand never moves it — the country leads
            take.payroll_country = res.country_code;
            nh.countryWhy = "team";
        }
        this.patch(take, { auto: true });
        delete nh.auto.parent_name;
        this.persist();
        this.refreshAll();
    }

    /** P8: the person picks one of the country's pay schemes by hand
     *  (several for the country). `false` goes back to the usual one. */
    pickScheme(id) {
        this.patch({ scheme_id: id || false, advance_scheme_id: null });
    }
    /** PSCHEME P1 E.3: the mid-month advance — false = none, an id = that one. */
    pickAdvance(id) {
        this.patch({ advance_scheme_id: id || false });
    }

    setUsual(code, amount) {
        const answer = this.nh.payAnswer;
        if (!answer?.typed_codes?.includes(code)) return;
        const row = [...answer.asks, ...answer.sections.flatMap(s => s.lines)].find(r => r.code === code);
        const usual = { ...this.nh.draft.usual };
        const usualAmount = row?.usual ?? (code === answer.head.code ? answer.head.usual : undefined);
        if (amount === null || amount === usualAmount) delete usual[code];
        else usual[code] = amount;
        delete this.nh.fromOffer[code];
        this.patch({ usual });
    }

    // ------------------------------------------------------------ the steps
    get data() { return this.nh.data; }
    get first() { return firstName(this.nh.draft.name) || _t("the new person"); }
    get team() { return (this.data?.teams || []).find((t) => t.id === this.nh.draft.department_id) || null; }
    get teamName() { return this.team ? this.team.name : ""; }
    get jobName() {
        const d = this.nh.draft;
        const job = (this.data?.jobs || []).find((j) => j.id === d.job_id);
        return job ? job.name : (d.job_title || "").trim();
    }
    get countryName() {
        const c = (this.data?.countries || []).find((x) => x.code === this.nh.draft.payroll_country);
        return c ? c.name : "";
    }
    get currency() {
        const dec = this.nh.decides;
        if (dec && dec.currency) {
            return dec.currency;
        }
        return (this.data?.currencies || {})[this.nh.draft.payroll_country] || null;
    }
    get scaleFound() {
        const s = this.nh.hint && this.nh.hint.scale;
        return Boolean(s && s.found && s.amount);
    }
    get whoReady() {
        const d = this.nh.draft;
        return Boolean(String(d.name || "").trim() && d.date_start);
    }
    get roleReady() {
        const d = this.nh.draft;
        return Boolean(d.department_id && d.payroll_country && (d.job_id || String(d.job_title || "").trim()));
    }
    /** P5b: step 2's rail line names only what is still missing (one whole sentence per case, so each translates). */
    get roleMissingText() {
        const d = this.nh.draft;
        const team = !d.department_id;
        const job = !(d.job_id || String(d.job_title || "").trim());
        const country = !d.payroll_country;
        if (team && job && country) {
            return _t("Country, team and job needed");
        }
        if (team && job) {
            return _t("Team and job needed");
        }
        if (team && country) {
            return _t("Country and team needed");
        }
        if (job && country) {
            return _t("Country and job needed");
        }
        if (team) {
            return _t("Team needed");
        }
        if (job) {
            return _t("Job needed");
        }
        return _t("Country needed");
    }
    get payReady() {
        const d = this.nh.draft;
        const wageOk = this.headlineReady;
        const endOk = d.contract_kind !== "fixed" || (d.date_end && d.date_end > d.date_start);
        return Boolean(wageOk && endOk);
    }
    get ready() { return this.whoReady && this.roleReady && this.payReady; }
    /** P2: required own fields block Send (not "Skip to the end"). */
    get sendable() { return this.ready && !this.ownMissing.length && !this.docGaps.length; }

    status(key) {
        const status = this.draftStatus(key);
        // Skipped optional steps can use defaults. A pending request can
        // still be withdrawn, so keep the person's real progress until added.
        if (this.nh.result?.applied && status.state !== "done") {
            return { state: "done", text: _t("Completed") };
        }
        return status;
    }

    draftStatus(key) {
        const nh = this.nh;
        const d = nh.draft;
        if (key === "who") {
            return this.whoReady
                ? { state: "done", text: _t("%(name)s, starts %(day)s", { name: String(d.name).trim(), day: fmtDay(d.date_start) }) }
                : { state: "warn", text: _t("Name and first day needed") };
        }
        if (key === "role") {
            if (!this.roleReady) {
                return { state: "warn", text: this.roleMissingText };
            }
            return nh.seen.role
                ? { state: "done", text: _t("%(job)s, %(country)s", { job: this.jobName, country: this.countryName }) }
                : { state: "todo", text: _t("Suggested. Check it") };
        }
        if (key === "pay") {
            if (!this.payReady) {
                return { state: "warn", text: d.contract_kind === "fixed" && !d.date_end && this.headlineReady
                    ? _t("End date needed") : _t("Pay needed") };
            }
            const answer = nh.payAnswer;
            const wage = answer?.has_failed ? _t("Pay typed · check the scheme")
                : answer?.totals.net != null ? _t("Take-home %s a month", money(answer.totals.net, this.currency))
                : d.wage > 0 || answer?.head?.monthly ? _t("%s a month", money(answer?.head?.monthly || d.wage, this.currency))
                : _t("From the pay scale");
            return nh.seen.pay ? { state: "done", text: wage } : { state: "todo", text: _t("Suggested. Check it") };
        }
        if (key === "sched") {
            const clash = nh.clockCheck && nh.clockCheck.ok === false;
            if (clash) {
                return { state: "warn", text: _t("Clock number taken") };
            }
            const text = this.weekName || _t("Company's usual hours");
            return nh.seen.sched ? { state: "done", text } : { state: "todo", text: _t("Team defaults are ready") };
        }
        if (key === "docs") {
            if (!d.payroll_country) {
                return { state: "todo", text: _t("Needs the country of work") };
            }
            if (!nh.docs) {
                return { state: "todo", text: _t("Working it out") };
            }
            const gaps = this.docGaps;
            if (gaps.length) {
                return { state: "warn", text: gaps.length === 1 ? _t("Finish: %s", gaps[0].label)
                    : _t("%s rows to finish", gaps.length) };
            }
            const t = docTallyOf(nh);
            const text = _t("%(ask)s for %(first)s, %(have)s with you", { ask: t.ask, first: this.first, have: t.have });
            return nh.seen.docs ? { state: "done", text } : { state: "todo", text };
        }
        if (key === "welcome") {
            const missing = this.ownMissing.length;
            if (missing) {
                return { state: "warn", text: missing === 1 ? _t("1 of your own fields is needed")
                    : _t("%s of your own fields are needed", missing) };
            }
            const w = nh.welcome;
            const has = Boolean(w && w.case && w.case.available && nh.draft.open_case !== false);
            const text = has ? _t("Checklist ready") : _t("No checklist");
            return nh.seen.welcome ? { state: "done", text } : { state: "todo", text: has ? _t("Checklist is ready") : text };
        }
        if (SOON.includes(key)) {
            return { state: "soon", text: _t("Arrives next") };
        }
        if (nh.result) {
            return { state: "done", text: nh.result.applied ? _t("Added") : _t("Sent for approval") };
        }
        return { state: "todo", text: _t("Last step") };
    }
    get current() { return this.steps.find((s) => s.key === this.nh.step) || this.steps[0]; }
    get nextStep() { return this.steps[this.current.n] || null; }

    /** Move to a step (and focus one of its fields). The host's bookkeeping
     *  (seen, stored draft) happens in `onStepSelect`, which the shell calls
     *  for every move — rail, Back, Skip, keys and this method alike. */
    async go(key, field = false) {
        const nh = this.nh;
        if (nh.moving || !STEP_KEYS.includes(key)) {
            return;
        }
        nh.seen[nh.step] = true;
        if (key !== nh.step) {
            await this.studio.go(key, { focus: field ? `pbnh-f-${field}` : "" });
        } else if (field) {
            // the shell does not move to the step already shown: focus here
            this.focusAfter = field;
            this.focusHeading(false);
        }
    }
    /** The shell changed the step (or the current one was chosen again):
     *  both the step left and the one arrived at count as seen, so the rail
     *  turns green on arrival; the draft remembers where the person is. */
    onStepSelect(key, from) {
        const nh = this.nh;
        nh.seen[from] = true;
        nh.seen[key] = true;
        nh.step = key;
        this.persist();
    }
    /** Set the step without a move (no scroll, no focus): the kept draft's step. */
    syncStep(key) {
        this.studio.state.step = key;
        this.nh.step = key;
        this.props.updateActionState?.({ step: key });
    }
    next() {
        if (this.nextStep) {
            this.go(this.nextStep.key);
        }
    }

    /** After a step change the heading takes focus (screen readers read the
     *  new question); "Change" from the check list focuses its field. */
    focusHeading(changed) {
        const el = this.studio.rootEl;
        if (!el) {
            return;
        }
        requestAnimationFrame(() => {
            if (this.focusAfter) {
                const target = el.querySelector(`#pbnh-f-${this.focusAfter}`);
                this.focusAfter = null;
                if (target) {
                    target.focus();
                    target.scrollIntoView?.({ block: "center" });
                    return;
                }
            }
            if (changed) {
                el.querySelector(".pbgs-stage h1")?.focus({ preventScroll: true });
            }
        });
    }

    // ------------------------------------------------------------ keyboard
    /** The shell's keys (Ctrl/Cmd+Enter, Alt+arrows) rest while loading, with
     *  no data, after Send, or when the key was typed outside this screen
     *  (nothing focused included). Its dialog always answers Esc and Tab. */
    keysOff() {
        const nh = this.nh;
        if (this.studio.state.dialog) {
            return false;
        }
        const root = this.studio.rootEl;
        return nh.loading || !nh.data || Boolean(nh.result) || !root || !root.contains(document.activeElement);
    }
    /** Enter in a text box moves to the next box, or runs the step's button on the last one. */
    onKey(ev) {
        const nh = this.nh;
        const root = this.studio.rootEl;
        if (!root || this.studio.state.dialog || nh.loading || !nh.data) {
            return;
        }
        const t = ev.target;
        if (!root.contains(t)) {
            return;
        }
        if (ev.key === "Enter" && !(ev.metaKey || ev.ctrlKey) && t.tagName === "INPUT"
                && !["checkbox", "radio", "button", "submit"].includes(t.type) && !t.closest(".pbnh-pick")) {
            ev.preventDefault();
            const stage = root.querySelector(".pbgs-stage");
            const items = [...stage.querySelectorAll("input:not([disabled]), select:not([disabled])")]
                .filter((n) => n.offsetParent !== null);
            const i = items.indexOf(t);
            if (i >= 0 && i < items.length - 1) {
                items[i + 1].focus();
            } else {
                this.primary();
            }
        }
    }
    /** The step's one solid button. */
    primary() {
        const nh = this.nh;
        if (nh.result) {
            return;
        }
        if (nh.step === "check") {
            this.send();
        } else {
            this.next();
        }
    }

    // ------------------------------------------------------------ sending
    get sendDraft() {
        const d = this.nh.draft;
        const p2 = {};
        for (const [key, [, send]] of Object.entries(P2_KEYS)) {
            if (send) {
                p2[key] = send(d);
            }
        }
        return {
            ...p2, sg_offer: d.payroll_country === "SG" ? this.singaporeProfile : {},
            name: d.name, date_start: d.date_start, work_email: d.work_email, personal: d.personal,
            department_id: d.department_id, job_id: d.job_id || false,
            job_title: d.job_id ? "" : d.job_title, payroll_country: d.payroll_country,
            parent_id: d.parent_id || false, work_location_id: d.work_location_id || false,
            country_id: d.country_id || false, wage: d.wage === null ? "" : d.wage,
            contract_kind: d.contract_kind, date_end: d.contract_kind === "fixed" ? d.date_end : "",
            trial_on: d.trial_on, usual: Object.entries(d.usual || {}).map(([code, amount]) => ({ code, amount })),
            pb_scale_pin_reason: d.pb_scale_pin_reason || "", fill_job_id: d.fill_job_id || false,
            scheme_id: d.scheme_id || false,
            advance_scheme_id: advanceArg(d),
        };
    }

    async send() {
        const nh = this.nh;
        if (nh.sending || nh.result || !this.sendable || nh.data?.approval?.problem) {
            return;
        }
        nh.sending = true;
        nh.refusal = null;
        try {
            const res = await this.orm.call(MODEL, "send", [this.sendDraft, this.sendFiles]);
            if (res && res.ok === false) {
                nh.refusal = res;
                if (res.field) {
                    nh.fieldErr[res.field] = res.message;
                }
                if (res.step && res.step !== "check") {
                    this.go(res.step, res.field);
                    this.toast(res.message, { kind: "error" });
                }
                return;
            }
            if (res && (res.applied || res.pending)) {
                nh.result = res;
                this.clearStore();
                this.studio.rootEl?.scrollTo({ top: 0, behavior: "auto" });
                return;
            }
            // proposed, but neither waiting nor carried out (the engine said why)
            nh.refusal = { message: (res && (res.block_note || res.message)) || _t("The hire could not be sent. Try again in a moment.") };
        } catch (e) {
            nh.refusal = { message: errorText(e) };
        } finally {
            nh.sending = false;
        }
    }

    async withdraw() {
        const nh = this.nh;
        const res = nh.result;
        if (!res || !res.proposal_id || nh.sending) {
            return;
        }
        nh.sending = true;
        try {
            const out = await this.orm.call(MODEL, "withdraw", [res.proposal_id, _t("Withdrawn to change it.")]);
            if (!out.ok) {
                this.toast(out.message, { kind: "error" });
                return;
            }
            nh.result = null;
            this.persist();
            this.go("check");
            this.toast(_t("Withdrawn. Change what you need, then send it again."), { kind: "info" });
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
        } finally {
            nh.sending = false;
        }
    }

    again(fromToast = false) {
        const nh = this.nh;
        this.clearStore();
        nh.result = null;
        nh.refusal = null;
        nh.fieldErr = {};
        nh.auto = {};
        nh.touched = {};
        nh.seen = { who: true };
        nh.decides = null;
        nh.teamScheme = null;
        nh.hint = null;
        nh.dup = null;
        nh.paySchemeId = 0;
        nh.payAnswer = null;
        nh.payTries = {};
        nh.fromOffer = {};
        nh.welcome = null;
        nh.clockCheck = null;
        nh.files = {};
        nh.offer = null;
        nh.source = "type";
        nh.example = null;
        nh.exampleBusy = false;
        this.exampleToken = (this.exampleToken || 0) + 1;
        this.exampleKey = "";
        // P7: the next person starts in the country last picked here
        const last = this.lastCountry();
        const code = last && (nh.data.countries || []).some((c) => c.code === last)
            ? last : (nh.data.draft.payroll_country || "");
        nh.draft = Object.assign(blankDraft(nh.data.today), { payroll_country: code });
        nh.placeNotice = null;
        nh.countryWhy = last && code === last ? "last" : ((nh.data.default_country || {}).why || "");
        if (code) {
            nh.auto.payroll_country = true;
        }
        this.refreshPlaces();
        this.refreshCats();
        this.refreshSched();
        this.refreshDocs();
        if (fromToast) {
            this.closeToast();
        }
        if (nh.step === "who") {
            this.focusAfter = "name";
            this.focusHeading(false);
        } else {
            this.go("who", "name");
        }
    }

    openRecord() {
        const res = this.nh.result;
        if (!res || !res.employee_id) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.client", tag: "pb_people", name: _t("Employees"),
            params: { emp: res.employee_id },
        });
    }

    backToEmployees() {
        if (!goBack(this.action, this.back.fromStack ? EMPLOYEES : this.back)) {
            this.action.doAction(EMPLOYEES.xmlid);
        }
    }

    // ------------------------------------------------------------ leaving
    async beforeLeave({ forceLeave } = {}) {
        const nh = this.nh;
        if (forceLeave || nh.result || !String(nh.draft.name || "").trim()) {
            return true;
        }
        const leave = await this.ask_({
            title: _t("Leave without adding %s?", String(nh.draft.name).trim()),
            body: _t("Nothing has been sent yet. If you leave, what you typed here is cleared."),
            ok: _t("Leave"), cancel: _t("Stay here"),
        });
        if (leave) {
            this.clearStore();
        }
        return leave;
    }
    /** The in-page question: {title, body, ok, cancel} -> Promise<boolean>.
     *  The shell draws it: ok plain, cancel the primary (focused, the safe
     *  answer), both on the right; a click outside or Esc answers cancel. */
    ask_({ title, body, ok, cancel }) {
        return this.studio.confirm({ title, line: body, ok, cancel, safe: "cancel", scrimCancels: true, align: "end" });
    }
    closeDialog(answer) {
        this.studio.closeDialog(answer);
    }

    // ------------------------------------------------------------ the toast
    /** toast(msg, {kind: ok|error|info, action: {label, run}, ms}): the shell's toast, "ok" by default. */
    toast(msg, opts = {}) {
        this.studio.toast(msg, { kind: opts.kind || "ok", action: opts.action || null, ms: opts.ms });
    }
    closeToast() {
        this.studio.closeToast();
    }

    get skeletonRows() { return [1, 2, 3, 4, 5, 6, 7]; }
    get skipTitle() { return this.ready ? _t("Go straight to Check and add") : _t("Finish the three required steps first"); }
    /** Skip to the end: hidden after Send (and on the last step), waits for the three required steps. */
    get skipShown() { return { show: !this.nh.result, disabled: !this.ready, title: this.skipTitle }; }
    get noTeams() { return this.data && !(this.data.teams || []).length; }
    async openTeams() {
        try {
            await this.action.doAction("hr.hr_department_kanban_action");
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
        }
    }
    clone(v) { return deepClone(v); }
}

registry.category("actions").add("pb_new_hire_studio", NewHireStudio);
