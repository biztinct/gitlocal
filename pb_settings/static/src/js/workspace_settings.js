/** @odoo-module **/
import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { ic } from "@pb_import_kit/js/import_icons";
import { HubShell } from "@pb_hub/js/hub_shell";
import { resolveLensAccess } from "@pb_hub/js/hub_gates";
import { featureGate } from "@pb_hub/js/hub_features";
import { openHub } from "@pb_hub/js/hub_nav";
import { allCategories } from "./settings_hub";
import { MENU_HOMES, isRetired, matches, openNativeSection } from "./settings_homes";
import { SettingsStudio, makeStep, menuSettingsLabel } from "./settings_studio";

// SETTINGSFLOW P1: which menu owns which card lives in ONE place,
// settings_homes.js (SF-R2). Keys refer to the effective registry after
// optional modules have registered their overrides; a slash selects just one
// card within a shared category.
const catalogue = Object.fromEntries(Object.entries(MENU_HOMES).map(([key, home]) => [key, home.refs]));
// SETTINGSFLOW P2: the sections of each menu's Settings, IN THE ORDER THEY ARE
// DRAWN, and the cards of each section in order (handover §4.3). A card whose
// id is not listed goes to the section holding "*", else to the last section.
const workspaceSections = {
    home: [[_t("Announcements"), ["comm_templates", "comm_responsibles"]], [_t("Ask HR"), ["ask_hr"]]],
    calendar: [[_t("My account"), ["connections"]], [_t("Company connections"), ["*"]]],
    pay: [[_t("Payment and statutory rules"), ["bank_layouts", "statutory", "*"]]],
    people: [[_t("Jobs and pay"), ["pb_org_structure.action_pb_org_jobs", "pb_pay_scales.action_pb_pay_scales", "pb_pay.action_pb_pay_band"]],
        [_t("Employee lifecycle"), ["doc_studio", "pb_lifecycle.action_journey_template", "journeys", "*"]]],
    hiring: [[_t("Recruitment"), ["hiring_setup", "hiring_forms", "hiring_rules", "*"]],
        [_t("Assessment and offers"), ["hiring_criteria", "hiring_bgv_lines", "hiring_doc_lines"]]],
    workforce: [[_t("Guided setup"), ["setup"]], [_t("Leave and devices"), ["leave_kinds", "pb_timeoff.action_calendar_settings", "attendance_connectors"]],
        [_t("Self-service"), ["employee_self_service"]], [_t("Overtime rules"), ["work_rules", "pb_hr_workforce.action_pb_ot_ceiling"]]],
    expenses: [[_t("Travel policy"), ["pb_business_trip.action_pb_trip_policy", "pb_business_trip.action_pb_trip_expense_category"]],
        [_t("Claim rules"), ["pb_expense_allowance.action_pb_expense_allowance", "pb_expense_payroll.action_pb_expense_pay_setup", "*"]]],
    insights: [[_t("Reporting"), ["*"]]],
    compliance: [[_t("Safeguards"), ["pb_young_worker.action_pb_young_worker_rule"]], [_t("Statutory rules"), ["*"]]],
    talent: [[_t("Performance"), ["pb_goals.action_pb_goal_cycle", "pb_goals.action_pb_goal_template", "review_forms", "*"]],
        [_t("Employee voice"), ["voice_library"]]],
    learning: [[_t("Course administration"), ["country_packs", "day_one"]],
        [_t("Communications"), ["reminders", "feedback", "report_pack", "*"]]],
};

/** [section index, place in the section] of one card on one menu's page. */
export function cardPlace(workspace, card) {
    const grouping = workspaceSections[workspace] || [];
    let section = grouping.findIndex(([, ids]) => ids.includes(card.id));
    if (section < 0) section = grouping.findIndex(([, ids]) => ids.includes("*"));
    if (section < 0) section = grouping.length - 1;
    if (section < 0) return [0, 0];
    const ids = grouping[section][1];
    const at = ids.indexOf(card.id);
    return [section, at < 0 ? (ids.includes("*") ? ids.indexOf("*") : ids.length) : at];
}

