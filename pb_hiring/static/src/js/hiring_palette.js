/** @odoo-module **/
/**
 * The Hiring lens's doors.
 *
 *   1. **(Retired by NAV P2.)** The board used to be the Lifecycle hub's
 *      Hiring lens; it is now its own hub (`hiring_hub.js`). The notes below
 *      are kept for the record. The Lifecycle hub's Hiring lens was registered into P0's lens
 *      registry rather than imported into its config, because the dependency
 *      runs the other way: this module depends on the hub, so the hub cannot
 *      import this one back.
 *
 *      SEQUENCE 10, AND IT IS FIRST FOR A REASON. New joiners took 20, Exits
 *      30, Probation 40, Growth plans 50, Contracts 60. Hiring happens
 *      BEFORE somebody joins, so it belongs before the lens about their
 *      arrival — the rail then reads as the order of a working life.
 *
 *      The LABEL is "Hiring", six characters, comfortably inside the 60px
 *      rail label box (R63/R84). "Recruitment" was measured and spills, the
 *      same way "Recognition" and "Improvement" did.
 *
 *      Its gate is P0's tier list, restated here because the Python/JS
 *      boundary cannot be imported across. `pb.hiring._can_read()` enforces
 *      the real one independently — and is WIDER, because a department head
 *      who holds no lifecycle group may still raise a request — so this only
 *      decides whether the lens is OFFERED on the hub.
 *
 *   2. **A Settings category**, "Hiring", holding the one thing an
 *      administrator sets up: who recruits for which company and country.
 *      It is a single-card category, so the hub's own `soleCard` rule opens
 *      the list directly instead of drawing a section page whose only
 *      content is that door. The card is an XMLID rather than a client
 *      action tag — `_cardPresent` accepts either, and an xmlid needs no
 *      twenty-line client action whose whole body is a `doAction`.
 *
 *   3. **⌘K palette rows**, in the **3500** deep-link block. Wave 1 ran to
 *      3200 and the Approval Matrix, Pay and Work-segment modules took up to
 *      3450, so Wave 2 starts here. Every door is an XMLID and never a bare
 *      tag: a bare tag is synthesised with no action NAME, so anything
 *      returning through a breadcrumb lands on a crumb labelled "Unnamed".
 *
 * Every icon is from the shared `ic()` registry in pb_import_kit — no
 * module-local map, no emoji.
 */
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { SETTINGS_CATEGORIES } from "@pb_settings/js/settings_hub";
import { registerModuleInsight } from "@pb_insights_hub/js/insights_hub";
import { PbModuleInsights } from "@pb_insights/js/module_insights";
import { HIRING_BANK_GATE, HIRING_HUB_GATE, PROBE } from "@pb_hiring/js/hiring_hub";

/**
 * The Hiring › Insights tab's gate, shared by the tab and its ⌘K row: the
 * Access home ticks that row from these exact values.
 */
const HIRING_NUMBERS_GATE = [
    "pb_hiring.group_hiring_user",
    "pb_hiring.group_hiring_manager",
    "pb_hiring.group_hiring_admin",
    "base.group_system",
];

// NAV P2 (2026-10-21): the board is no longer a tab of the Lifecycle hub. It
// is the Hiring hub's three rail items (`hiring_hub.js`), so nothing is
// registered into LIFECYCLE_LENSES any more.

/* ------------------------------------------------- the Insights lens ----
 * A3. `pb_insights_hub`'s four shipped lenses carry no sequence, so
 * bolted-on ones start at 20 — P9 took Budget 20 (R96), so Hiring takes
 * **30** and lands after it: what a role was supposed to cost, then how long
 * it took to fill.
 *
 * ITS OWN GATE AND NOT THE HUB'S. A recruiter holds no analytics group and a
 * data analyst holds no hiring group, so this lens's readers are genuinely
 * not the hub's usual readers (R97, the same shape the Budget lens met). The
 * facade `pb.hiring.analytics` enforces independently; this only decides
 * whether the lens is OFFERED.
 *
 * "Hiring" measures 37px in the 60px rail label box (R63/R141) — comfortably
 * inside — and it is the same word the reader sees on the Lifecycle hub.
 */
registerModuleInsight("hiring", {
    key: "hiring",
    icon: "userPlus",
    label: _t("Insights"),
    Component: PbModuleInsights,
    props: { area: "hiring" },
    groups: HIRING_NUMBERS_GATE,
    // The board's own question (R-gate): Lifecycle readers who are not on
    // the hiring team, administrators included, are not offered this tab.
    probe: PROBE,
}, { sequence: 30 });

