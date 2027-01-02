/** @odoo-module **/
/**
 * `pb_settings_hub` — the cog.
 *
 * Option A's rail is six missions and a cog, and this is what is behind the cog:
 * a left column of eight categories, a right pane of one or two cards each, and
 * nothing else. Every card OPENS something that already exists. The hub stores
 * no setting, computes no default and owns no model — if it ever did, it would
 * become a second place where a configuration lives, which is precisely the
 * problem the one-door law exists to end.
 *
 * Four rules the surface is built to, each of them scar tissue:
 *
 *  1. **A card that opens nothing is not rendered.** Client-action cards are
 *     probed against the actions registry; `act_window` cards are probed
 *     server-side (`pb.settings.resolve_actions`). A tile pointing at a deleted
 *     action renders normally and answers a click with silence (W79), and a
 *     door that can only produce an error is worse than no door (W29). A
 *     category whose every card is missing disappears with them.
 *  2. **A category this persona cannot use is ABSENT, not disabled** — the same
 *     answer HubShell gives a lens it may not show. Group resolution FAILS OPEN
 *     per group: an xmlid that will not resolve means the module is not
 *     installed, and reading that as "denied" hides a category for the wrong
 *     reason. Nothing here is a security boundary; every action keeps its own.
 *     ONE EXCEPTION, ADDED BY ACCESS P5: the three categories that belong to
 *     whoever runs the PLATFORM rather than to the customer whose database this
 *     is — the fleet of tenants, the raw permission table, and the settings
 *     screen carrying the developer-mode links — are answered by the SERVER
 *     (`pb.settings.resolve_gates`) and fail CLOSED. The browser is editable;
 *     that answer must not be.
 *  3. **A cockpit is opened with a back chip; a native form is opened with a
 *     breadcrumb.** The bespoke cockpits render `<HubBackChip/>` from the
 *     `pb_back` context key. The four native `act_window` cards cannot — they
 *     are Odoo's own views — so they are opened WITHOUT clearing the
 *     breadcrumbs, and "Settings" is the crumb that brings you back. Both are
 *     real return paths; neither is a dead end (W5).
 *  4. **Every door is a CLICK handler.** Nothing in this file writes anything
 *     from a mount hook, and `_opening` makes a double-click one navigation
 *     rather than two (C1's flag, W21.1's lesson).
 */
