/** @odoo-module **/
/**
 * SETTINGSFLOW P6 — "everything in place", part 1 (ledger SF-R18).
 *
 * The steps that used to say "Open" are changed right here, in the middle of
 * the Settings page: Your company, Branding, Zoho single sign-on, Demo data and
 * Overtime ceilings as fields; Kinds of leave and Job structure as lists edited
 * row by row (the shell's `GsListEditor`). Outgoing email's sender form lives
 * with its test button in `settings_inline.js`.
 *
 * Every change saves the moment it is made, through a seam that already exists:
 *   * Branding, Zoho single sign-on — `pb_save_section` (the page's own `save`,
 *     with Undo); the client secret is write-only and never read back;
 *   * Your company — `pb.company.profile.save` (the company page's own guard:
 *     the reader's OWN company, a whitelist of fields);
 *   * Demo data — `pb.settings.demo_add` / `demo_remove` (the panel's own Load
 *     and Remove buttons), each asked first;
 *   * Overtime ceilings — `pb.settings.ot_ceiling_save`, this company only;
 *   * Kinds of leave — `pb.leave.setup.save_kind` / `set_active` (the Kinds of
 *     leave screen's own server half, its own rights check);
 *   * Job structure — `pb.org.structure.save_job` / `add_job` / `set_job_active`.
 * Each saved change shows "Saved" by the control and a toast with Undo (a
 * picture, a secret and demo people are the exceptions: there is nothing
 * earlier to put back). A reader who may look but not change sees the values
 * as words; a reader who may not look gets the step as it was (facts + Open).
 *
 * LISTS FOR P7: a list step is `{kind: "list", list: "<key>"}` in `INPLACE`
 * and a `LISTS[<key>]` adapter: `load(self, offset)` -> {rows, total,
 * canWrite}, `columns(self)`, `save(self, row, key, value)` -> the new row,
 * optional `add(self, text)`, `remove(self, row)` / `restore(self, row)`,
 * `removeAsk(row)`, `addLabel()`, `empty()`. See the two below.
 */
