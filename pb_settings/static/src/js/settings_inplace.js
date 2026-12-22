/** @odoo-module **/
/**
 * SETTINGSFLOW P6 — "everything in place", part 1 (ledger SF-R18).
 *
 * The steps that used to say "Open" are changed right here, in the middle of
 * the Settings page: Your company, Branding, Zoho single sign-on, Demo data and
 * Overtime ceilings as fields; Job structure as a list edited row by row (the
 * shell's `GsListEditor`). (Kinds of leave was a list here too until LEAVESETUP
 * P3 moved it into Leave set-up's step 3; the step now shows Leave set-up.) Outgoing email's sender form lives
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
 *
 * SETTINGSFLOW P7a — twelve more lists. Pay bands go through the Pay Bands
 * screen's own server half (`pb.pay.bands`: its rights check and its approval
 * route — a held change says "Sent for approval" and leaves the row as it
 * was). The other eleven are plain models with no server half of their own:
 * `ormList` reads and writes them through the ORM under the reader's own
 * rights (`has_access` for the read-only rows; access and record rules do the
 * checking — nothing here uses sudo). An "On" column is the record's `active`
 * (switching off asks first: that is the archive; Undo switches it back on).
 * Nothing is ever deleted. A step that shares its place with a big builder
 * (`card`: Group's Exchange rates, Companies & Tenants' Companies) keeps the
 * builder's own Open button beside the list.
 *
 * SETTINGSFLOW P7b — choices, embeds and lists with a row panel:
 *   * Learning (Report pack, Reminders, Feedback, Day one) — fields over the
 *     Learning screen's own `pb.training.settings_get` / `settings_set` (head of
 *     training only; everybody else reads);
 *   * How claims are paid — `pb.settings.claims_pay` / `claims_pay_save`, through
 *     the pop-up's own `action_save` (its gate);
 *   * Calendar providers — `pb.shared.calendar.provider_configuration` /
 *     `save_provider_configuration` (system only); the client secret is sent,
 *     never read: the server answers `secret_saved` only;
 *   * Young worker rules — the night window and the age bands, through the ORM;
 *   * About — Support access (the switch + the trail, `pb.tenancy`), and What's
 *     new / Plan & usage shown as they are;
 *   * EMBEDS: an existing component shown in the middle as it is — Country packs
 *     (`PbRequiredSettings packsOnly`), Personal connections (the Calendar hub's
 *     own Connect lens), AI providers (`ProviderConnections`, one per purpose).
 *     `SettingsEmbed` gives the embedded component an empty breadcrumb trail, so
 *     a back chip it draws (`HubBackChip`, `fromStack`) has nowhere to go and hides
 *     itself; its own page header is hidden by `.pbsf-embed` styles;
 *   * three lists whose rows open a side panel (`GsRowPanel`): Templates (the
 *     message as HTML in the system's own editor, and posters), Journey checklists
 *     (the steps, a nested list) and Goal templates (the long text).
 *
 * SETTINGSFLOW P8a — the big screens inside the step (owner: "reuse, not
 * rewrite"): Pay scales, Journeys, Report definitions, Hiring set-up and its
 * Countries, Access & delegation, Navigation and Vendors are the SAME screens,
 * mounted by `SettingsBuilder` (kind `builder`, found at run time through
 * `findBuilder`). While one is open the Settings list shrinks to icons and the
 * side column goes (settings_studio.js `builderStep`). Each screen keeps its
 * own gate, its own server checks and its own messages; a screen that fails to
 * draw shows a plain sentence and its "Full screen" door, never a broken page.
 */
import { Component, onError, onWillStart, useState, useSubEnv, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { Record } from "@web/model/record";
import { Field } from "@web/views/fields/field";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { GsField, GsRowPanel, GsSwitchRow } from "@pb_guided_studio/js/parts";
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
    "pb_timeoff.action_calendar_settings": { kind: "builder", embed: "holiday_board", more: false },
    "pb_hr_workforce.action_pb_ot_ceiling": { kind: "ot", more: false },
    // LEAVESETUP P3: the whole Leave set-up page (its own five steps), not a second list of the kinds
    leave_kinds: { kind: "builder", embed: "leave_set_up", keys: "own", more: false },
    "leave_kinds/leave_kinds": { kind: "builder", embed: "leave_set_up", keys: "own", more: false },
    "pb_org_structure.action_pb_org_jobs": { kind: "list", list: "jobs", more: true },
    // ---- P7a
    "announcements/comm_responsibles": { kind: "list", list: "comm", more: true },
    "pb_pay.action_pb_pay_band": { kind: "list", list: "bands", more: true },
    "hiring/hiring_criteria": { kind: "list", list: "criteria", more: true },
    "hiring/hiring_bgv_lines": { kind: "list", list: "bgv", more: true },
    "hiring/hiring_doc_lines": { kind: "list", list: "joinerDocs", more: true },
    "pb_business_trip.action_pb_trip_policy": { kind: "list", list: "perDiem", more: true },
    "pb_business_trip.action_pb_trip_expense_category": { kind: "list", list: "tripCategories", more: true },
    "pb_expense_allowance.action_pb_expense_allowance": { kind: "list", list: "claimLimits", more: true },
    "pb_goals.action_pb_goal_cycle": { kind: "list", list: "goalYears", more: true },
    "voice/voice_library": { kind: "list", list: "questions", more: true },
    voice: { kind: "list", list: "questions", more: true },
    // Group's Exchange rates and Companies & Tenants' Companies: P8b made them TABS beside their builders (below)
    // ---- P7b
    "learning/report_pack": { kind: "learning", tab: "report_pack", more: true },
    "learning/reminders": { kind: "learning", tab: "reminders", more: true },
    "learning/feedback": { kind: "learning", tab: "feedback", more: true },
    "learning/day_one": { kind: "learning", tab: "day_one", more: true },
    "learning/country_packs": { kind: "embed", embed: "packs", more: false },
    "pb_expense_payroll.action_pb_expense_pay_setup": { kind: "claims", more: false },
    connections: { kind: "embed", embed: "calendar", more: false },
    "calendars/calendars": { kind: "calendars", more: false },
    calendars: { kind: "calendars", more: false },
    "pb_young_worker.action_pb_young_worker_rule": { kind: "list", list: "youngBands", head: "night", more: true },
    about: { kind: "about", more: false },
    payai_providers: { kind: "embed", embed: "payai", more: false },
    "announcements/comm_templates": { kind: "list", list: "commTemplates", more: true },
    "pb_lifecycle.action_journey_template": { kind: "list", list: "journeys", more: true },
    "pb_goals.action_pb_goal_template": { kind: "list", list: "goalTemplates", more: true },
    // ---- P8a: a big screen shown inside the step (`BUILDERS` below); the Settings list shrinks to icons
    "pb_pay_scales.action_pb_pay_scales": { kind: "builder", embed: "pay_scales", more: false },
    journeys: { kind: "builder", embed: "journeys", more: false },
    "journeys/journeys": { kind: "builder", embed: "journeys", more: false },
    report_builder: { kind: "builder", embed: "lens", more: false },
    "hiring/hiring_setup": { kind: "builder", embed: "hiring_setup", more: false },
    "hiring/hiring_rules": { kind: "builder", embed: "hiring_setup", props: { setupFocus: "countries" }, more: false },
    access: { kind: "builder", embed: "access", more: false },
    nav: { kind: "builder", embed: "access", props: { startLens: "screens" }, more: false },
    vendors: { kind: "builder", embed: "vendors", more: false },
    // ---- P8b: the builders that needed an "inside Settings" mode of their own (in their own modules)
    formula: { kind: "builder", embed: "formula", more: false },
    approvals: { kind: "builder", embed: "approvals", more: false },
    documents: { kind: "builder", embed: "doc_studio", more: false },
    "documents/doc_studio": { kind: "builder", embed: "doc_studio", more: false },
    statutory: { kind: "builder", embed: "statutory", more: false },
    "statutory/statutory": { kind: "builder", embed: "statutory", more: false },
    bank_layouts: { kind: "builder", embed: "bank_layouts", more: false },
    "bank_layouts/bank_layouts": { kind: "builder", embed: "bank_layouts", more: false },
    "hiring/hiring_forms": { kind: "builder", embed: "hiring_forms", more: false },
    reviews: { kind: "builder", embed: "review_forms", more: false },
    "reviews/review_forms": { kind: "builder", embed: "review_forms", more: false },
    guided_setup: { kind: "builder", embed: "blueprint", more: false },
    // a category with several screens: one tab each (`tabs`, the About tabs are the precedent). A tab is a
    // card of the step; its `spec` is an ordinary in-place spec (a builder, or a P7a list).
    integrations: { kind: "tabs", more: false, tabs: [
        { id: "integrations", card: "integrations", spec: { kind: "builder", embed: "integrations", card: "integrations", more: false } },
        { id: "mapping", card: "mapping", spec: { kind: "builder", embed: "mapping", card: "mapping", more: false } },
    ] },
    form_builder: { kind: "tabs", more: false, tabs: [
        { id: "fields", card: "form_builder", label: () => _t("Field library"),
          spec: { kind: "builder", embed: "field_library", card: "form_builder", more: false } },
        { id: "page", card: "my_payobook_page", spec: { kind: "builder", embed: "page_builder", card: "my_payobook_page", more: false } },
    ] },
    group: { kind: "tabs", more: false, tabs: [
        { id: "group", card: "group", spec: { kind: "builder", embed: "group", card: "group", more: false } },
        { id: "rates", card: "rates", spec: { kind: "list", list: "rates", card: "rates", more: true } },
    ] },
    org: { kind: "tabs", more: false, tabs: [
        { id: "companies", card: "companies", spec: { kind: "list", list: "companies", card: "companies", more: true } },
        { id: "tenants", card: "tenants", spec: { kind: "builder", embed: "tenants", card: "tenants", more: false } },
    ] },
    // ---- P8c: Workflow Studio, and the Workforce set-up studio (itself a guided-studio shell). `keys: "own"` = while
    // the screen is mounted, Alt+Up/Down and Ctrl/Cmd+Enter are the screen's, not the Settings page's (SF88).
    // Attendance connectors is the same studio opened on its "Time clocks" step (as its Open did).
    workflow_studio: { kind: "builder", embed: "workflow_studio", more: false },
    workforce_workspace: { kind: "builder", embed: "workforce_setup", keys: "own", more: false },
    "workforce_workspace/setup": { kind: "builder", embed: "workforce_setup", keys: "own", more: false },
    attendance_connectors: { kind: "builder", embed: "workforce_setup", props: { startStep: "clocks" }, keys: "own", more: false },
    "attendance_connectors/attendance_connectors": { kind: "builder", embed: "workforce_setup", props: { startStep: "clocks" }, keys: "own", more: false },
};

/** P7b: the in-place kinds that ask the shell for the wide middle (SF49). P8a: and the builders. */
export const WIDE_KINDS = ["list", "ot", "embed", "about", "calendars", "learning", "builder", "tabs"];
/** P8a: the kinds that are a whole screen: the Settings list shrinks to icons and the side column goes.
 *  P8b: and a step whose screens are tabs (a list tab shares the slim list with its builder tabs). */
export const BUILDER_KINDS = ["builder", "tabs"];