/** The ref a card's words and facts are keyed by. */
export function cardRef(card) {
    if (card.lens) return card.lens;
    return card.cat ? `${card.cat}/${card.id}` : card.id;
}
const system = "base.group_system";
const payManager = "pb_pay.group_pay_manager";
const expenseManagers = ["hr_expense.group_hr_expense_manager", "pb_hr_payroll_base.group_payroll_base_manager", "om_hr_payroll.group_hr_payroll_manager"];
function actionCard(xmlid, label, sub, icon, groups) {
    return { id: xmlid, xmlid, label, sub, icon, groups: [...groups, system] };
}
const shortcuts = {
    workforce: [
        actionCard("pb_timeoff.action_calendar_settings", _t("Holiday calendars"), _t("Add standard holidays, compare countries and publish changes."), "calendar", ["hr_holidays.group_hr_holidays_user"]),
        actionCard("pb_hr_workforce.action_pb_ot_ceiling", _t("Overtime checks and limits"), _t("Set daily, weekly, fortnightly, monthly and annual overtime limits."), "sliders", ["hr_attendance.group_hr_attendance_manager"]),
    ],
    people: [
        actionCard("pb_org_structure.action_pb_org_jobs", _t("Job structure"), _t("Maintain jobs and levels."), "briefcase", ["hr.group_hr_user", "pb_hiring.group_hiring_manager"]),
        actionCard("pb_pay_scales.action_pb_pay_scales", _t("Pay scales"), _t("Configure scales and grades."), "layers", [payManager]),
        actionCard("pb_pay.action_pb_pay_band", _t("Pay bands"), _t("Maintain salary ranges by job level."), "banknote", [payManager]),
        actionCard("pb_lifecycle.action_journey_template", _t("Journey checklists"), _t("Configure joiner, mover and leaver checklists."), "list", ["pb_lifecycle.group_lifecycle_admin"]),
    ],
    expenses: [
        actionCard("pb_business_trip.action_pb_trip_policy", _t("Per-diem policies"), _t("Set daily travel allowances and payment channels."), "globe", ["hr.group_hr_manager"]),
        actionCard("pb_business_trip.action_pb_trip_expense_category", _t("Trip expense categories"), _t("Maintain categories for trip costs."), "list", ["hr.group_hr_manager"]),
        actionCard("pb_expense_allowance.action_pb_expense_allowance", _t("Yearly claim limits"), _t("Set annual expense allowances."), "sliders", expenseManagers),
        actionCard("pb_expense_payroll.action_pb_expense_pay_setup", _t("How claims are paid"), _t("Choose how approved claims are reimbursed."), "banknote", expenseManagers),
    ],
    talent: [
        actionCard("pb_goals.action_pb_goal_cycle", _t("Goal years"), _t("Configure goal cycles."), "calendar", ["pb_goals.group_goals_manager", "pb_goals.group_goals_admin"]),
        actionCard("pb_goals.action_pb_goal_template", _t("Goal templates"), _t("Set starting goals for new goal sheets."), "target", ["pb_goals.group_goals_manager", "pb_goals.group_goals_admin"]),
    ],
    compliance: [
        actionCard("pb_young_worker.action_pb_young_worker_rule", _t("Young worker rules"), _t("Maintain rules for young workers."), "shield", ["om_hr_payroll.group_hr_payroll_manager"]),
    ],
};

export async function workspaceCards(env, orm, key, lenses = []) {
    try {
        return await resolveWorkspaceCards(env, orm, key, lenses);
    } catch (error) {
        console.warn("Could not resolve workspace settings", key, error);
        return [];
    }
}

async function resolveWorkspaceCards(env, orm, key, lenses) {
    const refs = catalogue[key] || [];
    const categories = allCategories().flatMap(cat => {
        const cards = (cat.cards || []).filter(card => !isRetired(cat, card)
            && refs.some(ref => matches(ref, cat, card)));
        return cards.length ? [{...cat, cards}] : [];
    });
    const extra = shortcuts[key] || [];
    // A native settings card has no xmlid: its presence is its views (SF3).
    const xmlids = [...categories.flatMap(c => c.cards), ...extra]
        .flatMap(c => c.viewXmlids || (c.xmlid ? [c.xmlid] : []));
    const lensKey = {calendar: "connections", insights: "report_builder"}[key];
    const lens = lenses.find(l => l.key === lensKey);
    const [gates, present, allowed] = await Promise.all([
        orm.call("pb.settings", "resolve_gates", [categories.map(c => ({
            key: c.key, groups: c.groups, feature: c.feature,
            cards: c.cards.map(({id, tag, xmlid, feature}) => ({id, tag, xmlid, feature})),
        }))]),
        orm.call("pb.settings", "resolve_actions", [xmlids]),
        resolveLensAccess([...extra.map(c => ({...c, key: c.id})), ...(lens ? [lens] : [])], orm),
    ]);
    const actions = registry.category("actions");
    const cards = categories.flatMap(cat => gates.categories[cat.key] ? cat.cards.filter(c =>
        gates.cards[cat.key + ":" + c.id] && (c.nativeSection ? c.viewXmlids.some(id => present[id])
            : c.tag ? actions.contains(c.tag) : present[c.xmlid])
    ).map(c => ({...c, section: cat.label, cat: cat.key, feature: c.feature || cat.feature})) : []);
    for (const card of extra) if (present[card.xmlid] && allowed[card.id]) cards.push(card);
    if (lens && allowed[lens.key]) cards.unshift({
        id: lens.key, lens: lens.key, icon: lens.icon, feature: lens.feature,
        label: key === "calendar" ? _t("Personal connections") : _t("Report definitions"),
        sub: key === "calendar" ? _t("Connect your own calendar.") : _t("Build and save reusable reports."),
        // SETTINGSFLOW P7b: the lens's own component, so the Settings step can show it in place
        embed: lens.Component ? {Component: lens.Component, props: {...(lens.props || {}), embedded: true}} : null,
    });
    return cards.filter(c => !featureGate(env, c.feature || "").locked && featureGate(env, c.feature || "").shown);
}