const HUB_XMLID = "pb_hiring.action_pb_hiring_hub";
const HIRING_GATE = [
    "pb_hiring.group_hiring_user",
    "pb_hiring.group_hiring_manager",
    "pb_hiring.group_hiring_admin",
    "base.group_system",
];
// The mission row's gate. No administrator and no Lifecycle group here:
// `pb.hiring._can_read()` lets neither in, and a ⌘K row that opens onto
// "looked after by the hiring team" is the same lie as the tab was.
const HIRING_BOARD_GATE = [
    "pb_hiring.group_hiring_user",
    "pb_hiring.group_hiring_manager",
    "pb_hiring.group_hiring_admin",
];
// THE ROWS THAT OPEN A TAB carry that tab's gate exactly — its groups AND its
// `probe` — imported from hiring_hub.js rather than restated (2026-11-04). The
// Access home ticks "they see it" from a row's gate, and these rows' narrower
// copy said "off" for a line manager whose own Hiring rail showed the board.
// The palette asks the probe too, so ⌘K still offers the board only to
// someone `pb.hiring.can_open()` lets in. pb_hub's test_palette_lens_gates
// keeps every tab row equal to its tab.
const HIRING_ADMIN = [
    "pb_hiring.group_hiring_admin",
    "base.group_system",
];
// RECRUIT P1 — the talent lead (and above) sets hiring up.
const HIRING_SETUP_GATE = [
    "pb_hiring.group_hiring_manager",
    "pb_hiring.group_hiring_admin",
    "base.group_system",
];

/* ------------------------------------------------------------ Settings ---- */
// The eight shipped categories carry no sequence, so bolted-on ones start at
// 20. P11 took Vendors 20 and Access 30 (R119), so Hiring takes 40.
registry.category(SETTINGS_CATEGORIES).add("hiring", {
    key: "hiring",
    group: "hr",                       // NAV P2: Settings › HR
    icon: "userPlus",
    label: _t("Hiring"),
    blurb: _t("Who picks a hiring request up, and what a panel is asked to score."),
    groups: HIRING_SETUP_GATE,
    cards: [{
        // RECRUIT P1 (G-10): the talent lead's own door, first.
        id: "hiring_setup",
        xmlid: "pb_hiring.action_pb_hiring_setup",
        icon: "sliders",
        label: _t("Hiring set-up"),
        sub: _t("Stages, which columns a role shows, emails and switches."),
    }, {
        // RECRUIT P2 (G-01): the application forms, one press from Settings.
        id: "hiring_forms",
        xmlid: "pb_hiring.action_pb_hiring_forms",
        icon: "fileText",
        label: _t("Application forms"),
        sub: _t("The questions candidates answer, per role, in three languages."),
    }, {
        // RFIT F2 (RF-D12): the raw list is for system administrators now.
        id: "hiring_rules",
        xmlid: "pb_hiring.action_pb_hiring_countries",
        icon: "globe",
        label: _t("Countries"),
        sub: _t("Who looks after hiring in each country."),
    }, {
        id: "hiring_criteria",
        xmlid: "pb_hiring.action_pb_hiring_criterion",
        icon: "checkCheck",
        label: _t("What a panel scores on"),
        sub: _t("The five lines every interviewer is asked to score, one to five."),
    }, {
        id: "hiring_bgv_lines",
        xmlid: "pb_hiring.action_pb_hiring_bgv_template",
        icon: "shieldCheck",
        label: _t("What a background check covers"),
        sub: _t("Each line has to be answered before an offer can be drafted."),
    }, {
        id: "hiring_doc_lines",
        xmlid: "pb_hiring.action_pb_hiring_doc_template",
        icon: "paperclip",
        label: _t("What a joiner is asked for"),
        sub: _t("The list on the candidate's own page, with the sentence under each one."),
    }],
}, { sequence: 40 });

/* ---------------------------------------------------------- command bar --- */
const palette = registry.category("pb_hub_palette");

/* NAV P2: the Hiring mission row (135) — under People (130) in the palette, as Hiring
 * sits under People on the rail. The old word "Lifecycle" still finds it. */
palette.add("hiring_hub", {
    id: "hiring_hub",
    label: _t("Hiring"),
    sublabel: _t("Roles, candidates and interviews"),
    icon: "userPlus",
    groups: HIRING_BOARD_GATE,
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID },
    keywords: ["lifecycle", "recruit", "recruitment", "vòng đời", "tuyển dụng"],
}, { sequence: 135 });