import { Component, useState, useEffect, onWillStart, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { isMacOS } from "@web/core/browser/feature_detection";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { HubBackChip, hubBack, openHub } from "@pb_hub/js/hub_nav";
// FLEET P4. Which parts of the product this company has. The kit owns the
// answer (and its fail-open rules) so this hub, the workspace rail and the
// command palette cannot each decide it differently.
import { featureGate, featuresState } from "@pb_hub/js/hub_features";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { publishPlace, clearPlace } from "@pb_hub/js/hub_place";
// SETTINGSFLOW P1: one home per setting. A card a menu's own Settings page
// owns, or one the owner retired, is not drawn here (SF-R1, SF-R3).
import { MENU_DOORS, MENU_HOMES, isRetired, menuOwner, openNativeSection } from "./settings_homes";
// SETTINGSFLOW P2: the page is the shared guided studio in index mode; this
// component keeps every rule about WHAT is shown (gates, presence, padlocks,
// platform, arrival, remembered place) and hands the steps to it.
import { SettingsStudio, areaWords, makeStep } from "./settings_studio";

/** localStorage: which category was open last. Namespaced and versioned.
 *  NAV P2: read once, to land a returning reader on that category's GROUP. */
const STORAGE_KEY = "pbst.cat.v1";
/** localStorage: which rail group was open last (NAV P2). */
const GROUP_STORAGE_KEY = "pbst.group.v1";

/**
 * The gates — derived from what each target's OWN `ir.model.access` grants,
 * never from the rail item that used to open it.
 *
 * That is a deliberate departure from Cycle 1's palette rule ("every gate
 * mirrors the rail item that owns the same door"), and it was forced by the
 * live run rather than chosen: the rail's Formula Engine item is gated at the
 * pb_hr_payroll_base OFFICER tier, `hr.formula.config` grants read to
 * `pb_hr_payroll_formula.group_formula_user` / `_manager`, and NEITHER tier
 * implies the other on this database. A persona holding the first and not the
 * second sees the item, clicks it, and gets an access dialog — W29's door that
 * can only produce an error, and it has been shipping on the rail. Cycle 3 does
 * not fix the rail (that is C5's data), and it does not reproduce the bug in a
 * second place either.
 *
 * So each list below is ANY-of the groups the model ACL actually grants READ
 * to, verified against `ir_model_access` on the live database:
 *
 *   Formula Studio      hr.formula.config          formula user | manager
 *   Salary Structures   hr.payroll.structure       hr user | payroll user
 *   Statutory           vietnam.insurance.policy   payroll base user | manager
 *   Integrations        hr.integration.connector   formula user | formula admin
 *   Payroll defaults    res.config.settings        base.group_system ONLY
 *
 * The demo group (`pb_demo.group_payobook_demo`) appears in three of those
 * ACLs and is deliberately NOT listed: it is a read-only demo persona, and a
 * settings hub is where configuration is changed.
 *
 * Consequence worth stating because it differs from the handover's table:
 * **Payroll defaults is an ADMINISTRATOR card, not a manager one.** Odoo grants
 * `res.config.settings` to `base.group_system` alone, and its own (hidden) menu
 * says the same. Offering it to a payroll manager would be the exact error door
 * the paragraph above exists to prevent.
 */
const FORMULA_MANAGER = "pb_hr_payroll_formula.group_formula_manager";
const FORMULA_USER = "pb_hr_payroll_formula.group_formula_user";
const FORMULA_ADMIN = "pb_hr_payroll_formula.group_formula_admin";
const HR_USER = "hr.group_hr_user";
const PAYROLL_USER = "om_hr_payroll.group_hr_payroll_user";
const PB_BASE_USER = "pb_hr_payroll_base.group_payroll_base_user";
const PB_MANAGER = "pb_hr_payroll_base.group_payroll_base_manager";
const SYSTEM = "base.group_system";
/**
 * ACCESS P9. The permission written for "Your company" — one record, the
 * caller's own, thirteen fields on it. It is NOT the administrator permission
 * and it is NOT the access-team one: "may correct the letterhead" is its own
 * small thing, and the whole point of the phase is that a customer's own
 * administrator can do it without holding anything belonging to the platform.
 *
 * Exported because the ⌘K row for the same surface gates on it, and two copies
 * of a gate drift silently in both directions (see settings_palette.js).
 */
export const COMPANY_EDITOR = "pb_settings.group_company_editor";

const G_FORMULA = [FORMULA_MANAGER, FORMULA_USER];
const G_STRUCTURES = [PAYROLL_USER, HR_USER];
const G_STATUTORY = [PB_BASE_USER, PB_MANAGER];
const G_INTEGRATIONS = [FORMULA_ADMIN, FORMULA_USER];
const ADMIN = [SYSTEM];
const G_COMPANY = [COMPANY_EDITOR];

/**
 * The eight categories, in the order the mockup fixes them.
 *
 * A card is one of two kinds and never both:
 *   `tag`    a bespoke client action — opened through `openHub` with a `pb_back`
 *            return door, which the cockpit renders as a chip;
 *   `xmlid`  a native `act_window` — opened WITHOUT clearing breadcrumbs, so
 *            Odoo's own crumb is the return path.
 *
 * `sub` is the one line that says what lives there. It is a SENTENCE, built as
 * one string, because a translator cannot reorder fragments (W80).
 */
export const CATEGORIES = [
    {
        key: "formula", icon: "calculator", label: _t("Formula Engine"),
        blurb: _t("Configurations, components and shadow runs — the calculation itself."),
        groups: G_FORMULA,
        cards: [
            { id: "studio", tag: "pb_formula_studio", icon: "calculator",
              label: _t("Formula Studio"),
              sub: _t("Every configuration, its columns and its formulas, full screen.") },
        ],
    },
    {
        key: "structures", icon: "layers", label: _t("Salary Structures"),
        blurb: _t("Pay structures, their salary rules and category make-up."),
        groups: G_STRUCTURES,
        cards: [
            { id: "structures", tag: "pb_structures", icon: "layers",
              label: _t("Salary Structures"),
              sub: _t("Structures, rules and the employees each one covers.") },
        ],
    },
    {
        key: "statutory", icon: "shield", label: _t("Statutory"),
        blurb: _t("Insurance policies, tax tables and dependent relief."),
        groups: G_STATUTORY,
        cards: [
            { id: "statutory", tag: "pb_statutory", icon: "shield",
              label: _t("Insurance & Tax"),
              sub: _t("Contribution rates, ceilings, tax brackets and actuals.") },
        ],
    },
    {
        key: "integrations", icon: "database", label: _t("Integrations"),
        blurb: _t("Connectors, their field mappings and everything they have pulled."),
        groups: G_INTEGRATIONS,
        cards: [
            { id: "integrations", tag: "pb_integrations", icon: "database",
              label: _t("Integrations"),
              sub: _t("The only home for connectors — Import deep-links into it.") },
            // Integrations Cycle 2. The category's SECOND card, which is also
            // what retires Cycle 1's single-card auto-open here: `soleCard`
            // stays exactly as written and the section page comes back on its
            // own, with nothing to remember to undo.
            // JOURNEY J1 — one board, one name. The tag is unchanged: this card
            // is asserted by test_settings.py and it opens the same cockpit.
            { id: "mapping", tag: "pb_mapping_studio", icon: "gitMerge",
              label: _t("Mapping"),
              sub: _t("Wire any source — API feeds, spreadsheets, employee records — onto your payroll schemes.") },
        ],
    },
    {
        key: "payroll", icon: "settings", label: _t("Payroll defaults"),
        blurb: _t("The payroll settings screen, reachable in the product at last."),
        groups: ADMIN,
        cards: [
            { id: "payroll_defaults",
              xmlid: "om_hr_payroll.action_hr_payroll_configuration",
              icon: "settings", label: _t("Payroll settings"),
              sub: _t("The native payroll configuration form — use the crumb to come back.") },
        ],
    },
    {
        key: "org", icon: "building", label: _t("Companies & Tenants"),
        blurb: _t("The organisational scope everything else is measured in."),
        groups: ADMIN,
        cards: [
            { id: "companies", xmlid: "base.action_res_company_form",
              icon: "building", label: _t("Companies"),
              sub: _t("Legal entities, their currency and their working calendar.") },
            { id: "tenants", tag: "pb_tenants", icon: "server",
              label: _t("Tenants"),
              sub: _t("Tenant Mission Control — one platform, many databases.") },
        ],
    },
    {
        key: "nav", icon: "compass", label: _t("Navigation"),
        blurb: _t("What the left rail offers, and in what order."),
        groups: ADMIN,
        cards: [
            { id: "sidebar_items", xmlid: "pb_sidebar.action_pb_sidebar_item",
              icon: "list", label: _t("Sidebar items"),
              sub: _t("Each rail entry, the surface behind it and who may see it.") },
            { id: "sidebar_sections", xmlid: "pb_sidebar.action_pb_sidebar_section",
              icon: "layers", label: _t("Sidebar sections"),
              sub: _t("The blocks the rail entries are grouped into.") },
        ],
    },
    // ACCESS P9 — the NINTH category, and the first one that is the customer's
    // own rather than the platform's or the payroll team's.
    //
    // IT IS NOT "Companies & Tenants" WITH THE LOCK TAKEN OFF. That category
    // stays exactly where P5 put it: platform-only, refused server-side, and
    // it edits every company on the database, the currency, the hierarchy and
    // everything provisioning wrote. This one edits ONE record — whoever is
    // reading it — and thirteen fields on it. Two different jobs, two doors,
    // and the narrow one is the only one a customer needs.
    //
    // It has a single card, so the generic rule takes over and the entry opens
    // the surface directly rather than a page listing one tile.
    {
        key: "company", icon: "idCard", label: _t("Your company"),
        blurb: _t("Your own name, address, tax numbers and logo."),
        groups: G_COMPANY,
        cards: [
            { id: "company_profile", tag: "pb_company_profile", icon: "idCard",
              label: _t("Your company"),
              sub: _t("The details that print on payslips, filings and letters — and a preview of each one.") },
        ],
    },
    {
        key: "email", icon: "mail", label: _t("Outgoing email"),
        blurb: _t("Configure the server used to send email from this site."),
        groups: ADMIN,
        cards: [
            { id: "outgoing_email", xmlid: "pb_settings.action_outgoing_email",
              icon: "mail", label: _t("Outgoing email server"),
              sub: _t("Edit your company’s server, test the connection, and activate it when ready. New servers start inactive.") },
        ],
    },
];

/**
 * THE SOFT REGISTRY — how a later module bolts a category on.
 *
 * A module that adds a Settings category DEPENDS on this hub, so this hub can
 * never import it back; the registry is what lets the dependency run one way
 * only. It is the exact shape `pb_people_hub` has always had for its lenses,
 * and the one P7 gave `pb_payhub` (R73), P8 `pb_home_hub` (R83) and P9
 * `pb_insights_hub` (R96) — here applied to CATEGORIES rather than lenses,
 * because that is the unit this hub is made of.
 *
 *     registry.category(SETTINGS_CATEGORIES).add("vendors", {
 *         key: "vendors", icon: "briefcase", label: _t("Vendors"),
 *         blurb: _t("…"), groups: [...],
 *         cards: [{ id: "vendors", tag: "pb_vendors_board", … }],
 *     }, { sequence: 20 });
 *
 * A registered descriptor is EXACTLY a `CATEGORIES` entry and goes through
 * every rule this file already has: its gates are resolved with the same
 * fail-open pass, its cards are probed for existence, a single-card category
 * opens its one door directly, and a category nobody can use is absent rather
 * than disabled. Nothing about it is special-cased.
 *
 * The eight shipped categories carry no sequence, so bolted-on ones land after
 * them and start at 20.
 */
export const SETTINGS_CATEGORIES = "pb_settings_category";

/**
 * NAV P2 — THE SEVEN RAIL GROUPS (owner's revised menu, design review §12.4).
 *
 * Eighteen categories on a text list became seven icon-rail items (ledger R1:
 * 72px rail, a short capital word under each icon). Each group's page lists
 * its categories as titled sections of their cards. The order is fixed; a
 * group with no category this persona may use is absent (R6).
 *
 * A category says which group it belongs to with `group`. Categories that
 * modules registered before NAV P2 carry none, so `GROUP_OF_CATEGORY` answers
 * for the known keys; anything else lands in SYSTEM. The descriptor's own
 * `group` always wins.
 */
export const SETTINGS_GROUPS = [
    { key: "company", icon: "building", label: _t("Company") },
    { key: "access", icon: "key", label: _t("Access") },
    { key: "payroll", icon: "calculator", label: _t("Payroll") },
    { key: "hr", icon: "sliders", label: _t("HR") },
    { key: "workflows", icon: "workflow", label: _t("Workflows") },
    // "INTEGRATIONS" measures 73px at 9px/800/.04em — wider than the 72px
    // rail — so the rail word is CONNECT and the full name is the tooltip.
    { key: "integrations", icon: "plug", label: _t("Connect"), title: _t("Integrations") },
    { key: "system", icon: "globe", label: _t("System") },
];

/** Where each known category sits when its descriptor names no group. */
export const GROUP_OF_CATEGORY = {
    formula: "payroll", structures: "payroll", statutory: "payroll",
    payroll: "payroll",
    org: "company", company: "company", group: "company",
    nav: "access", access: "access", vendors: "access",
    integrations: "integrations",
    hiring: "hr", announcements: "hr", journeys: "hr",
    approvals: "workflows",
    guided_setup: "system", about: "system", payai_can_act: "system",
    demo_data: "system", email: "system",
};

/** The rail group a category belongs to. */
export function groupOf(cat) {
    const known = SETTINGS_GROUPS.map((g) => g.key);
    const asked = cat && (cat.group || GROUP_OF_CATEGORY[cat.key]);
    return known.includes(asked) ? asked : "system";
}

/**
 * THE PLATFORM-ONLY SET, RESTATED HERE — AND ONLY AS A FALLBACK.
 *
 * The real answer comes from the server (`pb.settings.resolve_gates`), which
 * refuses these three categories and these doors to anybody who is not a system
 * administrator WITHOUT looking at what the browser sent. This copy exists for
 * the one case the server cannot answer: the call itself failed. When that
 * happens the hub falls back to asking about permissions the old way, and these
 * lists are what keep that fallback closed rather than open.
 *
 * They are the same three names as `pb_settings/models/pb_settings.py`. If they
 * ever disagree the SERVER's list is the one that decides — this one can only
 * ever hide something the server would also have hidden.
 */
export const PLATFORM_ONLY_CATEGORIES = ["org", "payroll"];
export const PLATFORM_ONLY_ACTIONS = [
    "base.action_res_users",
    "base.action_res_company_form",
    "om_hr_payroll.action_hr_payroll_configuration",
    "pb_sidebar.action_pb_sidebar_item",
    "pb_sidebar.action_pb_sidebar_section",
];
export const PLATFORM_ONLY_TAGS = ["pb_tenants"];

/** The stable name of one card, used as the key of the server's answer. */
export function cardKey(cat, card) {
    return `${cat.key}:${card.id}`;
}

/**
 * The registered categories, resolved ONCE per component (see `setup`).
 *
 * A getter would rebuild the array on every render and hand OWL a fresh object
 * for every card on every keystroke (W21), which is exactly the bug the
 * insights-hub test was written to prevent.
 */
export function extraCategories() {
    return registry.category(SETTINGS_CATEGORIES).getAll().filter(Boolean);
}

/**
 * The eight shipped categories plus anything a later module registered.
 *
 * A REGISTERED CATEGORY WITH A SHIPPED CATEGORY'S KEY REPLACES IT, IN PLACE.
 * That is the seam a module needs when it does not add a new door but builds a
 * BETTER ONE for a door that is already here: Navigation shipped as two raw
 * list views, and the module that owns the Access home replaces it with the
 * lens that draws the same rows as the rail itself. Registering a second "nav"
 * would leave the hub showing the word twice, and editing this file from the
 * other module would put the dependency the wrong way round.
 *
 * IN PLACE, so a replacement keeps the position the reader learnt. And only
 * where the module is actually installed: on a build without it, nothing is
 * registered and the shipped category stands exactly as it always did — which
 * is what keeps this safe on the databases the replacing module never reaches.
 */
export function allCategories() {
    const extra = extraCategories();
    const byKey = new Map(extra.map((c) => [c.key, c]));
    const shipped = CATEGORIES.map((c) => byKey.get(c.key) || c);
    const replaced = new Set(CATEGORIES.map((c) => c.key));
    return [...shipped, ...extra.filter((c) => !replaced.has(c.key))];
}

// Keep each request within the server's probe limits even on full installations.
async function queryBatches(orm, method, items, size) {
    const calls = [];
    for (let start = 0; start < items.length; start += size) {
        calls.push(orm.call("pb.settings", method, [items.slice(start, start + size)]));
    }
    return Promise.all(calls);
}

/** Every action xmlid the descriptor names, for one probe round trip. */
export function settingsActionXmlids() {
    return [...new Set(allCategories().flatMap(
        (c) => (c.cards || []).flatMap((k) => k.viewXmlids || (k.xmlid ? [k.xmlid] : []))))];
}

export class PbSettingsHub extends Component {
    static template = "pb_settings.PbSettingsHub";
    static components = { HubBackChip, SettingsStudio };
    static props = { action: { type: Object, optional: true }, "*": true };

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.palette = useService("pb_hub_palette");
        this.dialog = useService("dialog");
        // PAYAI P2-F2. Opened by its TAG (a ⌘K row, the /bizapp/pb_settings_hub
        // address, a reload) the action carries no name, and a native card
        // opened from here with the breadcrumbs kept showed "Unnamed" as the
        // way back. A client action with no control panel names itself — the
        // pb_hiring board's fix, copied.
        if (!this.props.embedded && this.env.config && this.env.config.setDisplayName) {
            this.env.config.setDisplayName(_t("Settings"));
        }
        // FLEET P4. Subscribed rather than read: a switch flipped on the
        // platform reaches an open page within a minute, and a padlock that
        // needs a reload to appear is a padlock nobody trusts. Null when the
        // Platform Link is not installed, and then nothing is ever locked.
        // The return value IS the subscription (a discarded `useState` watches
        // nothing); `cardLock` touches it.
        const feats = featuresState(this.env);
        this._features = feats ? useState(feats) : null;

        // Read ONCE, from props, never written back (HubShell's rule).
        this.back = hubBack(this.props);

        // Resolved ONCE, here, never in a getter (W21). The registry cannot
        // change while a component is mounted — a module either loaded before
        // this one or it did not.
        this.all = allCategories();

        // SETTINGSFLOW P2: the step remembered last time, read BEFORE `_resolve`
        // moves `state.cat` (a remembered "glance" is a step, not a category).
        this._rememberedStep = this._restoreCat();
        this._studio = null;
        this.steps = [];
        this.state = useState({
            step: "",
            resolved: false,
            filter: "",
            nativeMenus: null,
            platform: false,
            // category key -> boolean; null while unresolved
            allowed: null,
            // action xmlid -> boolean
            present: {},
            // "categoryKey:cardId" -> false for a door the server refuses to
            // offer this persona. Absent means "not refused"; the map only ever
            // carries denials, so an unanswered card behaves exactly as it did
            // before Rail C.
            blocked: {},
            cat: this._restoreCat(),
            // NAV P2: the rail group on screen. Resolved in `_resolve` once
            // the categories are known (an arrival `pb_lens` may name a group
            // or a category; a remembered category maps to its group).
            group: this._restoreGroup(),
        });

        // One navigation at a time. Two clicks on a card 40ms apart are one
        // intent, and doAction is happy to run both (W21.1's lesson, applied to
        // navigation rather than to writes).
        this._opening = false;

        onWillStart(async () => { await this._resolve(); });

        // LEARN REFRESH step 1 — Settings is a category page, not lenses, but
        // a learner reads its categories as its tabs: publish them to the
        // same "where am I" store the hubs write (pb_hub/js/hub_place.js).
        // The list is `categories` — exactly what the left column shows this
        // person — and a switch goes through `setCat`, the column's own click.
        useEffect(
            () => { this._publishPlace(); },
            () => [this.state.cat, this.state.step, this.state.resolved, this.state.allowed,
                   this.state.present],
        );
        onWillUnmount(() => clearPlace(this));
    }

    _publishPlace() {
        // NAV P2: the "tabs" a learner reads are the seven rail groups now.
        // `switchTo` takes a group key, or a category key (mapped to its
        // group), so a lesson written against either still lands.
        // SETTINGSFLOW P2 (SF12): the page is one step per category; the
        // "tab" on screen is the current step's group, and `switchTo` moves
        // to a category's own step, or to a group's first step.
        const step = this.steps.find((s) => s.key === this.state.step);
        const group = step ? this.groups.find((g) => g.key === step.group) : null;
        publishPlace(this, {
            tag: (this.props.action && this.props.action.tag) || "pb_settings_hub",
            hubKey: "settings",
            hubLabel: _t("Settings"),
            lens: group ? group.key : "",
            lenses: this.groups.map((g) => ({
                key: g.key, label: g.label, icon: g.icon })),
            ready: this.state.resolved,
            switchTo: (key) => this.setGroup(key),
        });
    }

    ic(n, s = 16) { return ic(n, s); }

    // ------------------------------------------------------------- resolution
    _restoreCat() {
        try {
            return window.localStorage.getItem(STORAGE_KEY) || "";
        } catch { return ""; }         // private mode
    }

    /** The remembered group, or "" (NAV P2). */
    _restoreGroup() {
        try {
            return window.localStorage.getItem(GROUP_STORAGE_KEY) || "";
        } catch { return ""; }         // private mode
    }

    /**
     * What the opening action asked for: `pb_lens` may be a group key or a
     * category key (NAV P2 — old deep links named categories).
     */
    _arrivalGroup() {
        const ctx = (this.props.action && this.props.action.context) || {};
        const asked = ctx.pb_lens || "";
        if (!asked) { return ""; }
        if (SETTINGS_GROUPS.some((g) => g.key === asked)) { return asked; }
        const cat = this.all.find((c) => c.key === asked);
        return cat ? groupOf(cat) : "";
    }

    /**
     * Two questions, asked in parallel: what may this persona see, and what is
     * actually installed here.
     */
    async _resolve() {
        const [gates, present] = await Promise.all([
            this._resolveGates(), this._resolveActions(),
        ]);
        this.state.platform = Boolean(gates.isSystem);
        this.state.allowed = gates.categories;
        this.state.blocked = gates.cards;
        this.state.present = present;
        this.state.resolved = true;

        // Never open on a category this persona cannot read, or one whose cards
        // all turned out to be absent: a remembered key is a preference, not a
        // permission.
        const first = this.categories[0];
        const catKept = this.categories.some((c) => c.key === this.state.cat);
        if (!catKept) {
            this.state.cat = first ? first.key : "";
        }
        // NAV P2: the group on screen — the arrival's, else the remembered
        // one, else the group of the remembered category, else the first
        // group this persona has. Never a group they cannot use.
        // SETTINGSFLOW P1: a remembered category that is no longer here (it
        // moved to a menu's own Settings, or was retired) says nothing about
        // the group either, so the page opens on the FIRST group rather than
        // on the group of whichever category happens to be listed first.
        const usable = this.groups.map((g) => g.key);
        const remembered = catKept && this.all.find((c) => c.key === this.state.cat);
        const pick = [this._arrivalGroup(), this.state.group,
                      remembered ? groupOf(remembered) : ""]
            .find((k) => k && usable.includes(k));
        this.state.group = pick || usable[0] || "";
        // SETTINGSFLOW P2: the steps, built once (the gates cannot change while
        // the page is open), and the step to open on.
        this.steps = this._buildSteps();
        this.state.step = this._firstStep();
    }

    // ------------------------------------------------- SETTINGSFLOW P2: steps
    /**
     * At a glance, then one step per category this reader may use, in the rail
     * groups' order, then (platform administrators only) the original
     * application settings. A step's title is the category's label (SF-R7).
     */
    _buildSteps() {
        const steps = [makeStep({ key: "glance", ref: "glance", title: _t("At a glance"),
                                  icon: "layoutGrid", group: "", cards: [] })];
        for (const g of SETTINGS_GROUPS) {
            for (const cat of this.categories.filter((c) => groupOf(c) === g.key)) {
                steps.push(makeStep({
                    key: cat.key, ref: cat.key, cat: cat.key, title: cat.label, icon: cat.icon,
                    group: g.key, sub: cat.blurb,
                    cards: this.cardsOf(cat).map((k) => ({ id: k.id, label: k.label, card: k })),
                }));
            }
        }
        if (this.state.platform) {
            steps.push(makeStep({ key: "native_apps", ref: "native_apps", title: _t("Original application settings"),
                                  icon: "appWindow", group: "system", cards: [] }));
        }
        return steps;
    }

    /** The arrival's step (a category, or a group's first step), else the
     *  remembered one if it is still listed, else At a glance. */
    _firstStep() {
        const keys = this.steps.map((s) => s.key);
        const ctx = (this.props.action && this.props.action.context) || {};
        const asked = ctx.pb_lens || "";
        if (asked && keys.includes(asked)) { return asked; }
        const group = asked && this._arrivalGroup();
        const first = group && this.steps.find((s) => s.group === group);
        if (first) { return first.key; }
        if (keys.includes(this._rememberedStep)) { return this._rememberedStep; }
        return "glance";
    }

    get groupLabels() {
        return Object.fromEntries(SETTINGS_GROUPS.map((g) => [g.key, g.label]));
    }

    registerStudio(studio) { this._studio = studio; }

    /** The studio moved to a step: remember it (and its group, as before). */
    onStep(key) {
        this.state.step = key;
        const step = this.steps.find((s) => s.key === key);
        if (step && step.cat) {
            this.state.cat = step.cat;
            this.state.group = step.group;
        }
        if (key === "native_apps") { this.loadNativeMenus(); }
        try {
            window.localStorage.setItem(STORAGE_KEY, key);
            if (step && step.group) { window.localStorage.setItem(GROUP_STORAGE_KEY, step.group); }
        } catch { /* private mode */ }
        this._publishPlace();
    }

    /** One tile per menu that has its own Settings page here. The server says
     *  which of them this reader may open (the left menu's rule). */
    get tiles() {
        const words = areaWords();
        // SETTINGSFLOW P3 (SF21): with what the menu's page would hold, so the
        // server hides a menu whose Settings page has no step for this reader
        // (`menuProbe`, registered by workspace_settings.js: it imports this file).
        const probe = registry.category("pb_settings_menu_probe").get("describe", null);
        return Object.entries(MENU_HOMES).filter(([key, home]) => MENU_DOORS[key] && home.present())
            .map(([key]) => ({ key, name: words[key].name, lead: words[key].lead, xmlid: MENU_DOORS[key].xmlid,
                               menu: probe ? probe(this.env, key) : null,
                               open: () => this.openMenuSettings(key) }));
    }

    /** A menu's own Settings page, with the way back to At a glance. */
    async openMenuSettings(key) {
        if (this._opening) { return; }
        this._opening = true;
        try {
            const door = MENU_DOORS[key];
            await openHub(this.actionService, { xmlid: door.xmlid, lens: "workspace_settings",
                                                lensKey: door.lensKey, back: this.backToSettings });
        } finally {
            this._opening = false;
        }
    }

    get companyName() { return user.activeCompany?.name || ""; }
    get settingsWord() { return _t("Settings"); }
    /** A step's Open button: exactly the card's door as before (padlock, cockpit, native form). */
    openStepCard(card) { return this.openCard(card); }
    get firstStepKey() { return this.state.step || "glance"; }

    /**
     * WHO MAY SEE WHAT — ASKED OF THE SERVER (Rail C).
     *
     * Most of this cog is the customer's own configuration and its gates fail
     * OPEN on purpose. Three categories are the PLATFORM's — the fleet of
     * customer databases, the raw permission table, and the settings screen
     * that carries the developer-mode links — and "the browser decides" is not
     * an answer for those: this file is the browser, and it is editable.
     *
     * So the answer comes from `pb.settings.resolve_gates`, which refuses the
     * platform-only set to anybody who is not a system administrator without
     * consulting the payload at all. Everything else keeps exactly the rule it
     * has always had.
     *
     * ON FAILURE IT FALLS BACK, AND THE FALLBACK IS CLOSED. The old per-group
     * pass runs (which already answers "no" for those three, since each of them
     * names the administrator permission and nothing else), and the platform-
     * only lists are applied on top so that a category somebody has since
     * re-gated cannot come back through the failure path.
     */
    async _resolveGates() {
        const payload = this.all.map((c) => ({
            key: c.key,
            groups: c.groups || [],
            // FLEET P4. Which part of the product a category or a card belongs
            // to, when it belongs to one that is sold on its own. Sent to the
            // server rather than decided here, for the same reason the
            // platform-only set is: the browser is editable. The server
            // refuses a card whose feature is switched off and HIDDEN; a
            // feature the platform asked to be shown locked comes back allowed
            // and is drawn with a padlock below.
            feature: c.feature || "",
            cards: (c.cards || []).map(
                (k) => ({ id: k.id, tag: k.tag, xmlid: k.xmlid,
                          feature: k.feature || "" })),
        }));
        try {
            const batches = await queryBatches(this.orm, "resolve_gates", payload, 40);
            return this._floor({
                categories: Object.assign({}, ...batches.map(batch => batch.categories)),
                cards: Object.assign({}, ...batches.map(batch => batch.cards)),
            }, Boolean(batches[0]?.is_system));
        } catch (e) {
            console.warn("pb_settings: could not ask the server who may see "
                         + "which category — falling back", e);
            return this._closedFallback();
        }
    }

    /** The old browser-side pass, with the platform-only set forced shut. */
    async _closedFallback() {
        let isSystem = false;
        try { isSystem = await user.hasGroup(SYSTEM); } catch { isSystem = false; }
        const categories = await this._resolveGroups();
        return this._floor({ categories, cards: {} }, isSystem);
    }

    /**
     * The platform-only set, applied as a FLOOR on whatever answer we have.
     *
     * It can only ever take something away, and never from the person who runs
     * the platform. Applied to the server's answer as well as to the fallback,
     * so a category the server did not answer for — a descriptor a later module
     * registered with an odd key, say — cannot be the way one of these three
     * comes back.
     */
    _floor(gates, isSystem) {
        gates.isSystem = isSystem;
        if (isSystem) { return gates; }
        for (const c of this.all) {
            if (PLATFORM_ONLY_CATEGORIES.includes(c.key)) {
                gates.categories[c.key] = false;
            }
            for (const k of c.cards || []) {
                if (PLATFORM_ONLY_TAGS.includes(k.tag)
                    || PLATFORM_ONLY_ACTIONS.includes(k.xmlid)) {
                    gates.cards[cardKey(c, k)] = false;
                }
            }
        }
        return gates;
    }

    /** Fails OPEN per group — see the header. */
    async _resolveGroups() {
        const names = [...new Set(this.all.flatMap((c) => c.groups || []))];
        const flags = {};
        await Promise.all(names.map(async (g) => {
            try { flags[g] = await user.hasGroup(g); }
            catch (e) {
                console.warn("pb_settings: could not resolve group", g, e);
                flags[g] = true;
            }
        }));
        const allowed = {};
        for (const c of this.all) {
            allowed[c.key] = !(c.groups || []).length
                || c.groups.some((g) => flags[g]);
        }
        return allowed;
    }

    /**
     * Which `act_window` cards exist. One RPC for the whole descriptor.
     *
     * On failure every xmlid card is treated as ABSENT rather than present:
     * the alternative offers doors the server has just told us nothing about,
     * and an empty category is a smaller lie than a broken one. It is reported,
     * never swallowed into a decoration (W40).
     */
    async _resolveActions() {
        const xmlids = settingsActionXmlids();
        if (!xmlids.length) { return {}; }
        try {
            return Object.assign({}, ...await queryBatches(this.orm, "resolve_actions", xmlids, 50));
        } catch (e) {
            console.warn("pb_settings: could not probe the action xmlids", e);
            return {};
        }
    }

    // --------------------------------------------------------------- the tree
    /**
     * Is the thing behind this card on this database, AND may this persona be
     * offered it?
     *
     * Two questions with one answer on purpose: a door the server refuses to
     * offer is ABSENT here, exactly as a door that was never installed is —
     * the same choice rule 1 in the header makes, and the same answer HubShell
     * gives a lens it may not show. A disabled tile would be a door that can
     * only produce an access dialog, which is the thing this file exists to
     * stop shipping (W29).
     */
    _cardPresent(cat, card) {
        if (this.state.blocked[cardKey(cat, card)] === false) {
            return false;
        }
        if (card.nativeSection) return card.viewXmlids.some(id => this.state.present[id]);
        if (card.tag) {
            return registry.category("actions").contains(card.tag);
        }
        return !!this.state.present[card.xmlid];
    }

    /**
     * The single choke point for what this page draws (`categories`,
     * `groups`, `filteredCards` and `platformGroup` all come through here).
     * SETTINGSFLOW P1: a retired card, and a card whose menu is installed and
     * owns it, live elsewhere — see settings_homes.js. When that menu is not
     * installed the card stays here, so it never vanishes from everywhere.
     */
    cardsOf(cat) {
        return (cat.cards || []).filter((k) => !isRetired(cat, k)
            && !menuOwner(cat, k) && this._cardPresent(cat, k));
    }

    /**
     * The categories on the left: allowed AND with something behind them.
     *
     * While `allowed` is null the answer is "everything present", so the nav
     * never flashes empty and then fills in — the same choice HubShell makes.
     */
    get categories() {
        const allowed = this.state.allowed;
        // An EXPLICIT false hides a category; anything else leaves it to its
        // cards. A key the answer did not carry must not disappear on that
        // account — the platform-only set is refused explicitly (`_floor`), so
        // silence here can only ever be about a category nobody is guarding.
        return this.all.filter(
            (c) => (!allowed || allowed[c.key] !== false)
                && this.cardsOf(c).length);
    }

    get current() {
        return this.categories.find((c) => c.key === this.state.cat)
            || this.categories[0] || null;
    }

    get currentCards() {
        const c = this.current;
        return c ? this.cardsOf(c) : [];
    }

    /**
     * NAV P2 — the rail: the seven groups in their fixed order, each carrying
     * the categories (already allowed and with a door behind them) that sit in
     * it. A group with none is ABSENT, never greyed (R6).
     */
    get groups() {
        const cats = this.categories;
        return SETTINGS_GROUPS.map((g) => ({
            ...g, cats: cats.filter((c) => groupOf(c) === g.key),
        })).filter((g) => g.cats.length);
    }

    get platformGroup() {
        if (!this.state.platform) return null;
        const keys = ["company", "email", "nav", "form_builder", "payai_providers", "payai_can_act"];
        return {key: "platform", icon: "settings", label: _t("Platform settings"),
            cats: this.categories.filter(c => keys.includes(c.key)).map(c => c.key === "form_builder"
                ? {...c, cards: c.cards.filter(k => k.id === "form_builder")} : c)};
    }

    get currentGroup() {
        const groups = this.groups;
        if (this.state.group === "platform" && this.platformGroup) return this.platformGroup;
        return groups.find((g) => g.key === this.state.group) || groups[0] || null;
    }

    filteredCards(cat) {
        const term = this.state.filter.trim().toLocaleLowerCase();
        return this.cardsOf(cat).filter(k => [cat.label,k.label,k.sub].join(" ").toLocaleLowerCase().includes(term));
    }

    async loadNativeMenus() {
        if (this.state.nativeMenus === null) {
            this.state.nativeMenus = await this.orm.call("pb.settings", "application_settings", []);
        }
    }

    get nativeGroups() {
        const apps = new Map();
        for (const row of this.state.nativeMenus || []) {
            if (!row.path.toLocaleLowerCase().includes(this.state.filter.trim().toLocaleLowerCase())) continue;
            if (!apps.has(row.app)) apps.set(row.app, []);
            apps.get(row.app).push(row);
        }
        return [...apps].map(([app, rows]) => ({app, rows}));
    }

    /**
     * Learn's `switchTo` (SF12). Takes a category key (that step), a group key
     * (the group's first step), or "platform" (the first platform-only step).
     * SETTINGSFLOW P2: the rail is steps now; this moves the studio.
     */
    setGroup(key) {
        let target = "";
        if (this.steps.some((s) => s.key === key)) {
            target = key;
        } else if (key === "platform" && this.state.platform) {
            target = (this.steps.find((s) => ["org", "native_apps"].includes(s.key)) || {}).key || "";
        } else {
            const cat = this.all.find((c) => c.key === key);
            const group = SETTINGS_GROUPS.some((g) => g.key === key) ? key : (cat ? groupOf(cat) : "");
            target = (this.steps.find((s) => s.group === group) || {}).key || "";
        }
        if (!target || target === this.state.step) { return; }
        if (this._studio) { this._studio.go(target); } else { this.onStep(target); }
    }

    /**
     * A category with exactly ONE door is not a page, it is that door.
     *
     * Integrations is the case that forced it: a category headline, a blurb, a
     * single card and an "Open" button, so reaching the connectors cost two
     * clicks and one screen that said the same word three times. The rule is
     * GENERIC rather than a special case for that key — the moment Cycle 2 adds
     * a second card to the category, the section page comes back on its own,
     * with nothing to remember to undo.
     *
     * Resolved AFTER `_resolveGroups` and `_cardPresent`, so "one card" means
     * one card THIS persona can actually see on THIS database: a category whose
     * second card is absent behaves like a single-card one, which is the honest
     * answer rather than a page listing one tile.
     */
    soleCard(cat) {
        const cards = this.cardsOf(cat);
        return cards.length === 1 ? cards[0] : null;
    }

    /**
     * A CLICK handler — on a category's section title (NAV P2: the rail is
     * groups now; each group page lists its categories). A category with one
     * door opens it; otherwise the category becomes the remembered one.
     */
    setCat(key) {
        const cat = this.categories.find((c) => c.key === key);
        const sole = cat && this.soleCard(cat);
        if (sole) {
            // Straight through. `state.cat` is NOT moved and nothing is
            // persisted: the remembered rail state is a preference about which
            // PAGE to show, and this category does not have one — writing it
            // would bring the user back to a section page that only exists to
            // be skipped. The way back is the `pb_back` chip openCard writes.
            this.openCard(sole);
            return;
        }
        if (this.state.cat === key) { return; }
        this.state.cat = key;
        this._publishPlace();
        try { window.localStorage.setItem(STORAGE_KEY, key); }
        catch { /* private mode */ }
    }

    // ----------------------------------------------------------------- doors
    /**
     * The return door every cockpit card hands out.
     *
     * By XMLID, not by tag. A bare tag makes the action service build
     * `{type: "ir.actions.client", tag}` with no NAME, and the breadcrumb the
     * four native cards return through then reads "Unnamed" — a way back that
     * does not say where it goes. Found on the live run; the xmlid carries the
     * record, and the record is called Settings.
     */
    get backToSettings() {
        return { label: _t("Settings"),
                 xmlid: "pb_settings.action_pb_settings_hub" };
    }

    /**
     * (locked, sentence) for a card whose part of the product is switched off
     * and shown locked rather than taken away.
     *
     * Read through the KIT's helper, so a database with no Platform Link — and
     * a card that names no feature — answers "not locked" without this file
     * knowing anything about platforms or customers.
     */
    cardLock(card) {
        // Watch the one value that moves when a switch is flipped.
        if (this._features) { void this._features.features_sig; }
        const g = featureGate(this.env, card.feature || "");
        return g.locked ? (g.text || _t("This part of Payobook is not "
                                        + "switched on for your company.")) : "";
    }

    async openCard(card) {
        // A padlock is a door that says why. The click is answered with the
        // sentence and NEVER navigates — a card for something the company has
        // not got must not open a screen the product does not have here.
        const lock = this.cardLock(card);
        if (lock) {
            this.dialog.add(AlertDialog, {
                title: _t("Not switched on for your company"),
                body: lock,
                confirmLabel: _t("Got it"),
            });
            return;
        }
        if (card.nativeSection) {
            return openNativeSection(this.actionService, card);
        }
        if (this._opening) { return; }
        this._opening = true;
        try {
            if (card.tag) {
                // `context` is per-card and optional: a card that wants to land
                // its cockpit on a particular lens or scope says so in the
                // descriptor, and `openHub` merges it (hub_nav.js:63). Nothing
                // needs it today; the alternative is every future deep-linking
                // card editing this method.
                await openHub(this.actionService, {
                    tag: card.tag,
                    context: card.context || {},
                    back: this.backToSettings,
                });
            } else {
                // Native Odoo views. `clearBreadcrumbs: false` keeps "Settings"
                // in the trail — these render Odoo's control panel, so the crumb
                // is visible and is the return path a back chip cannot be here.
                await this.actionService.doAction(card.xmlid, { clearBreadcrumbs: false });
            }
        } finally {
            this._opening = false;
        }
    }

    openPalette() { this.palette.open(); }

    /** "Command K" on macOS, "Ctrl K" elsewhere — the label must match the key. */
    get paletteHint() { return isMacOS() ? "\u2318K" : "Ctrl K"; }

    // ----------------------------------------------------------------- empty
    get emptyTitle() { return _t("Nothing here is available to you."); }

    get emptyNote() {
        return _t("Settings collects the surfaces that change how payroll is "
                  + "configured. Your account holds none of the groups that "
                  + "may change them.");
    }
}

registry.category("actions").add("pb_settings_hub", PbSettingsHub);
