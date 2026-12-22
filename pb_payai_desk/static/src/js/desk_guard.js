/** @odoo-module **/
/**
 * PAYAI DESK P3 — owner decision D10: while a record is open in the Desk, PayAI
 * never explains a set-up change and never points to a settings screen. What it
 * may not say becomes a card that offers a ticket (desk_chat.js, desk_coach.js).
 *
 * FAIL CLOSED. A lesson is shown because its KEY is on the list below, never
 * because nothing bad was found in it. A new lesson, walkthrough, screen or
 * control is therefore held back until somebody adds it here. Words are the
 * second net: a paragraph that names a settings screen is left out of a lesson,
 * and an answer PayAI wrote by itself is shown only when it reads figures from
 * the pay data or is the server's own card.
 *
 * Pure: a turn in, a verdict out. No DOM, no state.
 */
const keys = (words) => new Set(words.trim().split(/\s+/));

/** Everyday work, read one by one on 23 Dec 2026. Left out on purpose:
 *  changeroute, delegate, leavewho, leavepart, leaveatonce, stuckwaiting, orgmove,
 *  bulkupdate, newscheme, newcompany, hiringsetup, currency, changerate, … */
export const LESSONS = keys(`
    addperson affectrun approve approveot bandcheck bhxh bhyt checkfinal confidence confirmjoined endtrial
    expirysoon fileinsurance firstday fixerror getpaid hiremail hiremerge hiringnumbers howmanyslips howrun
    leaver lockweek monthloop movecandidate needreview netpay newjoiner payrollready practice prorata reject
    rejectright retroq seeslip sentbackvsturneddown sharecandidate thisrunonly variance whatif whatnext whatpage
    whichfilings whichlane whoapproves whosignsreview whydiff`);

export const WALKS = keys(`
    sc_welcome sc_payrun sc_payslips sc_import sc_people sc_paybands sc_payreview sc_decisionroom sc_hiring
    sc_hiringrole sc_joiners sc_exits sc_probation sc_wftoday sc_wftime sc_wfclocks sc_wfclose sc_filings`);

export const SCREENS = keys(`
    runpayroll payrun_detail payruns payslips import importwizard fullfinal proration retro adjust results
    afterrun dashboard approvals employees newhire contracts insights explorer workforcean reports govreports
    paybands payreview decisionroom peoplemore hiringrole hiring hiring_request hiringnumbers joining joiners
    probation growth contractends exits wftoday wftime wfclocks wftimeoff wfovertime wfclose filing_flow
    compliancemore hub_home hub_pay hub_people hub_hiring hub_workforce hub_expenses hub_insights hub_compliance
    hub_talent hub_learning hub_learn`);

/** A control's name starts with its screen's own letters (pb_learn anchors.json). */
export const CONTROLS = keys(`
    ah ai aw bg cd cl cp ct dash dl dr ex ex2 gr gw helper hb hi hn im in iw joining lg nh nj pc pe pk pp pr ps
    pw rp rs run tm wa wf`);
const NOT_CONTROLS = keys("im-connectors wf-ot-rules");

/** The screens a PayAI card may open. */
const HUBS = keys(`
    pb_home_hub pb_pay_hub pb_people_hub pb_workforce pb_insights_hub pb_compliance_hub pb_talent_hub
    pb_hiring_hub pb_expenses_hub pb_learning_hub`);