/**
 * SETTINGSFLOW P3 (SF21) — what this menu's Settings page would hold, for the
 * main Settings' At a glance, WITHOUT opening the menu: the same lists
 * `resolveWorkspaceCards` reads, checked on the server in the page's one
 * `step_facts` call (`_menus_with_steps`). What only the browser can know is
 * decided here: a cockpit card whose screen is not loaded, a feature switched
 * off, and the menu's lens card.
 */
export function menuProbe(env, key) {
    const refs = catalogue[key] || [];
    const actions = registry.category("actions");
    const shown = (feature) => !featureGate(env, feature || "").locked && featureGate(env, feature || "").shown;
    const cats = allCategories().flatMap(cat => {
        const cards = (cat.cards || []).filter(card => !isRetired(cat, card) && refs.some(ref => matches(ref, cat, card))
            && shown(card.feature || cat.feature) && (card.nativeSection || !card.tag || actions.contains(card.tag)))
            .map(card => ({id: card.id, tag: card.tag, xmlid: card.xmlid, feature: card.feature,
                needs: card.nativeSection ? card.viewXmlids : card.tag ? [] : [card.xmlid || ""]}));
        return cards.length ? [{key: cat.key, groups: cat.groups, feature: cat.feature, cards}] : [];
    });
    const lens = MENU_LENS[key] ? MENU_LENS[key]() : false;
    // P4: `key` names the menu's page, `lensKey` the lens card's step ref (setup_progress).
    return {key, cats, present: cats.flatMap(c => c.cards.flatMap(card => card.needs)),
        shortcuts: (shortcuts[key] || []).map(({xmlid, groups}) => ({xmlid, groups})), lens,
        lensKey: {calendar: "connections", insights: "report_builder"}[key] || ""};
}
/** The lens card a menu's Settings page leads with (`resolveWorkspaceCards`). */
const MENU_LENS = {
    // Calendar's "Connect" lens has no gate of its own.
    calendar: () => registry.category("actions").contains("pb_shared_calendar"),
    insights: () => {
        const lens = registry.category("pb_insights_hub_lens").get("report_builder", null);
        return lens ? {groups: lens.groups || [], probe: lens.probe || null} : false;
    },
};
registry.category("pb_settings_menu_probe").add("describe", menuProbe);

/**
 * A menu's own Settings page (SETTINGSFLOW P2): the shared guided studio, one
 * step per card, grouped by the menu's sections in their fixed order. Every
 * Open still goes through `open(card)` below, unchanged (Workforce patches it).
 */