/** P8a: a client action's component, or null (its module is not installed here). */
function clientAction(tag, className = "") {
    const Component = registry.category("actions").get(tag, null);
    return Component ? { Component, className } : null;
}

/**
 * P8a — where each big screen is found, at run time (pb_settings never imports
 * them). A module may also register its screen itself:
 * `registry.category("pb_settings_embed").add("<embed name>", {Component, props?, className?})`
 * — such an entry wins over this table. Each finder answers
 * `{Component, props?, className?}` or null (the module is not installed, or
 * its screen not loaded): the step then goes back to facts + Open.
 */
const BUILDERS = {
    // People › Settings › Pay scales: the Pay screen's own Scales tab, without the Pay screen around it
    pay_scales: () => {
        const tab = registry.category("pb_pay_tabs").get("scales", null);
        return tab && tab.Component ? { Component: tab.Component } : null;
    },
    // People › Settings › Journeys: the journeys board (its `embedded` mode drops its header and back chip)
    journeys: () => clientAction("pb_journeys"),
    // a menu's lens card (Insights › Report definitions): the lens's own component (workspace_settings.js)
    lens: (step) => {
        const card = ((step.cards || [])[0] || {}).card || {};
        return card.embed && card.embed.Component ? card.embed : null;
    },
    // Hiring › Settings › Hiring set-up and Countries: only pb_hiring's own `pb_settings_embed` entry
    hiring_setup: () => null,
    // Access & delegation, and Navigation (the board's Screens lens)
    access: () => clientAction("pb_access_board"),
    vendors: () => clientAction("pb_vendors_board"),
    // ---- P8b. Each screen hides its own page title on `inSettings` (its own module); `tall` screens fill a
    // window-high frame and scroll inside it (they are workbenches, not pages: settings_studio.scss)
    formula: () => clientAction("pb_formula_studio", "pbsf-embed--tall"),
    approvals: () => clientAction("pb_approval_matrix"),
    integrations: () => clientAction("pb_integrations"),
    mapping: () => clientAction("pb_mapping_studio", "pbsf-embed--tall"),
    doc_studio: () => clientAction("pb_doc_studio"),
    statutory: () => clientAction("pb_statutory"),
    bank_layouts: () => clientAction("pb_bank_layouts"),
    group: () => clientAction("pb_group"),
    hiring_forms: () => clientAction("pb_hiring_forms"),
    review_forms: () => clientAction("pb_review_forms_studio"),
    field_library: () => clientAction("pb_form_library"),
    page_builder: () => clientAction("pb_page_builder", "pbsf-embed--tall"),
    blueprint: () => clientAction("pb_blueprint"),
    tenants: () => clientAction("pb_tenants"),
    // ---- P8c. The Workforce set-up studio is itself a guided-studio shell: it sits in a window-high frame and the
    // outer page's shell rules are kept away from it (settings_studio.scss, P8c). Its tag, never the old
    // `pb_workforce_setup` (pb_workforce_setup's takeover maps that one; without the module it is the old panel).
    holiday_board: () => clientAction("pb_holidays", "pbsf-embed--holidays"),
    workforce_setup: () => clientAction("pb_workforce_setup_studio", "pbsf-embed--tall pbsf-embed--studio"),
    // Workflow Studio is an iframe app (pb_lifecycle): the frame keeps the iframe's own 600px minimum
    workflow_studio: () => clientAction("pb_workflow_studio", "pbsf-embed--tall pbsf-embed--frame"),
    // LEAVESETUP P3: Workforce › Settings › How is leave set up? — the Leave set-up page (pb_leave_setup), itself a
    // guided-studio shell like the Workforce set-up studio; found by its tag, so this module does not depend on it
    leave_set_up: () => clientAction("pb_leave_set_up", "pbsf-embed--tall pbsf-embed--studio"),
};

/**
 * P8a: the builder a step shows, or null. Its props always carry
 * `embedded: true` (the hub-lens contract, W17: no page header the host
 * already draws) and `inSettings: true` (inside a Settings step: no back
 * chip, no page name, no address of its own), then the step's own start
 * values (`spec.props`, e.g. the Screens lens). Built ONCE per step: a fresh
 * props object on every repaint would redraw the whole screen (W21).
 */
export function findBuilder(spec, step) {
    if (!spec || !spec.embed) return null;
    const soft = registry.category("pb_settings_embed").get(spec.embed, null);
    const finder = BUILDERS[spec.embed];
    const found = soft && soft.Component ? soft : (finder ? finder(step) : null);
    if (!found || !found.Component) return null;
    return { key: spec.embed, Component: found.Component, className: found.className || "",
        props: { ...(found.props || {}), embedded: true, inSettings: true, ...(spec.props || {}) } };
}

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

// ====================================================================== P7a: plain lists
/** A refused value, shown under its cell in the same words a server refusal is. */
function refuse(message) {
    const error = new Error(message);
    error.data = { message };
    throw error;
}
/** A date cell's value: "YYYY-MM-DD", or false for an empty optional one. */
function day(value, optional = false) {
    const text = String(value || "").trim();
    if (!text && optional) return false;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(text) || Number.isNaN(Date.parse(text))) refuse(_t("Choose a date."));
    return text;
}
function today() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function m2o(value) { return Array.isArray(value) ? value[0] : (value || 0); }
function m2oName(value) { return Array.isArray(value) ? value[1] || "" : ""; }
function activeCompanyId() { return user.activeCompany ? user.activeCompany.id : false; }
function activeCompanyIds() { return (user.activeCompanies || []).map((c) => c.id); }
/** One of `items` named `text`: the exact name, else the only one containing it. */
function findByName(items, text, name = (i) => i.name) {
    const want = String(text || "").trim().toLowerCase();
    const exact = items.filter((i) => String(name(i) || "").toLowerCase() === want);
    if (exact.length === 1) return exact[0];
    const near = items.filter((i) => String(name(i) || "").toLowerCase().includes(want));
    return near.length === 1 ? near[0] : null;
}
/** The reader's own rights on a model (access list + record rules), never widened. */
async function rights(self, model) {
    const [read, write] = await Promise.all([
        self.orm.call(model, "has_access", [[], "read"]),
        self.orm.call(model, "has_access", [[], "write"]),
    ]);
    return { read: Boolean(read), write: Boolean(write) };
}
/** A selection's choices in the model's own (translated) words. */
async function choices(self, model, field) {
    const info = await self.orm.call(model, "fields_get", [[field]], { attributes: ["selection"] });
    return ((info[field] && info[field].selection) || []).map(([value, label]) => ({ value, label }));
}
/** A change the Pay Bands route holds for approval: said, not applied. */
function held(answer) {
    return answer && answer.pending ? { held: answer.message || _t("Sent for approval.") } : null;
}
const OFF_ASK = (name) => ({ title: _t("Switch off %s?", name), line: _t("It stops being used. Nothing is deleted."), ok: _t("Switch off") });
const ON_COLUMN = () => ({ key: "on", label: _t("On"), type: "switch", ask: (row, value) => (value ? null : OFF_ASK(row.name)) });

/**
 * A plain list read and written through the ORM, under the reader's own
 * rights. `cfg`: model, fields, order, row(record, self), vals(key, value,
 * row, self), columns(self); optional domain(self), context(self),
 * prepare(self) (the choices the columns need, read with the first page),
 * create(self, text) (the new record's values), onOff (the "On" column is
 * `active`; switched-off rows stay listed), save(self, row, key, value) (a
 * server half instead of the ORM write), and the adapter's words.
 */
function ormList(cfg) {
    const context = (self) => ({ ...(cfg.onOff ? { active_test: false } : {}), ...(cfg.context ? cfg.context(self) : {}) });
    const reread = async (self, id) => {
        const [record] = await self.orm.searchRead(cfg.model, [["id", "=", id]], cfg.fields, { context: context(self) });
        if (!record) refuse(_t("That line is not there any more."));
        return cfg.row(record, self);
    };
    const adapter = {
        async load(self, offset) {
            let can = null;
            if (!offset) {
                can = await rights(self, cfg.model);
                if (!can.read) return null;
                if (cfg.prepare) await cfg.prepare(self);
            }
            const domain = cfg.domain ? cfg.domain(self) : [];
            const [records, total] = await Promise.all([
                self.orm.searchRead(cfg.model, domain, cfg.fields,
                    { offset, limit: GS_LIST_PAGE, order: cfg.order, context: context(self) }),
                self.orm.searchCount(cfg.model, domain, { context: context(self) }),
            ]);
            return { rows: records.map((r) => cfg.row(r, self)), total, canWrite: can ? can.write : undefined };
        },
        columns: cfg.columns,
        async save(self, row, key, value) {
            if (cfg.save) return cfg.save(self, row, key, value);
            if (cfg.onOff && key === "on") {
                await self.orm.call(cfg.model, value ? "action_unarchive" : "action_archive", [[row.id]]);
            } else {
                await self.orm.write(cfg.model, [row.id], cfg.vals(key, value, row, self), { context: context(self) });
            }
            return reread(self, row.id);
        },
        addLabel: cfg.addLabel, addedLine: cfg.addedLine, empty: cfg.empty,
        isOff: cfg.onOff ? (row) => !row.on : undefined,
        panel: cfg.panel,     // P7b: the row's side panel (GsRowPanel), see SettingsInPlace.openPanel
    };
    if (cfg.create) {
        adapter.add = async (self, text) => {
            const [id] = await self.orm.create(cfg.model, [await cfg.create(self, text)], { context: context(self) });
            return reread(self, id);
        };
    }
    return adapter;
}

/** Hiring › What a panel scores on / What a background check covers / What a joiner is asked for. */
function hiringLines(model, required, words) {
    return ormList({
        model, onOff: true, order: "sequence, id",
        fields: ["name", "help_text", "active", ...(required ? ["required"] : [])],
        row: (r) => ({ id: r.id, name: r.name || "", help: r.help_text || "", required: Boolean(r.required), on: Boolean(r.active) }),
        vals: (key, value) => (key === "name" ? { name: value } : key === "help" ? { help_text: value || false } : { required: Boolean(value) }),
        columns: () => [
            { key: "name", label: words().name, type: "text" },
            { key: "help", label: words().help, type: "text", optional: true, placeholder: words().helpHint },
            ...(required ? [{ key: "required", label: words().required, type: "switch" }] : []),
            ON_COLUMN(),
        ],
        create: (self, text) => ({ name: text, company_id: activeCompanyId() }),
        addLabel: () => words().add, empty: () => words().empty,
    });
}

function bandRow(b) {
    return { id: b.id, name: `${b.family} · ${b.level}`, family_id: b.family_id, level: b.level, country: b.country,
        currency: b.currency, min: b.min, mid: b.mid, max: b.max, from: b.date_from, to: b.date_to, people: b.people };
}
const BAND_FIELDS = { family_id: "family_id", level: "level", country: "country_code", min: "min_amount",
    mid: "mid_amount", max: "max_amount", from: "date_from", to: "date_to" };