palette.add("hiring_board", {
    id: "hiring_board",
    label: _t("Who we are hiring"),
    sublabel: _t("Hiring"),
    icon: "userPlus",
    groups: HIRING_HUB_GATE,
    probe: PROBE,
    // The presence probe: the actions registry holding this tag is what says
    // the module shipped its JS.
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID, lens: "overview" },
    keywords: ["lifecycle", "recruitment"],
}, { sequence: 3500 });

/* NAV P3a: the two registers, in the 3500 deep-link block next to the board. */
palette.add("hiring_applicants", {
    id: "hiring_applicants",
    label: _t("Applicants"),
    sublabel: _t("Hiring"),
    icon: "columns",
    groups: HIRING_HUB_GATE,
    probe: PROBE,
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID, lens: "applicants" },
    keywords: ["applications", "candidates", "pipeline", "ứng viên"],
}, { sequence: 3501 });

palette.add("hiring_offers", {
    id: "hiring_offers",
    label: _t("Offers"),
    sublabel: _t("Hiring"),
    icon: "send",
    groups: HIRING_HUB_GATE,
    probe: PROBE,
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID, lens: "offers" },
    keywords: ["offer letters", "joining", "lời mời", "nhận việc"],
}, { sequence: 3502 });

/* The hub's other tabs, gated exactly as hiring_hub.js gates them — the Access
 * home lists the screens inside Hiring from these rows. */
palette.add("hiring_roles", {
    id: "hiring_roles",
    label: _t("Roles"),
    sublabel: _t("Hiring"),
    icon: "briefcase",
    groups: HIRING_HUB_GATE,
    probe: PROBE,
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID, lens: "roles" },
    keywords: ["open roles", "vacancies"],
}, { sequence: 3503 });

palette.add("hiring_interviews_tab", {
    id: "hiring_interviews_tab",
    label: _t("Interviews"),
    sublabel: _t("Hiring"),
    icon: "calendarClock",
    groups: HIRING_HUB_GATE,
    probe: PROBE,
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID, lens: "interviews" },
}, { sequence: 3504 });

palette.add("hiring_jobboards", {
    id: "hiring_jobboards",
    label: _t("Job boards"),
    sublabel: _t("Hiring"),
    icon: "globe",
    groups: HIRING_HUB_GATE,
    probe: { model: "pb.hiring", method: "can_open_job_boards" },
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID, lens: "jobboards" },
    keywords: ["advertise", "job ads"],
}, { sequence: 3505 });

palette.add("hiring_setup_tab", {
    id: "hiring_setup_tab",
    label: _t("Set-up"),
    sublabel: _t("Hiring"),
    icon: "sliders",
    groups: HIRING_SETUP_GATE,
    probe: PROBE,
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID, lens: "setup" },
}, { sequence: 3506 });

// OPENROLE P6 (§5.1): the board's Roles view, not the raw list (whose rows
// opened the old nine-step form).
palette.add("hiring_requests", {
    id: "hiring_requests",
    label: _t("Hiring requests"),
    sublabel: _t("Hiring"),
    icon: "briefcase",
    groups: HIRING_HUB_GATE,
    probe: PROBE,
    requires: "pb_hiring_hub",
    action: { xmlid: HUB_XMLID, lens: "roles" },
}, { sequence: 3510 });

palette.add("hiring_jds", {
    id: "hiring_jds",
    label: _t("Job descriptions"),
    sublabel: _t("Hiring"),
    icon: "fileText",
    groups: HIRING_GATE,
    requires: "pb_hiring_board",
    action: { xmlid: "pb_hiring.action_pb_hiring_jd" },
}, { sequence: 3520 });

palette.add("hiring_referrals", {
    id: "hiring_referrals",
    label: _t("Referrals"),
    sublabel: _t("Hiring"),
    icon: "users",
    groups: HIRING_GATE,
    requires: "pb_hiring_board",
    action: { xmlid: "pb_hiring.action_pb_hiring_referral" },
}, { sequence: 3530 });

palette.add("hiring_rules", {
    id: "hiring_rules",
    label: _t("Countries"),
    sublabel: _t("Hiring set-up"),
    icon: "globe",
    groups: ["pb_hiring.group_hiring_manager", "pb_hiring.group_hiring_admin"],
    requires: "pb_hiring_board",
    action: { xmlid: "pb_hiring.action_pb_hiring_countries" },
}, { sequence: 3540 });

