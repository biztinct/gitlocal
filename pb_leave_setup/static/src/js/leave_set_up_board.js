/** @odoo-module **/
/**
 * LEAVESETUP P2 — step 2 of Leave set-up, "Who approves each kind?".
 *
 * One lane per approval path (the ready-made four in a fixed order, then the
 * company's own paths), each kind of leave a card on the lane of its MAIN
 * path. A path for one part of the business holds EXCEPTIONS: the kind keeps
 * its main path and those people follow this one (LS4). A kind moves by drag
 * (desktop), by "Move here" after picking it (any screen, keyboard too) or by
 * its "Move to…" picker (phones). Every change is saved at once through
 * `pb.leave.setup` and the page is read again; nothing here works anything
 * out that the server has not said.
 *
 * R1 — no `t-as` variable is named lt/gt/lte/gte/and/or/not/in.
 * R2 — icons are the shell's cached markup (`gsIcon`).
 * R3 — every sentence is a `_t()` literal or comes from the server translated.
 */
import { Component, onWillUnmount, useEffect, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { GsField, GsRowPanel, GsSwitchRow } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";

export const MODEL = "pb.leave.setup";
const MAX_STEPS = 6;
/** LEAVEPICK — the steps that ask whoever holds a responsibility. */
const ROLE_KINDS = ["hr", "payroll", "role"];
/** The steps with their own "Add" button (not in the plain list). */
const OWN_BUTTONS = ["person", "people", "role"];

/** The server's sentence from a refused call, else the fallback. */
export function refusal(error, fallback) {
    return error?.data?.message || error?.message?.data?.message || fallback;
}

/** The question asked before a shared kind's change reaches other companies (P3, C1): who they are, then the
 *  server's line. For `studio.confirm` (a promise of true / false). */
export function sharedAsk(confirm) {
    return {
        title: _t("Change it for %s too?", confirm.companies.join(", ")), line: confirm.line,
        ok: _t("Change it for all of them"), safe: "cancel",
    };
}

/**
 * Put a kind on a path; a kind other companies share asks first (`{confirm}`), then repeats with `confirmed`.
 * Answers `false` when the person says no (nothing was written), else the server's answer.
 */
export async function setKindPath(orm, ask, kindId, pathId) {
    const answer = await orm.call(MODEL, "set_kind_path", [kindId, pathId]);
    if (!answer || !answer.confirm) { return answer; }
    if (!(await ask(sharedAsk(answer.confirm)))) { return false; }
    return orm.call(MODEL, "set_kind_path", [kindId, pathId], { confirmed: true });
}

/**
 * A person picker: type a few letters, pick one of the people the server
 * offers (`search_people`: logins of this company; `search_employees`: the
 * company's people, for the example).
 */
export class LsPersonSearch extends Component {
    static template = "pb_leave_setup.LsPersonSearch";
    static props = ["method", "value", "onPick", "label", "placeholder?", "error?", "disabled?", "dark?"];
    icon = gsIcon;
    setup() {
        this.orm = useService("orm");
        this.state = useState({ editing: false, term: "", rows: [], open: false });
        this.seq = 0;
        this.timer = null;
        onWillUnmount(() => clearTimeout(this.timer));
    }
    async search() {
        const seq = ++this.seq;
        try {
            const rows = await this.orm.silent.call(MODEL, this.props.method, [this.state.term]);
            if (seq === this.seq) {
                this.state.rows = rows;
                this.state.open = true;
            }
        } catch {
            if (seq === this.seq) { this.state.rows = []; }
        }
    }
    edit() {
        if (this.props.disabled) { return; }
        this.state.editing = true;
        this.state.term = "";
        this.search();
    }
    onInput(ev) {
        this.state.term = ev.target.value;
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.search(), 200);
    }
    onFocus() { if (!this.state.open) { this.search(); } }
    onKey(ev) {
        if (ev.key === "Escape" && this.props.value) {
            ev.stopPropagation();
            this.state.editing = false;
            this.state.open = false;
        }
    }
    close() { setTimeout(() => { this.state.open = false; }, 180); }
    get typing() { return this.state.editing || !this.props.value; }
    get placeholder() { return this.props.placeholder || _t("Type a name"); }
    pick(row) {
        this.props.onPick(row);
        this.state.editing = false;
        this.state.open = false;
        this.state.term = "";   // a picker that stays open (several people) starts empty again
    }
}

