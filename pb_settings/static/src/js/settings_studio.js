/** @odoo-module **/
/**
 * SETTINGSFLOW P2 — the guided Settings page ("Later on" mode).
 *
 * ONE builder for both pages: the main Settings (`PbSettingsHub`, mode "main")
 * and every menu's own Settings (`WorkspaceSettings`, mode "menu"). Both hand
 * it a list of steps (one per category on the main page, one per card on a
 * menu page) and a way to open a card; this file owns the words, the live facts
 * and the look. It renders the shared shell `pb_guided_studio` in index mode
 * (GUIDED_STUDIO_STANDARD §2.6): a rail with "Find a setting", the step's
 * question + live facts + Open buttons in the middle, and the area and "Where
 * this shows" on the right.
 *
 * Rules it keeps (ledger SF-R5, SF-R7, SF-R8):
 *   * step TITLES are today's labels (lessons say "Settings › Integrations");
 *     the plain meaning is the QUESTION;
 *   * every fact is read on the server under the reader's own rights, once per
 *     page (`pb.settings.step_facts`), and left out when it cannot be read;
 *   * P3: a few small settings are answered right on their step
 *     (`settings_inline.js`, ledger SF-R11); every other step opens its own
 *     screen. An inline step keeps its Open button as "More options".
 */