import { Component, onWillStart, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { GsField, GsSwitchRow } from "@pb_guided_studio/js/parts";
import { GsListEditor, GS_LIST_PAGE } from "@pb_guided_studio/js/list_editor";
import { gsIcon } from "@pb_guided_studio/js/icons";

/**
 * ref -> how the step is changed in place. `section` (a `SECTIONS` key) when
 * the values come with the page's facts; `more: false` when the full screen
 * holds nothing more (no "More options" link at all).
 */
export const INPLACE = {
    company: { kind: "company", more: true },
    branding: { kind: "branding", section: "branding", more: true },
    zoho_sso: { kind: "zoho", section: "zoho_sso", more: true },
    demo_data: { kind: "demo", more: true },
    "pb_hr_workforce.action_pb_ot_ceiling": { kind: "ot", more: false },
    leave_kinds: { kind: "list", list: "leave", more: true },
    "leave_kinds/leave_kinds": { kind: "list", list: "leave", more: true },
    "pb_org_structure.action_pb_org_jobs": { kind: "list", list: "jobs", more: true },
};

/** The message of a refused call, in the server's own plain words. */
export function refusal(error) {
    return (error && error.data && error.data.message) || _t("Not saved. Try again.");
}
function denied(error) {
    const name = error && error.data && error.data.name;
    return Boolean(name && name.endsWith("AccessError"));
}

const ZOHO_REGIONS = () => [
    { value: "https://accounts.zoho.com", label: _t("United States / Global (.com)") },
    { value: "https://accounts.zoho.eu", label: _t("Europe (.eu)") },
    { value: "https://accounts.zoho.in", label: _t("India (.in)") },
    { value: "https://accounts.zoho.com.au", label: _t("Australia (.com.au)") },
    { value: "https://accounts.zoho.jp", label: _t("Japan (.jp)") },
    { value: "https://accounts.zoho.ca", label: _t("Canada (.ca)") },
    { value: "https://accounts.zoho.com.cn", label: _t("China (.com.cn)") },
    { value: "https://accounts.zoho.sa", label: _t("Saudi Arabia (.sa)") },
];

/** Overtime caps, in the order the step shows them. */
const OT_CAPS = () => [
    { key: "daily_cap", label: _t("In one day") },
    { key: "weekly_cap", label: _t("In one week") },
    { key: "biweekly_cap", label: _t("In two weeks") },
    { key: "monthly_cap", label: _t("In one month") },
    { key: "annual_cap", label: _t("In one year") },
    { key: "annual_cap_special", label: _t("In one year, special sectors") },
];

function hoursText(value) {
    const n = Number(value) || 0;
    return n ? _t("%s h", String(n)) : _t("Not limited");
}

// ====================================================================== lists
const PAY = () => [
    { value: "paid", label: _t("Paid") },
    { value: "unpaid", label: _t("Unpaid") },
    { value: "unconfigured", label: _t("Not decided yet") },
];

function leaveRow(kind) {
    return {
        id: kind.id, name: kind.name, on: kind.state === "on", state: kind.state,
        days: kind.days_per_year || 0,
        earning: kind.earning || "none", counted: Boolean(kind.counted),
        pay: kind.pay || "unconfigured", funding: kind.funding || "unconfigured",
        payLabel: kind.pay_label || "", policy: Boolean(kind.policy),
    };
}

export const LISTS = {
    // ------------------------------------------------ Workforce › Settings › Kinds of leave
    leave: {
        async load(self, offset) {
            const [board, page] = await Promise.all([
                offset ? Promise.resolve(null) : self.orm.call("pb.leave.setup", "get_board", []),
                self.orm.call("pb.leave.setup", "get_kinds_page", [{}, null, null, offset, GS_LIST_PAGE]),
            ]);
            if (board && board.allowed === false) return null;
            return { rows: (page.rows || []).map(leaveRow), total: page.total || 0,
                canWrite: board ? Boolean(board.can_write) : undefined };
        },
        columns() {
            return [
                { key: "name", label: _t("Kind"), type: "text" },
                { key: "days", label: _t("Days a year"), type: "number", min: 0,
                    readonly: (row) => (row.policy ? _t("Set by your leave policy")
                        : row.earning === "none" ? (row.counted ? _t("Given by HR") : _t("Not counted")) : false) },
                { key: "pay", label: _t("Pay"), type: "select",
                    options: (row) => (row.pay === "partial" ? [{ value: "partial", label: _t("Partly paid") }, ...PAY()] : PAY()),
                    readonly: (row) => (row.policy ? row.payLabel : false) },
                { key: "on", label: _t("On"), type: "switch",
                    ask: (row, value) => (value ? null : { title: _t("Switch off %s?", row.name),
                        line: _t("People can no longer ask for it. Days already given stay."), ok: _t("Switch off") }) },
            ];
        },
        async save(self, row, key, value) {
            let answer;
            if (key === "on") {
                answer = await self.orm.call("pb.leave.setup", "set_active", [row.id, Boolean(value)]);
            } else if (key === "name") {
                answer = await self.orm.call("pb.leave.setup", "save_kind", [row.id, { name: value }]);
            } else if (key === "days") {
                answer = await self.orm.call("pb.leave.setup", "save_kind", [row.id, { days_per_year: Number(value) || 0 }]);
            } else if (key === "pay") {
                const funding = value === "paid" ? (["employer", "external", "mixed"].includes(row.funding) ? row.funding : "employer")
                    : value === "unpaid" ? "none" : "unconfigured";
                answer = await self.orm.call("pb.leave.setup", "save_kind", [row.id, { pay: value, funding }]);
            }
            // the Kinds of leave drawer's answer has no list words: keep the row's own
            return { ...leaveRow(answer), policy: row.policy, payLabel: row.payLabel };
        },
        async add(self, text) {
            return leaveRow(await self.orm.call("pb.leave.setup", "save_kind", [0, { name: text }]));
        },
        addLabel: () => _t("Add a kind, for example \"Study leave\""),
        addedLine: () => _t("Added, switched off. Decide its pay, then switch it on."),
        empty: () => _t("No kinds of leave yet. Add the first one below."),
        isOff: (row) => !row.on,
    },
    // ------------------------------------------------ People › Settings › Job structure
    jobs: {
        async load(self, offset) {
            const [levels, page] = await Promise.all([
                offset ? Promise.resolve(null) : self.orm.call("pb.org.structure", "job_levels", []),
                self.orm.call("pb.org.structure", "get_job_page", [{}, null, null, offset, GS_LIST_PAGE]),
            ]);
            if (page.refused) return null;
            if (levels) self.state.levels = levels.levels || [];
            const rows = (page.rows || []).map(jobRow);
            await jobsHiring(self, rows);
            return { rows, total: page.total || 0, canWrite: levels ? Boolean(levels.can_manage) : undefined };
        },
        columns(self) {
            return [
                { key: "name", label: _t("Job"), type: "text" },
                { key: "level_id", label: _t("Level"), type: "select",
                    options: (row) => [{ value: 0, label: _t("No level") },
                        ...(self.state.levels || []).filter((l) => !l.company_id || l.company_id === row.company_id)
                            .map((l) => ({ value: l.id, label: l.name }))] },
                { key: "people", label: _t("People"), type: "static", show: (row) => String(row.people || 0) },
                { key: "hiring", label: _t("Hiring now"), type: "static",
                    show: (row) => (row.paused ? _t("Paused") : row.hiring ? _t("%s open", row.hiring) : _t("No")) },
            ];
        },
        async save(self, row, key, value) {
            const vals = key === "level_id" ? { level_id: Number(value) || 0 } : { [key]: value };
            const answer = await self.orm.call("pb.org.structure", "save_job", [row.id, vals]);
            return { ...jobRow(answer), hiring: row.hiring };
        },
        async add(self, text) {
            return { ...jobRow(await self.orm.call("pb.org.structure", "add_job", [{ name: text }])), hiring: 0 };
        },
        async remove(self, row) { await self.orm.call("pb.org.structure", "set_job_active", [row.id, false]); },
        async restore(self, row) { await self.orm.call("pb.org.structure", "set_job_active", [row.id, true]); },
        removeAsk: (row) => ({ title: _t("Archive %s?", row.name),
            line: _t("It leaves this list and every picker. Nothing that names it changes."), ok: _t("Archive") }),
        removeLabel: () => _t("Archive"),
        addLabel: () => _t("Add a job, for example \"Warehouse lead\""),
        empty: () => _t("No jobs yet. Add the first one below."),
    },
};

function jobRow(job) {
    return { id: job.id, name: job.name || "", level_id: job.level_id || 0, company_id: job.company_id || 0,
        people: job.people || 0, paused: Boolean(job.paused), hiring: 0 };
}
async function jobsHiring(self, rows) {
    if (!rows.length) return;
    try {
        const open = await self.orm.call("pb.org.structure", "hiring_now", [rows.map((r) => r.id)]);
        for (const row of rows) row.hiring = open[row.id] || 0;
    } catch {
        /* no Hiring here: "No" */
    }
}

export class SettingsInPlace extends Component {
    static template = "pb_settings.SettingsInPlace";
    static components = { GsField, GsSwitchRow, GsListEditor };
    static props = {
        step: Object,
        spec: Object,
        place: String,                       // "main" | "side"
        studio: Object,
        values: { optional: true },          // a section's values (Branding, Zoho), or null
        save: Function,                      // the page's section save (Undo included)
        savedField: { optional: true },
        error: { optional: true },
        rows: Array,                         // the step's live facts
        refresh: Function,                   // read the step's facts (and First time) again
        unavailable: Function,               // this reader may not look: the step goes back to facts + Open
    };

    setup() {
        this.orm = useService("orm");
        this.icon = gsIcon;
        this.state = useState({ data: null, saved: null, errors: {}, busy: null, note: null,
            rows: [], total: 0, canWrite: false, levels: [] });
        // the side picture reads the step's facts; only the middle loads
        onWillStart(() => (this.props.place === "main" ? this.load() : null));
    }

    get kind() { return this.props.spec.kind; }
    get v() { return this.props.values || {}; }
    get company() { return user.activeCompany?.name || ""; }
    get list() { return LISTS[this.props.spec.list]; }
    saved(field) { return this.state.saved === field || this.props.savedField === field; }
    error(field) { return this.state.errors[field] || ""; }

    // ------------------------------------------------------------ loading
    async load() {
        try {
            if (this.kind === "company") {
                const p = await this.orm.call("pb.company.profile", "profile", []);
                this.state.data = { ...p.company, logo_url: p.logo_url, has_logo: p.has_logo,
                    vat_label: (p.labels && p.labels.vat) || _t("Tax number"), countries: p.countries || [] };
            } else if (this.kind === "demo") {
                this.state.data = await this.orm.call("pb.settings", "demo_state", []);
            } else if (this.kind === "ot") {
                this.state.data = await this.orm.call("pb.settings", "ot_ceiling", []);
            } else if (this.kind === "list") {
                const page = await this.list.load(this, 0);
                if (!page) return this.props.unavailable();
                this.state.rows = page.rows;
                this.state.total = page.total;
                this.state.canWrite = Boolean(page.canWrite);
            }
        } catch (error) {
            if (denied(error)) return this.props.unavailable();
            this.state.note = { ok: false, text: refusal(error) };
        }
    }

    /** One change: saved, ticked, a toast with Undo (unless `undo` is null). */
    async change(field, run, undo) {
        delete this.state.errors[field];
        this.state.busy = field;
        try {
            await run();
        } catch (error) {
            this.state.errors[field] = refusal(error);
            return false;
        } finally {
            this.state.busy = null;
        }
        this.state.saved = field;
        this.props.studio.later("inplace-saved", 2600, () => { this.state.saved = null; });
        const title = this.props.step.title;
        this.props.studio.toast(_t("%s changed", title), { kind: "ok",
            action: undo ? { label: _t("Undo"), icon: "undo", run: async () => {
                try {
                    await undo();
                    this.props.studio.toast(_t("Changed back"), { kind: "ok" });
                } catch (error) {
                    this.props.studio.toast(refusal(error), { kind: "error" });
                }
                this.props.refresh();
            } } : undefined });
        this.props.refresh();
        return true;
    }

    // ------------------------------------------------------------ Your company
    get countries() {
        return [{ value: "", label: _t("Not set") }, ...((this.state.data && this.state.data.countries) || [])
            .map((c) => ({ value: String(c.id), label: c.name }))];
    }
    async saveCompany(field, value) {
        const d = this.state.data;
        const before = field === "country_id" ? (d.country_id ? String(d.country_id) : "") : d[field];
        const send = (v) => (field === "country_id" ? (Number(v) || false) : v);
        const apply = async (v) => {
            const answer = await this.orm.call("pb.company.profile", "save", [{ [field]: send(v) }]);
            const p = answer.profile;
            Object.assign(this.state.data, p.company, { logo_url: p.logo_url, has_logo: p.has_logo,
                vat_label: (p.labels && p.labels.vat) || this.state.data.vat_label });
        };
        return this.change(field, () => apply(value), field === "logo" ? null : () => apply(before));
    }
    get logoPreview() { return this.state.data && this.state.data.has_logo ? this.state.data.logo_url : ""; }

    // ------------------------------------------------------------ Branding, Zoho (section fields)
    saveSection(field, value, noUndo = false) {
        return this.props.save(this.props.step, { [field]: value }, field, null, false, noUndo);
    }
    get regions() { return ZOHO_REGIONS(); }
    get brandColor() { return this.v.biz_debrand_theme_color || "#5A4BB0"; }
    get brandName() { return this.v.biz_debrand_brand_name || "Payobook"; }

    // ------------------------------------------------------------ Demo data
    get demo() { return this.state.data || {}; }
    get demoPeople() { return _t("%s demo people", this.demo.people || 0); }
    async demoAdd() {
        const ok = await this.props.studio.confirm({ title: _t("Add demo people?"),
            line: _t("Five demo people and the records around them are added to %s.", this.company),
            ok: _t("Add demo people"), align: "end" });
        if (ok) return this.demoRun("demo_add", []);
    }
    async demoRemove() {
        const n = (this.demo.world && this.demo.world.people) || 0;
        const ok = await this.props.studio.confirm({ title: _t("Remove %s demo people?", n),
            line: _t("Everything the demo added goes. Their logins are switched off, not deleted."),
            ok: _t("Remove demo people"), safe: "cancel" });
        if (ok) return this.demoRun("demo_remove", [true]);
    }
    async demoRun(method, args) {
        this.state.busy = method;
        this.state.note = null;
        try {
            const answer = await this.orm.call("pb.settings", method, args);
            this.state.data = answer.state;
            // a success says only what happened; anything else says why, in the panel's own words
            const ok = answer.kind === "success";
            this.state.note = { ok, text: ok ? answer.title : [answer.title, answer.message].filter(Boolean).join(". ") };
            this.props.refresh();
        } catch (error) {
            this.state.note = { ok: false, text: refusal(error) };
        } finally {
            this.state.busy = null;
        }
    }

    // ------------------------------------------------------------ Overtime ceilings
    get caps() { return OT_CAPS(); }
    capLine(key) {
        const d = this.state.data;
        return d ? _t("Default: %s", hoursText(d.defaults[key])) : "";
    }
    saveCap(key, value) {
        const before = this.state.data.caps[key];
        const apply = async (v) => { this.state.data = await this.orm.call("pb.settings", "ot_ceiling_save", [{ [key]: v }]); };
        return this.change(key, () => apply(value), () => apply(before));
    }
    get otSummary() {
        const caps = (this.state.data && this.state.data.caps) || {};
        return [{ label: _t("A month"), value: hoursText(caps.monthly_cap) }, { label: _t("A year"), value: hoursText(caps.annual_cap) }];
    }

    // ------------------------------------------------------------ lists
    get columns() { return this.list.columns(this); }
    get listReadonly() { return !this.state.canWrite; }
    confirm(spec) { return this.props.studio.confirm(spec); }
    async listSave(row, key, value) {
        const before = row[key];
        const put = (fresh) => {
            const at = this.state.rows.findIndex((r) => r.id === row.id);
            if (at >= 0) this.state.rows[at] = fresh;
        };
        let refused = "";
        const ok = await this.change(`${row.id}:${key}`, async () => put(await this.list.save(this, row, key, value)),
            async () => put(await this.list.save(this, this.state.rows.find((r) => r.id === row.id) || row, key, before)));
        if (!ok) refused = this.state.errors[`${row.id}:${key}`];
        delete this.state.errors[`${row.id}:${key}`];
        return ok ? true : refused;
    }
    async listAdd(text) {
        try {
            const row = await this.list.add(this, text);
            this.state.rows.push(row);
            this.state.total += 1;
        } catch (error) {
            return refusal(error);
        }
        const line = this.list.addedLine ? this.list.addedLine() : _t("Added");
        const remove = this.list.remove;
        const added = this.state.rows[this.state.rows.length - 1];
        this.props.studio.toast(line, { kind: "ok", action: remove ? { label: _t("Undo"), icon: "undo",
            run: () => this.listRemove(added, true) } : undefined });
        this.props.refresh();
        return true;
    }
    async listRemove(row, quiet = false) {
        try {
            await this.list.remove(this, row);
        } catch (error) {
            if (quiet) this.props.studio.toast(refusal(error), { kind: "error" });
            return refusal(error);
        }
        const at = this.state.rows.findIndex((r) => r.id === row.id);
        if (at >= 0) this.state.rows.splice(at, 1);
        this.state.total = Math.max(0, this.state.total - 1);
        if (quiet) {
            this.props.studio.toast(_t("Changed back"), { kind: "ok" });
        } else {
            this.props.studio.toast(_t("%s archived", row.name), { kind: "ok", action: this.list.restore ? {
                label: _t("Undo"), icon: "undo", run: async () => {
                    await this.list.restore(this, row);
                    this.state.rows.splice(Math.max(0, at), 0, row);
                    this.state.total += 1;
                    this.props.studio.toast(_t("Changed back"), { kind: "ok" });
                    this.props.refresh();
                } } : undefined });
        }
        this.props.refresh();
        return true;
    }
    async listMore() {
        try {
            const page = await this.list.load(this, this.state.rows.length);
            if (page) {
                const have = new Set(this.state.rows.map((r) => r.id));
                this.state.rows.push(...page.rows.filter((r) => !have.has(r.id)));
                this.state.total = page.total;
            }
        } catch (error) {
            this.props.studio.toast(refusal(error), { kind: "error" });
        }
    }
    get listProps() {
        const L = this.list;
        const ro = this.listReadonly;
        return {
            label: this.props.step.title, columns: this.columns, rows: this.state.rows, total: this.state.total,
            readonly: ro, onSave: (row, key, value) => this.listSave(row, key, value),
            onAdd: L.add && !ro ? (text) => this.listAdd(text) : undefined, addLabel: L.addLabel ? L.addLabel() : "",
            onMore: () => this.listMore(), empty: L.empty ? L.empty() : "",
            onRemove: L.remove && !ro ? (row) => this.listRemove(row) : undefined,
            removeAsk: L.removeAsk, removeLabel: L.removeLabel ? L.removeLabel() : "",
            confirm: (spec) => this.confirm(spec), isOff: L.isOff,
        };
    }
}
