/** @odoo-module **/
/**
 * Workforce setup — the Setup Studio client action (WFSETUP P1).
 *
 * Three columns, as the design of record: the seven steps in order with live
 * status on the left, the one thing being done now in the centre, and a real
 * person on the right. The tag starts with `pb_` so the Payobook sidebar stays
 * (facts H). The current step lives in the URL (`?step=`) so a refresh lands
 * on the same step.
 *
 * Data: ONE `load()` payload; every save is followed by one `refresh()` that
 * is sequence-guarded against out-of-order replies (precedent `workspace.js`).
 * Children keep their unsaved work locally and register a leave guard that
 * saves it before the step changes.
 *
 * SHELLMOVE P3: the page chrome is the shared shell's (`pb_guided_studio`):
 * it owns the current step, the rail, the footer, Ctrl/Cmd+Enter, Alt+arrows
 * and the toast. This screen keeps its server-side rail status, its step
 * guards (`onLeaveStep`), its three kinds of primary button, the "..." menu,
 * the Undo path and the `api` handed to the steps (same names, same
 * signatures); `state.step` mirrors the shell's step in the same tick.
 */
import { Component, onWillStart, onWillUnmount, useEffect, useExternalListener, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { router } from "@web/core/browser/router";
import { HubBackChip, hubBack } from "@pb_hub/js/hub_nav";
import { GuidedStudio, useGuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { MODEL, icon, errorText, deepClone } from "./setup_util";
import { StepShifts } from "./step_shifts";
import { StepWeeks } from "./step_weeks";
import { StepPeople } from "./step_people";
import { StepRules } from "./step_rules";
import { StepHolidays } from "./step_holidays";
import { StepClocks } from "./step_clocks";
import { StepLive } from "./step_live";
import { PreviewPanel } from "./preview_panel";

export const ACTION_XMLID = "pb_workforce_setup.action_setup_studio";
const STEP_KEYS = ["shifts", "weeks", "people", "rules", "holidays", "clocks", "live"];
// SETTINGSFLOW P8c: inside a Settings step the studio never reads or writes the address; the step the person
// left is kept here instead, so the studio's own doors (and Back) come back to it
const SETTINGS_STEP_KEY = "pbws.settings.step";
// The old "Set up Workforce" screen's sections, for a door that still names
// one (the old action tag and the Settings redirects open this studio, P5a).
export const SECTION_STEP = {
    shifts: "shifts", patterns: "weeks", people: "people", policies: "rules", rates: "rules",
    ceilings: "rules", calendars: "holidays", holidays: "holidays", connectors: "clocks", rosters: "live",
};
const TOAST_MS = 8000;
// the toast's close cross: 14 px with a "Close" tooltip, as before
const TOAST_CLOSE = { size: 14, title: true };
// no "Skip to the end" on this screen
const NO_SKIP = { show: false };

// `group` = the rail's heading (the shell's standard words): the four steps the
// roster needs are required; holidays and clocks are optional; going live ends.
function stepList() {
    return [
        { key: "shifts", n: 1, group: "required", title: _t("Shifts"), icon: "clock", next: _t("Next: build the working week") },
        { key: "weeks", n: 2, group: "required", title: _t("Working weeks"), icon: "repeat", next: _t("Next: choose who works what") },
        { key: "people", n: 3, group: "required", title: _t("Who works what"), icon: "users", next: _t("Next: late and overtime rules") },
        { key: "rules", n: 4, group: "required", title: _t("Late and overtime rules"), icon: "sliders", next: _t("Next: holidays") },
        { key: "holidays", n: 5, group: "optional", title: _t("Holidays"), icon: "calendar", next: _t("Next: time clocks") },
        { key: "clocks", n: 6, group: "optional", title: _t("Time clocks"), icon: "plug", next: _t("Next: check and go live") },
        { key: "live", n: 7, group: "finish", title: _t("Check and go live"), icon: "send", next: "" },
    ];
}

export class SetupStudio extends Component {
    static template = "pb_workforce_setup.SetupStudio";
    static components = { GuidedStudio, HubBackChip, StepShifts, StepWeeks, StepPeople, StepRules, StepHolidays, StepClocks, StepLive, PreviewPanel };
    static props = { "*": true };

    setup() {
        this.orm = useService("orm");
        this.icon = icon;
        this.steps = stepList();
        this.toastClose = TOAST_CLOSE;
        this.noSkip = NO_SKIP;
        this.back = hubBack(this.props);
        this.guards = new Set();
        // the step asked for by the URL or by the door that opened us; none
        // = the first step that is not done yet, known once loaded (P5a)
        this.askedStep = this.initialStep();
        this.state = useState({
            loading: true,
            error: "",
            data: null,
            step: this.askedStep || "shifts",
            menuOpen: false,
            menuBusy: false,
            personId: false,
            // step 4: the screen's values, unsaved edits included (the pay
            // example on the right works them out as you type)
            rules: null,
            rulesRev: 0,
            rulesInvalid: false,
            confirming: false,
            // steps 5 and 6: the bar's one solid button, set by the step
            // ({label, icon, run, busy}) — "Confirm" until the step is done
            bars: {},
        });
        // step 3 opens on a quick filter when another step sends people there
        this.peopleFilter = null;
        // step 7's 12-week plan, kept for the whole visit (P5a): moving between
        // steps does not work it out again unless something it reads changed
        this.livePlan = null;
        this.rulesBusy = false;
        this.confirmFn = null;
        const studio = this;
        // The studio API the children call. A plain object, so a child never
        // needs the root component itself.
        this.api = {
            addGuard: (fn) => this.addGuard(fn),
            go: (key) => this.go(key),
            refresh: () => this.refresh(),
            // P6: the step on screen registers how to reload itself, so an
            // Undo pressed after the step that made the change was left and
            // opened again still runs (the studio's own call) and redraws
            // the step that is on screen now
            registerReload: (fn) => {
                this.reloader = fn;
                return () => {
                    if (this.reloader === fn) {
                        this.reloader = null;
                    }
                };
            },
            reloadStep: () => this.reloadStep(),
            putShift: (row) => this.put("shifts", row),
            dropShift: (id) => this.drop("shifts", id),
            putWeek: (row) => this.put("weeks", row),
            dropWeek: (id) => this.drop("weeks", id),
            setPerson: (id) => this.setPerson(id),
            stepMeta: (key) => this.steps.find((s) => s.key === key),
            toast: (msg, opts) => this.toast(msg, opts),
            get rules() { return studio.state.rules; },
            get rulesInvalid() { return studio.state.rulesInvalid; },
            rulesEdited: () => { this.state.rulesRev++; },
            setRules: (payload) => {
                this.state.rules = payload ? deepClone(payload) : null;
                this.state.rulesRev++;
            },
            setRulesBusy: (busy) => { this.rulesBusy = !!busy; },
            setRulesInvalid: (bad) => { this.state.rulesInvalid = !!bad; },
            setConfirming: (on) => { this.state.confirming = !!on; },
            setBar: (key, bar) => {
                if (bar) {
                    this.state.bars[key] = bar;
                } else {
                    delete this.state.bars[key];
                }
            },
            goFiltered: (key, filter) => {
                this.peopleFilter = filter || null;
                return this.go(key);
            },
            takePeopleFilter: () => {
                const f = this.peopleFilter;
                this.peopleFilter = null;
                return f;
            },
            onConfirm: (fn) => {
                this.confirmFn = fn;
                return () => { if (this.confirmFn === fn) { this.confirmFn = null; } };
            },
            get livePlan() { return studio.livePlan; },
            set livePlan(plan) { studio.livePlan = plan; },
            get motion() {
                return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
            },
        };
        // The shared shell draws the chrome and owns the current step; a move
        // runs every step guard first (`onLeaveStep`) and `onSelect` mirrors
        // the step here in the same tick. No step is locked, nothing is
        // saved by the shell, no leave dialog (steps save themselves).
        this.studio = useGuidedStudio({
            steps: this.steps,
            status: (key) => this.status(key),
            initialStep: () => this.state.step,
            scroll: "smooth",
            arrowsMove: true,
            onLeaveStep: () => this.runGuards(),
            onSelect: (key) => { this.state.step = key; this.keepSettingsStep(key); },
            primary: () => this.primary(),
            inactive: () => this.keysOff(),
        });
        if (this.props.inSettings) {
            // SETTINGSFLOW P8c, inside a Settings step: a move of the Settings page (another step, First time /
            // Later on, the helper) runs this studio's step guards first, as its own moves do
            if (this.env.pbSettingsGuard) {
                const off = this.env.pbSettingsGuard(() => this.runGuards());
                onWillUnmount(off);
            }
            // the Workforce menu's grouped tabs run it before switching tab (ceilings.js, workspace.js)
            if (this.env.pbWorkforce) {
                const guard = () => this.runGuards();
                this.env.pbWorkforce.guard = guard;
                onWillUnmount(() => {
                    if (this.env.pbWorkforce?.guard === guard) {
                        this.env.pbWorkforce.guard = null;
                    }
                });
            }
        }
        // Record the step in the action's state now, not only on a change:
        // the action service writes the URL from that state once mounted, and
        // without it a reload on `?step=weeks` loses the parameter (WS4).
        if (this.askedStep) {
            this.props.updateActionState?.({ step: this.state.step });
        }
        onWillStart(() => this.load());
        // the "..." menu: focus on the chosen arrangement once it is drawn;
        // it closes on Escape (focus back on its button) and on any click outside
        useEffect(() => {
            if (this.state.menuOpen) {
                this.studio.rootEl?.querySelector(".pbws-menu-pop [aria-checked='true']")?.focus();
            }
        }, () => [this.state.menuOpen]);
        useExternalListener(window, "keydown", (ev) => this.onMenuKey(ev), { capture: true });
        useExternalListener(window, "pointerdown", (ev) => {
            if (this.state.menuOpen && !ev.target.closest?.(".pbws-menu")) {
                this.state.menuOpen = false;
            }
        }, { capture: true });
        // a toast that shows while the window is resized stays above the bulk bar
        useExternalListener(window, "resize", () => {
            if (this.studio.state.toast) {
                this.liftToast();
            }
        });
    }

    // ------------------------------------------------------------ the URL
    initialStep() {
        if (this.props.inSettings) {
            // inside a Settings step: never the address, never an action's context (SETTINGSFLOW P8c)
            if (STEP_KEYS.includes(this.props.startStep)) {
                return this.props.startStep;
            }
            let kept = "";
            try {
                kept = window.sessionStorage.getItem(SETTINGS_STEP_KEY) || "";
            } catch {
                // private mode
            }
            return STEP_KEYS.includes(kept) ? kept : null;
        }
        const keys = STEP_KEYS;
        const ctx = this.props.action?.context || {};
        const cur = router.current || {};
        const mine = [this.props.action?.id, this.props.action?.xml_id, this.props.action?.path, ACTION_XMLID]
            .filter(Boolean).map(String);
        if (cur.step && keys.includes(cur.step) && mine.includes(String(cur.action))) {
            return cur.step;
        }
        for (const asked of [ctx.pb_wfs_step, ctx.pb_setup_step, SECTION_STEP[ctx.pb_workspace_section]]) {
            if (asked && keys.includes(asked)) {
                return asked;
            }
        }
        return null;
    }

    /** SETTINGSFLOW P8c: inside a Settings step (Set up Workforce, not Attendance connectors, which always opens
     *  on its own step) the step the person is on is remembered for this browser tab. */
    keepSettingsStep(key) {
        if (!this.props.inSettings || this.props.startStep) {
            return;
        }
        try {
            window.sessionStorage.setItem(SETTINGS_STEP_KEY, key);
        } catch {
            // private mode
        }
    }

    /** No step asked for: open on the first step that is not done yet, or on
     *  "Check and go live" when every step is (P5a §2.5). */
    landingStep(data) {
        const open = (data.steps || []).find((s) => s.state !== "done");
        return open ? open.key : "live";
    }

    // ------------------------------------------------------------ data
    async load() {
        const seq = (this.seq = (this.seq || 0) + 1);
        this.state.loading = !this.state.data;
        this.state.error = "";
        try {
            const data = await this.orm.call(MODEL, "load", [this.state.personId || false]);
            if (seq === this.seq) {
                if (!this.state.data && this.props.action?.context?.pb_wfs_menu && data.menu?.can_switch) {
                    this.state.menuOpen = true;
                }
                if (!this.askedStep && !this.state.data) {
                    // land without a move (no scroll, no focus), as before
                    this.studio.state.step = this.state.step = this.landingStep(data);
                    this.props.updateActionState?.({ step: this.state.step });
                }
                this.state.data = data;
                this.state.personId = data.person ? data.person.id : false;
                this.state.rules = data.rules ? deepClone(data.rules) : null;
                this.state.rulesRev++;
            }
        } catch (e) {
            if (seq === this.seq) {
                this.state.error = errorText(e);
            }
        } finally {
            if (seq === this.seq) {
                this.state.loading = false;
            }
        }
    }

    /** One load()-style refresh after any save; a late reply never wins. */
    async refresh() {
        const seq = (this.seq = (this.seq || 0) + 1);
        try {
            const data = await this.orm.call(MODEL, "load", [this.state.personId || false]);
            if (seq === this.seq && this.state.data) {
                Object.assign(this.state.data, data);
                // never over the top of rule edits that are still being saved
                if (data.rules && !this.rulesBusy) {
                    this.state.rules = deepClone(data.rules);
                    this.state.rulesRev++;
                }
            }
        } catch (e) {
            if (seq === this.seq) {
                this.toast(errorText(e), { kind: "error" });
            }
        }
    }

    retry() {
        this.state.data = null;
        this.load();
    }

    put(list, row) {
        const rows = this.state.data[list];
        const i = rows.findIndex((r) => r.id === row.id);
        if (i >= 0) {
            rows[i] = row;
        } else {
            rows.push(row);
        }
    }

    drop(list, id) {
        const rows = this.state.data[list];
        const i = rows.findIndex((r) => r.id === id);
        if (i >= 0) {
            rows.splice(i, 1);
        }
    }

    /** The right panel follows one person: fetch only that person's week
     *  (a whole load() per row click would recount every step). */
    async setPerson(id) {
        if (!id || id === this.state.personId) {
            return;
        }
        this.state.personId = id;
        const seq = (this.personSeq = (this.personSeq || 0) + 1);
        try {
            const person = await this.orm.call(MODEL, "person_week", [id]);
            if (seq === this.personSeq && this.state.data && this.state.personId === id) {
                this.state.data.person = person;
            }
        } catch (e) {
            if (seq === this.personSeq) {
                this.toast(errorText(e), { kind: "error" });
            }
        }
    }

    // ------------------------------------------------------------ steps
    addGuard(fn) {
        this.guards.add(fn);
        return () => this.guards.delete(fn);
    }

    /** Move to a step: the shell refuses while a move is running, runs every
     *  step guard (a refused save stays where its sentence is), then changes
     *  the step, the URL, scrolls up and focuses the step's question. */
    go(key) {
        return this.studio.go(key);
    }
    async runGuards() {
        for (const guard of [...this.guards]) {
            if (!(await guard())) {
                return false;       // a refused save stays where its sentence is
            }
        }
        return true;
    }

    // ------------------------------------------------------------ the toast
    /**
     * The studio's toast (the shell's): a dark pill at the bottom of the
     * screen, ~8 s, with Undo when the change can be undone. One at a time;
     * a new one replaces the last. While step 3's bulk bar shows, the pill
     * sits above it (`--pbgs-toast-bottom`, setup_studio.scss). Used by every
     * step instead of the web client's top-right notifications.
     */
    toast(msg, opts = {}) {
        const undo = opts.undo || null;
        this.liftToast();
        this.studio.toast(msg, {
            kind: opts.kind || "ok",
            ms: opts.ms || TOAST_MS,
            action: undo ? { label: _t("Undo"), icon: "undo", run: () => this.onToastUndo(undo) } : null,
        });
    }
    /** Step 3's bulk bar sits at the bottom of the screen: the toast goes
     *  above it. The stylesheet lifts it for a one-line bar; a bar that wraps
     *  (narrow centre column) is measured here so the toast never covers it. */
    liftToast() {
        const root = this.studio.rootEl;
        if (!root) {
            return;
        }
        root.style.removeProperty("--pbgs-toast-bottom");
        const bar = root.querySelector(".pbws-bulk");
        if (!bar) {
            return;
        }
        const base = parseFloat(getComputedStyle(root).getPropertyValue("--pbgs-toast-bottom")) || 28;
        const need = Math.ceil(window.innerHeight - bar.getBoundingClientRect().top + 20);
        if (need > base) {
            root.style.setProperty("--pbgs-toast-bottom", `${need}px`);
        }
    }
    /**
     * The ONE undo path (P6). A toast's `undo` is `{ method, args, kind }`:
     * the studio makes the call with its own services (a step that has been
     * left meanwhile can no longer call the server), then reloads the step on
     * screen and the studio data (rail, person panel) BEFORE saying it is
     * undone — the table never keeps showing the change it just took back.
     * The shell has closed the toast before this runs.
     */
    async onToastUndo(u) {
        if (!u || this.undoing) {
            return;
        }
        this.undoing = true;
        let res;
        try {
            res = await this.orm.call(MODEL, u.method, u.args || []);
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
            return;
        } finally {
            this.undoing = false;
        }
        await Promise.all([this.reloadStep(), this.refresh()]);
        this.toast(res?.summary || "", { kind: u.kind || "info" });
    }
    async reloadStep() {
        try {
            await this.reloader?.();
        } catch {
            // the step shows its own load error
        }
    }

    // ------------------------------------------------------------ the "..." menu
    /** Administrators only: how the Workforce menu is arranged for this
     *  company (the switch that lived on the old setup screen; it must stay
     *  doable on screen). The same company write as before. */
    get menu() { return this.data?.menu || null; }
    toggleMenu() {
        this.state.menuOpen = !this.state.menuOpen;
    }
    onMenuKey(ev) {
        if (ev.key === "Escape" && this.state.menuOpen) {
            ev.preventDefault();
            ev.stopPropagation();
            this.state.menuOpen = false;
            this.studio.rootEl?.querySelector(".pbws-menu-btn")?.focus();
        }
    }
    async setGrouped(grouped) {
        const m = this.menu;
        if (!m || this.state.menuBusy) {
            return;
        }
        if (m.grouped === grouped) {
            this.state.menuOpen = false;
            return;
        }
        this.state.menuBusy = true;
        try {
            m.grouped = await this.orm.call(MODEL, "set_workforce_menu", [grouped]);
            this.state.menuOpen = false;
            this.toast(grouped ? _t("The Workforce menu now shows grouped tabs.") : _t("The Workforce menu is back to the classic menu."));
            this.studio.rootEl?.querySelector(".pbws-menu-btn")?.focus();
        } catch (e) {
            this.toast(errorText(e), { kind: "error" });
        } finally {
            this.state.menuBusy = false;
        }
    }

    // ------------------------------------------------------------ step 4 confirm
    /** On step 4, while the rules can still be changed, the bar's one solid
     *  button confirms them instead of moving on (design of record). */
    get confirmShown() {
        return this.state.step === "rules" && !!this.state.rules?.can_edit;
    }
    /** Steps 5 and 6: the bar's solid button while the step can be confirmed. */
    get bar() {
        return this.state.bars[this.state.step] || null;
    }
    async runBar() {
        const bar = this.bar;
        if (bar && !bar.busy) {
            await bar.run();
        }
    }
    get confirmLabel() {
        return this.state.rules?.state === "revision" ? _t("Confirm the new version") : _t("These rules are right. Confirm");
    }
    async confirmRules() {
        if (this.state.confirming || !this.confirmFn) {
            return;
        }
        await this.confirmFn();
    }
    /** The bar's one solid button, as drawn: Confirm on step 4 while the rules
     *  can change, else the step's own action, else the next step; none on
     *  step 7. Ctrl/Cmd+Enter presses exactly that button. */
    get primaryKind() {
        return this.confirmShown ? "confirm" : this.bar ? "bar" : this.nextStep ? "next" : "";
    }
    primary() {
        const kind = this.primaryKind;
        if (kind === "confirm") {
            return this.confirmRules();
        }
        if (kind === "bar") {
            return this.runBar();
        }
        if (kind === "next") {
            return this.go(this.nextStep.key);
        }
    }
    /** The shell's keys rest while there is nothing to move through, while the
     *  "..." menu is open and while a step's drawer or inline question is open. */
    keysOff() {
        return this.state.loading || !this.state.data || this.state.menuOpen
            || Boolean(this.studio.rootEl?.querySelector('[role="dialog"], [role="alertdialog"]'));
    }

    get data() { return this.state.data; }
    get current() { return this.steps.find((s) => s.key === this.state.step) || this.steps[0]; }
    get nextStep() { return this.steps[this.current.n] || null; }
    status(key) {
        return (this.data?.steps || []).find((s) => s.key === key) || { state: "todo", text: "" };
    }
    get skeletonRows() { return [1, 2, 3, 4, 5, 6, 7]; }
}

registry.category("actions").add("pb_workforce_setup_studio", SetupStudio);