export class WorkspaceSettings extends Component {
    static template = "pb_settings.WorkspaceSettings";
    static components = { SettingsStudio };
    static props = ["*"];
    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        this.state = useState({ cards: this.props.cards || [] });
        if (!this.props.cards) onWillStart(async () => {
            this.state.cards = await workspaceCards(this.env, this.orm, this.props.workspace);
        });
        this._steps = null;
    }
    ic(name) { return ic(name, 18); }
    get storageKey() { return `pbst.ws.${this.props.workspace}.step`; }
    /** One step per card, in section order then card order. Built once. */
    get steps() {
        if (this._steps) return this._steps;
        const grouping = workspaceSections[this.props.workspace] || [];
        const placed = this.state.cards.map((card, i) => ({card, i, place: cardPlace(this.props.workspace, card)}));
        placed.sort((a, b) => a.place[0] - b.place[0] || a.place[1] - b.place[1] || a.i - b.i);
        this._groups = {};
        this._steps = placed.map(({card, place}) => {
            const group = String(place[0]);
            this._groups[group] = String(grouping[place[0]]?.[0] || card.section || _t("Configuration"));
            const ref = cardRef(card);
            return makeStep({key: ref, ref, cat: card.cat, title: card.label, icon: card.icon, group, sub: card.sub,
                cards: [{id: card.id, label: card.label, card}]});
        });
        return this._steps;
    }
    get groups() { this.steps; return this._groups; }
    get area() { return String(this.props.label || ""); }
    get firstStep() {
        let remembered = "";
        try { remembered = window.sessionStorage.getItem(this.storageKey) || ""; } catch { /* private mode */ }
        return this.steps.some(s => s.key === remembered) ? remembered : (this.steps[0]?.key || "");
    }
    remember(key) {
        try { window.sessionStorage.setItem(this.storageKey, key); } catch { /* private mode */ }
    }
    open(card) {
        if (card.lens) return this.props.select(card.lens);
        if (card.nativeSection) return openNativeSection(this.action, card);
        if (card.id === "attendance_connectors" && registry.category("actions").contains("pb_workforce_setup_studio")) {
            return openHub(this.action, {xmlid: "pb_workforce_setup.action_setup_studio", context: {pb_wfs_step: "clocks"}, back: this.props.back});
        }
        return openHub(this.action, {xmlid: card.xmlid, tag: card.tag, context: card.context, back: this.props.back, clearBreadcrumbs: false});
    }
}

patch(HubShell.prototype, {
    setup() {
        const config = this.props.config;
        if (config.key === "learn") {
            this.settingsConfig = {...config, lenses: config.lenses.map(l =>
                l.key === "settings" ? {...l, icon: "settings", label: _t("Settings"), pinned: true} : l)};
        } else if (catalogue[config.key]) {
            // SETTINGSFLOW P2: the way back from a screen opened here names the
            // menu ("Back to People settings"); the lens title is that crumb.
            this.settingsLens = {key: "workspace_settings", label: _t("Settings"), title: menuSettingsLabel(config.brand.label),
                icon: "settings", pinned: true, Component: WorkspaceSettings};
            this.settingsConfig = {...config, lenses: [...config.lenses.filter(l => l.key !== "access"),
                this.settingsLens, ...config.lenses.filter(l => l.key === "access")]};
            if (["expenses", "insights", "compliance", "talent", "learning"].includes(config.key)
                    && registry.category("actions").contains("pb_access_board")
                    && !config.lenses.some(l => l.key === "access")) {
                this.settingsConfig.lenses.push({key: "access", label: _t("Access"), icon: "shield", pinned: true,
                    groups: ["base.group_user"], Component: WorkspaceAccess, props: {workspace: config.key,
                        back: {tag: this.props.action?.tag, label: config.brand.label, lens: "access"}}});
            }
        }
        super.setup(...arguments);
    },
    get config() { return this.settingsConfig || super.config; },
    async _resolveAccess() {
        if (this.settingsLens) {
            const config = this.config;
            const cards = await workspaceCards(this.env, this.orm, config.key, config.lenses);
            if (cards.length) {
                this.settingsLens.props = {cards, workspace: config.key, label: config.brand.label, select: key => this.setLens(key),
                    back: {label: menuSettingsLabel(config.brand.label), tag: this.props.action?.tag || this.actionService.currentController?.action?.tag, lens: this.settingsLens.key}};
            } else {
                this.settingsConfig = {...config, lenses: config.lenses.filter(l => l !== this.settingsLens)};
            }
        }
        return super._resolveAccess(...arguments);
    },
    get pinnedLenses() {
        return super.pinnedLenses.filter(l => !(this.config.key === "hiring" && l.key === "setup"
            && this.state.lens !== "setup" && this.lenses.some(item => item.key === "workspace_settings")));
    },
});

export class WorkspaceAccess extends Component {
    static template = "pb_settings.WorkspaceAccess";
    static props = ["*"];
    setup() {
        const orm = useService("orm");
        this.action = useService("action");
        onWillStart(async () => {
            this.screen = await orm.call("pb.settings", "workspace_access", [this.props.workspace]);
        });
    }
    manage() {
        return openHub(this.action, {xmlid: "biz_access.action_pb_access_board", lens: "screens",
            context: {pb_screen_id: this.screen.id}, back: this.props.back, clearBreadcrumbs: false});
    }
}
