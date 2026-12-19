/** @odoo-module **/
/**
 * LEAVESETUP P2 — `pb_leave_set_up`, the Leave set-up page.
 *
 * One page on the shared guided shell (`pb_guided_studio`), five steps:
 * Kinds of leave (the existing Kinds of leave screen, embedded) · Who approves
 * (`LsWhoApproves`) · Allowance and pay (`LsAllowance`, P3) · Holidays ·
 * Check and finish (the finished state, P3). The aside holds what is set so
 * far and "Try an example" (`LsExample`), which asks the server who WOULD be
 * asked — the same questions the route asks a real request — and saves
 * nothing.
 *
 * P3: also the Workforce › Settings step "How is leave set up?" (pb_settings
 * mounts it through the actions registry with `inSettings`): no top bar of
 * its own there (the Settings page draws one), its own five-step rail stays.
 *
 * No drafts: every control saves the moment it changes (`run`), the top bar
 * shows "Saved", and the page is read again from the server.
 *
 * R1 — no `t-as` variable is named lt/gt/lte/gte/and/or/not/in.
 * R2 — icons are the shell's cached markup (`gsIcon`).
 * R3 — every sentence is a `_t()` literal or comes from the server translated.
 */
import { Component, onMounted, onWillUnmount, useEffect, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { useSetupAction } from "@web/search/action_hook";
import { GuidedStudio, useGuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { GsChecklist, GsDone, GsExample } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { PbLeaveKinds } from "./leave_setup";
import { LsPersonSearch, LsWhoApproves, MODEL, refusal } from "./leave_set_up_board";
import { LsAllowance } from "./leave_set_up_allowance";
import { LsRules } from "./leave_set_up_rules";

export const LEAVE_SET_UP = "pb_leave_setup.action_pb_leave_set_up";
const STEP_KEYS = ["kinds", "approve", "rules", "allowance", "holidays", "check"];
const FIX_CALLS = ["remove_exception", "delete_path"];
/** The everyday door to the Holiday calendar (Mission Control's Time off lens), and the plain screen. */
const HOLIDAYS_DOOR = "pb_mission.action_pb_workforce";
const HOLIDAYS_SCREEN = "pb_timeoff.action_pb_holidays";

function setUpSteps() {
    return [
        { key: "kinds", group: "required", title: _t("Kinds of leave"),
          heading: _t("Which kinds of leave do people take?"), lead: _t("Change who approves right on the row. Click a row for everything else.") },
        { key: "approve", group: "required", title: _t("Who approves"),
          heading: _t("Who approves each kind?"), lead: _t("Every kind has one main path. Move a kind to change who is asked.") },
        { key: "rules", group: "required", title: _t("Rules and requests"),
          heading: _t("How do people ask, and is anything stuck?"), lead: _t("Each country's leave policy, and requests that need HR, on one page.") },
        { key: "allowance", group: "optional", title: _t("Allowance and pay"),
          heading: _t("How many days, and is it paid?"), lead: _t("A leave policy decides this for the kinds it covers.") },
        { key: "holidays", group: "optional", title: _t("Holidays"),
          heading: _t("Which days is everyone off?"), lead: _t("Holidays follow the country a person works in.") },
        { key: "check", group: "finish", title: _t("Check and finish"),
          heading: _t("Anything that does not add up?"), lead: _t("Everything about leave, read together.") },
    ];
}

function today() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** "Try an example": one kind, one person, some days, a first day. */
export class LsExample extends Component {
    static template = "pb_leave_setup.LsExample";
    static components = { GsExample, LsPersonSearch };
    static props = ["data", "studio", "kindId?", "linked?"];
    icon = gsIcon;
    setup() {
        this.orm = useService("orm");
        this.state = useState({ kindId: 0, person: false, days: 1, date: today(), out: null, busy: false, failed: false });
        this.version = 0;
        // read again whenever the page's data changes (a kind moved, a switch)
        useEffect(() => this.schedule(), () => [this.props.data]);
        onWillUnmount(() => { this.version++; });
    }
    get title() { return _t("Who is asked"); }
    get askingLabel() { return _t("Who is asking"); }
    get asksLabel() { return _t("%s asks", this.state.out?.who || ""); }
    get kinds() {
        return this.props.data.kinds.filter(k => k.active && (!this.props.linked || k.id === this.props.kindId));
    }
    get kindId() {
        const asked = this.state.kindId || this.props.kindId;
        return this.kinds.some((k) => k.id === asked) ? asked : (this.kinds[0] || {}).id || 0;
    }
    setKind(ev) { this.state.kindId = parseInt(ev.target.value, 10) || 0; this.schedule(); }
    setPerson(row) { this.state.person = row; this.schedule(); }
    setDays(ev) { this.state.days = Math.max(0.5, Math.min(366, Number(ev.target.value) || 1)); this.schedule(); }
    setDate(ev) { this.state.date = ev.target.value || today(); this.schedule(); }
    schedule() {
        this.state.busy = true;
        this.props.studio.later("example", 220, () => this.run());
    }
    async run() {
        const kindId = this.kindId;
        if (!kindId) { this.state.busy = false; return; }
        const version = ++this.version;
        try {
            const out = await this.orm.silent.call(MODEL, "try_example", [kindId, this.state.person ? this.state.person.id : false, this.state.days, this.state.date]);
            if (version !== this.version) { return; }
            this.state.out = out;
            this.state.failed = false;
            if (!this.state.person && out.who) { this.state.person = { id: out.employee_id || 0, name: out.who }; }
        } catch {
            if (version === this.version) { this.state.failed = true; }
        } finally {
            if (version === this.version) { this.state.busy = false; }
        }
    }
    get daysLabel() {
        const n = this.state.days;
        return n === 1 ? _t("1 day of %s", this.state.out?.kind || "") : _t("%(n)s days of %(kind)s", { n, kind: this.state.out?.kind || "" });
    }
    get asked() { return (this.state.out?.asked || []); }
    get decided() { return this.asked.filter((a) => a.state !== "dropped").length; }
    get verdict() {
        const out = this.state.out;
        if (!out) { return ""; }
        if (out.at_once) { return _t("Approved at once"); }
        return this.decided === 1 ? _t("Approved after 1 approval") : _t("Approved after %s approvals", this.decided);
    }
    names(row) { return row.names.length ? row.names.join(", ") : row.who; }
}

export class PbLeaveSetUp extends Component {
    static template = "pb_leave_setup.LeaveSetUp";
    static components = { GuidedStudio, GsChecklist, GsDone, PbLeaveKinds, LsWhoApproves, LsRules, LsAllowance, LsExample };
    static props = { "*": true };
    icon = gsIcon;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.steps = setUpSteps();
        const asked = this.props.state?.step || this.props.action?.context?.pb_ls_step;
        this.state = useState({ data: null, loading: true, failed: false, focus: null, kindsFocus: "",
            kindsKey: 1, requestKind: 0, fixing: "" });
        this.studio = useGuidedStudio({
            steps: this.steps, status: (key) => this.status(key), backXmlid: "pb_settings.action_pb_settings_hub",
            initialStep: STEP_KEYS.includes(asked) ? asked : undefined, arrowsMove: true,
            inactive: () => !this.state.data,
        });
        // the way back from a door (Holidays, Leave policies, People & backups) lands on the step it left;
        // inside Settings the step belongs to the Settings page's own state, not to this screen's
        if (!this.props.inSettings) {
            useSetupAction({ getLocalState: () => ({ step: this.studio.state.step }) });
        }
        onMounted(() => this.load());
    }

    get d() { return this.state.data; }
    /** Inside a Settings step (pb_settings' builder step): the Settings page draws the top bar. */
    get inSettings() { return Boolean(this.props.inSettings); }
    get asideLabel() { return _t("Leave set-up so far"); }
    get crumbs() { return [_t("Workforce"), _t("Settings"), _t("Leave set-up")]; }
    get backLabel() { return _t("Back"); }
    status(key) {
        const line = this.d?.steps?.[key];
        return line ? { state: line.state, text: line.line } : { state: "todo", text: "" };
    }

    // ------------------------------------------------------------ reading
    async load() {
        this.state.failed = false;
        try {
            this.accept(await this.orm.silent.call(MODEL, "get_set_up", []));
        } catch {
            this.state.failed = true;
        } finally {
            this.state.loading = false;
        }
    }
    accept(data) { this.state.data = data; }
    async reload() { this.accept(await this.orm.silent.call(MODEL, "get_set_up", [])); }

    /** Save one change: "Saving…", the call, the page read again, "Saved";
     *  a refusal is the server's own sentence, said in a toast. A call that
     *  answers `false` changed nothing and reads nothing again. */
    async run(fn, { reload = true } = {}) {
        const s = this.studio.state;
        s.saved = "saving";
        try {
            const result = await fn();
            if (result === false) {
                s.saved = "saved";
                return false;
            }
            if (reload) { await this.reload(); }
            s.saved = "saved";
            return true;
        } catch (error) {
            s.saved = "saved";
            this.studio.toast(refusal(error, _t("That could not be saved.")), { kind: "error" });
            return false;
        }
    }

    // ------------------------------------------------------------ moving about
    goApprove(kindId) {
        this.state.focus = kindId ? { kind: kindId } : null;
        this.studio.go("approve");
    }
    go(target) {
        if (!target) { return; }
        if (target.step === "kinds") {
            this.state.kindsFocus = target.focus || "";
            this.state.kindsKey++;
        } else if (target.step === "approve") {
            // `adopt`, `path:<id>` or `kind:<id>` (the server's check rows)
            const [what, id] = String(target.focus || "").split(":");
            this.state.focus = what === "adopt" ? { adopt: true }
                : what === "path" ? { path: Number(id) }
                : what === "kind" ? { kind: Number(id) } : null;
        }
        this.studio.go(target.step);
    }
    async kindsChanged() { await this.run(async () => true); }
    /** The rules step fixed or found requests: read the rail's line again (quietly). */
    async attentionChanged(count) {
        const line = this.d?.steps?.rules;
        if (line && line.count !== count) {
            try { await this.reload(); } catch { /* the step itself already shows the answer */ }
        }
    }

    // ------------------------------------------------------------ step 4
    /** That country's Holiday calendar (Time off › Holiday calendar, the country picked); Back returns here. */
    async openHolidays(country) {
        await this.action.doAction("pb_timeoff.action_calendar_settings", {
            additionalContext: { holiday_country: country.code },
        });
    }
    holidayCount(country) {
        const n = country.count, year = this.d.holidays.year;
        return n === 1 ? _t("1 holiday in %s", year) : _t("%(n)s holidays in %(year)s", { n, year });
    }
    get noHolidaysWords() { return _t("No holidays in %s yet.", this.d.holidays.year); }
    calendarWords(country) { return country.calendar ? _t("Calendar: %s", country.calendar) : _t("No holiday calendar yet"); }

    // ------------------------------------------------------------ step 5
    get fixes() { return this.d.checks.filter((c) => c.level === "fix"); }
    get looks() { return this.d.checks.filter((c) => c.level !== "fix"); }
    /** "Choose who": People & backups on the team a path asks and nobody is in. */
    async choosePeople(check) {
        try {
            const action = await this.orm.call(MODEL, "get_people_action", [check.people]);
            if (action) { await this.action.doAction(action); }
        } catch (error) {
            this.studio.toast(refusal(error, _t("That could not be opened just now.")), { kind: "error" });
        }
    }
    // the finished state (P3 §A3)
    get doneLine() {
        const s = this.d.summary;
        return [
            s.kinds_on === 1 ? _t("1 kind of leave on") : _t("%s kinds of leave on", s.kinds_on),
            s.paths_in_use === 1 ? _t("1 approval path in use") : _t("%s approval paths in use", s.paths_in_use),
            s.countries === 1 ? _t("holidays for 1 country") : _t("holidays for %s countries", s.countries),
        ].join(" · ");
    }
    get doneTitle() { return _t("Leave is set up"); }
    get exampleLabel() { return _t("See a request the way an employee does"); }
    get settingsLabel() { return _t("Back to Settings"); }
    /** "See a request the way an employee does": the Try an example card, in view and focused. */
    showExample() {
        requestAnimationFrame(() => {
            const card = this.studio.rootEl?.querySelector(".pblsu-ex");
            card?.scrollIntoView?.({ block: "center", behavior: "smooth" });
            card?.querySelector("select, input, button")?.focus({ preventScroll: true });
        });
    }
    async fix(check) {
        if (!check.fix || !FIX_CALLS.includes(check.fix.call)) { return; }
        this.state.fixing = check.key;
        const ok = await this.run(() => this.orm.call(MODEL, check.fix.call, check.fix.args));
        this.state.fixing = "";
        if (ok) { this.studio.toast(_t("Done."), { kind: "ok" }); }
    }
    finish() { return this.studio.exit(); }

    // ------------------------------------------------------------ the aside
    get onCount() { return this.d.kinds.filter((k) => k.active).length; }
    get facts() {
        const d = this.d, e = d.extras;
        const extras = [e.long_on, e.unpaid_on, e.payrun_on].filter(Boolean).length;
        const own = d.paths.filter((p) => p.own).length;
        return [
            [_t("Kinds switched on"), String(this.onCount)],
            [_t("Paths of your own"), String(own)],
            [_t("Uses approval paths"), d.adopted ? _t("Yes") : _t("Not yet")],
            [_t("Extra checks on"), String(extras)],
            [_t("HR team"), d.seats.hr.join(", ") || _t("Nobody yet")],
            [_t("Payroll team"), d.seats.payroll.join(", ") || _t("Nobody yet")],
        ];
    }
    get readiness() {
        const rows = this.fixes.slice(0, 4).map((c) => ({ kind: "warn", title: c.line }));
        return rows.length ? rows : [{ kind: "ok", title: _t("Nothing to fix") }];
    }
    /** Full only when the page is finished (every step done means no check left to fix). */
    get ringDash() {
        const done = this.d.finished ? this.steps.length : Math.min(this.studio.count, this.steps.length - 1);
        return (done / this.steps.length * 100) + " 100";
    }
    get exampleKind() {
        return this.studio.current.key === "rules" ? this.state.requestKind : this.state.focus?.kind || 0;
    }
}

registry.category("actions").add("pb_leave_set_up", PbLeaveSetUp);