/* ---------------------------------------------------- A2, the interviews --
 * Still inside A1's 3500 block: the wave plan gives this module one block
 * and B1 starts at 3600, so the interview loop takes 3550 and 3560 rather
 * than opening a second block for the same module.
 */
palette.add("hiring_interviews", {
    id: "hiring_interviews",
    label: _t("Interviews this week"),
    sublabel: _t("Hiring"),
    icon: "calendar",
    groups: HIRING_GATE,
    requires: "pb_hiring_board",
    action: { xmlid: "pb_hiring.action_pb_hiring_interview" },
}, { sequence: 3550 });

// The recruiter's gate and not the wider one: chasing somebody for an
// opinion is the recruiter's work, and a list of who is late is a list of
// colleagues being slow.
palette.add("hiring_feedback", {
    id: "hiring_feedback",
    label: _t("Feedback owed"),
    sublabel: _t("Hiring"),
    icon: "inbox",
    groups: HIRING_GATE,
    requires: "pb_hiring_board",
    action: { xmlid: "pb_hiring.action_pb_hiring_feedback" },
}, { sequence: 3560 });

/* ------------------------------------------------ A3, the offer phase ----
 * Still inside A1's 3500 block: the wave plan gives this module one block
 * and B1 starts at 3600, so the offer phase takes 3570 and 3580 rather than
 * opening a second block for the same module.
 */
palette.add("hiring_analytics", {
    id: "hiring_analytics",
    label: _t("Hiring numbers"),
    sublabel: _t("Hiring"),
    icon: "barChart",
    groups: HIRING_NUMBERS_GATE,
    probe: PROBE,
    // The presence probe is the lens's OWN action tag, not the board's: a
    // build that shipped the board and not the numbers must not offer a door
    // into a screen that is not there.
    requires: "pb_hiring_numbers",
    action: { xmlid: "pb_hiring.action_pb_hiring_hub", lens: "numbers" },
}, { sequence: 3570 });

palette.add("hiring_cover", {
    id: "hiring_cover",
    label: _t("Cover for a recruiter"),
    sublabel: _t("Hiring"),
    icon: "userCheck",
    groups: HIRING_GATE,
    requires: "pb_hiring_board",
    action: { xmlid: "pb_hiring.action_pb_hiring_cover" },
}, { sequence: 3580 });

/* ------------------------------------------------ RECRUIT, the 4000 block --
 * The RECRUIT programme's own block (ledger: 4000–4099); 3500 stays wave 2's.
 */
palette.add("hiring_setup", {
    id: "hiring_setup",
    label: _t("Hiring set-up"),
    sublabel: _t("Stages, presets, emails and switches"),
    icon: "sliders",
    groups: HIRING_SETUP_GATE,
    requires: "pb_hiring_setup",
    action: { xmlid: "pb_hiring.action_pb_hiring_setup" },
}, { sequence: 4000 });

// RECRUIT P2: the application-form builder.
palette.add("hiring_forms", {
    id: "hiring_forms",
    label: _t("Application forms"),
    sublabel: _t("The questions candidates answer, in three languages"),
    icon: "fileText",
    groups: HIRING_SETUP_GATE,
    requires: "pb_hiring_forms",
    action: { xmlid: "pb_hiring.action_pb_hiring_forms" },
}, { sequence: 4010 });

// RECRUIT P4: the Resume bank — the hiring team's own (never a line manager's).
palette.add("hiring_bank", {
    id: "hiring_bank",
    label: _t("Resume bank"),
    sublabel: _t("Future-fit people, searched by skill, country and tag"),
    icon: "bookOpen",
    groups: HIRING_BANK_GATE,
    probe: PROBE,
    requires: "pb_hiring_board",
    action: { xmlid: HUB_XMLID, lens: "bank" },
    keywords: ["talent pool"],
}, { sequence: 4020 });

// OPENROLE P1: the guided "Open a role" screen — the hiring team's own door.
palette.add("hiring_open_role", {
    id: "hiring_open_role",
    label: _t("Open a role"),
    sublabel: _t("Hiring"),
    icon: "userPlus",
    groups: HIRING_BOARD_GATE,
    requires: "pb_hiring_role_studio",
    action: { xmlid: "pb_hiring.action_pb_hiring_role_studio" },
    keywords: ["new role", "vacancy", "hire"],
}, { sequence: 4030 });
