/** @odoo-module **/
/**
 * SETTINGSFLOW P1 — one home per setting (ledger SF-R1, SF-R2).
 *
 * The ONE list of which menu's own Settings page owns which Settings card.
 * Both readers import it and nothing else may keep a second copy:
 *
 *   * the menu Settings pages (`workspace_settings.js`) draw exactly these
 *     cards for their menu;
 *   * the main Settings (`settings_hub.js`, `cardsOf`) leaves out every card a
 *     menu owns — but only while that menu is installed on this database. A
 *     menu that is not installed gives its cards back to the main Settings, so
 *     a setting can never vanish from everywhere (SF-R1).
 *
 * A ref is a category key (every card of that category) or `category/card`
 * (one card of a shared category). The keys are the hubs' `config.key`.
 *
 * `present` is evaluated at CALL time, never at module load: the registries
 * fill as each module's assets load, and this file loads early.
 *
 * Retired cards (owner 2026-12-06, SF-R3) are drawn by nobody. Their screens,
 * actions, menus and records are untouched; only the Settings card goes.
 */
import { registry } from "@web/core/registry";

/** A HubShell menu: installed when its client action is registered. */
function hub(tag, refs) {
    return { refs, present: () => registry.category("actions").contains(tag) };
}

/** Workforce is a mission, not a HubShell: its Settings is a mission lens. */
function lens(key, refs) {
    return { refs, present: () => registry.category("pb_mission_lens").contains(key) };
}

export const MENU_HOMES = {
    home: hub("pb_home_hub", ["announcements", "ask_hr"]),
    calendar: hub("pb_shared_calendar", ["calendars"]),
    pay: hub("pb_pay_hub", ["bank_layouts", "statutory"]),
    people: hub("pb_people_hub", ["documents", "journeys"]),
    hiring: hub("pb_hiring_hub", ["hiring"]),
    workforce: lens("workspace_settings", ["workforce_workspace", "leave_kinds", "attendance_connectors", "attendance_calculation", "work_overtime", "employee_self_service"]),
    expenses: hub("pb_expenses_hub", []),
    insights: hub("pb_insights_hub", []),
    compliance: hub("pb_compliance_hub", []),
    talent: hub("pb_talent_hub", ["reviews", "voice/voice_library"]),
    learning: hub("pb_learning_hub", ["learning"]),
};

/**
 * SETTINGSFLOW P2: the action each menu is opened with, so the main Settings'
 * "At a glance" can offer a tile per menu (the server answers, in one call,
 * which of them this reader may open: the left menu's own rule). Workforce is
 * a mission: its Settings is the mission's lens, read from `pb_shell_lens`.
 */
export const MENU_DOORS = {
    home: { xmlid: "pb_home_hub.action_pb_home_hub" },
    calendar: { xmlid: "pb_hiring.action_shared_calendar" },
    pay: { xmlid: "pb_payhub.action_pb_pay_hub" },
    people: { xmlid: "pb_people_hub.action_pb_people_hub" },
    hiring: { xmlid: "pb_hiring.action_pb_hiring_hub" },
    workforce: { xmlid: "pb_mission.action_pb_workforce", lensKey: "pb_shell_lens" },
    expenses: { xmlid: "pb_expenses_hub.action_pb_expenses_hub" },
    insights: { xmlid: "pb_insights_hub.action_pb_insights_hub" },
    compliance: { xmlid: "pb_compliance_hub.action_pb_compliance_hub" },
    talent: { xmlid: "pb_talent_hub.action_pb_talent_hub" },
    learning: { xmlid: "pb_learning_hub.action_pb_learning_hub" },
};

/** Salary structures, Payroll settings, Approvals inbox, Survey action plans. */
export const RETIRED = ["structures", "payroll", "approvals/inbox", "voice/voice_actions"];

/** Does `ref` name this card (its whole category, or the card itself)? */
export function matches(ref, cat, card) {
    return ref === cat.key || ref === `${cat.key}/${card.id}`;
}

export function isRetired(cat, card) {
    return RETIRED.some((ref) => matches(ref, cat, card));
}

/** The installed menu whose Settings page owns this card, or null. */
export function menuOwner(cat, card) {
    for (const [key, home] of Object.entries(MENU_HOMES)) {
        if (home.refs.some((ref) => matches(ref, cat, card)) && home.present()) {
            return key;
        }
    }
    return null;
}

/**
 * Open a native settings card (`nativeSection`, see native_settings.js): the
 * real settings form, cut down to that one section, with Save and Discard.
 * Kept here so the main Settings and the menu Settings pages open it the same
 * way. Breadcrumbs are kept: the crumb is the way back.
 */
export function openNativeSection(actionService, card) {
    return actionService.doAction({
        type: "ir.actions.act_window", name: card.label, res_model: "res.config.settings",
        views: [[false, "form"]], target: "current",
        context: { form_view_ref: "base.res_config_settings_view_form", pb_settings_section: card.nativeSection },
    });
}
