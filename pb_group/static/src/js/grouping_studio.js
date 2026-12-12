/** @odoo-module **/
/**
 * GROUPINGS P1 — the "Add a grouping" studio, on the shared guided shell.
 *
 * Three steps (handover §6): which field splits the people, the units (merge,
 * split, rename), and check and name it. Everything is saved on the server
 * the moment it is done — picking a field makes (or re-aims) the reader's
 * draft, every merge, split and rename is one call that returns the whole
 * Group room — so closing the studio never loses work, and the draft is
 * offered again on the Groupings card as "Unfinished — continue".
 *
 * The "Try it" card asks the SERVER which unit a person lands in
 * (`try_grouping_person`, the same resolver approvals will call); nothing is
 * worked out here.
 *
 * Rules kept from the Group screen: every icon from the shared set, every
 * sentence one expression (no adjacent string literals), Escape listened for
 * in the capture phase and never swallowed.
 */
import { Component, onMounted, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { router } from "@web/core/browser/router";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { GuidedStudio, useGuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { GsChecklist, GsDone, GsExample } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";

const MODEL = "pb.group.room";
const HOME = "pb_group.action_pb_group";
/** Above this many units the list scrolls and a search box appears. */
const MANY = 60;

/** Lower case without accents, for the field search ("Vị trí" = "vi tri"). */
function fold(text) {
    return String(text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "")
        .replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase().trim();
}

export class PbGroupingStudio extends Component {
    static template = "pb_group.GroupingStudio";
    static props = { "*": true };
    static components = { GuidedStudio, GsChecklist, GsDone, GsExample };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        const context = (this.props.action && this.props.action.context) || {};
        const kept = this.props.state || {};
        this.state = useState({
            loading: true,
            failed: "",
            room: null,
            id: Number(kept.grouping || context.pb_grouping_id || 0) || 0,
            error: "",
            busy: false,
            ticks: {},
            search: "",
            tryTerm: "",
            tryPeople: [],
            tryPick: 0,
            tryAnswer: null,
            tryBusy: false,
            tryFailed: false,
            done: null,
            // GROUPINGS P5 — "Another field"
            otherOpen: false,
            otherSearch: "",
            otherPick: "",
            peek: null,
            peekBusy: false,
            peekFailed: false,
        });
        this.wantField = kept.grouping ? "" : (context.pb_field || "");
        this.wantStep = kept.step || "";
        this.steps = [
            { key: "field", group: "required", title: _t("Split by"),
              heading: _t("What splits your people?"),
              lead: _t("Pick one field. Its values become the units.") },
            { key: "units", group: "required", title: _t("Units"),
              heading: _t("The units"),
              lead: _t("One per value, ready to use. Tick two or more to merge.") },
            { key: "check", group: "finish", title: _t("Check and name"),
              heading: _t("Check and name it"),
              lead: _t("Give it a name people will recognise.") },
        ];
        this.studio = useGuidedStudio({
            steps: this.steps,
            status: (key) => this.status(key),
            backXmlid: HOME,
            primary: () => this.primary(),
            inactive: () => !this.state.room || !!this.state.done,
        });
        this._escape = (ev) => this.onEscape(ev);
        onMounted(() => {
            window.addEventListener("keydown", this._escape, { capture: true });
            this.load();
        });
        onWillUnmount(() => {
            window.removeEventListener("keydown", this._escape,
                                       { capture: true });
        });
    }

    icon(name, size = 16) { return gsIcon(name, size); }
    num(value) { return Number(value || 0).toLocaleString(); }

    people(count) {
        return Number(count || 0) === 1
            ? _t("1 person")
            : _t("%(count)s people", { count: this.num(count) });
    }

    // ================================================================ reading
    get room() { return this.state.room || {}; }
    get fields() { return this.room.grouping_fields || []; }

    /** The grouping being edited: a live one by id, else the reader's draft. */
    get grouping() {
        const id = this.state.id;
        const live = (this.room.groupings || []).find(
            (g) => g.id === id && !g.main);
        if (live) { return live; }
        const draft = this.room.grouping_draft;
        if (draft && (!id || draft.id === id)) { return draft; }
        return null;
    }

    get editing() { return !!this.grouping && this.grouping.state === "live"; }
    get units() { return this.grouping ? this.grouping.units : []; }
    get placed() { return this.units.reduce((sum, u) => sum + (u.people || 0), 0); }
    get noValue() { return this.grouping ? this.grouping.no_value : 0; }
    get fieldEntry() {
        const g = this.grouping;
        return g ? this.fields.find((f) => f.field === g.field) || null : null;
    }
    get fieldWord() {
        return this.grouping ? (this.grouping.field_label || "").toLowerCase() : "";
    }
    get allTaken() {
        return !!this.fields.length && this.fields.every((f) => f.taken)
            && this.otherFields.every((f) => f.taken);
    }

    // ====================================================== another field
    /** GROUPINGS P5: every other usable employee field (labels only). */
    get otherFields() { return this.room.grouping_other_fields || []; }
    /** The grouping being edited splits by a field from the list. */
    get onOther() { return !!this.grouping && !!this.grouping.other; }
    get otherOn() { return this.state.otherOpen || this.onOther; }
    get shownOther() {
        const needle = fold(this.state.otherSearch);
        if (!needle) { return this.otherFields; }
        return this.otherFields.filter((f) => fold(f.label).includes(needle));
    }
    get otherEntry() {
        const name = this.state.otherPick;
        return name ? this.otherFields.find((f) => f.field === name) || null : null;
    }
    get otherTileHint() {
        return this.onOther ? this.grouping.field_label
                            : _t("Any other field on the employee record");
    }
    get peekSample() {
        const p = this.state.peek;
        if (!p || p.field !== this.state.otherPick || !(p.sample || []).length) { return ""; }
        return _t("For example: %(values)s", { values: p.sample.join(", ") });
    }
    get peekLines() {
        const p = this.state.peek;
        if (!p || p.field !== this.state.otherPick) { return []; }
        const lines = [];
        if (p.many) {
            lines.push(_t("This would make %(count)s units. That is a lot to name people for.",
                          { count: this.num(p.values) }));
        }
        if (p.scattered) {
            lines.push(_t("Nearly everyone has a different value, so this would not group people."));
        }
        if (!p.values) {
            lines.push(_t("Nobody has a value in this field yet."));
        }
        return lines;
    }

    get shownUnits() {
        const needle = (this.state.search || "").trim().toLowerCase();
        if (!needle) { return this.units; }
        return this.units.filter((u) => (u.name || "").toLowerCase().includes(needle)
            || u.values.some((v) => (v.label || "").toLowerCase().includes(needle)));
    }
    get many() { return this.units.length > MANY; }
    get tickedIds() {
        return this.units.filter((u) => this.state.ticks[u.id]).map((u) => u.id);
    }
    get tickCount() { return this.tickedIds.length; }
    get mergeLabel() {
        return this.tickCount > 1
            ? _t("Merge ticked (%(count)s)", { count: this.tickCount })
            : _t("Merge ticked");
    }
    get newValueLine() {
        return _t("A new %(field)s on an employee record becomes a new unit by itself.",
                  { field: this.fieldWord });
    }

    async load() {
        this.state.loading = true;
        this.state.failed = "";
        try {
            let room = await this.orm.silent.call(MODEL, "get_room", []);
            if (!room.allowed || !room.groupings_on) {
                this.state.failed = _t("Groupings are not switched on yet.");
                return;
            }
            if (!room.can_edit) {
                this.state.failed = _t("Only an administrator can set up groupings.");
                return;
            }
            this.state.room = room;
            if (this.wantField && !this.editing) {
                const field = this.wantField;
                this.wantField = "";
                try {
                    room = await this.orm.silent.call(MODEL, "start_grouping", [field]);
                    this.state.room = room;
                    this.state.id = room.grouping_draft ? room.grouping_draft.id : 0;
                } catch (e) {
                    this.state.error = this._msg(e);
                }
            }
            if (!this.grouping) { this.state.id = 0; }
            else { this.state.id = this.grouping.id; }
            if (this.onOther) {
                // GROUPINGS P5: a draft on a field from the list re-opens it.
                this.state.otherOpen = true;
                if (!this.editing) { this.pickOther({ field: this.grouping.field }); }
            }
            let step = this.wantStep;
            if (!this.steps.some((s) => s.key === step)) {
                step = this.grouping ? "units" : "field";
            }
            this.studio.select(step);
            this.remember();
        } catch (e) {
            this.state.failed = this._msg(e, _t("The groupings could not be read."));
        } finally {
            this.state.loading = false;
        }
    }

    remember() {
        if (this.props.updateActionState) {
            this.props.updateActionState({ grouping: this.state.id || 0,
                                           step: this.studio.state.step });
        }
    }

    /** The server's own sentence, never the platform's (GR17). */
    _msg(error, fallback = "") {
        const data = (error && error.data)
            || (error && error.message && error.message.data);
        const message = data && (data.message
            || (data.arguments && data.arguments[0]));
        return message || fallback || _t("That could not be saved. Try again.");
    }

    /** One server call; the room comes back whole. Refusals show inline. */
    async call(method, args) {
        if (this.state.busy) { return null; }
        this.state.busy = true;
        this.state.error = "";
        this.studio.state.saved = "saving";
        try {
            const room = await this.orm.silent.call(MODEL, method, args);
            this.state.room = room;
            this.studio.state.saved = "saved";
            return room;
        } catch (e) {
            this.state.error = this._msg(e);
            this.studio.state.saved = "saved";
            return null;
        } finally {
            this.state.busy = false;
        }
    }

    // ================================================================ status
    status(key) {
        const g = this.grouping;
        if (key === "field") {
            return g ? { state: "done", text: g.field_label }
                     : { state: "todo", text: _t("Choose a field") };
        }
        if (key === "units") {
            if (!g) { return { state: "todo", text: "—" }; }
            const n = this.units.length;
            const text = n === 1 ? _t("1 unit") : _t("%(count)s units", { count: n });
            return { state: n ? "done" : "warn", text };
        }
        return { state: this.editing ? "done" : "todo",
                 text: (g && g.name) || "—" };
    }

    get chip() {
        if (!this.grouping) { return null; }
        return this.editing ? { tone: "ok", label: _t("In use") }
                            : { tone: "warn", label: _t("Draft") };
    }
    get crumbs() {
        return [_t("Settings"), _t("Group"),
                (this.grouping && this.grouping.name) || _t("New grouping")];
    }
    get backLabel() { return _t("Back to Group"); }

    get facts() {
        const g = this.grouping;
        const notSet = _t("Not set");
        return [
            [_t("Split by"), g ? g.field_label : notSet, !g],
            [_t("Units"), g ? String(this.units.length) : notSet, !g],
            [_t("People placed"), g ? this.num(this.placed) : notSet, !g],
            [_t("No value"), g ? this.num(this.noValue) : notSet, !g],
        ];
    }
    get ringShare() { return Math.round(this.studio.count / this.steps.length * 100); }
    get ringText() {
        const name = (this.grouping && this.grouping.name) || "";
        return name ? name.slice(0, 2).toUpperCase() : "··";
    }
    get ready() {
        const g = this.grouping;
        return [
            g ? { kind: "ok", title: _t("A field is picked") }
              : { kind: "warn", title: _t("Pick a field") },
            g && this.units.length
                ? { kind: "ok", title: this.units.length === 1
                    ? _t("1 unit") : _t("%(count)s units", { count: this.units.length }) }
                : { kind: "warn", title: _t("No units yet") },
        ].concat(!g ? [] : [this.noValue
            ? { kind: "warn", title: _t("%(people)s with no value", { people: this.people(this.noValue) }),
                line: _t("The whole-company person covers them.") }
            : { kind: "ok", title: _t("Everyone is placed") }]);
    }

    // ================================================================ step 1
    fieldLine(field) {
        return field.values === 1 ? _t("1 value")
                                  : _t("%(count)s values", { count: field.values });
    }
    blankLine(field) {
        return _t("%(people)s blank", { people: this.people(field.blank) });
    }
    isPicked(field) {
        return !this.state.otherOpen && !!this.grouping && this.grouping.field === field.field;
    }

    async pickField(field) {
        if (this.editing || field.taken) { return; }
        // A tile replaces a pick from the "Another field" list.
        this.state.otherOpen = false;
        this.state.otherPick = "";
        this.state.peek = null;
        if (this.isPicked(field)) { return; }
        const room = await this.call("start_grouping", [field.field]);
        if (room) {
            this.state.id = room.grouping_draft ? room.grouping_draft.id : 0;
            this.state.ticks = {};
            this.state.search = "";
            this.state.tryAnswer = null;
            this.remember();
        }
    }

    openOther() {
        if (this.editing || this.state.busy) { return; }
        this.state.otherOpen = true;
        this.state.error = "";
        if (this.onOther && !this.state.otherPick) {
            this.pickOther({ field: this.grouping.field });
        }
    }

    setOtherSearch(ev) { this.state.otherSearch = ev.target.value; }

    isOtherPicked(field) { return this.state.otherPick === field.field; }

    /** Pick a field from the list: show what it would make (a peek, no
     * save). "Save and continue" then makes the draft, as a tile does. */
    async pickOther(field) {
        if (this.editing || field.taken) { return; }
        this.state.otherPick = field.field;
        this.state.peek = null;
        this.state.peekFailed = false;
        this.state.peekBusy = true;
        this.state.error = "";
        try {
            await this.studio.ask("peek",
                (name) => this.orm.silent.call(MODEL, "grouping_field_peek", [name]),
                [field.field], (peek) => { this.state.peek = peek; });
        } catch (e) {
            this.state.peekFailed = true;
            this.state.error = this._msg(e);
        } finally {
            this.state.peekBusy = false;
        }
    }

    /** The picked field still has to become the draft. */
    get otherPending() {
        const pick = this.state.otherPick;
        return this.state.otherOpen && !!pick
            && !(this.grouping && this.grouping.field === pick);
    }

    // ================================================================ step 2
    toggleTick(unit) { this.state.ticks[unit.id] = !this.state.ticks[unit.id]; }
    setSearch(ev) { this.state.search = ev.target.value; }

    async renameUnit(unit, ev) {
        const name = (ev.target.value || "").trim();
        if (!name || name === unit.name) {
            ev.target.value = unit.name;
            return;
        }
        const room = await this.call("rename_unit", [unit.id, name]);
        if (!room) { ev.target.value = unit.name; }
    }

    onUnitKey(unit, ev) {
        if (ev.key === "Enter") { ev.preventDefault(); ev.target.blur(); }
        else if (ev.key === "Escape") { ev.target.value = unit.name; }
    }

    async merge() {
        const ids = this.tickedIds;
        if (ids.length < 2 || !this.grouping) { return; }
        const room = await this.call("merge_units", [this.grouping.id, ids]);
        if (room) { this.state.ticks = {}; }
    }

    async split(unit) { await this.call("split_unit", [unit.id]); }

    // ================================================================ step 3
    async renameGrouping(ev) {
        const g = this.grouping;
        const name = (ev.target.value || "").trim();
        if (!g || name === g.name) { return; }
        if (!name) { ev.target.value = g.name; return; }
        const room = await this.call("rename_grouping", [g.id, name]);
        if (!room) { ev.target.value = g.name; }
    }

    onNameKey(ev) {
        if (ev.key === "Enter") { ev.preventDefault(); ev.target.blur(); }
    }

    // ================================================================ try it
    onTryInput(ev) {
        this.state.tryTerm = ev.target.value;
        this.studio.later("try", 250, () => this.findPeople());
    }

    async findPeople() {
        if (!this.grouping) { return; }
        try {
            await this.studio.ask("people",
                (term) => this.orm.silent.call(MODEL, "grouping_people", [term]),
                [this.state.tryTerm], (rows) => { this.state.tryPeople = rows; });
            this.state.tryFailed = false;
        } catch {
            this.state.tryFailed = true;
        }
    }

    async tryPerson(person) {
        const g = this.grouping;
        if (!g) { return; }
        this.state.tryPick = person.id;
        this.state.tryBusy = true;
        try {
            await this.studio.ask("try",
                (gid, pid) => this.orm.silent.call(MODEL, "try_grouping_person", [gid, pid]),
                [g.id, person.id], (answer) => { this.state.tryAnswer = answer; });
            this.state.tryFailed = false;
        } catch {
            this.state.tryFailed = true;
        } finally {
            this.state.tryBusy = false;
        }
    }

    get tryTitle() {
        const a = this.state.tryAnswer;
        if (!this.grouping) { return _t("Pick a field first"); }
        if (!a) { return _t("Pick a person"); }
        return a.unit
            ? _t("%(name)s is in %(unit)s", { name: a.employee, unit: a.unit })
            : _t("%(name)s is in no unit", { name: a.employee });
    }
    get tryLine() {
        const a = this.state.tryAnswer;
        if (!a) { return _t("See which unit a real person lands in."); }
        return a.unit ? _t("Approvals will look for the person named for this unit.")
                      : _t("The whole-company person covers them.");
    }

    // ================================================================ moving on
    async primary() {
        if (this.state.busy || this.state.loading) { return; }
        const key = this.studio.state.step;
        if (key === "field") {
            if (this.otherPending) {
                const room = await this.call("start_grouping", [this.state.otherPick]);
                if (!room) { return; }
                this.state.id = room.grouping_draft ? room.grouping_draft.id : 0;
                this.state.ticks = {};
                this.state.search = "";
                this.state.tryAnswer = null;
                this.remember();
            } else if (this.state.otherOpen && !this.onOther) {
                this.state.error = _t("Pick a field from the list first.");
                return;
            }
            if (!this.grouping) {
                this.state.error = _t("Pick a field first.");
                return;
            }
            return this.studio.next();
        }
        if (key === "units") { return this.studio.next(); }
        return this.finish();
    }

    async finish() {
        const g = this.grouping;
        if (!g) {
            this.state.error = _t("Pick a field first.");
            return this.studio.go("field");
        }
        if (this.editing) {
            this.studio.toast(_t("Saved."), { kind: "ok" });
            return this.studio.exit();
        }
        const room = await this.call("publish_grouping", [g.id]);
        if (room) {
            const made = (room.groupings || []).find((x) => x.id === g.id) || g;
            this.state.done = { id: made.id, name: made.name, units: made.units.length };
        }
    }

    get primaryLabel() { return this.editing ? _t("Save") : _t("Create grouping"); }
    get blocked() { return !this.grouping || !this.units.length || this.state.busy; }

    get doneProps() {
        const done = this.state.done;
        return {
            title: _t("%(name)s is ready", { name: done.name }),
            line: _t("Approvals and workflows can now use it."),
            backLabel: this.backLabel,
            openLabel: _t("Edit units"),
            onBack: () => this.studio.exit(),
            onOpen: () => this.reopen(done.id),
        };
    }

    reopen(id) {
        this.state.done = null;
        this.state.id = id;
        this.state.ticks = {};
        this.studio.select("units");
        this.remember();
    }

    async discard() {
        const g = this.grouping;
        if (!g || this.editing) { return; }
        const ok = await this.studio.confirm({
            title: _t("Discard this grouping?"),
            line: _t("Nothing uses it yet, so nothing else changes."),
            ok: _t("Discard"), safe: "cancel", align: "end",
        });
        if (!ok) { return; }
        if (await this.call("discard_grouping_draft", [g.id])) { this.studio.exit(); }
    }

    async putAway() {
        const g = this.grouping;
        if (!g || !this.editing) { return; }
        const ok = await this.studio.confirm({
            title: _t("Put this grouping away?"),
            line: _t("Its units stop being offered. You can add it again later."),
            ok: _t("Put away"), safe: "cancel", align: "end",
        });
        if (!ok) { return; }
        if (await this.call("archive_grouping", [g.id])) { this.studio.exit(); }
    }

    onEscape(ev) {
        if (ev.key !== "Escape" || this.studio.state.dialog) { return; }
        const target = ev.target;
        if (target && target.closest && target.closest("input, textarea, select")) {
            return;
        }
        // Closing keeps the draft: everything is already saved on the server.
        // Never `preventDefault` on Escape: the platform still gets its turn.
        this.studio.exit();
    }
}

registry.category("actions").add("pb_grouping_studio", PbGroupingStudio);
