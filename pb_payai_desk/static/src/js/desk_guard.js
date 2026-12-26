/** @odoo-module **/
/**
 * PAYAI DESK P3 — owner decision D10: while a record is open in the Desk, PayAI
 * never explains a set-up change and never points to a settings screen.
 *
 * NOTHING IS ASKED OF ORDINARY PAYAI while a record is open (desk_chat.js,
 * desk_coach.js), so there is no free text here to judge. What can still be drawn
 * is ready-made help: a lesson, a screen's explanation, a walkthrough.
 *
 * FAIL CLOSED. It is shown because its KEY is on a list below, never because
 * nothing bad was found in it. Something new is held back until somebody reads it
 * and adds it here. Words are the second net: a paragraph of a lesson that names a
 * settings screen is left out.
 *
 * Pure: a turn in, a verdict out. No DOM, no state.
 */
const keys = (words) => new Set(words.trim().split(/\s+/));

/** Everyday work, read one by one on 23 Dec 2026. Left out on purpose:
 *  changeroute, delegate, leavewho, leavepart, leaveatonce, stuckwaiting, orgmove,
 *  bulkupdate, newscheme, newcompany, hiringsetup, currency, changerate, …;
 *  firstday (sends people to the welcome tour, which opens a settings screen);
 *  whatnext and whatpage (written from the screen on show: nobody has read them);
 *  desksettings (where an administrator turns the Desk on). */
export const LESSONS = keys(`
    addperson affectrun approve approveot askdesk bandcheck bhxh bhyt checkfinal confidence confirmjoined endtrial
    expirysoon fileinsurance fixerror getpaid hiremail hiremerge hiringnumbers howmanyslips howrun
    leaver lockweek monthloop movecandidate needreview netpay newjoiner payrollready practice prorata reject
    rejectright retroq seeslip sendticket sentbackvsturneddown sharecandidate thisrunonly variance whatif whichfilings
    whichlane whoapproves whosignsreview whydiff`);

/** Lessons about a PAY RUN whose everyday words ("approve", "reject", "fix") also
 *  fit a request or a leave. A typed question never brings them while a record is
 *  open: the person would read payslip steps as the answer for this record
 *  (check 3 finding 2). Their own buttons still open them. */
export const PAY_RUN_ONLY = keys("approve approveot reject fixerror");

export const WALKS = keys(`
    sc_payrun sc_payslips sc_import sc_people sc_paybands sc_payreview sc_decisionroom sc_hiring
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
    ah ai aw bg cd cl cp ct dash desk dl dr ex ex2 gr gw helpdesk helper hb hi hn im in iw joining lg nh nj pc pe pk pp pr ps
    pw rp rs run tm wa wf`);
const NOT_CONTROLS = keys("im-connectors wf-ot-rules");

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

const show = (turn) => ({ turn });
const REFUSE = { refuse: true };

/** The kinds of match that name one lesson (pb_learn `probe`). Shared words are
 *  not enough: the person would get an answer to another question. */
export function namesLesson(hit) {
    return Boolean(hit && hit.source === "intent" && ["exact", "contained"].includes(hit.kind)
                   && LESSONS.has(hit.key) && !PAY_RUN_ONLY.has(hit.key));
}

function judgeLesson(turn) {
    const a = turn.answer || {};
    const key = String(a.key || "");
    if (!a.matched || a.source_kind === "composed" || !everydayKey(key)) {
        return REFUSE;
    }
    const blocks = (a.blocks || []).filter((block) => !namesSetup([block.body, (block.steps || []).map((s) => s.text)]))
        .map((block) => ({ ...block, steps: (block.steps || []).map((s) => (everydayTarget(s.anchor) ? s : { ...s, anchor: "" })) }));
    if (namesSetup(a.label) || !blocks.some((block) => block.kind !== "source")) {
        return REFUSE;
    }
    return show({ ...turn, extra: null, lead: null, answer: {
        ...a, blocks, guide_door: false, suggest: everydayChips(a.suggest),
        simpler: namesSetup(a.simpler) ? null : a.simpler, show_me: (a.show_me || []).filter(everydayTarget),
        watch: everydayWalk(a.watch) ? a.watch : null, try: everydayWalk(a.try) ? a.try : null,
        practice_key: everydayWalk(a.practice_key) ? a.practice_key : null } });
}

function judgePractice(turn) {
    const p = turn.practice || {};
    if (p.key) {
        return everydayWalk(p.key) ? show(turn) : REFUSE;
    }
    const chips = (p.chips || []).filter((chip) => everydayWalk(chip.key));
    return chips.length || !(p.chips || []).length ? show({ ...turn, practice: { ...p, chips } }) : REFUSE;
}

/** What may be drawn of ready-made help while a record is open: `{turn}`, or
 *  `{refuse: true}`. Every other kind of turn is the person's own, the Desk's, a
 *  short fixed line, or an answer asked for before the record was opened. */
export function judge(turn) {
    if (turn.kind === "guide") {
        return judgeLesson(turn);
    }
    if (turn.kind === "practice") {
        return judgePractice(turn);
    }
    return turn.kind === "choose" ? REFUSE : show(turn);
}