const GOAL_FIELDS = ["name", "date_start", "date_end", "mid_year_date", "submission_days", "state"];
function goalRow(r) {
    return { id: r.id, name: r.name || "", start: r.date_start || "", end: r.date_end || "",
        mid: r.mid_year_date || "", days: r.submission_days || 0, state: r.state };
}
const GOAL_VALS = (key, value) => ({ name: () => ({ name: value }), start: () => ({ date_start: day(value) }),
    end: () => ({ date_end: day(value) }), mid: () => ({ mid_year_date: day(value, true) }),
    days: () => ({ submission_days: Number(value) || 0 }) }[key])();

/** The goal year a typed name means: the first four-digit year in it, else this year. */
function goalYear(text) {
    const hit = String(text || "").match(/\b(19|20)\d{2}\b/);
    return hit ? Number(hit[0]) : new Date().getFullYear();
}

// ====================================================================== P7b
/** Learning: the fields of each tab, in the Learning screen's own order and words. */
const LEARNING = () => ({
    report_pack: [
        { key: "report_pack", type: "switch", label: _t("Send the training pack by email") },
        { key: "report_pack_period", type: "select", label: _t("How often"),
            options: [{ value: "weekly", label: _t("Weekly") }, { value: "monthly", label: _t("Monthly") }],
            line: _t("For the week or the month that has just ended.") },
        { key: "report_pack_email", type: "text", label: _t("Who gets it"), placeholder: "hr.lead@company.com, ceo@company.com" },
    ],
    reminders: [
        { key: "reminders", type: "switch", label: _t("Remind people about their courses") },
        { key: "manager_days", type: "number", label: _t("Tell the manager after"), suffix: _t("days"), min: 0, max: 60,
            line: _t("Days late before their manager hears.") },
        { key: "hr_days", type: "number", label: _t("Tell the HR lead after"), suffix: _t("days"), min: 0, max: 90,
            line: _t("Days late before the HR lead hears.") },
        { key: "cert_reminders", type: "switch", label: _t("Remind people before a certificate runs out") },
        { key: "renew_before", type: "number", label: _t("Renewal window"), suffix: _t("days"), min: 0, max: 365 },
        { key: "enforce_cap", type: "number", label: _t("Most required courses in one morning"), min: 0, max: 10000 },
    ],
    feedback: [
        { key: "feedback_on", type: "switch", label: _t("Ask people how a course was") },
        { key: "followup_on", type: "switch", label: _t("Ask the manager whether it made a difference") },
        { key: "followup_days", type: "number", label: _t("Ask the manager after"), suffix: _t("days"), min: 1, max: 365,
            line: _t("Days after somebody finishes a course.") },
    ],
    day_one: [
        { key: "day1", type: "switch", label: _t("Put day-one courses on new joiners by themselves") },
    ],
});

/** Young worker rules: "22:00" <-> 22.0 (the model keeps the night window as hours). */
function clockText(hours) {
    const n = Number(hours) || 0;
    const h = Math.floor(n);
    const m = Math.round((n - h) * 60);
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}
function clockHours(text) {
    const hit = String(text || "").trim().match(/^(\d{1,2})(?:[:.h](\d{2}))?$/);
    const h = hit ? Number(hit[1]) : NaN;
    const m = hit && hit[2] ? Number(hit[2]) : 0;
    if (!hit || h > 24 || m > 59 || (h === 24 && m)) refuse(_t("Type a time like 22:00."));
    return h + m / 60;
}
const YW_FIELDS = ["age_min", "age_max", "max_hours_day", "max_hours_week", "ot_blocked", "night_blocked", "note"];
const YW_VALS = (key, value) => ({ from: () => ({ age_min: Math.round(Number(value) || 0) }),
    to: () => ({ age_max: Math.round(Number(value) || 0) }), day: () => ({ max_hours_day: Number(value) || 0 }),
    week: () => ({ max_hours_week: Number(value) || 0 }), ot: () => ({ ot_blocked: Boolean(value) }),
    night: () => ({ night_blocked: Boolean(value) }), label: () => ({ note: value || false }) }[key])();
function ywRow(r) {
    return { id: r.id, name: r.note || `${r.age_min}–${r.age_max}`, label: r.note || "", from: r.age_min, to: r.age_max,
        day: r.max_hours_day || 0, week: r.max_hours_week || 0, ot: Boolean(r.ot_blocked), night: Boolean(r.night_blocked) };
}

/** About › Support access: one line of the trail, in the page's own words. */
const SUPPORT_STATE = () => ({ active: _t("In progress"), ended: _t("Finished"), expired: _t("Finished, time ran out"),
    refused: _t("Refused"), issued: _t("Link sent, not used") });