export class LsWhoApproves extends Component {
    static template = "pb_leave_setup.LsWhoApproves";
    static components = { GsField, GsRowPanel, GsSwitchRow, LsPersonSearch };
    static props = ["data", "studio", "focus?", "run", "onData"];
    icon = gsIcon;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            sel: 0, over: 0, showOff: false, flash: "",
            editor: null, adopt: null, adoptBusy: false, saved: "",
        });
        useEffect((focus) => this.applyFocus(focus), () => [this.props.focus]);
    }

    get d() { return this.props.data; }
    /** Words passed to the shell's parts as props (an expression is never
     *  translated by the template, so they are `_t()` here). */
    get w() {
        return {
            path: _t("Approval path"),
            person: _t("Person"),
            standin: _t("Stand-in (needed)"),
            long: _t("Long leave also goes to HR"),
            longLine: _t("When one request is longer than the days below."),
            days: _t("Longer than this many days"),
            unpaid: _t("Unpaid leave also goes to HR"),
            unpaidLine: _t("Uses the kind of leave's own pay answer."),
            payrun: _t("Ask payroll when that month's pay is already being worked out"),
            payrunLine: _t("So a finished payslip is never changed quietly."),
            addPerson: _t("Add a person"),
        };
    }
    get pickLine() { return this.selected ? _t("%s: pick a path below", this.selected.name) : ""; }
    onlyWords(path) { return _t("%s only", path.division.name); }
    stopWords(path) { return _t("Stop using this path for %s", path.division.name); }
    emptyPartWords(path) { return _t("Move a kind here to use this path for %s only.", path.division.name); }
    moveToWords(kind) { return _t("Move %s to", kind.name); }
    get canWrite() { return Boolean(this.d.can_write); }
    get kindsById() {
        const out = {};
        for (const k of this.d.kinds) { out[k.id] = k; }
        return out;
    }
    get offCount() { return this.d.kinds.filter((k) => !k.active).length; }
    get stepLabels() {
        const out = {};
        for (const s of this.d.step_kinds || []) { out[s.key] = s.label; }
        return out;
    }

    // ------------------------------------------------------------ focus
    applyFocus(focus) {
        if (!focus) { return; }
        if (focus.kind) { this.state.sel = focus.kind; }
        const key = focus.kind ? "kind-" + focus.kind : focus.path ? "lane-" + focus.path : focus.adopt ? "adopt" : "";
        this.state.flash = key;
        requestAnimationFrame(() => {
            document.getElementById("pblsu-" + key)?.scrollIntoView?.({ block: "center", behavior: "smooth" });
        });
    }

    // ------------------------------------------------------------ lanes
    laneKinds(path) {
        if (path.division) { return []; }
        return path.kinds.map((id) => this.kindsById[id]).filter((k) => k && (k.active || this.state.showOff));
    }
    laneExceptions(path) {
        return path.exceptions.map((e) => ({ ...e, kind: this.kindsById[e.kind_id] }))
            .filter((e) => e.kind && (e.kind.active || this.state.showOff));
    }
    exceptWords(kind) {
        if (!kind.exceptions.length) { return ""; }
        return _t("except %s", kind.exceptions.map((e) => e.division.name).join(", "));
    }
    stepWords(step) {
        let words = step.label;
        if (step.kind === "person" && step.user) {
            words = step.standin ? _t("%(person)s or %(standin)s", { person: step.user.name, standin: step.standin.name }) : step.user.name;
        }
        return step.tell_only ? _t("%s (told only)", words) : words;
    }
    stepIcon(step) {
        if (step.tell_only) { return "bell"; }
        return ["hr", "payroll", "role", "people"].includes(step.kind) ? "users" : "user";
    }
    countWords(path) {
        const n = path.division ? path.exceptions.length : path.kinds.length;
        return n === 1 ? _t("1 kind") : _t("%s kinds", n);
    }
    get selected() { return this.state.sel ? this.kindsById[this.state.sel] : null; }
    onLane(path) {
        const k = this.selected;
        if (!k) { return false; }
        return path.division
            ? k.exceptions.some((e) => e.path_id === path.id)
            : k.main_path_id === path.id;
    }
    moveLabel(path) {
        return path.division ? _t("Use for %s", path.division.name) : _t("Move here");
    }
    pick(kind) {
        this.state.sel = this.state.sel === kind.id ? 0 : kind.id;
    }
    async move(path, kindId = this.state.sel) {
        if (!kindId || !this.canWrite) { return; }
        this.state.sel = 0;
        const ok = await this.props.run(() => setKindPath(this.orm, (ask) => this.props.studio.confirm(ask), kindId, path.id));
        if (ok) { this.state.flash = "kind-" + kindId; }
    }
    moveTo(kind, ev) {
        const path = this.d.paths.find((p) => p.id === parseInt(ev.target.value, 10));
        ev.target.value = "";
        if (path) { this.move(path, kind.id); }
    }
    moveOptions(kind) {
        return this.d.paths.filter((p) => p.ready_key !== "none" || !p.division)
            .filter((p) => (p.division ? !kind.exceptions.some((e) => e.path_id === p.id) : p.id !== kind.main_path_id));
    }
    async removeException(use) {
        await this.props.run(() => this.orm.call(MODEL, "remove_exception", [use.use_id]));
    }
    // drag: an enhancement on wide screens; "Move here" does the same
    onDragStart(kind, ev) {
        ev.dataTransfer?.setData("text/plain", String(kind.id));
        this.state.sel = kind.id;
    }
    onDragOver(path, ev) {
        if (!this.canWrite) { return; }
        ev.preventDefault();
        this.state.over = path.id;
    }
    onDragLeave(path, ev) {
        if (!ev.currentTarget.contains(ev.relatedTarget)) { this.state.over = 0; }
    }
    onDrop(path, ev) {
        ev.preventDefault();
        this.state.over = 0;
        const id = parseInt(ev.dataTransfer?.getData("text/plain") || "0", 10) || this.state.sel;
        if (id && !(this.kindsById[id] && (path.division
            ? this.kindsById[id].exceptions.some((e) => e.path_id === path.id)
            : this.kindsById[id].main_path_id === path.id))) {
            this.move(path, id);
        } else {
            this.state.sel = 0;
        }
    }
    teamWarn(path) { return (path.warn || [])[0] || ""; }

    // ------------------------------------------------------------ the editor
    blankEditor(path) {
        return {
            id: path ? path.id : 0,
            readonly: Boolean(path && !path.own),
            name: path ? path.name : "",
            unit_key: path && path.division ? path.division.key : "",
            steps: path ? path.steps.map((s) => this.stepCopy(s)) : [this.stepCopy({ kind: "manager" })],
            uses: path ? (path.division ? path.exceptions.length : path.kinds.length) : 0,
            named: null, errors: {}, saving: false, moveTo: "",
        };
    }
    /** One step as the editor holds it (every field, so nothing is lost on save). */
    stepCopy(s) {
        return {
            id: s.id || 0, kind: s.kind, label: s.label || "", user: s.user || false, standin: s.standin || false,
            role_id: s.role_id || 0, grouping_id: s.grouping_id || 0, users: (s.users || []).slice(),
            all_must: Boolean(s.all_must), tell_only: Boolean(s.tell_only),
        };
    }
    openPath(path) { this.state.editor = this.blankEditor(path); }
    newPath() { this.state.editor = this.blankEditor(null); }
    closeEditor() { this.state.editor = null; }
    get E() { return this.state.editor; }
    get editorTitle() {
        const e = this.E;
        if (e.readonly) { return e.name; }
        return e.id ? _t("Change your path") : _t("Your own path");
    }
    get freeKinds() {
        const used = new Set(this.E.steps.map((s) => s.kind));
        return (this.d.step_kinds || []).filter((s) => !OWN_BUTTONS.includes(s.key) && !used.has(s.key));
    }
    // ------------------------------------------------- LEAVEPICK: the pickers
    /** Groupings a team or a responsibility can be "for the person's …" (Settings › Group). */
    get stepGroupings() { return (this.d.groupings || []).filter((g) => g.for_steps); }
    /** Groupings a path can be for one unit of. */
    get pathGroupings() { return (this.d.groupings || []).filter((g) => g.units.length); }
    get roles() { return this.d.roles || []; }
    isRoleStep(es) { return ROLE_KINDS.includes(es.kind); }
    forWords(g) { return _t("for the person's %s", g.phrase); }
    unitWords(g, u) { return u.people === 1 ? _t("%s (1 person)", u.name) : _t("%(unit)s (%(n)s people)", { unit: u.name, n: u.people }); }
    setGrouping(es, ev) { es.grouping_id = parseInt(ev.target.value, 10) || 0; this.touch(); }
    setRole(es, ev) { es.role_id = parseInt(ev.target.value, 10) || 0; this.touch(); }
    setAllMust(es, ev) { es.all_must = ev.target.value === "all"; this.touch(); }
    setTell(es, ev) { es.tell_only = Boolean(ev.target.checked); this.touch(); }
    addRole() {
        if (!this.canAdd || !this.roles.length) { return; }
        this.E.steps.push(this.stepCopy({ kind: "role", role_id: this.roles[0].id }));
        this.touch();
    }
    addPeople() {
        if (!this.canAdd) { return; }
        this.E.steps.push(this.stepCopy({ kind: "people" }));
        this.touch();
    }
    addMember(es, row) {
        if (!es.users.some((u) => u.id === row.id)) { es.users.push({ id: row.id, name: row.name }); }
        this.touch();
    }
    dropMember(es, index) { es.users.splice(index, 1); this.touch(); }
    removeWords(u) { return _t("Remove %s", u.name); }
    /** What a step says in the read-only view and in "Who is asked". */
    stepTitle(es) {
        if (es.kind === "person" && es.user) { return es.user.name; }
        return es.label || this.stepLabels[es.kind] || "";
    }
    get canAdd() { return this.E.steps.length < MAX_STEPS; }
    touch() { this.E.errors = {}; }
    setName(ev) { this.E.name = ev.target.value; this.touch(); }
    setUnit(ev) { this.E.unit_key = ev.target.value || ""; this.touch(); }
    addStep(kind) {
        if (!this.canAdd) { return; }
        this.E.steps.push(this.stepCopy({ kind }));
        this.touch();
    }
    openNamed() { this.E.named = { user: false, standin: false }; this.touch(); }
    addNamed() {
        const n = this.E.named;
        if (!n.user || !n.standin) {
            this.E.errors = { named: _t("Choose the person and a stand-in.") };
            return;
        }
        if (n.user.id === n.standin.id) {
            this.E.errors = { named: _t("The stand-in must be someone else.") };
            return;
        }
        this.E.steps.push(this.stepCopy({ kind: "person", user: n.user, standin: n.standin }));
        this.E.named = null;
        this.touch();
    }
    removeStep(index) { this.E.steps.splice(index, 1); this.touch(); }
    shiftStep(index, by) {
        const steps = this.E.steps, to = index + by;
        if (to < 0 || to >= steps.length) { return; }
        [steps[index], steps[to]] = [steps[to], steps[index]];
        this.touch();
    }
    pickPerson(index, field, row) {
        this.E.steps[index][field] = row;
        this.touch();
    }
    stepError(index, field) { return this.E.errors["step:" + index + ":" + field] || ""; }
    async savePath() {
        const e = this.E;
        e.saving = true;
        const vals = {
            name: e.name, unit_key: e.unit_key || false,
            steps: e.steps.map((s) => ({
                id: s.id || 0, kind: s.kind, user_id: s.user ? s.user.id : false, standin_user_id: s.standin ? s.standin.id : false,
                role_id: s.role_id || false, grouping_id: s.grouping_id || false, user_ids: s.users.map((u) => u.id),
                all_must: Boolean(s.all_must), tell_only: Boolean(s.tell_only),
            })),
        };
        let answer = null;
        const ok = await this.props.run(async () => {
            answer = await this.orm.call(MODEL, "save_path", [e.id || 0, vals]);
            return answer.ok !== false;
        });
        e.saving = false;
        if (answer && answer.ok === false) {
            e.errors = { [answer.field]: answer.message };
            return;
        }
        if (ok) {
            this.state.editor = null;
            this.state.flash = "lane-" + answer.path.id;
            this.props.studio.toast(_t("Path saved."), { kind: "ok" });
        }
    }
    async copyPath() {
        try {
            const draft = await this.orm.call(MODEL, "copy_path", [this.E.id]);
            this.state.editor = this.blankEditor(draft);
            this.state.editor.id = 0;
            this.state.editor.uses = 0;
        } catch (error) {
            this.props.studio.toast(refusal(error, _t("That could not be copied.")), { kind: "error" });
        }
    }
    get moveChoices() {
        const e = this.E;
        const unit = e.unit_key || "";
        const out = this.d.paths.filter((p) => p.id !== e.id && (p.division ? p.division.key : "") === unit)
            .map((p) => ({ value: String(p.id), label: p.name }));
        if (unit) { out.unshift({ value: "main", label: _t("Their main path") }); }
        return out;
    }
    get usesWords() {
        const n = this.E.uses;
        return n === 1 ? _t("1 kind uses this path. Move it first:") : _t("%s kinds use this path. Move them first:", n);
    }
    async removePath() {
        const e = this.E;
        if (e.uses && !e.moveTo) {
            e.errors = { move: _t("Choose where its kinds go.") };
            return;
        }
        const yes = await this.props.studio.confirm({
            title: _t("Remove this path?"),
            line: e.uses ? _t("Its kinds move first. Requests already waiting keep their path.") : _t("Nothing uses it."),
            ok: _t("Remove"), safe: "cancel",
        });
        if (!yes) { return; }
        const ok = await this.props.run(() => this.orm.call(MODEL, "delete_path", [e.id, e.moveTo === "main" ? "main" : (parseInt(e.moveTo, 10) || false)]));
        if (ok) {
            this.state.editor = null;
            this.props.studio.toast(_t("Path removed."), { kind: "ok" });
        }
    }

    // ------------------------------------------------------------ extra checks
    async setExtra(key, value) {
        const ok = await this.props.run(() => this.orm.call(MODEL, "set_extras", [{ [key]: value }]));
        if (ok) { this.state.saved = key; }
        return ok;
    }
    get teamLine() {
        const seats = this.d.seats;
        const hr = seats.hr.length ? seats.hr.join(", ") : _t("nobody yet");
        const pay = seats.payroll.length ? seats.payroll.join(", ") : _t("nobody yet");
        return { hr, pay };
    }
    async openPeople() {
        const action = await this.orm.call(MODEL, "get_people_action", []);
        if (action) { this.action.doAction(action); }
    }

    // ------------------------------------------------------------ switching over
    async openAdopt() {
        try {
            this.state.adopt = await this.orm.call(MODEL, "adoption_preview", []);
        } catch (error) {
            this.props.studio.toast(refusal(error, _t("That could not be read just now.")), { kind: "error" });
        }
    }
    closeAdopt() { this.state.adopt = null; }
    async adopt() {
        this.state.adoptBusy = true;
        let data = null;
        const ok = await this.props.run(async () => {
            data = await this.orm.call(MODEL, "adopt_paths", []);
        }, { reload: false });
        this.state.adoptBusy = false;
        if (ok && data) {
            this.state.adopt = null;
            this.props.onData(data);
            this.props.studio.toast(_t("Leave now follows these approval paths."), { kind: "ok" });
        }
    }
    get bannerLine() {
        const legacy = this.d.legacy || {};
        if (legacy.state === "default" || legacy.state === "custom") {
            return _t("Today the steps set under Approvals decide who approves leave, not these paths.");
        }
        return (legacy.lines || [])[0] || "";
    }
    /** P3 (C4): what today's set-up does, in one quiet line, when the bold line does not already say it. */
    get todayLine() {
        const first = ((this.d.legacy || {}).lines || [])[0] || "";
        return first === this.bannerLine ? "" : first;
    }
}
