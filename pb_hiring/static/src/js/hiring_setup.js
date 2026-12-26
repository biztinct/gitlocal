/** @odoo-module **/
/**
 * `pb_hiring_setup` — Hiring set-up, the talent lead's door (RECRUIT P1, G-10).
 *
 * Six cards, each with a status sentence and a way in; the Stages card is
 * live in this phase: rename a stage by clicking its name, drag to reorder,
 * write its one-line meaning, and set which columns a NEW role shows per
 * department and country. "Preview as a board" draws the columns a preset
 * would give, so the choice is seen rather than imagined.
 *
 * Undo, not confirm: a rename, a meaning, a deleted preset all offer Undo for
 * five seconds. The server (`pb.hiring._require_write`) decides who may
 * change anything; `can_edit` only decides what is OFFERED.
 */
import { Component, useState, onWillStart, onMounted, useRef, onWillUnmount } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { useSortable } from "@web/core/utils/sortable_owl";
import { registry } from "@web/core/registry";

const TOAST_MS = 5000;

export class PbHiringSetup extends Component {
    static template = "pb_hiring.PbHiringSetup";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");
        // SETTINGSFLOW P8a: inside a Settings step (`inSettings`) the page keeps its own name
        if (!this.props.inSettings && this.env.config && this.env.config.setDisplayName) {
            this.env.config.setDisplayName(_t("Hiring set-up"));
        }
        this.state = useState({
            loaded: false, data: null, error: "",
            editing: null, editName: "", meanings: {},
            adding: null, previewId: null, toast: null, busy: false,
            whoQ: "",
            // RECRUIT P4: consent & retention
            retEdit: null, retAdd: { country_id: "", months: 12 }, retConfirm: false,
            // WF2 P4a (D17): add a company stage, remove one
            stageAdd: null, removing: null,
            // OPENROLE P2: rename a template by clicking its name
            presetEditing: null, presetName: "",
        });
        this.listRef = useRef("stages");
        useSortable({
            enable: () => !!(this.state.data && this.state.data.can_edit),
            ref: this.listRef,
            elements: ".pbhr-su-row",
            handle: ".pbhr-su-grip",
            cursor: "grabbing",
            placeholderClasses: ["pbhr-su-ph"],
            onDrop: ({ element, previous }) => this.onReorder(element, previous),
        });
        onWillStart(() => this.load());
        onMounted(() => this.suArrive());
        onWillUnmount(() => { clearTimeout(this._toastTimer); clearTimeout(this._suTimer); });
    }

    /** OPENROLE P5: a door may open the page on one more card (Open a role's
     *  "Set up places" and "Change" links). Countries keeps its own (hiring_f2). */
    suArrive() {
        const where = { channels: ".pbhr-su-p7ch", prejoin: ".pbhr-su-p6",
            candidate_mail: ".pbhr-candidate-mail-switch" }[this.props.setupFocus || ""];
        if (!where) { return; }
        this._suTimer = setTimeout(() => {
            const el = document.querySelector(where);
            if (el && el.scrollIntoView) { el.scrollIntoView({ behavior: "smooth", block: "start" }); }
        }, 60);
    }

    ic(n, s = 16) { return ic(n, s); }
    /** A literal written inside a template expression: OWL only translates
     *  text nodes and plain attributes, so the template passes it here. */
    tr(s, ...a) { return _t(s, ...a); }

    async load() {
        try {
            const data = await this.orm.call("pb.hiring", "get_setup", []);
            const meanings = {};
            for (const st of data.stages) { meanings[st.id] = st.meaning; }
            Object.assign(this.state, { data, meanings, loaded: true, error: "" });
        } catch (e) {
            this.state.loaded = true;
            this.state.error = (e && e.data && e.data.message) || _t("Hiring set-up could not be read.");
        }
    }

    async call(verb, payload, { undo = null } = {}) {
        this.state.busy = true;
        try {
            const res = await this.orm.call("pb.hiring", "act", [verb, payload]);
            await this.load();
            if (res && res.note) { this.toast(res.note, undo ? () => undo(res) : null); }
            return res;
        } catch (e) {
            this.notif.add((e && e.data && e.data.message) || _t("That did not work."), { type: "danger" });
            await this.load();
            return null;
        } finally {
            this.state.busy = false;
        }
    }

    toast(text, undo) {
        clearTimeout(this._toastTimer);
        this.state.toast = { text, undo };
        this._toastTimer = setTimeout(() => { this.state.toast = null; }, TOAST_MS);
    }

    async runUndo() {
        const t = this.state.toast;
        this.state.toast = null;
        clearTimeout(this._toastTimer);
        if (t && t.undo) { await t.undo(); }
    }

    // ------------------------------------------------------------ stages
    get stages() { return (this.state.data && this.state.data.stages) || []; }

    get openStages() { return this.stages.filter((s) => s.family !== "closed"); }

    get closedStages() { return this.stages.filter((s) => s.family === "closed"); }

    /** The columns a preset decides: open stages that are not always on. */
    get optionalStages() { return this.stages.filter((s) => s.family === "open" && !s.always_on); }

    get alwaysOnNames() {
        return this.stages.filter((s) => s.always_on && s.family !== "closed").map((s) => s.name).join(", ");
    }

    familyLabel(fam) {
        return { open: _t("Working column"), done: _t("Done"), closed: _t("Closed outcome") }[fam] || "";
    }

    get rolesCountLabel() {
        const n = (this.state.data && this.state.data.roles_count) || 0;
        return n === 1 ? _t("Used by 1 role") : _t("Used by %s roles", n);
    }

    get previewTitle() { return _t("A new role from %s would show these columns", this.previewName); }

    cellTitle(preset, st) {
        return this.has(preset, st) ? _t("Shown: %s", st.name) : _t("Hidden: %s", st.name);
    }

    get renameTitle() { return this.state.data && this.state.data.can_edit ? _t("Click to rename") : ""; }

    usedBy(st) {
        const n = st.roles_using || 0;
        return n === 1 ? _t("Used by 1 role") : _t("Used by %s roles", n);
    }

    startRename(st) {
        if (!this.state.data.can_edit) { return; }
        this.state.editing = st.id;
        this.state.editName = st.name;
    }

    async saveRename(st) {
        // Enter saves and removes the input, which then fires blur: the
        // second call must see that this rename is already done.
        if (this.state.editing !== st.id) { return; }
        const name = (this.state.editName || "").trim();
        this.state.editing = null;
        if (!name || name === st.name) { return; }
        await this.call("stage_rename", { stage_id: st.id, name }, {
            undo: (res) => this.call("stage_rename", { stage_id: st.id, name: res.old }),
        });
    }

    onRenameKey(ev, st) {
        if (ev.key === "Enter") { ev.preventDefault(); this.saveRename(st); }
        if (ev.key === "Escape") { ev.preventDefault(); this.state.editing = null; }
    }

    async saveMeaning(st) {
        const meaning = (this.state.meanings[st.id] || "").trim();
        if (meaning === (st.meaning || "")) { return; }
        await this.call("stage_meaning", { stage_id: st.id, meaning }, {
            undo: (res) => this.call("stage_meaning", { stage_id: st.id, meaning: res.old }),
        });
    }

    // WF2 P4a (D17) — a company stage: add one after a working stage, remove
    // one nobody is in. The server (`stage_add` / `stage_remove`) decides.
    get workingStages() { return this.stages.filter((s) => s.family === "open"); }

    get ownCounts() { return (this.state.data && this.state.data.own_stages) || null; }

    get ownCounter() {
        const c = this.ownCounts;
        return c ? _t("%(used)s of %(total)s company stages used", { used: c.used, total: c.total }) : "";
    }

    get canAddStage() { const c = this.ownCounts; return !c || c.used < c.total; }

    startAddStage() {
        const working = this.workingStages;
        this.state.removing = null;
        this.state.stageAdd = { name: "", after_id: working.length ? String(working[working.length - 1].id) : "" };
    }

    onAddStageKey(ev) {
        if (ev.key === "Enter") { ev.preventDefault(); this.saveAddStage(); }
        if (ev.key === "Escape") { ev.preventDefault(); this.state.stageAdd = null; }
    }

    async saveAddStage() {
        const f = this.state.stageAdd;
        if (!f || !(f.name || "").trim()) { return; }
        const res = await this.call("stage_add", { name: f.name.trim(), after_stage_id: Number(f.after_id) || false });
        if (res) { this.state.stageAdd = null; }
    }

    askRemoveStage(st) { this.state.stageAdd = null; this.state.removing = st.id; }

    async removeStage(st) {
        const res = await this.call("stage_remove", { stage_id: st.id });
        this.state.removing = null;
        return res;
    }

    async onReorder(element, previous) {
        const id = Number(element.dataset.id);
        const moving = this.stages.find((s) => s.id === id);
        if (!moving) { return; }
        const prevId = previous ? Number(previous.dataset.id) : null;
        const prevStage = this.stages.find((s) => s.id === prevId);
        const family = this.stages.filter((s) => s.family === moving.family && s.id !== id);
        let at = 0;
        if (prevStage && prevStage.family === moving.family) {
            at = family.findIndex((s) => s.id === prevId) + 1;
        } else if (prevStage && prevStage.family !== moving.family) {
            at = (["open", "done", "closed"].indexOf(prevStage.family) < ["open", "done", "closed"].indexOf(moving.family)) ? 0 : family.length;
        }
        family.splice(at, 0, moving);
        const others = this.stages.filter((s) => s.family !== moving.family);
        const ids = [...family, ...others].map((s) => s.id);
        const before = this.stages.filter((s) => s.family === moving.family).map((s) => s.id);
        await this.call("stage_reorder", { ids }, {
            undo: () => this.call("stage_reorder", { ids: before }),
        });
    }

    // ----------------------------------------------------------- presets
    get presets() { return (this.state.data && this.state.data.presets) || []; }

    has(preset, st) { return preset.stage_ids.includes(st.id); }

    async toggleCell(preset, st) {
        if (!this.state.data.can_edit) { return; }
        const on = this.has(preset, st);
        const ids = on ? preset.stage_ids.filter((i) => i !== st.id) : [...preset.stage_ids, st.id];
        const before = [...preset.stage_ids];
        await this.call("preset_save", { id: preset.id, stage_ids: ids }, {
            undo: () => this.call("preset_save", { id: preset.id, stage_ids: before }),
        });
    }

    // OPENROLE P2: a template is a name and a kind of role (a "named" one, picked
    // in Open a role), or a department and/or a country (picked by itself).
    startAdd() { this.state.adding = { name: "", scorecard_family: "", department_id: "", country_id: "" }; }

    get kinds() { return (this.state.data && this.state.data.kinds) || []; }

    async saveAdd() {
        const f = this.state.adding;
        const name = ((f && f.name) || "").trim();
        if (!f || (!f.department_id && !f.country_id && !name)) {
            this.notif.add(_t("Give the template a name, or pick a department or a country."), { type: "warning" });
            return;
        }
        const res = await this.call("preset_save", {
            name,
            scorecard_family: f.scorecard_family || false,
            department_id: Number(f.department_id) || false,
            country_id: Number(f.country_id) || false,
        });
        if (res) { this.state.adding = null; }
    }

    get presetRenameTitle() { return this.state.data && this.state.data.can_edit ? _t("Click to rename") : ""; }

    presetLine(preset) {
        if (preset.is_standard) { return _t("the fallback"); }
        if (preset.named) { return preset.kind_label || _t("Any kind of role"); }
        return preset.kind_label || "";
    }

    startPresetRename(preset) {
        if (!this.state.data.can_edit || preset.is_standard) { return; }
        this.state.presetEditing = preset.id;
        this.state.presetName = preset.name;
    }

    async savePresetRename(preset) {
        // Enter saves and removes the input, which then fires blur (same guard as a stage rename)
        if (this.state.presetEditing !== preset.id) { return; }
        const name = (this.state.presetName || "").trim();
        this.state.presetEditing = null;
        if (!name || name === preset.name) { return; }
        const old = preset.name;
        await this.call("preset_save", { id: preset.id, name }, {
            undo: () => this.call("preset_save", { id: preset.id, name: old }),
        });
    }

    onPresetRenameKey(ev, preset) {
        if (ev.key === "Enter") { ev.preventDefault(); this.savePresetRename(preset); }
        if (ev.key === "Escape") { ev.preventDefault(); this.state.presetEditing = null; }
    }

    async removePreset(preset) {
        await this.call("preset_delete", { id: preset.id }, {
            undo: (res) => this.call("preset_save", { ...res.saved }),
        });
    }

    // ----------------------------------------------------------- preview
    togglePreview(preset) {
        this.state.previewId = this.state.previewId === preset.id ? null : preset.id;
    }

    get previewColumns() {
        const preset = this.presets.find((p) => p.id === this.state.previewId);
        if (!preset) { return []; }
        return this.stages.filter((s) => s.family !== "closed" && (s.always_on || preset.stage_ids.includes(s.id)));
    }

    get previewName() {
        const preset = this.presets.find((p) => p.id === this.state.previewId);
        return preset ? preset.name : "";
    }

    sampleCount(i) { return [3, 2, 2, 1, 1, 1, 0, 0, 0, 0, 0, 0][i] || 0; }

    sampleCards(i) { return Array.from({ length: this.sampleCount(i) }, (_x, n) => n); }

    // ----------------------------------------------------------- the rest
    async toggleSwitch(key) {
        const on = !this.state.data.switches[key];
        await this.call("set_switch", { key, on }, {
            undo: () => this.call("set_switch", { key, on: !on }),
        });
    }

    async openCard(card) {
        if (card.key === "stages") {
            const el = document.querySelector(".pbhr-su-stages");
            if (el && el.scrollIntoView) { el.scrollIntoView({ behavior: "smooth", block: "start" }); }
            return;
        }
        if (card.key === "people") {
            const el = document.querySelector(".pbhr-su-who");
            if (el && el.scrollIntoView) { el.scrollIntoView({ behavior: "smooth", block: "start" }); }
            return;
        }
        if (card.key === "retention") {
            const el = document.querySelector(".pbhr-su-ret");
            if (el && el.scrollIntoView) { el.scrollIntoView({ behavior: "smooth", block: "start" }); }
            return;
        }
        if (card.key === "automations") {
            const el = document.querySelector(".pbhr-su-switches");
            if (el && el.scrollIntoView) { el.scrollIntoView({ behavior: "smooth", block: "start" }); }
            return;
        }
        if (card.action) { await this.action.doAction(card.action); }
    }

    // ---------------------------------------------- RECRUIT P3: who does what
    get who() { return (this.state.data && this.state.data.who) || { budget_flag: [], users: [], docreq_triggers: [] }; }

    get budgetIds() { return this.who.budget_flag.map((u) => u.id); }

    get budgetChoices() {
        const q = (this.state.whoQ || "").trim().toLowerCase();
        const on = new Set(this.budgetIds);
        return this.who.users.filter((u) => !on.has(u.id) && (!q || u.name.toLowerCase().includes(q))).slice(0, 8);
    }

    async setBudgetPeople(ids) {
        const before = this.budgetIds;
        await this.call("set_budget_people", { user_ids: ids }, {
            undo: () => this.call("set_budget_people", { user_ids: before }),
        });
        this.state.whoQ = "";
    }

    addBudgetPerson(u) { return this.setBudgetPeople([...this.budgetIds, u.id]); }

    removeBudgetPerson(u) { return this.setBudgetPeople(this.budgetIds.filter((i) => i !== u.id)); }

    async setMrApprover(value) {
        const before = this.who.mr_approver ? this.who.mr_approver.id : false;
        await this.call("set_mr_approver", { user_id: Number(value) || false }, {
            undo: () => this.call("set_mr_approver", { user_id: before }),
        });
    }

    async setDocreqTrigger(key) {
        const before = this.who.docreq_trigger;
        if (key === before) { return; }
        await this.call("set_docreq_trigger", { key }, {
            undo: () => this.call("set_docreq_trigger", { key: before }),
        });
    }

    // ------------------------------------------ RECRUIT P4: retention
    get ret() { return (this.state.data && this.state.data.retention) || null; }

    whenLong(stored) {
        if (!stored) { return ""; }
        const when = new Date(`${String(stored).replace(" ", "T")}Z`);
        if (isNaN(when.getTime())) { return String(stored); }
        return when.toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    }

    startRetEdit(mk) {
        this.state.retEdit = { key: mk.rule_id || `c${mk.country_id}`, months: mk.months, mode: mk.mode };
    }

    async saveRetRule(mk) {
        const f = this.state.retEdit;
        if (!f) { return; }
        const months = Number(f.months) || 0;
        this.state.retEdit = null;
        if (!mk.rule_id && !mk.country_id) {
            await this.setRetFallback(months);
            return;
        }
        const payload = mk.rule_id ? { id: mk.rule_id, months, mode: f.mode, note: mk.note }
            : { country_id: mk.country_id, months, mode: f.mode };
        await this.call("retention_rule_save", payload, {
            undo: mk.rule_id ? (res) => this.call("retention_rule_save", { id: mk.rule_id, months: res.before.months, mode: res.before.mode, note: res.before.note }) : null,
        });
    }

    async addRetRule() {
        const f = this.state.retAdd;
        if (!f.country_id) { return; }
        const res = await this.call("retention_rule_save", { country_id: Number(f.country_id), months: Number(f.months) || 12 });
        if (res) { this.state.retAdd = { country_id: "", months: 12 }; }
    }

    async deleteRetRule(mk) {
        await this.call("retention_rule_delete", { id: mk.rule_id }, {
            undo: (res) => this.call("retention_rule_save", { country_id: res.saved.country_id, months: res.saved.months, mode: res.saved.mode, note: res.saved.note }),
        });
    }

    async setRetFallback(value) {
        const months = Number(value) || 0;
        if (!months) { return; }
        await this.call("retention_fallback", { months }, {
            undo: (res) => this.call("retention_fallback", { months: res.before }),
        });
    }

    async toggleRetention() {
        const on = !this.ret.enabled;
        await this.call("retention_switch", { on }, {
            undo: () => this.call("retention_switch", { on: !on }),
        });
    }

    async runRetention() {
        this.state.retConfirm = false;
        await this.call("retention_run", {});
    }

    openForms() { this.action.doAction("pb_hiring.action_pb_hiring_forms"); }

    openBoard() {
        // NAV P2: Hiring is its own hub now (it was Lifecycle › Hiring).
        this.action.doAction("pb_hiring.action_pb_hiring_hub", {
            additionalContext: { pb_lens: "overview" },
        });
    }
}

// The legacy action is registered by hiring_hub.js so every entry keeps the rail.

// SETTINGSFLOW P8a: Hiring › Settings shows this page inside its Hiring set-up
// and Countries steps. pb_settings finds it here at run time (it never imports
// pb_hiring); the step passes `embedded`, `inSettings` and, for Countries,
// `setupFocus: "countries"`. Opened from the Hiring menu nothing changes.
registry.category("pb_settings_embed").add("hiring_setup", { Component: PbHiringSetup });