function stamp(value) {
    if (!value) return "";
    const d = new Date(`${String(value).replace(" ", "T")}Z`);
    if (Number.isNaN(d.getTime())) return String(value);
    return d.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

/** A component shown in the middle as it is (P7b embeds). */
export class SettingsEmbed extends Component {
    static template = xml`<div t-attf-class="pbsf-embed {{props.className or ''}}"><t t-component="props.Component" t-props="props.props or {}"/></div>`;
    static props = ["Component", "props?", "className?"];
    setup() {
        // An empty trail: a back chip the component draws from the action stack (`HubBackChip`, `fromStack`) has
        // no page to go back to and hides itself; a screen name it would set is not the Settings page's.
        const config = this.env.config || {};
        useSubEnv({ config: { ...config, breadcrumbs: [], setDisplayName: () => {} } });
    }
}

/**
 * P8a: a big screen inside a Settings step (`SettingsEmbed` + a "Full screen"
 * door in its top-right corner). If the screen throws while it starts or
 * draws, the error stops here: the step says so in plain words and keeps the
 * door, and the rest of the Settings page keeps working.
 */
export class SettingsBuilder extends Component {
    static template = "pb_settings.SettingsBuilder";
    static components = { SettingsEmbed };
    static props = { found: Object, full: { type: Function, optional: true },
        bar: { type: Boolean, optional: true } };   // P8b: false = a tab row above already holds Full screen
    setup() {
        this.icon = gsIcon;
        this.state = useState({ failed: false });
        onError((error) => {
            console.warn("pb_settings: this screen could not be shown inside Settings", error);
            this.state.failed = true;
        });
    }
    get fullTitle() { return _t("Open this screen on its own, full screen"); }
}

/** A text field of a row's side panel (Goal templates). */
const GOAL_TEXT = () => [
    { key: "description", label: _t("Why it matters and what good looks like"), rows: 4 },
    { key: "kr_titles", label: _t("Key results, one per line"), rows: 4, optional: true },
    { key: "note", label: _t("Notes for the HR team"), rows: 2, optional: true },
];
const JOURNEY_FIELDS = ["name", "case_type", "country_id", "step_count", "active"];
const STEP_FIELDS = ["name", "step_kind", "assignee_rule", "offset_days", "escalation_days", "blocking_ff", "sequence"];
function stepRow(r) {
    return { id: r.id, name: r.name || "", kind: r.step_kind, who: r.assignee_rule, days: r.offset_days || 0,
        escalate: r.escalation_days || 0, blocks: Boolean(r.blocking_ff), sequence: r.sequence || 0 };
}
const STEP_VALS = (key, value) => ({ name: () => ({ name: value }), kind: () => ({ step_kind: value }),
    who: () => ({ assignee_rule: value }), days: () => ({ offset_days: Math.round(Number(value) || 0) }),
    escalate: () => ({ escalation_days: Math.round(Number(value) || 0) }), blocks: () => ({ blocking_ff: Boolean(value) }) }[key])();
function names(ids, lookup) {
    return (ids || []).map((id) => (lookup || {})[id]).filter(Boolean);
}

export const LISTS = {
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

    // ------------------------------------------------ Home › Settings › Who looks after them
    comm: ormList({
        model: "pb.hr.comm.default", order: "company_id", fields: ["company_id", "user_id", "note"],
        async prepare(self) {
            self.state.lookup.users = await self.orm.searchRead("res.users", [["share", "=", false]],
                ["name", "company_ids"], { order: "name", limit: 500 });
        },
        row: (r) => ({ id: r.id, name: m2oName(r.company_id), company_id: m2o(r.company_id),
            user_id: m2o(r.user_id), person: m2oName(r.user_id), note: r.note || "" }),
        vals: (key, value) => (key === "user_id" ? { user_id: Number(value) } : { note: value || false }),
        columns: (self) => [
            { key: "company", label: _t("Company"), type: "static", show: (row) => row.name },
            { key: "user_id", label: _t("Who looks after them"), type: "select",
                options: (row) => {
                    const people = (self.state.lookup.users || []).filter((u) => (u.company_ids || []).includes(row.company_id));
                    if (!people.some((u) => u.id === row.user_id)) people.unshift({ id: row.user_id, name: row.person });
                    return people.map((u) => ({ value: u.id, label: u.name }));
                } },
            { key: "note", label: _t("Why"), type: "text", optional: true, placeholder: _t("A line for whoever reads this next") },
        ],
        async create(self, text) {
            const person = findByName(self.state.lookup.users || [], text);
            if (!person) refuse(_t("No one with a login is called \"%s\". Type their full name.", text));
            return { company_id: activeCompanyId(), user_id: person.id };
        },
        addLabel: () => _t("Name a person for this company, for example \"Lan Nguyen\""),
        empty: () => _t("The HR lead of each company looks after them. Name someone else below."),
    }),
    // ------------------------------------------------ People › Settings › Pay bands
    bands: {
        async load(self, offset) {
            const answer = await self.orm.call("pb.pay.bands", "band_list", [offset, GS_LIST_PAGE]);
            if (!answer.allowed) return null;
            if (!offset) self.state.lookup.bands = { families: answer.families || [], countries: answer.countries || [] };
            return { rows: (answer.rows || []).map(bandRow), total: answer.total || 0,
                canWrite: offset ? undefined : Boolean(answer.can_write) };
        },
        columns(self) {
            const look = self.state.lookup.bands || { families: [], countries: [] };
            const amount = (key, label) => ({ key, label, type: "number", min: 0, width: "minmax(108px,1fr)" });
            return [
                { key: "family_id", label: _t("Job family"), type: "select", width: "minmax(110px,1.1fr)",
                    options: look.families.map((f) => ({ value: f.id, label: f.name })) },
                { key: "level", label: _t("Level"), type: "number", min: 1, width: "64px" },
                { key: "country", label: _t("Country"), type: "select", width: "minmax(104px,1fr)",
                    options: look.countries.map((c) => ({ value: c.code, label: c.label })) },
                amount("min", _t("Lowest")), amount("mid", _t("Middle")), amount("max", _t("Highest")),
                // the end of a band is set when its successor is written: under More options, with adding a band
                { key: "from", label: _t("From"), type: "date", width: "140px" },
                { key: "people", label: _t("People"), type: "static", width: "64px", show: (row) => String(row.people || 0) },
            ];
        },
        async save(self, row, key, value) {
            let v = value;
            if (key === "from") v = day(value);
            else if (key === "to") v = day(value, true);
            else if (key === "family_id" || key === "level") v = Number(value) || 0;
            else if (["min", "mid", "max"].includes(key)) v = Number(value) || 0;
            const answer = await self.orm.call("pb.pay.bands", "save_band", [{ id: row.id, [BAND_FIELDS[key]]: v }]);
            const wait = held(answer);
            if (wait) return wait;
            const fresh = await self.orm.call("pb.pay.bands", "band_list", [0, 1, [row.id]]);
            return fresh.rows && fresh.rows.length ? bandRow(fresh.rows[0]) : row;
        },
        async remove(self, row) { return held(await self.orm.call("pb.pay.bands", "set_band_active", [row.id, false, true])); },
        async restore(self, row) { return held(await self.orm.call("pb.pay.bands", "set_band_active", [row.id, true])); },
        removeAsk: (row) => ({ title: _t("Archive %s?", row.name),
            line: _t("It leaves this list and every pay band picture. Nobody's pay changes."), ok: _t("Archive") }),
        removeLabel: () => _t("Archive"),
        empty: () => _t("No pay bands yet. Add the first ones under More options."),
    },
    // ------------------------------------------------ Hiring › Settings
    criteria: hiringLines("pb.hiring.criterion", false, () => ({
        name: _t("What is scored"), help: _t("What a five looks like"), helpHint: _t("One sentence"),
        add: _t("Add a line, for example \"Communication\""), empty: _t("No scoring lines yet. Add the first one below.") })),
    bgv: hiringLines("pb.hiring.bgv.template", true, () => ({
        name: _t("What is checked"), help: _t("What good looks like"), helpHint: _t("One sentence"), required: _t("Must be answered"),
        add: _t("Add a check, for example \"Past employers\""), empty: _t("No checks yet. Add the first one below.") })),
    joinerDocs: hiringLines("pb.hiring.doc.template", true, () => ({
        name: _t("What is asked for"), help: _t("What we need exactly"), helpHint: _t("One sentence"), required: _t("Must be sent"),
        add: _t("Add a paper, for example \"Bank details\""), empty: _t("Nothing is asked for yet. Add the first paper below.") })),
    // ------------------------------------------------ Expenses › Settings › Per-diem policies
    perDiem: ormList({
        model: "pb.trip.policy", onOff: true, order: "country_id, city_tier, sequence",
        fields: ["work_country_id", "trip_type", "valid_from", "valid_to", "name", "country_id", "city_tier", "hotel_limit", "per_diem_rate", "currency_id", "per_diem_channel", "active"],
        // no record rule on this model: the reader sees shared policies and their own companies' only
        domain: () => ["|", ["company_id", "=", false], ["company_id", "in", activeCompanyIds()]],
        async prepare(self) {
            const [countries, currencies, tiers, channels, work] = await Promise.all([
                self.orm.searchRead("res.country", [], ["name", "code"], { order: "name" }),
                self.orm.searchRead("res.currency", [], ["name"], { order: "name" }),
                choices(self, "pb.trip.policy", "city_tier"),
                choices(self, "pb.trip.policy", "per_diem_channel"),
                choices(self, "hr.employee", "payroll_country"),
            ]);
            const workCountries = work.flatMap(({value, label}) => {
                const country = countries.find(c => c.code === value);
                return country ? [{value: country.id, label}] : [];
            });
            self.state.lookup.perDiem = { countries, currencies, tiers, channels, workCountries };
        },
        row: (r) => ({ id: r.id, destinationName: m2oName(r.country_id), name: r.name || "", work_country_id: m2o(r.work_country_id),
            trip_type: r.trip_type || "", valid_from: r.valid_from || "", valid_to: r.valid_to || "",
            country_id: m2o(r.country_id), tier: r.city_tier || "",
            hotel: r.hotel_limit || 0, rate: r.per_diem_rate || 0, currency_id: m2o(r.currency_id), currency: m2oName(r.currency_id),
            channel: r.per_diem_channel || "payroll", on: Boolean(r.active) }),
        vals: (key, value) => ({
            name: () => ({ name: value }), country_id: () => ({ country_id: Number(value) || false }),
            work_country_id: () => ({ work_country_id: Number(value) || false }),
            trip_type: () => ({ trip_type: value || false }),
            valid_from: () => ({ valid_from: value || false }), valid_to: () => ({ valid_to: value || false }),
            tier: () => ({ city_tier: value || false }), hotel: () => ({ hotel_limit: Number(value) || 0 }),
            rate: () => ({ per_diem_rate: Number(value) || 0 }),
            currency_id: () => ({ currency_id: Number(value) || false }), channel: () => ({ per_diem_channel: value }) }[key])(),
        columns(self) {
            const look = self.state.lookup.perDiem || { countries: [], currencies: [], tiers: [], channels: [] };
            return [
                { key: "name", label: _t("Policy"), type: "text", width: "minmax(120px,2fr)" },
                { key: "work_country_id", label: _t("Country of Work"), type: "select",
                    options: row => {
                        const options = [{ value: 0, label: _t("All work countries") }, ...(look.workCountries || [])];
                        const saved = look.countries.find(c => c.id === row.work_country_id);
                        if (saved && !options.some(o => o.value === saved.id)) {
                            options.push({ value: saved.id, label: saved.name });
                        }
                        return options;
                    } },
                { key: "trip_type", label: _t("Trip type"), type: "select", options: [
                    { value: "", label: _t("Both types") }, { value: "domestic", label: _t("Domestic") },
                    { value: "international", label: _t("International") }] },
                ...(self.state.showDestinations ? [{ key: "country_id", label: _t("Destination country"), type: "select",
                    options: [{ value: 0, label: _t("Any destination") }, ...look.countries.map((c) => ({ value: c.id, label: c.name }))] }] : []),
                { key: "tier", label: _t("City"), type: "select", width: "minmax(110px,1fr)",
                    options: [{ value: "", label: _t("Any city") }, ...look.tiers] },
                { key: "hotel", label: _t("Hotel per night"), type: "number", min: 0, width: "minmax(108px,1fr)" },
                { key: "rate", label: _t("A day"), type: "number", min: 0, width: "minmax(96px,.8fr)" },
                { key: "currency_id", label: _t("Currency"), type: "select", width: "84px",
                    options: (row) => {
                        const list = look.currencies.map((c) => ({ value: c.id, label: c.name }));
                        return list.some((o) => o.value === row.currency_id) ? list : [{ value: row.currency_id, label: row.currency }, ...list];
                    } },
                { key: "channel", label: _t("Paid with"), type: "select", options: look.channels },
                { key: "valid_from", label: _t("Effective from"), type: "date", optional: true },
                { key: "valid_to", label: _t("Effective to"), type: "date", optional: true },
                ON_COLUMN(),
            ].map(col => ({ ...col, inlineLabel: true }));
        },
        // a new policy starts switched off, so no trip is paid a rate of nothing
        create: (self, text) => ({ name: text, active: false, company_id: activeCompanyId() }),
        addLabel: () => _t("Add a policy, for example \"India domestic\""),
        addedLine: () => _t("Added, switched off. Set the rate, then switch it on."),
        empty: () => _t("No per-diem policies yet. Add the first one below."),
    }),
    // ------------------------------------------------ Expenses › Settings › Trip expense categories
    tripCategories: ormList({
        model: "pb.trip.expense.category", onOff: true, order: "sequence, name", fields: ["name", "sequence", "active"],
        row: (r) => ({ id: r.id, name: r.name || "", sequence: r.sequence || 0, on: Boolean(r.active) }),
        vals: (key, value) => (key === "name" ? { name: value } : { sequence: Number(value) || 0 }),
        columns: () => [
            { key: "name", label: _t("Category"), type: "text" },
            { key: "sequence", label: _t("Order"), type: "number", min: 0, width: "84px" },
            ON_COLUMN(),
        ],
        create: (self, text) => ({ name: text }),
        addLabel: () => _t("Add a category, for example \"Visa fees\""),
        empty: () => _t("No categories yet. Add the first one below."),
    }),
    // ------------------------------------------------ Expenses › Settings › Yearly claim limits
    claimLimits: ormList({
        model: "pb.expense.allowance", onOff: true, order: "year desc, product_id, employee_id, id desc",
        fields: ["year", "product_id", "employee_id", "amount", "currency_id", "note", "active"],
        async prepare(self) {
            self.state.lookup.products = await self.orm.searchRead("product.product", [["can_be_expensed", "=", true]],
                ["name"], { order: "name", limit: 300 });
        },
        row: (r) => ({ id: r.id, name: m2oName(r.product_id), year: r.year, product_id: m2o(r.product_id),
            person: m2oName(r.employee_id), amount: r.amount || 0, currency: m2oName(r.currency_id),
            note: r.note || "", on: Boolean(r.active) }),
        vals: (key, value) => ({ year: () => ({ year: Number(value) || 0 }), product_id: () => ({ product_id: Number(value) }),
            amount: () => ({ amount: Number(value) || 0 }), note: () => ({ note: value || false }) }[key])(),
        columns: (self) => [
            { key: "year", label: _t("Year"), type: "number", min: 2000, width: "84px" },
            { key: "product_id", label: _t("Kind of expense"), type: "select",
                options: (row) => {
                    const list = (self.state.lookup.products || []).map((p) => ({ value: p.id, label: p.name }));
                    return list.some((o) => o.value === row.product_id) ? list : [{ value: row.product_id, label: row.name }, ...list];
                } },
            { key: "person", label: _t("For"), type: "static", show: (row) => row.person || _t("Everybody") },
            { key: "amount", label: _t("Limit"), type: "number", min: 0, width: "minmax(96px,1fr)" },
            { key: "currency", label: _t("Currency"), type: "static", width: "72px", show: (row) => row.currency },
            { key: "note", label: _t("Why this figure"), type: "text", optional: true },
            ON_COLUMN(),
        ],
        async create(self, text) {
            const product = findByName(self.state.lookup.products || [], text);
            if (!product) refuse(_t("No kind of expense is called \"%s\".", text));
            const year = new Date().getFullYear();
            const twin = await self.orm.searchCount("pb.expense.allowance", [["company_id", "=", activeCompanyId()],
                ["year", "=", year], ["product_id", "=", product.id], ["employee_id", "=", false]], { context: { active_test: false } });
            if (twin) refuse(_t("%(what)s already has a limit for %(year)s. Change that one.", { what: product.name, year }));
            // starts switched off: a limit of nothing would stop every claim of this kind
            return { product_id: product.id, year, amount: 0, active: false, company_id: activeCompanyId() };
        },
        addLabel: () => _t("Add a kind of expense, for example \"Taxi\""),
        addedLine: () => _t("Added for everybody this year, switched off. Set the limit, then switch it on."),
        empty: () => _t("No limits yet, so claims are not checked. Add the first one below."),
    }),
    // ------------------------------------------------ Talent › Settings › Goal years
    goalYears: ormList({
        model: "pb.goal.cycle", order: "date_start desc, id desc",
        fields: GOAL_FIELDS,
        async prepare(self) { self.state.lookup.goalStates = await choices(self, "pb.goal.cycle", "state"); },
        row: (r) => goalRow(r),
        vals: GOAL_VALS,
        columns: (self) => [
            { key: "name", label: _t("Goal year"), type: "text" },
            { key: "start", label: _t("Runs from"), type: "date" },
            { key: "end", label: _t("Runs to"), type: "date" },
            { key: "mid", label: _t("Half-way"), type: "date", optional: true },
            { key: "days", label: _t("Days to write"), type: "number", min: 1, width: "88px" },
            // Open / back to being set up: the goal year form's own buttons (one open year at a time is
            // the model's rule). Closing freezes the year and stamps scores: it stays under More options.
            { key: "state", label: _t("Status"), type: "select",
                options: () => (self.state.lookup.goalStates || []).filter((s) => s.value !== "closed"),
                readonly: (row) => (row.state === "closed"
                    ? ((self.state.lookup.goalStates || []).find((s) => s.value === "closed") || {}).label || "" : false),
                ask: (row, value) => (value === "open"
                    ? { title: _t("Open %s?", row.name), line: _t("People can be given their goal sheets for it. One goal year is open at a time."), ok: _t("Open it") }
                    : { title: _t("Move %s back to being set up?", row.name), line: _t("Nobody's goal sheet changes."), ok: _t("Move back") }) },
        ],
        save: async (self, row, key, value) => {
            if (key === "state") {
                await self.orm.call("pb.goal.cycle", value === "open" ? "action_open" : "action_back_to_draft", [[row.id]]);
            } else {
                await self.orm.write("pb.goal.cycle", [row.id], GOAL_VALS(key, value));
            }
            const [fresh] = await self.orm.searchRead("pb.goal.cycle", [["id", "=", row.id]], GOAL_FIELDS);
            return goalRow(fresh);
        },
        create: (self, text) => {
            const year = goalYear(text);
            return { name: text, date_start: `${year}-01-01`, date_end: `${year}-12-31`, company_id: activeCompanyId() };
        },
        addLabel: () => _t("Add a goal year, for example \"2027\""),
        addedLine: () => _t("Added for the calendar year. Change the dates if yours runs differently."),
        empty: () => _t("No goal years yet. Add the first one below."),
    }),
    // ------------------------------------------------ Talent › Settings › Question library
    questions: ormList({
        model: "pb.voice.library", onOff: true, order: "sequence, id",
        fields: ["text", "kind", "theme", "options", "active"],
        async prepare(self) {
            const [kinds, themes] = await Promise.all([choices(self, "pb.voice.library", "kind"), choices(self, "pb.voice.library", "theme")]);
            self.state.lookup.voice = { kinds, themes };
        },
        row: (r) => ({ id: r.id, name: r.text || "", kind: r.kind, theme: r.theme,
            options: String(r.options || "").split("\n").map((o) => o.trim()).filter(Boolean).join("; "), on: Boolean(r.active) }),
        vals: (key, value) => ({ name: () => ({ text: value }), kind: () => ({ kind: value }), theme: () => ({ theme: value }),
            options: () => ({ options: String(value || "").split(";").map((o) => o.trim()).filter(Boolean).join("\n") || false }) }[key])(),
        columns: (self) => {
            const look = self.state.lookup.voice || { kinds: [], themes: [] };
            return [
                { key: "name", label: _t("Question"), type: "text", width: "minmax(200px,3fr)" },
                { key: "kind", label: _t("Answered as"), type: "select", options: look.kinds },
                { key: "theme", label: _t("Theme"), type: "select", options: look.themes },
                { key: "options", label: _t("Options"), type: "text", optional: true, placeholder: _t("Yes; No; Not sure"),
                    readonly: (row) => (row.kind === "choice" ? false : _t("Not needed")) },
                ON_COLUMN(),
            ];
        },
        create: (self, text) => ({ text, company_id: activeCompanyId() }),
        addLabel: () => _t("Add a question, for example \"I know what is expected of me\""),
        empty: () => _t("No questions yet. Add the first one below."),
    }),
    // ------------------------------------------------ Main › Group › Exchange rates
    rates: ormList({
        model: "res.currency.rate", order: "name desc, id desc", fields: ["name", "currency_id", "inverse_company_rate"],
        async prepare(self) {
            const [companies, currencies] = await Promise.all([
                self.orm.searchRead("res.company", [["id", "=", activeCompanyId()]], ["currency_id"]),
                self.orm.searchRead("res.currency", [], ["name"], { order: "name" }),
            ]);
            const home = companies.length ? companies[0].currency_id : false;
            self.state.lookup.rates = { home: m2oName(home), homeId: m2o(home), currencies };
        },
        row: (r) => ({ id: r.id, name: m2oName(r.currency_id), date: r.name || "", rate: r.inverse_company_rate || 0 }),
        vals: (key, value) => {
            if (key === "date") return { name: day(value) };
            if (!(Number(value) > 0)) refuse(_t("A rate is above zero."));
            return { inverse_company_rate: Number(value) };
        },
        columns: (self) => {
            const home = (self.state.lookup.rates || {}).home || "";
            return [
                { key: "date", label: _t("Date"), type: "date" },
                { key: "currency", label: _t("Currency"), type: "static", show: (row) => row.name },
                { key: "rate", label: home ? _t("Value in %s", home) : _t("Rate"), type: "number", min: 0,
                    width: "minmax(120px,1.4fr)" },
            ];
        },
        async create(self, text) {
            const look = self.state.lookup.rates || { currencies: [] };
            const currency = findByName(look.currencies, text);
            if (!currency) refuse(_t("No currency %s is switched on here.", text));
            if (currency.id === look.homeId) refuse(_t("%s is this company's own money: it needs no rate.", currency.name));
            const [last] = await self.orm.searchRead("res.currency.rate", [["currency_id", "=", currency.id]],
                ["inverse_company_rate"], { order: "name desc", limit: 1 });
            return { currency_id: currency.id, name: today(), inverse_company_rate: (last && last.inverse_company_rate) || 1 };
        },
        addLabel: () => _t("Add today's rate for a currency, for example \"USD\""),
        addedLine: () => _t("Added for today, copied from the last rate. Type today's figure."),
        empty: () => _t("No exchange rates yet. Amounts stay in the money they were paid in."),
    }),
    // ------------------------------------------------ Main › Companies & Tenants › Companies (platform only)
    companies: ormList({
        model: "res.company", order: "sequence, name", fields: ["name", "country_id", "currency_id"],
        // every company this reader may open, not only the ones ticked in the company switcher
        context: () => ({ allowed_company_ids: (user.allowedCompanies || []).map((c) => c.id) }),
        async prepare(self) {
            self.state.lookup.countries = await self.orm.searchRead("res.country", [], ["name"], { order: "name" });
        },
        row: (r) => ({ id: r.id, name: r.name || "", country_id: m2o(r.country_id), currency: m2oName(r.currency_id) }),
        vals: (key, value) => (key === "name" ? { name: value } : { country_id: Number(value) || false }),
        // the web client reloads the page after any res.company write it sees (SF53): saved through pb.settings
        save: async (self, row, key, value) => self.orm.call("pb.settings", "company_list_save",
            [row.id, key === "name" ? { name: value } : { country_id: Number(value) || false }]),
        columns: (self) => [
            { key: "name", label: _t("Company"), type: "text" },
            { key: "country_id", label: _t("Country"), type: "select",
                options: [{ value: 0, label: _t("Not set") }, ...(self.state.lookup.countries || []).map((c) => ({ value: c.id, label: c.name }))] },
            { key: "currency", label: _t("Currency"), type: "static", show: (row) => row.currency },
        ],
        empty: () => _t("No companies."),
    }),
    // ================================================ P7b
    // ------------------------------------------------ Compliance › Settings › Young worker rules (the age bands)
    youngBands: ormList({
        model: "pb.young.worker.band", order: "age_min, id", fields: YW_FIELDS,
        // the current company's rule (one per company, made when the module was installed); its night window
        // is drawn above the list (`head: "night"`)
        async prepare(self) {
            const [rule] = await self.orm.searchRead("pb.young.worker.rule", [["company_id", "=", activeCompanyId()]],
                ["name", "night_from", "night_to"], { limit: 1, order: "id" });
            self.state.data = { rule: rule || null };
        },
        domain: (self) => [["rule_id", "=", (self.state.data && self.state.data.rule && self.state.data.rule.id) || 0]],
        row: (r) => ywRow(r),
        vals: (key, value) => YW_VALS(key, value),
        columns: () => [
            { key: "label", label: _t("Band"), type: "text", optional: true, placeholder: _t("For example \"Under 15\"") },
            { key: "from", label: _t("From age"), type: "number", min: 0, width: "84px" },
            { key: "to", label: _t("Under age"), type: "number", min: 1, width: "84px" },
            { key: "day", label: _t("Hours a day"), type: "number", min: 0, width: "92px" },
            { key: "week", label: _t("Hours a week"), type: "number", min: 0, width: "96px" },
            { key: "ot", label: _t("No overtime"), type: "switch", width: "96px" },
            { key: "night", label: _t("No night work"), type: "switch", width: "104px" },
        ],
        // written THROUGH the rule (`band_ids` (1, id, vals)): the "bands may not overlap" check is the rule's
        save: async (self, row, key, value) => {
            const rule = self.state.data && self.state.data.rule;
            await self.orm.write("pb.young.worker.rule", [rule.id], { band_ids: [[1, row.id, YW_VALS(key, value)]] });
            const [fresh] = await self.orm.searchRead("pb.young.worker.band", [["id", "=", row.id]], YW_FIELDS);
            return ywRow(fresh);
        },
        empty: () => _t("No age bands for this company. Add them under More options."),
    }),
    // ------------------------------------------------ Home › Settings › Templates (the message in the side panel)
    commTemplates: ormList({
        model: "pb.hr.comm.template", onOff: true, order: "sequence, name", fields: ["name", "subject", "note", "active"],
        row: (r) => ({ id: r.id, name: r.name || "", subject: r.subject || "", note: r.note || "", on: Boolean(r.active) }),
        vals: (key, value) => ({ name: () => ({ name: value }), subject: () => ({ subject: value || false }),
            note: () => ({ note: value || false }) }[key])(),
        columns: () => [
            { key: "name", label: _t("Template"), type: "text" },
            { key: "subject", label: _t("Subject line"), type: "text", optional: true },
            { key: "note", label: _t("When to use it"), type: "text", optional: true },
            ON_COLUMN(),
        ],
        create: (self, text) => ({ name: text, company_id: activeCompanyId() }),
        addLabel: () => _t("Add a template, for example \"Public holiday notice\""),
        addedLine: () => _t("Added. Open it to write the message."),
        empty: () => _t("No templates yet. Add the first one below."),
        panel: { kind: "message", model: "pb.hr.comm.template", label: () => _t("Open the message"),
            line: () => _t("What it says, and its poster") },
    }),
    // ------------------------------------------------ People › Settings › Journey checklists (the steps in the side panel)
    journeys: ormList({
        model: "pb.journey.template", onOff: true, order: "sequence, name, id", fields: JOURNEY_FIELDS,
        async prepare(self) {
            const [cases, countries] = await Promise.all([
                choices(self, "pb.journey.template", "case_type"),
                self.orm.searchRead("res.country", [], ["name"], { order: "name" }),
            ]);
            self.state.lookup.journeys = { cases, countries };
        },
        row: (r) => ({ id: r.id, name: r.name || "", case: r.case_type, country_id: m2o(r.country_id),
            steps: r.step_count || 0, on: Boolean(r.active) }),
        vals: (key, value) => ({ name: () => ({ name: value }), case: () => ({ case_type: value }),
            country_id: () => ({ country_id: Number(value) || false }) }[key])(),
        columns(self) {
            const look = self.state.lookup.journeys || { cases: [], countries: [] };
            return [
                { key: "name", label: _t("Checklist"), type: "text" },
                { key: "case", label: _t("For"), type: "select", options: look.cases },
                { key: "country_id", label: _t("Country"), type: "select",
                    options: [{ value: 0, label: _t("Any country") }, ...look.countries.map((c) => ({ value: c.id, label: c.name }))] },
                { key: "steps", label: _t("Steps"), type: "static", width: "64px", show: (row) => String(row.steps || 0) },
                ON_COLUMN(),
            ];
        },
        // starts switched off: the first switched-on checklist of a kind is the one new journeys use, so an empty
        // new one would replace the real one the moment its "For" is set
        create: (self, text) => ({ name: text, active: false, company_id: activeCompanyId() }),
        addLabel: () => _t("Add a checklist, for example \"Joining in Hanoi\""),
        addedLine: () => _t("Added for joiners, switched off. Open it to add its steps, then switch it on."),
        empty: () => _t("No checklists yet. Add the first one below."),
        panel: { kind: "steps", model: "pb.journey.template", label: () => _t("Open the steps"),
            line: () => _t("Each step, who does it and when") },
    }),
    // ------------------------------------------------ Talent › Settings › Goal templates (the long text in the side panel)
    goalTemplates: ormList({
        model: "pb.goal.template", onOff: true, order: "sequence, name", fields: ["name", "title", "job_ids", "department_ids", "active"],
        async prepare(self) {
            const [jobs, departments] = await Promise.all([
                self.orm.searchRead("hr.job", [], ["name"], { limit: 2000 }),
                self.orm.searchRead("hr.department", [], ["name"], { limit: 2000 }),
            ]);
            self.state.lookup.goalTemplates = {
                jobs: Object.fromEntries(jobs.map((j) => [j.id, j.name])),
                departments: Object.fromEntries(departments.map((d) => [d.id, d.name])),
            };
        },
        row: (r, self) => {
            const look = (self && self.state.lookup.goalTemplates) || {};
            return { id: r.id, name: r.name || "", title: r.title || "", on: Boolean(r.active),
                jobs: names(r.job_ids, look.jobs), departments: names(r.department_ids, look.departments) };
        },
        vals: (key, value) => ({ name: () => ({ name: value }), title: () => ({ title: value }) }[key])(),
        columns: () => [
            { key: "name", label: _t("Template"), type: "text" },
            { key: "title", label: _t("The goal, as it will be written"), type: "text", width: "minmax(180px,2fr)" },
            { key: "jobs", label: _t("Jobs"), type: "static", show: (row) => (row.jobs.length ? row.jobs.join(", ") : _t("Everybody")) },
            { key: "departments", label: _t("Departments"), type: "static",
                show: (row) => (row.departments.length ? row.departments.join(", ") : _t("Everybody")) },
            ON_COLUMN(),
        ],
        // a goal template needs its "why"; it starts switched off until that is written
        create: (self, text) => ({ name: text, title: text, description: text, active: false, company_id: activeCompanyId() }),
        addLabel: () => _t("Add a template, for example \"Grow a region\""),
        addedLine: () => _t("Added, switched off. Open it to write why it matters, then switch it on."),
        empty: () => _t("No goal templates yet. Add the first one below."),
        panel: { kind: "text", model: "pb.goal.template", fields: GOAL_TEXT, label: () => _t("Open the details"),
            line: () => _t("Why it matters, and its key results") },
    }),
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
    static components = { GsField, GsSwitchRow, GsListEditor, GsRowPanel, SettingsEmbed, SettingsBuilder, Record, Field };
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
        full: { type: Function, optional: true },   // P8a: a builder's "Full screen" door (the card's own screen)
        lock: { type: Function, optional: true },   // P8b: a card's padlock sentence, or "" (the page's `lock`)
        bar: { type: Boolean, optional: true },     // P8b: false = a builder tab: its Full screen sits in the tab row
    };

    setup() {
        this.orm = useService("orm");
        this.icon = gsIcon;
        this.state = useState({ data: null, saved: null, errors: {}, busy: null, note: null,
            rows: [], total: 0, canWrite: false, levels: [], lookup: {},
            // P7b: the open row panel, the About tab, the calendar client IDs waiting for their secret
            panel: null, tab: "", drafts: {},
            // P8b: tabs whose screen this reader may not look at (they leave the step)
            gone: {},
            // a replaced loading-screen logo keeps its address: a new mark makes the preview fetch it again
            pictureBump: 0 });
        this.action = useService("action");
        // P7b: the message editor's record (Templates' side panel), kept to save it with the panel's Save
        this.panelRoot = null;
        this.messageHooks = { onRootLoaded: (root) => { this.panelRoot = root; } };
        // ids of rows added here (Add), not read from a server page: the next page starts after the server's rows
        this.addedIds = new Set();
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
                this.state.data = { ...p.company, logo_url: p.logo_url, has_logo: p.has_logo, phoneApp: p.phone_app,
                    vat_label: (p.labels && p.labels.vat) || _t("Tax number"), countries: p.countries || [] };
            } else if (this.kind === "demo") {
                this.state.data = await this.orm.call("pb.settings", "demo_state", []);
            } else if (this.kind === "ot") {
                this.state.data = await this.orm.call("pb.settings", "ot_ceiling", []);
                Object.assign(this.state, {exampleHours: 8, hourly: 20, exampleRate: 150});
                this.selectTeam("all");
            } else if (this.kind === "learning") {
                const d = await this.orm.call("pb.training", "settings_get", []);
                if (!d || d.allowed === false) return this.props.unavailable();
                this.state.data = d;
            } else if (this.kind === "claims") {
                this.state.data = await this.orm.call("pb.settings", "claims_pay", []);
            } else if (this.kind === "calendars") {
                this.state.data = { providers: await this.orm.call("pb.shared.calendar", "provider_configuration", []) };
            } else if (this.kind === "about") {
                await this.loadAbout();
            } else if (this.kind === "embed") {
                if (!this.embeds.length) return this.props.unavailable();
            } else if (this.kind === "builder") {
                // P8a: found once; a screen whose module is not here sends the step back to facts + Open.
                // P8b: so does a screen whose card carries a padlock (not switched on for this company)
                this.found = this.cardLocked(this.props.spec.card) ? null : findBuilder(this.props.spec, this.props.step);
                if (!this.found) return this.props.unavailable();
            } else if (this.kind === "tabs") {
                if (!this.tabs.length) return this.props.unavailable();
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
        let answer;
        try {
            answer = await run();
        } catch (error) {
            this.state.errors[field] = refusal(error);
            return false;
        } finally {
            this.state.busy = null;
        }
        if (answer && answer.held) {
            // P7a: the change waits for an approval: said in a toast, nothing to undo yet
            this.props.studio.toast(answer.held, { kind: "info" });
            this.props.refresh();
            return "held";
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
            Object.assign(this.state.data, p.company, { logo_url: p.logo_url, has_logo: p.has_logo, phoneApp: p.phone_app,
                vat_label: (p.labels && p.labels.vat) || this.state.data.vat_label });
        };
        return this.change(field, () => apply(value), field === "logo" ? null : () => apply(before));
    }
    get logoPreview() { return this.state.data && this.state.data.has_logo ? this.state.data.logo_url : ""; }

    savePhoneApp(field, value) {
        const before = this.state.data.phoneApp.name;
        const apply = async (v) => {
            this.state.data.phoneApp = await this.orm.call("pb.settings", "save_phone_app", [field, v]);
        };
        return this.change("phone_" + field, () => apply(value), field === "name" ? () => apply(before) : null);
    }

    // ------------------------------------------------------------ Branding, Zoho (section fields)
    saveSection(field, value, noUndo = false) {
        return this.props.save(this.props.step, { [field]: value }, field, null, false, noUndo);
    }
    get regions() { return ZOHO_REGIONS(); }
    get brandColor() { return this.v.biz_debrand_theme_color || "#5A4BB0"; }
    get brandName() { return this.v.biz_debrand_brand_name || "Payobook"; }
    /** The loading-screen logo: the server keeps one address across uploads, so a replacement adds a mark. */
    get loaderPreview() {
        const url = this.v.biz_debrand_loader_logo_url || "";
        if (!url || !this.state.pictureBump) return url;
        return `${url}${url.includes("?") ? "&" : "?"}unique=${this.state.pictureBump}`;
    }
    async saveLoaderLogo(value) {
        const ok = await this.saveSection("biz_debrand_loader_logo", value, true);
        if (ok) this.state.pictureBump = Date.now();
        return ok;
    }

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
    get exampleSplit() {
        const hours = Math.max(0, Number(this.state.exampleHours) || 0);
        const limit = this.state.data.caps.daily_cap || hours;
        const within = Math.min(hours, limit);
        const pay = within * Math.max(0, Number(this.state.hourly) || 0) * (Number(this.state.exampleRate) || 0) / 100;
        return _t("%s overtime hours · %s bonus hours · %s estimated overtime pay", within, +(hours-within).toFixed(2), pay.toFixed(2));
    }
    get checkGroups() {
        const {plans, teams} = this.state.data;
        return [{id:"all", name:_t("Company default")}, ...teams].map(team => {
            const plan = plans[team.id] || plans.all;
            const line = plan ? this.checkFields.filter(f => plan[f.key]).map(f => f.label).join(" · ") ||
                _t("No additional checks") : _t("Follows the employee’s existing rules");
            return {...team, line};
        });
    }
    get checkFields() {
        return [{key:"consent", label:_t("Date the employee agreed")},
                {key:"manager", label:_t("Date the manager approved")},
                {key:"reference", label:_t("Approval email or document reference")},
                {key:"timesheet", label:_t("Timesheet reference after work")}];
    }
    selectTeam(team) {
        this.state.checkNote = "";
        this.state.team = team;
        const plans = this.state.data.plans;
        this.state.checks = {...(plans[team] || plans.all || {consent:true, manager:true, reference:true, timesheet:true})};
    }
    async saveChecks(reset) {
        this.state.busy = "checks";
        try {
            this.state.data = await this.orm.call("pb.settings","save_ot_checks",[this.state.team, reset ? false : this.state.checks]);
            this.selectTeam(this.state.team);
            this.state.checkNote = _t("Saved for new submissions.");
        } catch (e) { this.state.checkNote = e.data?.message || e.message; }
        finally { this.state.busy = null; }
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

    // ------------------------------------------------------------ P7b: Learning
    get learningFields() { return LEARNING()[this.props.spec.tab] || []; }
    learnValue(key) { return ((this.state.data && this.state.data.values) || {})[key]; }
    learnLine(field) {
        const words = (this.state.data && this.state.data.words) || {};
        if (words[field.key]) return words[field.key];
        if (field.key === "report_pack_email") {
            return _t("Email addresses, separated by commas. At most %s.", (this.state.data && this.state.data.mail_cap) || 20);
        }
        return field.line || "";
    }
    get learnCanWrite() { return Boolean(this.state.data && this.state.data.can_write); }
    saveLearning(key, value) {
        const before = this.learnValue(key);
        const apply = async (v) => { this.state.data = await this.orm.call("pb.training", "settings_set", [{ [key]: v }]); };
        return this.change(key, () => apply(value), () => apply(before));
    }

    // ------------------------------------------------------------ P7b: How claims are paid
    saveClaims(key, value) {
        const before = this.state.data[key];
        const apply = async (v) => { this.state.data = await this.orm.call("pb.settings", "claims_pay_save", [{ [key]: v }]); };
        return this.change(key, () => apply(value), () => apply(before));
    }

    // ------------------------------------------------------------ P7b: Calendar providers (system only)
    providerLabel(p) { return p.key === "google" ? _t("Google Calendar") : _t("Microsoft 365"); }
    providerState(p) {
        if (!p.configured) return _t("Application setup needed");
        return p.paused ? _t("Synchronisation paused") : _t("Ready for people to connect");
    }
    calId(p) { return this.state.drafts[p.key] ?? p.client_id; }
    calIdLine(p) {
        return this.state.drafts[p.key] !== undefined ? _t("Now paste the matching client secret. Both are saved together.")
            : _t("From the provider's developer console.");
    }
    /** The provider's answer replaces its row (the secret itself never comes back: `secret_saved` only). */
    async calSave(p, values) {
        const current = this.state.data.providers.find((x) => x.key === p.key) || p;
        const saved = await this.orm.call("pb.shared.calendar", "save_provider_configuration", [p.key,
            { client_id: values.client_id ?? current.client_id, client_secret: values.secret || "",
                paused: values.paused ?? current.paused }, current.revision]);
        const at = this.state.data.providers.findIndex((x) => x.key === p.key);
        if (at >= 0) this.state.data.providers[at] = saved;
    }
    saveCalId(p, value) {
        const text = String(value || "").trim();
        if (!text) {
            this.state.errors[`${p.key}:id`] = _t("This cannot be empty.");
            return false;
        }
        delete this.state.errors[`${p.key}:id`];
        // a new client ID is only saved with its own secret (the server's rule): it waits for the secret
        if (text === p.client_id) delete this.state.drafts[p.key]; else this.state.drafts[p.key] = text;
        return true;
    }
    async saveCalSecret(p, secret) {
        const ok = await this.change(`${p.key}:secret`, () => this.calSave(p,
            { client_id: this.state.drafts[p.key] ?? p.client_id, secret }), null);
        if (ok === true) delete this.state.drafts[p.key];
        return ok === true;
    }
    saveCalPaused(p, on) {
        return this.change(`${p.key}:paused`, () => this.calSave(p, { paused: on }), () => this.calSave(p, { paused: !on }));
    }

    // ------------------------------------------------------------ P7b: Young worker rules (the night window)
    get rule() { return (this.state.data && this.state.data.rule) || null; }
    nightValue(key) { return this.rule ? clockText(this.rule[key]) : ""; }
    saveNight(key, text) {
        const rule = this.rule;
        const before = rule[key];
        const apply = async (v) => {
            await this.orm.write("pb.young.worker.rule", [rule.id], { [key]: v });
            rule[key] = v;
        };
        return this.change(key, () => apply(clockHours(text)), () => apply(before));
    }

    // ------------------------------------------------------------ P7b: About (support access, what's new, plan)
    get aboutTabs() {
        const actions = registry.category("actions");
        const words = { whats_new: _t("What's new"), plan_usage: _t("Plan & usage"), support_access: _t("Support access") };
        return (this.props.step.cards || []).map((c) => c.id).filter((id) => words[id])
            .filter((id) => (id === "support_access" ? Boolean(this.state.data && this.state.data.support)
                : actions.contains(id === "whats_new" ? "pb_tenancy_whats_new" : "pb_tenancy_plan_usage")))
            .map((id) => ({ id, label: words[id] }));
    }
    async loadAbout() {
        let support = null;
        if ((this.props.step.cards || []).some((c) => c.id === "support_access")) {
            try {
                const d = await this.orm.call("pb.tenancy", "support_page", []);
                if (d && d.may_manage) support = d;
            } catch {
                /* not theirs: the tab is left out */
            }
        }
        this.state.data = { support };
        const tabs = this.aboutTabs;
        if (!tabs.length) return this.props.unavailable();
        if (!tabs.some((t) => t.id === this.state.tab)) this.state.tab = tabs[0].id;
    }
    aboutEmbed(id) {
        const tag = id === "whats_new" ? "pb_tenancy_whats_new" : "pb_tenancy_plan_usage";
        return registry.category("actions").get(tag, null);
    }
    get support() { return (this.state.data && this.state.data.support) || {}; }
    get supportRows() {
        const words = SUPPORT_STATE();
        return (this.support.rows || []).map((r) => ({ id: r.id, name: stamp(r.used_at || r.issued_at), who: r.who || "",
            reason: r.reason || "", what: words[r.state] || words.ended, screens: (r.screens || []).length }));
    }
    get supportColumns() {
        return [
            { key: "name", label: _t("When"), type: "static" },
            { key: "who", label: _t("Who"), type: "static" },
            { key: "reason", label: _t("Why"), type: "static", width: "minmax(160px,2fr)" },
            { key: "what", label: _t("What happened"), type: "static" },
            { key: "screens", label: _t("Screens opened"), type: "static", width: "88px" },
        ];
    }
    get supportLine() {
        return this.support.allowed
            ? _t("Every time they do, it is listed below: who, why and which screens.")
            : _t("Payobook support cannot open your data, even if you ask. Nobody at Payobook can switch this back on.");
    }
    async saveSupport(on) {
        if (!on) {
            const ok = await this.props.studio.confirm({ title: _t("Switch support access off?"),
                line: _t("Payobook support can no longer open your data. A session running now ends at once."),
                ok: _t("Switch off"), safe: "cancel" });
            if (!ok) return false;
        }
        const apply = async (v) => {
            this.state.data.support = await this.orm.call("pb.tenancy", "support_set_allowed", [v]);
        };
        return this.change("support", () => apply(on), () => apply(!on));
    }

    // ------------------------------------------------------------ P8b: a step with several screens, as tabs
    /** The step's card `id` (or its first card) carries a padlock for this company. */
    cardLocked(id) {
        const cards = this.props.step.cards || [];
        const card = (id && cards.find((c) => c.id === id)) || cards[0];
        return Boolean(card && this.props.lock && this.props.lock(card));
    }
    /** The tabs this reader gets: a tab whose card is not on the step (its module is not here, or a gate
     *  keeps it out), carries a padlock, or whose screen refused the reader, is left out. */
    get tabs() {
        const cards = this.props.step.cards || [];
        return (this.props.spec.tabs || []).map((t) => {
            const card = cards.find((c) => c.id === t.card);
            if (!card || this.state.gone[t.id] || this.cardLocked(t.card)) return null;
            return { id: t.id, card: t.card, spec: t.spec, label: t.label ? t.label() : card.label };
        }).filter(Boolean);
    }
    get currentTab() {
        const tabs = this.tabs;
        return tabs.find((t) => t.id === this.state.tab) || tabs[0] || null;
    }
    pickTab(id) { this.state.tab = id; }
    /** A tab's screen may not be shown to this reader: the tab goes; the last one sends the step back. */
    tabGone(id) {
        this.state.gone[id] = true;
        if (!this.tabs.length) this.props.unavailable();
    }
    /** A tab's Full screen door (a list tab: its "More options" link) opens that tab's own card. */
    tabFull(tab) {
        const full = this.props.full;
        return full && tab ? () => full(tab.card) : undefined;
    }
    get fullTitle() { return _t("Open this screen on its own, full screen"); }
    get tabUnavailable() {
        const id = this.currentTab && this.currentTab.id;
        return () => this.tabGone(id);
    }

    // ------------------------------------------------------------ P7b: embeds
    /** The components this step shows as they are: [{key, title, sub, Component, props, className}]. */
    get embeds() {
        const embed = this.props.spec.embed;
        const actions = registry.category("actions");
        if (embed === "packs") {
            const Component = actions.get("pb_training_required_settings", null);
            return Component ? [{ key: "packs", Component, props: { packsOnly: true } }] : [];
        }
        if (embed === "calendar") {
            const card = ((this.props.step.cards || [])[0] || {}).card || {};
            return card.embed && card.embed.Component ? [{ key: "calendar", ...card.embed }] : [];
        }
        if (embed === "payai") {
            const found = registry.category("pb_settings_embed").get("payai_providers", null);
            if (!found) return [];
            const shown = new Set((this.props.step.cards || []).map((c) => c.id));
            return (found.purposes || []).filter((p) => shown.has(p.id)).map((p) => ({ key: p.id, title: p.label, sub: p.sub,
                Component: found.Component, props: { purpose: p.id }, className: "payai-provider-settings" }));
        }
        return [];
    }

    // ------------------------------------------------------------ P7b: a row's side panel (GsRowPanel)
    get panelSpec() { return (this.list && this.list.panel) || null; }
    panelRow() {
        const p = this.state.panel;
        return p ? this.state.rows.find((r) => r.id === p.id) || null : null;
    }
    get panelTitle() { const row = this.panelRow(); return row ? row.name : ""; }
    async openPanel(row) {
        const spec = this.panelSpec;
        if (!spec) return;
        if (this.state.panel && this.state.panel.id === row.id) return this.closePanel();
        this.state.panel = { id: row.id, kind: spec.kind, n: (this.state.panel ? this.state.panel.n : 0) + 1, saving: false,
            error: "", ready: false, draft: {}, before: {}, posters: [], steps: [], stepWrite: false };
        const panel = this.state.panel;     // the reactive one: what is filled in below is drawn
        try {
            if (spec.kind === "text") {
                const keys = spec.fields().map((f) => f.key);
                const [record] = await this.orm.searchRead(spec.model, [["id", "=", row.id]], keys, { context: { active_test: false } });
                for (const key of keys) panel.before[key] = (record && record[key]) || "";
                Object.assign(panel.draft, panel.before);
            } else if (spec.kind === "message") {
                await this.loadPosters(panel);
            } else if (spec.kind === "steps") {
                await this.loadSteps(panel);
            }
            panel.ready = true;
        } catch (error) {
            panel.error = refusal(error);
        }
    }
    closePanel() { this.state.panel = null; }
    get panelSaves() { return Boolean(this.state.panel && this.state.panel.ready && !this.listReadonly
        && ["text", "message"].includes(this.state.panel.kind)); }
    get panelFields() { return this.panelSpec && this.panelSpec.fields ? this.panelSpec.fields() : []; }
    onPanelText(key, ev) { this.state.panel.draft[key] = ev.target.value; }
    async panelSave() {
        const panel = this.state.panel;
        const spec = this.panelSpec;
        if (!panel || panel.saving) return;
        panel.error = "";
        if (panel.kind === "text") {
            const missing = this.panelFields.find((f) => !f.optional && !String(panel.draft[f.key] || "").trim());
            if (missing) {
                panel.error = _t("%s cannot be empty.", missing.label);
                return;
            }
            const changed = Object.fromEntries(Object.entries(panel.draft).filter(([k, v]) => v !== panel.before[k])
                .map(([k, v]) => [k, v || false]));
            if (!Object.keys(changed).length) return this.closePanel();
            const undo = Object.fromEntries(Object.keys(changed).map((k) => [k, panel.before[k] || false]));
            const id = panel.id;
            panel.saving = true;
            const ok = await this.change(`panel:${id}`, () => this.orm.write(spec.model, [id], changed),
                async () => {
                    await this.orm.write(spec.model, [id], undo);
                    if (this.state.panel && this.state.panel.id === id) this.reopenPanel();
                });
            panel.saving = false;
            if (ok === true) Object.assign(panel.before, panel.draft);
            else panel.error = this.state.errors[`panel:${id}`] || "";
        } else if (panel.kind === "message") {
            const root = this.panelRoot;
            if (!root) return;
            const id = panel.id;
            const [old] = await this.orm.searchRead(spec.model, [["id", "=", id]], ["body_html"], { context: { active_test: false } });
            const before = (old && old.body_html) || false;
            panel.saving = true;
            const ok = await this.change(`panel:${id}`, async () => {
                const done = await root.save();
                if (done === false) refuse(_t("Not saved. Try again."));
            }, async () => {
                await this.orm.write(spec.model, [id], { body_html: before });
                if (this.state.panel && this.state.panel.id === id) this.reopenPanel();
            });
            panel.saving = false;
            if (ok !== true) panel.error = this.state.errors[`panel:${id}`] || "";
        }
    }
    /** After an Undo while the panel is open: show what is saved now. */
    reopenPanel() {
        const row = this.panelRow();
        if (!row) return;
        this.state.panel = null;
        return this.openPanel(row);
    }
    // `messageHooks` is made in setup: a template reads it through a scope object, so a getter's `this` would
    // not be the component and `this.panelRoot = …` would land on that scope (SF59)

    // ---- Templates: the posters (a picture or a PDF that goes out with the message)
    async loadPosters(panel) {
        const [record] = await this.orm.searchRead("pb.hr.comm.template", [["id", "=", panel.id]], ["poster_ids"],
            { context: { active_test: false } });
        const ids = (record && record.poster_ids) || [];
        panel.posters = ids.length ? await this.orm.searchRead("ir.attachment", [["id", "in", ids]], ["name", "mimetype"]) : [];
    }
    async addPoster(ev) {
        const file = ev.target.files && ev.target.files[0];
        ev.target.value = "";
        const panel = this.state.panel;
        if (!file || !panel) return;
        const data = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result || ""));
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });
        const id = panel.id;
        let added = null;
        const link = (cmd) => this.orm.write("pb.hr.comm.template", [id], { poster_ids: [[cmd, added]] });
        await this.change(`poster:${id}`, async () => {
            [added] = await this.orm.create("ir.attachment", [{ name: file.name, datas: data.slice(data.indexOf(",") + 1),
                res_model: "pb.hr.comm.template", res_id: id }]);
            await link(4);
            if (this.state.panel && this.state.panel.id === id) await this.loadPosters(this.state.panel);
        }, async () => {
            // Undo takes the poster off the template; the file itself is kept
            await link(3);
            if (this.state.panel && this.state.panel.id === id) await this.loadPosters(this.state.panel);
        });
    }
    async removePoster(poster) {
        const panel = this.state.panel;
        if (!panel) return;
        const ok = await this.props.studio.confirm({ title: _t("Take %s off this template?", poster.name),
            line: _t("Announcements already sent keep it. The file is not deleted."), ok: _t("Take it off"), safe: "cancel" });
        if (!ok) return;
        const id = panel.id;
        const link = (cmd) => async () => {
            await this.orm.write("pb.hr.comm.template", [id], { poster_ids: [[cmd, poster.id]] });
            if (this.state.panel && this.state.panel.id === id) await this.loadPosters(this.state.panel);
        };
        await this.change(`poster:${id}`, link(3), link(4));
    }

    // ---- Journey checklists: the steps, a list inside the panel
    async loadSteps(panel) {
        if (!this.state.lookup.steps) {
            const [kinds, who] = await Promise.all([choices(this, "pb.journey.template.step", "step_kind"),
                choices(this, "pb.journey.template.step", "assignee_rule")]);
            this.state.lookup.steps = { kinds, who };
        }
        const can = await rights(this, "pb.journey.template.step");
        const rows = await this.orm.searchRead("pb.journey.template.step", [["template_id", "=", panel.id]], STEP_FIELDS,
            { order: "sequence, id" });
        panel.steps = rows.map(stepRow);
        panel.stepWrite = can.write;
    }
    get stepColumns() {
        const look = this.state.lookup.steps || { kinds: [], who: [] };
        return [
            { key: "name", label: _t("Step"), type: "text", width: "minmax(130px,2fr)" },
            { key: "kind", label: _t("Kind"), type: "select", options: look.kinds, width: "minmax(110px,1fr)" },
            { key: "who", label: _t("Who does it"), type: "select", options: look.who, width: "minmax(110px,1fr)" },
            { key: "days", label: _t("Days after"), type: "number", min: -365, width: "72px" },
            { key: "escalate", label: _t("Escalate after"), type: "number", min: 0, width: "80px" },
            { key: "blocks", label: _t("Blocks final pay"), type: "switch", width: "72px" },
        ];
    }
    async stepSave(row, key, value) {
        const panel = this.state.panel;
        const before = row[key];
        const put = async (current, v) => {
            await this.orm.write("pb.journey.template.step", [current.id], STEP_VALS(key, v));
            const [fresh] = await this.orm.searchRead("pb.journey.template.step", [["id", "=", current.id]], STEP_FIELDS);
            const list = this.state.panel ? this.state.panel.steps : [];
            const at = list.findIndex((r) => r.id === current.id);
            if (fresh && at >= 0) list[at] = stepRow(fresh);
        };
        const field = `step:${row.id}:${key}`;
        const ok = await this.change(field, () => put(row, value), () => put(row, before));
        if (ok === true || !panel) return true;
        const message = this.state.errors[field];
        delete this.state.errors[field];
        return message || false;
    }
    async stepAdd(text) {
        const panel = this.state.panel;
        if (!panel) return false;
        const last = panel.steps.length ? panel.steps[panel.steps.length - 1].sequence : 0;
        try {
            const [id] = await this.orm.create("pb.journey.template.step", [{ template_id: panel.id, name: text, sequence: last + 10 }]);
            const [fresh] = await this.orm.searchRead("pb.journey.template.step", [["id", "=", id]], STEP_FIELDS);
            panel.steps.push(stepRow(fresh));
        } catch (error) {
            return refusal(error);
        }
        const row = this.panelRow();
        if (row) row.steps = panel.steps.length;
        this.props.studio.toast(_t("Step added at the end. Journeys started from now on have it."), { kind: "ok" });
        this.props.refresh();
        return true;
    }
    get stepProps() {
        const panel = this.state.panel;
        const ro = !panel.stepWrite;
        return {
            label: _t("Steps"), columns: this.stepColumns, rows: panel.steps, total: panel.steps.length, readonly: ro,
            onSave: (row, key, value) => this.stepSave(row, key, value),
            onAdd: ro ? undefined : (text) => this.stepAdd(text), addLabel: _t("Add a step, for example \"Laptop ready\""),
            empty: _t("No steps yet. Add the first one below."), confirm: (spec) => this.confirm(spec),
        };
    }
    /** The checklist's full form: the rarely used step fields (an email, a letter, questions). */
    openChecklist() {
        const panel = this.state.panel;
        if (!panel) return;
        return this.action.doAction({ type: "ir.actions.act_window", res_model: "pb.journey.template", res_id: panel.id,
            views: [[false, "form"]], target: "current" });
    }

    // ------------------------------------------------------------ lists
    get columns() { return this.list.columns(this); }
    get listReadonly() { return !this.state.canWrite; }
    confirm(spec) { return this.props.studio.confirm(spec); }
    async listSave(row, key, value) {
        const before = row[key];
        const was = { ...row };     // the whole row before the change: Undo puts back what the change moved

        const put = (fresh) => {
            const at = this.state.rows.findIndex((r) => r.id === row.id);
            if (at >= 0) this.state.rows[at] = fresh;
        };
        // a held answer ({held}) leaves the row as it was
        const apply = async (current, v, previous = null) => {
            const fresh = await this.list.save(this, current, key, v, previous);
            if (fresh && fresh.held) return fresh;
            put(fresh);
        };
        let refused = "";
        const ok = await this.change(`${row.id}:${key}`, () => apply(row, value),
            () => apply(this.state.rows.find((r) => r.id === row.id) || row, before, was));
        if (ok === "held") return false;
        if (!ok) refused = this.state.errors[`${row.id}:${key}`];
        delete this.state.errors[`${row.id}:${key}`];
        return ok ? true : refused;
    }
    async listAdd(text) {
        try {
            const row = await this.list.add(this, text);
            this.state.rows.push(row);
            this.state.total += 1;
            this.addedIds.add(row.id);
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
        let answer;
        try {
            answer = await this.list.remove(this, row);
        } catch (error) {
            if (quiet) this.props.studio.toast(refusal(error), { kind: "error" });
            return refusal(error);
        }
        if (answer && answer.held) {
            this.props.studio.toast(answer.held, { kind: "info" });
            return true;
        }
        const at = this.state.rows.findIndex((r) => r.id === row.id);
        if (at >= 0) this.state.rows.splice(at, 1);
        this.state.total = Math.max(0, this.state.total - 1);
        const wasAdded = this.addedIds.delete(row.id);
        if (quiet) {
            this.props.studio.toast(_t("Changed back"), { kind: "ok" });
        } else {
            this.props.studio.toast(_t("%s archived", row.name), { kind: "ok", action: this.list.restore ? {
                label: _t("Undo"), icon: "undo", run: async () => {
                    let back;
                    try {
                        back = await this.list.restore(this, row);
                    } catch (error) {
                        this.props.studio.toast(refusal(error), { kind: "error" });
                        return;
                    }
                    if (back && back.held) {
                        this.props.studio.toast(back.held, { kind: "info" });
                        return;
                    }
                    this.state.rows.splice(Math.max(0, at), 0, row);
                    this.state.total += 1;
                    if (wasAdded) this.addedIds.add(row.id);
                    this.props.studio.toast(_t("Changed back"), { kind: "ok" });
                    this.props.refresh();
                } } : undefined });
        }
        this.props.refresh();
        return true;
    }
    async listMore() {
        try {
            // the next page starts after the rows read from the server: a row added here may sort anywhere in
            // the server's order, so counting it would skip one of the server's rows
            const offset = this.state.rows.filter((r) => !this.addedIds.has(r.id)).length;
            const page = await this.list.load(this, offset);
            if (page) {
                const have = new Set(this.state.rows.map((r) => r.id));
                // a row added here that the server now lists is one of its rows from now on
                for (const r of page.rows) this.addedIds.delete(r.id);
                this.state.rows.push(...page.rows.filter((r) => !have.has(r.id)));
                // an empty page means every row is here: "Show more" goes
                this.state.total = page.rows.length ? page.total : this.state.rows.length;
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
            // P7b: a row opens its side panel
            ...(L.panel ? { onOpen: (row) => this.openPanel(row), openLabel: L.panel.label(),
                openRow: this.state.panel ? this.state.panel.id : null } : {}),
        };
    }
}

// P8b: a tab of a several-screen step is an ordinary in-place step drawn inside this one
SettingsInPlace.components = { ...SettingsInPlace.components, SettingsInPlace };