import { Component, onMounted, useEffect, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { GuidedStudio, useGuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { INLINE, SettingsInline, factsHidden, inlineSummary } from "./settings_inline";

/** A saved value as `pb_save_section` takes it back (a person -> their id). */
function plain(value) {
    return value && typeof value === "object" ? value.id || false : value;
}

/** One step's words: the question, ONE lead line, and where it shows. */
function W(q, lead, used = []) { return { q, lead, used }; }

let cache = null;

/**
 * THE WORDS, in one place, keyed by ref. Main Settings: the category key.
 * A menu's Settings: `category/card`, a shortcut's action xmlid, or a lens key.
 * Built on first use (not at load time), so every `_t` sees the reader's
 * language. A ref with no entry falls back to the card's own title and line
 * (never a crash) — and `test_settings.py` fails the build for it.
 */
export function stepWords() {
    if (cache) return cache;
    cache = {
        // ------------------------------------------------- main Settings
        glance: W(_t("What needs you, and where is everything?"),
            _t("Workspace settings here; each area keeps its own.")),
        org: W(_t("Which companies are on this platform?"), _t("For platform administrators only."),
            [_t("Sign-in page"), _t("Every company")]),
        company: W(_t("What is your company called?"), _t("Heads every payslip, letter and the sign-in page."),
            [_t("Payslips"), _t("Letters"), _t("Sign-in page")]),
        payai_providers: W(_t("Which AI service does PayAI use?"), _t("The account PayAI thinks with."),
            [_t("PayAI"), _t("Field help")]),
        group: W(_t("How do your companies add up?"), _t("Only needed when you run more than one company."),
            [_t("Insights"), _t("Group totals")]),
        nav: W(_t("What does the left menu show?"), _t("Who sees each entry, and in what order."),
            [_t("Left menu")]),
        vendors: W(_t("Which agencies and suppliers do you use?"), _t("And who here looks after each one."),
            [_t("Hiring"), _t("Learning")]),
        access: W(_t("Who can do what?"), _t("Roles, people, and cover while someone is away."),
            [_t("Every menu")]),
        formula: W(_t("How is pay worked out?"), _t("Your pay schemes and the formula behind each."),
            [_t("Pay runs"), _t("Payslips"), _t("Add employee")]),
        attendance_approvals: W(_t("Which hours does pay read?"), _t("Hours, worked days and overtime for each pay run."),
            [_t("Pay runs"), _t("Timesheets")]),
        pay_run_review: W(_t("When should a payslip be checked?"),
            _t("Marked \"Need review\" when take-home pay moves this much."),
            [_t("Pay run review"), _t("Payslips")]),
        approvals: W(_t("Who signs off what?"), _t("One route per process."),
            [_t("Pay run board"), _t("Leave"), _t("Updates")]),
        workflow_studio: W(_t("Which of your own processes run here?"), _t("Steps, forms and tasks you build yourself."),
            [_t("My tasks")]),
        integrations: W(_t("Which other systems send data here?"), _t("All optional. Mapping says where each value lands."),
            [_t("Import"), _t("Pay runs")]),
        zoho_sso: W(_t("Can people sign in with Zoho?"), _t("Adds a \"Sign in with Zoho\" button."),
            [_t("Sign-in page")]),
        email: W(_t("Which address sends your emails?"), _t("Works already. Use your own server if you prefer."),
            [_t("Welcome links"), _t("Payslip emails"), _t("Password resets")]),
        guided_setup: W(_t("Build a new pay scheme, step by step?"), _t("Six steps with one person's pay shown throughout."),
            [_t("Formula Studio")]),
        about: W(_t("What is new, and what is your plan?"), _t("Release notes, your plan and what you use."),
            [_t("Billing")]),
        branding: W(_t("How does the product look?"), _t("Name and colour on every screen."),
            [_t("Every screen"), _t("Sign-in page")]),
        form_builder: W(_t("Which extra fields does your company keep?"), _t("Your own fields, and the staff profile page."),
            [_t("Employee record"), _t("My Payobook")]),
        payai_can_act: W(_t("What may PayAI do for people?"), _t("People ask in words. PayAI can act for them."),
            [_t("Ask PayAI"), _t("Field help")]),
        demo_data: W(_t("Show example people?"), _t("Demo people to try things on. Remove any time."),
            [_t("Every menu")]),
        native_apps: W(_t("Need a setting not shown above?"), _t("The original screens, for platform administrators.")),
        // A menu's whole category, drawn by the main Settings only on a database
        // without that menu (SF-R1). Single-card ones reuse the card's words below.
        hiring: W(_t("How do you hire?"), _t("Stages, forms, countries and what a panel scores."),
            [_t("Roles"), _t("Offers")]),
        announcements: W(_t("Which announcements are written once?"), _t("Templates, and who looks after them."),
            [_t("Announcements")]),
        attendance_calculation: W(_t("How are worked hours counted?"), _t("Policies, rosters, patterns and working calendars."),
            [_t("Attendance"), _t("Pay runs")]),
        learning: W(_t("How does learning run?"), _t("Country packs, day one, reminders and reports."),
            [_t("Courses"), _t("My learning")]),

        // ------------------------------------------------- Home › Settings
        "announcements/comm_templates": W(_t("Which announcements are written once?"),
            _t("Town hall, holiday notice and others, ready to copy."), [_t("Announcements")]),
        "announcements/comm_responsibles": W(_t("Who writes announcements?"),
            _t("The HR lead of each company, unless you name someone."), [_t("Announcements")]),
        "ask_hr/ask_hr": W(_t("Who answers staff questions?"), _t("New questions from staff go here first."),
            [_t("My Payobook › Ask HR"), _t("Ask HR queue")]),
        // ------------------------------------------------- Calendar › Settings
        connections: W(_t("Is your own calendar connected?"), _t("See your meetings beside leave and shifts."),
            [_t("Calendar")]),
        "calendars/calendars": W(_t("Which calendar services can people connect?"), _t("Set up once for everyone."),
            [_t("Calendar")]),
        // ------------------------------------------------- Payroll › Settings
        "bank_layouts/bank_layouts": W(_t("Which bank pays your people?"), _t("The payment file your bank takes."),
            [_t("Pay run › Pay"), _t("Bank files")]),
        "statutory/statutory": W(_t("Which insurance and tax tables apply?"), _t("Ready-made for each country. Check the rates."),
            [_t("Payslips"), _t("Statutory reports")]),
        // ------------------------------------------------- People › Settings
        "pb_org_structure.action_pb_org_jobs": W(_t("Which jobs and levels exist?"),
            _t("Every person and every role points at one."), [_t("Add employee"), _t("Hiring roles"), _t("Org chart")]),
        "pb_pay_scales.action_pb_pay_scales": W(_t("Do you pay by grade and step?"), _t("Only if your company uses grades."),
            [_t("Contracts")]),
        "pb_pay.action_pb_pay_band": W(_t("What is the salary range for each level?"),
            _t("Shows when an offer is outside the range."), [_t("Offers"), _t("Contracts")]),
        "documents/doc_studio": W(_t("Which letters and certificates do you send?"), _t("Wording, languages and page design."),
            [_t("Offers"), _t("Contracts"), _t("Exits")]),
        "pb_lifecycle.action_journey_template": W(_t("What does each journey start with?"),
            _t("The list for joiners, movers and leavers."), [_t("Joiners"), _t("Exits")]),
        "journeys/journeys": W(_t("Which joining and leaving steps are running?"),
            _t("Each person's steps, with a date and a name."), [_t("People"), _t("Joiners"), _t("Exits")]),
        // ------------------------------------------------- Hiring › Settings
        "hiring/hiring_setup": W(_t("How do you hire?"), _t("Stages, emails and switches for every role."),
            [_t("Roles"), _t("Applicants board")]),
        "hiring/hiring_forms": W(_t("What do candidates answer?"), _t("Per role, in each language."),
            [_t("Job boards"), _t("Apply page")]),
        "hiring/hiring_rules": W(_t("Who looks after hiring in each country?"), _t("One owner per country."),
            [_t("Roles"), _t("Offers")]),
        "hiring/hiring_criteria": W(_t("What do interviewers score?"), _t("Each line scored one to five."),
            [_t("Interviews")]),
        "hiring/hiring_bgv_lines": W(_t("What does a background check cover?"), _t("Answered before an offer is drafted."),
            [_t("Offers")]),
        "hiring/hiring_doc_lines": W(_t("Which papers does a joiner send?"), _t("Shown on the candidate's own page."),
            [_t("Joining page")]),
        // ------------------------------------------------- Workforce › Settings
        "workforce_workspace/setup": W(_t("How do shifts and working weeks run?"), _t("Seven guided steps, in order."),
            [_t("Schedules"), _t("Pay runs")]),
        "leave_kinds/leave_kinds": W(_t("Which kinds of leave do people take?"), _t("Ready-made kinds for each country."),
            [_t("Leave requests"), _t("Payslips")]),
        "attendance_connectors/attendance_connectors": W(_t("Are office time clocks connected?"),
            _t("An office computer uploads the clock-ins."), [_t("Attendance")]),
        "employee_self_service/employee_self_service": W(_t("What can staff do from their own page?"),
            _t("Clock in, and record project time."), [_t("My Payobook"), _t("Attendance")]),
        "pb_hr_workforce.action_pb_ot_ceiling": W(_t("How much overtime is allowed?"),
            _t("The law sets a cap. You can set a lower one."), [_t("Schedules"), _t("Pay runs")]),
        "attendance_calculation/policies": W(_t("How are worked hours counted?"), _t("Shift edges, unpaid breaks and lateness."),
            [_t("Attendance"), _t("Pay runs")]),
        "attendance_calculation/employees": W(_t("Which rules does each person follow?"), _t("Worker or manager, and their policy."),
            [_t("Attendance")]),
        "attendance_calculation/rosters": W(_t("Are the shifts and hours right?"), _t("Check suggested shifts, then publish them."),
            [_t("Schedules"), _t("Pay runs")]),
        "attendance_calculation/patterns": W(_t("Which shift patterns repeat?"), _t("Working days, rest days and repeating rosters."),
            [_t("Schedules")]),
        "attendance_calculation/calendars": W(_t("What is a normal working week?"), _t("Standard days and paid holidays for pay."),
            [_t("Payslips"), _t("Leave")]),
        // ------------------------------------------------- Expenses › Settings
        "pb_business_trip.action_pb_trip_policy": W(_t("What does a day of travel pay?"),
            _t("Daily allowances and how they are paid."), [_t("Business trips")]),
        "pb_business_trip.action_pb_trip_expense_category": W(_t("Which trip costs can be claimed?"),
            _t("Hotel, transport, meals and others."), [_t("Business trips")]),
        "pb_expense_allowance.action_pb_expense_allowance": W(_t("How much can each person claim a year?"),
            _t("Limits by kind of expense."), [_t("Expenses")]),
        "pb_expense_payroll.action_pb_expense_pay_setup": W(_t("How are approved claims paid back?"),
            _t("With pay, or paid separately."), [_t("Pay runs"), _t("Expenses")]),
        // ------------------------------------------------- Insights, Compliance
        report_builder: W(_t("Which reports do you keep?"), _t("Build a report once, reuse it."), [_t("Insights")]),
        "pb_young_worker.action_pb_young_worker_rule": W(_t("What limits apply to young workers?"),
            _t("Hours and work rules by age."), [_t("Schedules")]),
        // ------------------------------------------------- Talent › Settings
        "pb_goals.action_pb_goal_cycle": W(_t("When does a goal year run?"), _t("Most companies use the calendar year."),
            [_t("Goals"), _t("Reviews")]),
        "pb_goals.action_pb_goal_template": W(_t("Which goals does a new sheet start with?"),
            _t("Starting goals for each goal sheet."), [_t("Goals")]),
        "reviews/review_forms": W(_t("What does the year-end review ask?"),
            _t("Goals, a few skills and how the result is worked out."), [_t("Reviews")]),
        "voice/voice_library": W(_t("Which survey questions are ready to use?"), _t("Switch off, reword or add your own."),
            [_t("Surveys")]),
        // ------------------------------------------------- Learning › Settings
        "learning/country_packs": W(_t("Which country courses are required?"), _t("Required courses for each country."),
            [_t("Courses")]),
        "learning/day_one": W(_t("What does a joiner learn first?"), _t("Courses a new person gets on day one."),
            [_t("Joiners"), _t("My learning")]),
        "learning/reminders": W(_t("Who is reminded, and when?"), _t("For courses and certificates."), [_t("My learning")]),
        "learning/feedback": W(_t("How do you ask how a course went?"), _t("And ask the manager whether it worked."),
            [_t("Courses")]),
        "learning/report_pack": W(_t("Who gets the training numbers by email?"), _t("Weekly or monthly, to whoever you choose."),
            [_t("Insights")]),
    };
    // A single-card category shown on the main Settings (its menu is not
    // installed here) says what its one card says.
    for (const [key, ref] of Object.entries(SAME_AS)) cache[key] = cache[ref];
    return cache;
}

/** Main-Settings category key -> the menu card whose words it borrows. */
export const SAME_AS = {
    statutory: "statutory/statutory",
    documents: "documents/doc_studio",
    journeys: "journeys/journeys",
    workforce_workspace: "workforce_workspace/setup",
    leave_kinds: "leave_kinds/leave_kinds",
    attendance_connectors: "attendance_connectors/attendance_connectors",
    employee_self_service: "employee_self_service/employee_self_service",
    ask_hr: "ask_hr/ask_hr",
    bank_layouts: "bank_layouts/bank_layouts",
    calendars: "calendars/calendars",
    reviews: "reviews/review_forms",
    voice: "voice/voice_library",
};

/** Each menu's own words: its name and one line (also the At a glance tile). */
export function areaWords() {
    return {
        home: { name: _t("Home"), lead: _t("Announcements, and who answers staff questions.") },
        calendar: { name: _t("Calendar"), lead: _t("Calendars people connect.") },
        pay: { name: _t("Payroll"), lead: _t("How pay leaves the company and what the law takes.") },
        people: { name: _t("People"), lead: _t("Records, letters, jobs and pay ranges.") },
        hiring: { name: _t("Hiring"), lead: _t("Everything a role, a candidate and a panel needs.") },
        workforce: { name: _t("Workforce"), lead: _t("Weeks, shifts, leave and time clocks.") },
        expenses: { name: _t("Expenses"), lead: _t("Travel and claim rules.") },
        insights: { name: _t("Insights"), lead: _t("Reports you keep.") },
        compliance: { name: _t("Compliance"), lead: _t("Rules that protect people.") },
        talent: { name: _t("Talent"), lead: _t("Goals, reviews and surveys.") },
        learning: { name: _t("Learning"), lead: _t("Courses, reminders and day one.") },
    };
}

/** "People settings": the name of a menu's Settings page (its way back says it). */
export function menuSettingsLabel(menu) {
    return _t("%(menu)s settings", { menu: String(menu || "") });
}

/**
 * A step as the shell wants it, from what a host knows:
 *   {key, ref, title, icon, group, groupLabel, sub, cards: [{card, label, lock}]}
 * The words are looked up by `ref`, then by the category key, then fall back
 * to the card's own title and line.
 */
export function makeStep(raw) {
    const words = stepWords();
    const found = words[raw.ref] || (raw.cat && words[raw.cat]) || null;
    return {
        ...raw,
        heading: found ? found.q : raw.title,
        question: found ? found.q : raw.title,
        lead: found ? found.lead : (raw.sub || ""),
        used: found ? found.used : [],
        words: Boolean(found),
    };
}

export class SettingsStudio extends Component {
    static template = "pb_settings.SettingsStudio";
    static components = { GuidedStudio, SettingsInline };
    static props = {
        mode: String,                          // "main" | "menu"
        steps: Array,                          // makeStep(...) results, in rail order
        groups: Object,                        // group key -> heading
        area: String,                          // the eyebrow's second word ("Settings", "People")
        name: String,                          // side card 1: the company or the menu
        initialStep: { type: String, optional: true },
        onStep: { type: Function, optional: true },
        openCard: Function,                    // (card, step) -> the card's screen
        cardLock: { type: Function, optional: true },
        tiles: { type: Array, optional: true },          // main: [{key, name, lead, xmlid, open}]
        top: { type: Boolean, optional: true },
        crumbs: { type: Array, optional: true },
        rootClass: { type: String, optional: true },
        registerStudio: { type: Function, optional: true },   // the host may move the studio (Learn's switchTo)
        slots: { type: Object, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.icon = gsIcon;
        // P3: `values` = {section: {field: value}} of the inline steps (pb_read_section),
        // `saved` = the control that just saved, `errors` = {ref: the server's message}.
        this.state = useState({ query: "", facts: null, hubs: null, values: {}, saved: null, errors: {} });
        this.studio = useGuidedStudio({
            steps: this.props.steps,
            status: (key) => this.status(key),
            initialStep: this.props.initialStep,
            onSelect: (key, from) => { if (key !== from) this.props.onStep?.(key); },
            arrowsMove: true,
            primary: () => null,                // nothing to "save": Ctrl+Enter does nothing here
            scroll: "smooth",
        });
        this.props.registerStudio?.(this.studio);
        onMounted(() => this.loadFacts());
        // A long rail scrolls on its own (index mode): keep the current step in
        // view when the page opens on a remembered step and after a jump.
        useEffect(() => {
            requestAnimationFrame(() => {
                const cur = this.studio.rootEl?.querySelector(".pbgs-steps .pbgs-step.is-cur");
                const rail = cur?.closest(".pbgs-steps");
                if (!cur || !rail) return;
                const box = rail.getBoundingClientRect(), at = cur.getBoundingClientRect();
                if (rail.scrollHeight > rail.clientHeight && (at.top < box.top + 48 || at.bottom > box.bottom)) {
                    rail.scrollTop += at.top - box.top - rail.clientHeight / 3;
                }
                // narrow screens: the rail is a sideways strip
                if (rail.scrollWidth > rail.clientWidth && (at.left < box.left || at.right > box.right)) {
                    rail.scrollLeft += at.left - box.left - rail.clientWidth / 2 + at.width / 2;
                }
            });
        }, () => [this.studio.state.step]);
    }

    // ------------------------------------------------------------ facts
    async loadFacts() {
        const refs = this.props.steps.map((s) => s.ref).filter(Boolean);
        const tiles = this.props.tiles || [];
        const hubs = tiles.map((t) => t.xmlid);
        // SF21: what each menu's Settings page would hold, so a menu with no step
        // for this reader gets no tile (answered in the same call).
        const menus = Object.fromEntries(tiles.filter((t) => t.menu).map((t) => [t.xmlid, t.menu]));
        const sections = this.inlineSections(this.props.steps);
        try {
            const answer = await this.orm.call("pb.settings", "step_facts", [refs], { hubs, menus, sections });
            this.state.facts = answer.facts || {};
            this.state.hubs = answer.hubs || {};
            this.state.values = answer.values || {};
        } catch (error) {
            // A page without facts still works: question, lead and Open.
            console.warn("pb_settings: no live facts", error);
            this.state.facts = {};
            this.state.hubs = {};
            this.state.values = {};
        }
    }

    // ------------------------------------------------------------ P3: inline steps
    inlineSections(steps) {
        return [...new Set(steps.map((s) => INLINE[s.ref]?.section).filter(Boolean))];
    }
    /** The step's inline spec, or null: an inline step whose values could not be
     *  read (not an administrator, or the module is not here) stays a P2 step. */
    inline(step) {
        const spec = step && INLINE[step.ref];
        if (!spec) return null;
        if (!spec.section || this.loading) return spec;
        return this.state.values[spec.section] ? spec : null;
    }
    valuesOf(step) {
        const spec = INLINE[step.ref];
        return (spec && spec.section && this.state.values[spec.section]) || null;
    }
    showFacts(step) { return !factsHidden(this.inline(step)); }
    savedField(step) { return this.state.saved && this.state.saved.ref === step.ref ? this.state.saved.field : null; }

    /** One inline change: saved the moment it is pressed (pb_save_section),
     *  shown at once, put back if the server refuses, then read back with the
     *  step's facts. A toast offers Undo, which saves the previous value back. */
    async save(step, changes, field, display = null, undo = false) {
        const spec = INLINE[step.ref];
        if (!spec || !spec.section) return false;
        const section = spec.section;
        const before = { ...(this.state.values[section] || {}) };
        const previous = Object.fromEntries(Object.keys(changes).map((k) => [k, plain(before[k])]));
        const shownBefore = Object.fromEntries(Object.keys(changes).map((k) => [k, before[k]]));
        // `display` = how a changed value reads on screen (a person as {id, display_name}).
        this.state.values[section] = { ...before, ...changes, ...(display || {}) };
        delete this.state.errors[step.ref];
        try {
            await this.orm.call("res.config.settings", "pb_save_section", [section, changes]);
        } catch (error) {
            this.state.values[section] = before;
            this.state.errors[step.ref] = (error && error.data && error.data.message) || _t("Not saved. Try again.");
            return false;
        }
        this.state.saved = { ref: step.ref, field };
        this.studio.later("inline-saved", 2600, () => { this.state.saved = null; });
        if (undo) {
            this.studio.toast(_t("Changed back"), { kind: "ok" });
        } else {
            this.studio.toast(_t("%s changed", step.title), { kind: "ok",
                action: { label: _t("Undo"), icon: "undo", run: () => this.save(step, previous, field, shownBefore, true) } });
        }
        await this.refreshStep(step);
        return true;
    }

    /** The step's facts and values, read again after a save (one call). */
    async refreshStep(step) {
        const spec = INLINE[step.ref];
        try {
            await this.studio.ask("refresh:" + step.ref, (...a) => this.orm.call(...a),
                ["pb.settings", "step_facts", [[step.ref]], { sections: spec && spec.section ? [spec.section] : [] }],
                (answer) => {
                    const rows = (answer.facts || {})[step.ref];
                    if (rows) this.state.facts[step.ref] = rows; else delete this.state.facts[step.ref];
                    Object.assign(this.state.values, answer.values || {});
                });
        } catch (error) {
            console.warn("pb_settings: could not read the step again", error);
        }
    }

    get loading() { return this.state.facts === null; }
    rows(step) { return (this.state.facts && this.state.facts[step.ref]) || []; }
    warnRow(step) { return this.rows(step).find((r) => r.tone === "warn") || null; }
    /** A neutral step (P3, SF-R12): not working, not failing — e.g. no mail server here. */
    offRow(step) { return this.rows(step).find((r) => r.tone === "off") || null; }
    value(row) { return row.value || _t("Not set"); }

    status(key) {
        const step = this.props.steps.find((s) => s.key === key);
        if (!step) return { state: "idle", text: "" };
        if (key === "glance") {
            const n = this.warnSteps.length;
            return n ? { state: "warn", text: _t("%(count)s need attention", { count: n }) }
                : { state: "idle", text: this.loading ? "" : _t("Everything is working") };
        }
        const warn = this.warnRow(step);
        if (warn) return { state: "warn", text: warn.value };
        const values = this.inline(step) && this.valuesOf(step);
        if (values) return { state: "idle", text: inlineSummary(INLINE[step.ref], values) };
        const first = this.rows(step)[0];
        if (first) return { state: "idle", text: _t("%(label)s: %(value)s", { label: first.label, value: this.value(first) }) };
        return { state: "idle", text: step.lead };
    }

    // ------------------------------------------------------------ the rail
    get filter() {
        const term = this.state.query.trim().toLocaleLowerCase();
        if (!term) return undefined;
        return (step) => [step.title, step.question, step.lead, ...(step.used || []),
            ...(step.cards || []).map((c) => c.label)].join(" ").toLocaleLowerCase().includes(term);
    }
    get noHit() { return _t("Nothing called \"%s\" here.", this.state.query.trim()); }
    onFindKey(ev) {
        if (ev.key === "Escape" && this.state.query) {
            ev.preventDefault();
            ev.stopPropagation();
            this.state.query = "";
        }
    }

    // ------------------------------------------------------------ the page
    get current() { return this.studio.current; }
    get settingSteps() { return this.props.steps.filter((s) => s.cards && s.cards.length); }
    get warnSteps() { return this.settingSteps.filter((s) => this.warnRow(s)); }
    get eyebrow() {
        const step = this.current;
        const group = step && step.group && this.props.groups[step.group];
        return group ? _t("%(group)s · %(area)s", { group, area: this.props.area }) : this.props.area;
    }
    get summary() {
        return _t("%(count)s settings · %(warn)s need attention",
            { count: this.settingSteps.length, warn: this.warnSteps.length });
    }
    get sideLabel() { return this.props.mode === "main" ? _t("Workspace") : _t("This area"); }

    lock(card) { return this.props.cardLock ? this.props.cardLock(card.card) : ""; }
    openLabel(card) { return this.inline(this.current) ? _t("More options") : _t("Open %s", card.label); }
    open(card) { return this.props.openCard(card.card, this.current); }
    jump(step) {
        this.state.query = "";
        return this.studio.go(step.key);
    }

    // ------------------------------------------------------------ At a glance
    get tiles() {
        const hubs = this.state.hubs;
        if (!hubs) return [];
        return (this.props.tiles || []).filter((t) => hubs[t.xmlid]);
    }
    get glanceNumbers() {
        const warn = this.warnSteps.length;
        // A neutral step (no mail server here, SF-R12) is neither working nor failing.
        const off = this.settingSteps.filter((s) => !this.warnRow(s) && this.offRow(s)).length;
        return [
            { key: "ok", value: this.loading ? "" : String(this.settingSteps.length - warn - off), label: _t("settings working") },
            { key: "warn", value: this.loading ? "" : String(warn), label: _t("need attention"), tone: warn ? "warn" : "" },
            { key: "menus", value: this.state.hubs === null ? "" : String(this.tiles.length), label: _t("menus with their own Settings") },
        ];
    }
}