/** One plain form for both languages: no tags, no accents, no case. */
export function fold(text) {
    return String(text).replace(/<[^>]*>/g, " ").replace(/&(?:nbsp|amp);/g, " ").replace(/[*`#~]/g, "")
        .normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[đĐ]/g, "d").toLowerCase()
        .replace(/[_\u00a0\u2010-\u2015-]+/g, " ").replace(/[ \t\r\n]+/g, " ").trim();
}

const any = (...parts) => new RegExp(parts.join("|"));

/** The name of a place where things are set up. */
const NAMES = any(
    "\\bsettings?\\b", "\\bset ?ups?\\b", "\\bsetting up\\b", "\\bset (?:\\w+ ){1,3}up\\b", "configur",
    "approval matrix", "route builder", "component treatment", "formula (?:engine|studio)", "salary structure",
    "\\bintegrations\\b", "access (?:and|&)? ?delegation", "people (?:and|&)? ?backups", "leave polic",
    "\\b(?:manage|add) connectors?\\b", "\\bcai dat\\b", "\\bthiet lap\\b", "\\bcau hinh\\b", "\\bma tran\\b",
    "bo may cong thuc", "cau truc luong", "\\banh xa\\b", "xu ly thanh phan", "chinh sach nghi");

const CHANGE = "\\b(?:chang|add|assign|set|pick|choos|replac|remov|switch|updat|edit|creat|link|connect|appoint|nam|giv|grant|allow|"
    + "turn|adjust|modif|correct|fill|put|select|enter|defin|mak)(?:e|es|ed|ing|s|ting|ning|ies|y)?\\b";
const WHOM = "(?:managers?|approvers?|logins?|users?|roles?|permissions?|access|polic(?:y|ies)|paths?|routes?|workflows?|rules?|"
    + "records?|backups?|heads?|leads?|deput(?:y|ies)|steps?|who)\\b";
const DOI = "\\b(?:doi|them|chon|gan|sua|cap nhat|thay|tao|bo sung|chi dinh|lien ket|cap|bat|tat|dat)\\b";
const AI = "(?:nguoi duyet|nguoi phe duyet|nguoi quan ly|quan ly|tai khoan|quyen|vai tro|ho so|quy tac|chinh sach|buoc|ai)\\b";

/** How a set-up change is described without naming the place. */
const CHANGES = any(
    `${CHANGE}(?:[^\\w.?!]+\\w+){0,7}[^\\w.?!]+${WHOM}`, "approval (?:path|route|workflow|rule|flow|chain)",
    "\\b(?:no|without|missing|not have an?|lacks an?) (?:\\w+ ){0,2}(?:manager|approver|login|user account|backup)", "\\badministrators?\\b",
    "\\badmin\\b", "\\bpermissions?\\b", "access rights?", "\\bdelegat", "\\bhand(?:s|ed|ing)? (?:\\w+ ){0,4}over\\b", "\\bstand(?:s|ing)? ?in\\b", "\\breassign", "\\b(?:enable|disable)\\b",
    "\\b(?:switch|turn)(?:ed|ing)? (?:\\w+ ){0,4}(?:on|off)\\b",
    `${DOI}(?:[^\\w.?!]+\\w+){0,6}[^\\w.?!]+${AI}`, "(?:quy trinh|lo trinh|luong|quy tac) (?:phe )?duyet",
    "quan tri vien", "phan quyen", "quyen truy cap", "\\buy quyen", "(?:chua|khong) co (?:\\w+ ){0,2}(?:quan ly|nguoi duyet|tai khoan)");

/** Every piece of text inside a value, whatever its shape. */
function strings(value, out = [], deep = 0) {
    if (typeof value === "string") {
        out.push(value);
    } else if (value && typeof value === "object" && deep < 9) {
        for (const part of Array.isArray(value) ? value : Object.values(value)) {
            strings(part, out, deep + 1);
        }
    }
    return out;
}

export const namesSetup = (value) => strings(value).some((text) => NAMES.test(fold(text)));
/** The stricter reading, for words nobody has checked beforehand. */
export const tellsSetup = (value) => strings(value).some((text) => {
    const plain = fold(text);
    return NAMES.test(plain) || CHANGES.test(plain);
});

export function everydayWalk(key) {
    return WALKS.has(String(key || ""));
}

/** A "Show me" target: a control, or `scenario:<key>#<step>`. */
export function everydayTarget(target) {
    const name = String(target || "");
    const walk = /^scenario:([a-z0-9_]+)(?:#[a-z0-9_]+)?$/.exec(name);
    return walk ? WALKS.has(walk[1]) : CONTROLS.has(name.split("-")[0]) && !NOT_CONTROLS.has(name);
}

export const everydayKey = (key) => (String(key).startsWith("screen:") ? SCREENS.has(key.slice(7)) : LESSONS.has(key));
const everydayChips = (chips) => (chips || []).filter((chip) => chip && everydayKey(chip.key || ""));
/** A choice or an extra button: a lesson, a walkthrough, or words for PayAI. */
function everydayChoice(choice) {
    if (choice.route === "guide") {
        return everydayKey(choice.key || "");
    }
    return choice.route === "practice" ? WALKS.has(choice.key) : !tellsSetup([choice.label, choice.text]);
}

const show = (turn) => ({ turn });
const refuse = (why) => ({ refuse: why });

// ------------------------------------------------------------------- a lesson
function judgeLesson(turn) {
    const a = turn.answer || {};
    const extra = turn.extra ? turn.extra.filter(everydayChoice) : turn.extra;
    if (!a.matched) {
        return show({ ...turn, extra, answer: { ...a, suggest: everydayChips(a.suggest) } });
    }
    const key = String(a.key || "");
    if (a.source_kind === "composed") {
        return refuse(tellsSetup(a) ? "setup" : "unsure");
    }
    if (key.startsWith("column:")) {
        if (tellsSetup([a.label, a.blocks, a.simpler])) {
            return refuse("setup");
        }
    } else if (a.source_kind !== "capability" && key !== "capability" && !everydayKey(key)) {
        return refuse("setup");
    }
    // "What should I do next?" is built from what is on screen: nobody has read it.
    const bad = key === "whatnext" ? tellsSetup : namesSetup;
    const blocks = (a.blocks || []).filter((block) => !bad([block.body, (block.steps || []).map((s) => s.text)]))
        .map((block) => ({ ...block, steps: (block.steps || []).map((s) => (everydayTarget(s.anchor) ? s : { ...s, anchor: "" })) }));
    if (bad(a.label) || !blocks.some((block) => block.kind !== "source")) {
        return refuse("setup");
    }
    return show({ ...turn, extra, lead: tellsSetup(turn.lead) ? null : turn.lead, answer: {
        ...a, blocks, guide_door: false, suggest: everydayChips(a.suggest),
        simpler: namesSetup(a.simpler) ? null : a.simpler, show_me: (a.show_me || []).filter(everydayTarget),
        watch: everydayWalk(a.watch) ? a.watch : null, try: everydayWalk(a.try) ? a.try : null,
        practice_key: everydayWalk(a.practice_key) ? a.practice_key : null } });
}

function judgePractice(turn) {
    const p = turn.practice || {};
    if (p.key) {
        return everydayWalk(p.key) ? show(turn) : refuse("setup");
    }
    const chips = (p.chips || []).filter((chip) => everydayWalk(chip.key));
    return chips.length || !(p.chips || []).length ? show({ ...turn, practice: { ...p, chips } }) : refuse("setup");
}

// ------------------------------------------------------------ PayAI's own reply
/** `door(id)`: the screen behind a door of the ⌘K list, or null. */
function opensSetup(act, door) {
    if (act.id === "learn") {
        return !everydayWalk(act.scenario || "sc_payrun");
    }
    if (!["door", "prefill"].includes(act.id)) {
        return false;
    }
    const hub = act.hub && (act.hub.tag || act.hub.xmlid) ? act.hub : door(act.door_id);
    const tag = hub && (hub.tag || String(hub.xmlid || "").split(".action_").pop());
    return !hub || !HUBS.has(tag) || tellsSetup([hub.lens, hub.focus].map((word) => word || ""))
        || /setup|matrix|route|polic|rule/.test(String(hub.lens || ""));
}

function judgeReply(turn, door) {
    if (turn.intent === "error" || (!turn.intent && !turn.card)) {
        return refuse("failed");            // no answer came: that is not a set-up change
    }
    const card = turn.card || null;
    if (tellsSetup([turn.content, turn.insights, turn.followUpQuestions, turn.chart, turn.action, card])
        || (turn.action && turn.action.walkthrough && !everydayWalk(turn.action.walkthrough))
        || ((card && card.actions) || []).some((act) => opensSetup(act, door))) {
        return refuse("setup");
    }
    return ["payroll_data", "command"].includes(turn.intent)
        ? show({ ...turn, extra: turn.extra ? turn.extra.filter(everydayChoice) : turn.extra }) : refuse("unsure");
}

/** What may be drawn of `turn` while a record is open: `{turn}`, or `{refuse}` =
 *  "setup" | "unsure" (nobody can say it is not set-up) | "failed". */
export function judge(turn, door = () => null) {
    if (turn.role === "user" || ["person", "desk", "context", "consent", "marker", "gcard", "gfields", "gnow"].includes(turn.kind)) {
        return show(turn);
    }
    switch (turn.kind) {
        case "guide":
            return judgeLesson(turn);
        case "practice":
            return judgePractice(turn);
        case "choose":
            return (turn.choices || []).every(everydayChoice) ? show(turn) : refuse("setup");
        case "note":
            return tellsSetup(turn.note) ? refuse("setup") : show({ ...turn, suggest: everydayChips(turn.suggest) });
        case undefined:
        case null:
        case "":
            return judgeReply(turn, door);
        default:
            return refuse("unsure");
    }
}
