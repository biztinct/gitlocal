/**
 * PAYAI CALM P1 — one calm chat, run in node (handover §4, T1–T10 and T12).
 *
 *   T1  guideCardHTML, full data (PAYAI DESK P1, the calmer card): one line
 *       and "More"; the amber strip; one row per walkthrough, its three mode
 *       chips when it is open; the three folds (Lesson, Fields, Where this
 *       fits — with the trail in order) and what each one holds.
 *   T2  guideCardHTML, nothing but a purpose: no walkthrough / lesson / more /
 *       footer parts, and none of the old empty-state sentences.
 *   T3  loading → skeleton; failed → Retry.
 *   T4  the Access ruling: a before / next / path door into Settings › Access
 *       is dropped from the card (ledger C8).
 *   T7  escaping: <script>, quotes and & in names, purpose and field text are
 *       escaped in all three cards and the opening card.
 *   T8  the Fields card: 7 fields → find box, 6 → none; an expanded field
 *       carries the full field card.
 *   T9  live vs old: a card for another screen, or an older one of the same
 *       kind, is the one quiet line with no buttons; the drawer draws it so.
 *   T10 words: every new chrome key in EN and VI, non-empty, VI ≠ EN, no
 *       brand word.
 *   T13 PAYAI DESK P1: never two solid buttons, in every state; one lesson
 *       button, for the `doors.station` lesson; one fold open at a time; an
 *       empty fold is absent; only this tab, only what this person may open;
 *       three tasks, then "Show all"; the drawer wires it (tab name, reach,
 *       focus state, station).
 *   T12 the More menu offers both languages and Dock / Float (≥ 1280 px).
 *
 * Run: node pb_learn/tests/js/calm.test.mjs   (exit 1 on failure)
 */
import fs from "node:fs";
import path from "node:path";
import { check, load, summary, ROOT } from "./harness.mjs";

const pb = globalThis.__pb;
const noop = () => {};
globalThis.document = {
    addEventListener: noop, removeEventListener: noop,
    body: { classList: { add: noop, remove: noop, contains: () => false, toggle: noop } },
    documentElement: { style: { setProperty: noop } },
    querySelector: () => null, querySelectorAll: () => [], activeElement: null,
};
globalThis.window = {
    localStorage: { getItem: () => null, setItem: noop },
    matchMedia: () => ({ matches: false }),
    innerHeight: 900, innerWidth: 1440,
    addEventListener: noop,
};

const CONTENT = JSON.parse(fs.readFileSync(
    path.join(ROOT, "pb_learn", "static", "content", "learn_content.json"), "utf-8"));
const GUIDE = JSON.parse(fs.readFileSync(
    path.join(ROOT, "pb_learn", "tests", "data", "guide_treatment_en.json"), "utf-8"));
const runtime = await load("@pb_learn/engine/runtime");
const panel = await load("@pb_learn/coach/guide_panel", ["@pb_learn/engine/runtime"]);
const { RT } = runtime;
RT.chrome = CONTENT.chrome;
RT.lang = "en";
const T = (k) => runtime.T(k);
const E = (k) => runtime.esc(T(k));
const clone = (x) => JSON.parse(JSON.stringify(x));
const stations = CONTENT.stations || [];
const acts = (html) => Array.from(String(html).matchAll(/data-act="([a-z-]+)"/g), (m) => m[1]);
const count = (html, re) => (String(html).match(re) || []).length;

/** The fixture with a third mode and two walkthroughs. */
function fullGuide() {
    const g = clone(GUIDE);
    g.doors.tasks = [
        { key: "sc_a", name: "First walkthrough", modes: ["watch", "try", "do"] },
        { key: "sc_b", name: "Second walkthrough", modes: ["watch", "try", "do"] },
    ];
    return g;
}

// ============================================================ T1
const FULL_UI = { stations, offers: () => true, text: (p) => runtime.tx(p), canPlay: true };
/** The card with something open: {purpose, task, all, fold, last}. */
const draw = (g, open = {}, ui = {}) => panel.guideCardHTML(g, Object.assign({}, FULL_UI, ui, { card: open }));
const words = (html) => String(html).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
/** The solid buttons on show (`.pri`). */
const solids = (html) => Array.from(String(html).matchAll(/class="lrn-(?:btn sm|tchip) pri"\s+data-act="([a-z-]+)"/g), (m) => m[1]);
/** The Guide with nothing live to do: no strip. */
function quiet(g = fullGuide()) {
    g.right_now.items = [];
    return g;
}

function t1() {
    console.log("T1 the Screen guide card, full data");
    const g = fullGuide();
    check(!draw(g).includes('data-act="c-gpurpose"'), "a purpose of one sentence: no More");
    g.screen.purpose += " Start with the amber rows.";
    const html = draw(g);
    check(html.includes(">Component treatment</b>") && html.includes(E("screenGuide")),
          "head: the screen's name, and the small Screen guide label");
    const line = panel.firstSentence(g.screen.purpose);
    check(g.screen.purpose.length > line.length && html.includes(runtime.esc(line))
          && !html.includes(runtime.esc(g.screen.purpose)) && html.includes(`<span>${E("gMore")}</span>`),
          "one sentence of the purpose, and More");
    const more = draw(g, { purpose: true, last: "purpose" });
    check(more.includes(runtime.esc(g.screen.purpose)) && more.includes(`<span>${E("gLess")}</span>`),
          "More: the whole paragraph, and Less");
    check(draw(g, {}, { tabLine: "The tab's own line." }).includes("The tab's own line."), "the tab's line comes before the purpose");
    const lined = clone(g);
    lined.screen.line = "Its one line.";
    check(draw(lined, {}, { tabLine: "The tab's own line." }).includes("Its one line."), "… and the manifest's own line before both");
    check(count(html, /class="lrn-gtask"/g) === 2 && count(html, /data-act="c-scenario"/g) === 0,
          "one closed row per walkthrough (2), no mode buttons yet");
    check(html.includes(E("gCanDo")) && html.includes(`<small>${E("scWatch")}</small>`), "… under \"What you can do here\", with the first way to do it");
    for (const key of ["sc_a", "sc_b"]) {
        const open = draw(g, { task: key, last: "task" });
        const modes = Array.from(open.matchAll(/data-act="c-scenario" data-key="([a-z_]+)" data-mode="([a-z]+)"/g), (m) => `${m[1]}:${m[2]}`);
        check(modes.join() === `${key}:watch,${key}:try,${key}:do`, `${key} open: Watch · Practise · Do it live, and only its own`, modes.join());
        check(count(open, /aria-expanded="true"/g) === 1, "… the one open control says so");
    }
    const told = clone(g);
    Object.assign(told.doors.tasks[0], { line: "What it shows.", minutes: 2 });
    check(draw(told).includes(`${E("scWatch")} · 2 ${E("min")}`) && !draw(told).includes("What it shows."), "minutes on the row when known");
    check(draw(told, { task: "sc_a" }).includes("What it shows."), "… its one line when open");
    const folds = Array.from(html.matchAll(/data-act="c-gfold"\s+data-key="([a-z]+)"/g), (m) => m[1]);
    check(folds.join() === "lesson,fields,fits" && words(html).includes(`${T("gLesson")} · 6 ${T("min")}`)
          && html.includes(`${E("fieldsLink")} (6)`) && html.includes(E("gFits")), "one row of folds: Lesson · 6 min, Fields (6), Where this fits", folds.join());
    const lesson = draw(g, { fold: "lesson" });
    check(lesson.includes('data-act="c-lpstart"') && lesson.includes(E("gMistakes")) && lesson.includes("Setting hours or days to add to net pay"),
          "Lesson: Start the lesson, and the common mistakes");
    const fields = draw(g, { fold: "fields" });
    check(count(fields, /<dt>/g) === 6 && fields.includes('data-act="c-gfields"') && fields.includes(E("gFieldHelp")),
          "Fields: six names with their line, and Open field help");
    const fits = draw(g, { fold: "fits" });
    const order = ["lrn-gchip before", "lrn-gchip path", "lrn-gchip here", "lrn-gchip after"].map((c) => fits.indexOf(c));
    check(order.every((i) => i > 0) && order.every((i, k) => !k || i > order[k - 1]),
          "Where this fits: the trail in order, before → path → here → next", order.join(","));
    check(fits.includes('data-gloss="payRole"') && fits.includes(E("gTerms")), "… and the words used here");
    const at = ["lrn-gpurpose", "lrn-gtop", "lrn-gtask", "lrn-gfolds"].map((c) => html.indexOf(c));
    check(at.every((i, k) => i > 0 && (!k || i > at[k - 1])), "top → bottom: one line · what needs you · what you can do · the folds", at.join());
}

// ============================================================ T2
const OLD_EMPTY = ["No walkthrough for this screen yet", "No lesson for this screen yet",
                   "No field cards for this screen yet", "Nothing live for this screen yet"];
function t2() {
    console.log("T2 nothing but a purpose");
    const bare = {
        screen: { key: "about", name: "About", purpose: "What this system is.", path: [], before: [], after: [] },
        right_now: { ok: false, items: [] }, fields: [], actions: [],
        doors: { station: null, station_name: "", lesson: null, tasks: [], terms: [] },
        lang: "en_US", missing: [panel.NO_MANIFEST],
    };
    const html = panel.guideCardHTML(bare, { stations, offers: () => true });
    check(html.includes("What this system is."), "the purpose is drawn");
    for (const part of ["lrn-gtask", "lrn-gfold", "lrn-nowstrip", "lrn-gstrip", "lrn-glink", "lrn-glabel"]) {
        check(!html.includes(part), `no ${part}`);
    }
    for (const sentence of OLD_EMPTY) {
        check(!html.includes(sentence), `never "${sentence}"`);
    }
    check(!html.includes("lrn-gstate"), "no state line at all (an empty box is never drawn)");
}

// ============================================================ T3
function t3() {
    console.log("T3 loading and failure");
    const loading = panel.guideCardHTML(null, { screenName: "Runs" });
    check(loading.includes("lrn-gskel") && loading.includes(">Runs</b>") && !loading.includes("c-gretry"),
          "loading: the head and a skeleton, no Retry");
    const failed = panel.guideCardHTML(null, { screenName: "Runs", error: true });
    check(failed.includes('data-act="c-gretry"') && failed.includes(E("gFailed")) && !failed.includes("lrn-gskel"),
          "failed: the reason and Retry");
    check(panel.nowCardHTML(null, { error: true }).includes('data-act="c-gretry"')
          && panel.fieldsCardHTML(null, { error: true }).includes('data-act="c-gretry"'),
          "… the Right now and Fields cards too");
}

// ============================================================ T4
function t4() {
    console.log("T4 the Access ruling (C8)");
    const g = clone(GUIDE);
    g.screen.before = [{ screen: "access", name: "Access and delegations", why: "x" }];
    g.screen.after = [{ screen: "x", name: "Menu editor", why: "y",
                        open: { xmlid: "pb_settings.action_pb_settings_hub", lens: "nav" } },
                      { screen: "runpayroll", name: "Run", why: "z" }];
    const raw = draw(g, { fold: "fits" });
    check(!raw.includes("Access and delegations") && !raw.includes("Menu editor") && raw.includes(">Run</button>"),
          "a before / next chip into Access or the menu editor is dropped; Run stays");
    const p = clone(GUIDE);
    p.screen.path = [{ label: "Settings", open: { xmlid: "pb_settings.action_pb_settings_hub" } },
                     { label: "Access and delegations", open: { xmlid: "pb_settings.action_pb_settings_hub", lens: "access" } }];
    const ph = draw(p, { fold: "fits" });
    check(!ph.includes("Access and delegations") && !ph.includes('data-act="c-gpath"'), "a path into Access is dropped");
    const n = clone(GUIDE);
    n.right_now.items[0].action = { kind: "open", xmlid: "pb_settings.action_pb_settings_hub", lens: "access" };
    check(!panel.nowCardHTML(n, {}).includes('data-act="c-gact"'),
          "a Right now button into Access is not drawn (card and strip)");
    check(GUIDE.screen.before.length === 1 && GUIDE.screen.path.length === 2, "the input Guide is never written");
}

// ============================================================ T5
// ============================================================ T7
function t7() {
    console.log("T7 escaping");
    const evil = `<script>alert("x")</script> & 'q' "dq"`;
    const g = fullGuide();
    g.screen.name = evil;
    g.screen.purpose = evil;
    g.screen.before[0].name = evil;
    g.screen.path[0].label = evil;
    g.doors.tasks[0].name = evil;
    g.doors.station_name = evil;
    g.fields[0].column = evil;
    g.fields[0].help = evil;
    g.right_now.items[0].text = evil;
    g.doors.terms[0].term = evil;
    g.screen.line = evil;
    g.screen.tabs = { x: { en: evil, vi: evil } };
    g.doors.tasks[0].line = evil;
    g.doors.tasks[0].minutes = evil;
    const html = ["lesson", "fields", "fits"].map((fold) => draw(g, { fold, task: "sc_a", purpose: true }, { tab: "x" })).join("")
        + panel.fieldsCardHTML(g, { expanded: g.fields[0].key })
        + panel.nowCardHTML(g, {})
        + panel.quietLineHTML("gcard", evil);
    check(!html.includes("<script>") && !html.includes('alert("x")'), "no raw <script> and no raw quotes from data anywhere");
    check(html.includes("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp;"), "… names, purpose, fields and questions are escaped");
    check(!/data-label="[^"]*<script/.test(html) && !/data-text="[^"]*<script/.test(html), "… attributes too");
}

// ============================================================ T8
function t8() {
    console.log("T8 the Fields card");
    const six = panel.fieldsCardHTML(GUIDE, {});
    check(!six.includes("data-gfind"), "6 fields: no find box");
    const seven = clone(GUIDE);
    seven.fields.push(Object.assign({}, seven.fields[0], { key: "x7", column: "Seventh" }));
    const s7 = panel.fieldsCardHTML(seven, {});
    check(s7.includes('data-gfind="1"') && s7.indexOf("data-gfind") < s7.indexOf("lrn-gfields"), "7 fields: the find box, above the rows");
    check(s7.includes(`<span class="lrn-gbadge mute">7</span>`) && s7.includes(E("gSecFields")), "head: Fields on this screen + 7");
    const open = panel.fieldsCardHTML(GUIDE, { expanded: "pay_role", watchFor: () => true });
    const part = open.split('data-field="pay_role"')[1] || "";
    // PLAINWORDS P1 — the card's sections became tabs: How it is filled →
    // Where it comes from; Used by + If you change it → What it changes.
    for (const [what, needle] of [["help", "lrn-fc-help"], ["Choices", E("fhChoices")], ["Where it comes from", E("fhWhere")],
                                  ["What it changes", E("fhChanges")], ["If you change it", "lrn-fc-if"],
                                  ["Watch this field", 'data-fc="watch"'], ["Was this helpful", 'data-fc="up"']]) {
        check(part.includes(needle), `the open field carries its full card: ${what}`);
    }
    const lane = GUIDE.fields.find((f) => f.derived);
    const lh = panel.fieldsCardHTML(GUIDE, { expanded: lane.key }).split(`data-field="${lane.key}"`)[1] || "";
    check(lh.includes(E("fhChoices")), "… a worked-out field: its values under Choices (PLAINWORDS P1)");
    check(count(open, /class="lrn-gfcard"/g) === 1, "only the one expanded field opens");
    const filtered = panel.fieldsCardHTML(seven, { query: "seventh" });
    check(count(filtered, /class="lrn-gfield(?: open)?" data-field="[^"]+" hidden/g) === 6 && filtered.includes('value="seventh"'),
          "a find word hides the other rows and is kept in the box");
}

// ============================================================ T9
async function t9() {
    console.log("T9 live vs old");
    const q = panel.quietLineHTML("gcard", "Component treatment");
    check(q.includes(`${E("screenGuide")}: Component treatment`) && !q.includes("<button") && !acts(q).length,
          "the quiet line: icon · Screen guide: Component treatment, no buttons");
    check(panel.quietLineHTML("gfields", "Runs").includes(`${E("fieldsLink")}: Runs`)
          && panel.quietLineHTML("gnow", "Runs").includes(`${E("gSecNow")}: Runs`), "… Fields: … and Right now: …");

    // The drawer draws it so (the guide-only stream: no chat here).
    pb.services.orm = { call: async (m, meth) => (m === "learn.guide" && meth === "rpc_guide" ? clone(GUIDE) : null) };
    pb.services.action = { currentController: null, doAction: async () => {} };
    pb.services["learn.scenario"] = { state: {}, load: async () => {}, forScreen: () => [], steps: () => [],
                                      get: (k) => (CONTENT.scenarios || []).find((s) => s.key === k) || null };
    const coachMod = await load("@pb_learn/coach/coach",
                                ["@pb_learn/engine/runtime", "@pb_learn/engine/glossary",
                                 "@pb_learn/coach/guide_panel", "@pb_learn/coach/field_info", "@pb_hub/js/hub_nav"]);
    const { CoachHost, COACH_ACTIONS } = coachMod;
    pb.hookCtx.current = { willStart: [], mounted: [] };
    const host = new CoachHost({}, { bus: { trigger: noop } });
    host.setup();
    pb.hookCtx.current = null;
    check(!host.launcherPlace.inBar, "full screen starts with the helper in its own row");
    const Slot = pb.registry.category("systray").get("pb_learn.helper").Component;
    const slotHooks = { mounted: [], willStart: [] };
    pb.hookCtx.current = slotHooks;
    new Slot().setup();
    pb.hookCtx.current = null;
    slotHooks.mounted.forEach(fn => fn());
    check(host.launcherPlace.inBar, "the helper moves only when its top bar slot is mounted");
    host.place = { tag: "pb_mapping_studio", lens: "treatment", subs: {}, lenses: [], seq: 1, detail: "", ready: true, extra: {} };
    host.bundle = { screens: CONTENT.screens, global_suggest: [], chrome: CONTENT.chrome, stations, guide: true };
    host.state.ready = true;
    host.state.open = true;
    host.state.screen = "treatment";
    await host._loadGuide();
    host._guideCard("gcard");
    check(host.state.panel === "gcard" && host.state.turns.length === 0, "Guide opens beside the stream");
    check(String(host.windowPanelBody).includes("lrn-gcard gcard"), "the panel draws the Guide");
    const old = host.turnMarkup({ id: "old", kind: "gcard", name: "Treatment" });
    check(old.includes("lrn-gold") && !old.includes("<button"), "saved guide turns are quiet lines");
    check(["c-panel", "c-panel-close", "c-gfields", "c-gnow", "c-lpask", "c-lpresume"].every((a) => COACH_ACTIONS.has(a)),
          "panel controls are declared");
    host.bundle.guide = false;
    check(!host.windowTools.includes('data-panel-open="gfields"'), "Guide off hides Fields");
    globalThis.__t9host = host;
}

// ============================================================ T10
const NEW_KEYS = ["screenGuide", "hiName", "howHelp", "seeThem", "nowLink",
                  "fieldsLink", "gMore", "gLess", "gPlusMore", "gCanDo", "gShowAll", "gLesson", "gFieldHelp", "gFits", "askQuestion", "lessonPaused", "language"];
const RETIRED = ["gSecScreen", "gSecTasks", "gSecUnderstand", "gSecAsk", "gNoTask", "gLessonMap", "gNoLessonMap",
                 "gHead", "gShowGuide", "moreAboutScreen"];
function t10() {
    console.log("T10 words");
    const ch = CONTENT.chrome;
    const bad = NEW_KEYS.filter((k) => !ch[k] || !String(ch[k].en || "").trim() || !String(ch[k].vi || "").trim()
                                     || ch[k].en === ch[k].vi);
    check(!bad.length, `all ${NEW_KEYS.length} new keys: EN and VI, non-empty, VI differs`, bad.join(","));
    const brand = [...NEW_KEYS, "gOpenGuide"].filter((k) => /odoo/i.test(`${ch[k].en} ${ch[k].vi}`));
    check(!brand.length, "no brand word in any of them", brand.join(","));
    check(RETIRED.every((k) => !(k in ch)), "the retired keys are gone from the content", RETIRED.filter((k) => k in ch).join(","));
    check(ch.gOpenGuide.en === "See the screen guide", "the door under Explain reads \"See the screen guide\"");
    // Every new key is really used by the drawer or its cards.
    const src = ["coach/coach.js", "coach/guide_panel.js"].map((f) =>
        fs.readFileSync(path.join(ROOT, "pb_learn", "static", "src", f), "utf-8")).join("\n");
    const unused = NEW_KEYS.filter((k) => !src.includes(`"${k}"`));
    check(!unused.length, "every new key is used", unused.join(","));
}

// ============================================================ T13
/** The Time screen's own Guide, in the shape learn_guide.py gives it. */
function timeGuide() {
    const task = (key, tab) => Object.assign({ key, name: `Task ${key}`, line: "", modes: ["watch", "try"] }, tab ? { tab } : {});
    const field = (key, tab) => Object.assign({ key, column: `Field ${key}`, filled_by: "How. More.", derived: true, used_by: [] }, tab ? { tab } : {});
    return {
        screen: { key: "wftime", name: "Time, time off and overtime", line: "Check everyone's hours before payroll.",
                  purpose: "Choose a week. Then read it. Then close it.",
                  tabs: { timeline: { en: "Timeline", vi: "Dòng thời gian" }, import: { en: "Import", vi: "Nhập" } },
                  path: [{ label: "Workforce", open: { xmlid: "a.b" } }, { label: "Time", open: { xmlid: "a.b", lens: "time" } }],
                  before: [], after: [] },
        right_now: { ok: true, provider: true, items: [{ key: "to_fix", count: 4, severity: "warn", text: "4 entries need fixing this week",
            action: { kind: "open", xmlid: "pb_mission.action_pb_workforce", lens: "time", lens_key: "pb_shell_lens",
                      focus: "this_week", context: { pb_lens: "exceptions" } } }] },
        fields: [field("timeline", "timeline"), field("exceptions"), field("import", "import"), field("clocks", "clocks")],
        doors: { station: "wftime", station_name: "Time", lesson: "L21", terms: [],
                 tasks: [task("t_all"), task("t_line", "timeline"), task("t_import", "import"), task("t_4"), task("t_5"), task("t_6")] },
        lang: "en_US", missing: [],
    };
}
async function t13() {
    console.log("T13 PAYAI DESK P1: the calmer card");
    const g = timeGuide();
    const zero = timeGuide();
    zero.right_now.items = [{ key: "ok", count: 0, severity: "ok", text: "No entries need fixing this week.", action: null }];
    // Check 2: the solid buttons, in every state the card has.
    const folds = ["", "lesson", "fields", "fits"];
    const strip = folds.flatMap((fold) => ["", "t_all"].map((task) => solids(draw(g, { fold, task })).join()));
    check(strip.every((x) => x === "c-gact"), "strip showing: the strip's button is the only solid one, whatever is open", strip.join("|"));
    const row = folds.map((fold) => solids(draw(zero, { fold, task: "t_all" })).join());
    check(row.every((x) => x === "c-scenario"), "no strip, a row open: its first button is the only solid one", row.join("|"));
    check(folds.every((fold) => !solids(draw(zero, { fold })).length), "no strip, no row open: none (nothing is chosen yet)");
    check(!draw(zero).includes("lrn-nowstrip"), "zero days to fix: no strip, no empty box");
    check(draw(g).includes("4 entries need fixing this week") && draw(g).includes(`${E("gShow")}</button>`), "the strip: the sentence and Show");
    // The most serious item, its count when the words have none, and the rest.
    const many = timeGuide();
    many.right_now.items = [{ key: "a", severity: "info", count: 1, text: "Small." },
                            { key: "b", severity: "warn", count: 7, text: "Rows to check.", action: { kind: "filter", value: "x" } },
                            { key: "c", severity: "warn", count: 1, text: "Later." }];
    const m = draw(many);
    check(m.includes("Rows to check.") && !m.includes("Small.") && !m.includes("Later.") && m.includes("<b>7</b>")
          && m.includes('data-act="c-gact" data-i="1"'), "several: the most serious one, with its count and its own button");
    check(m.includes(`data-act="c-gnow" ><span>${runtime.esc(panel.fmt(T("gPlusMore"), { n: 2 }))}</span>`) && solids(m).length === 1,
          "… and +2 more opens the Right now card");
    many.right_now.items = [{ key: "a", severity: "warn", count: 1, text: "No door." }];
    check(solids(draw(many)).join() === "c-gnow", "an item with no button of its own: See them");
    // Check 3: one lesson button, for doors.station.
    const start = draw(g, { fold: "lesson" });
    check(start.includes('data-act="c-lpstart"') && !start.includes('data-act="c-lesson"'), "a lesson that plays here: Start the lesson only");
    const door = timeGuide();
    door.doors.lesson = null;
    const open = draw(door, { fold: "lesson" });
    check(open.includes('data-act="c-lesson" data-station="wftime"') && !open.includes('data-act="c-lpstart"'),
          "otherwise: Open the lesson only, and it names its station");
    // Check 4: one fold open; an empty one is absent.
    for (const fold of folds.slice(1)) {
        const h = draw(g, { fold });
        check(count(h, /class="lrn-gfoldb/g) === 1 && count(h, /class="lrn-gfold on"/g) === 1, `${fold}: the one fold open`);
    }
    check(!draw(g).includes("lrn-gfoldb"), "none open: no fold body");
    const none = timeGuide();
    Object.assign(none.doors, { station: null, lesson: null });
    none.fields = [];
    check(!draw(none).includes('data-key="lesson"') && !draw(none).includes('data-key="fields"') && draw(none).includes('data-key="fits"'),
          "no lesson and no fields: only Where this fits");
    none.screen.path = [];
    check(!draw(none).includes("lrn-gfolds"), "nothing in any of them: no row at all");
    // Checks 5 and 6: only what I may open, only my tab.
    const noReach = draw(g, { all: true }, { canReach: (k) => k !== "t_4" });
    check(!noReach.includes("Task t_4") && noReach.includes("Task t_5"), "a task this person cannot open is not drawn");
    check(!draw(g, {}, { canReach: () => false }).includes(E("gCanDo")), "… none left: the section goes too");
    const tl = draw(g, { all: true, fold: "fields" }, { tab: "timeline" });
    check(tl.includes(">Time · Timeline</b>"), "the head names the tab: Time · Timeline");
    check(tl.includes("Task t_line") && !tl.includes("Task t_import") && tl.includes("Field timeline") && tl.includes("Field exceptions")
          && !tl.includes("Field import") && !tl.includes("Field clocks") && tl.includes(`${E("fieldsLink")} (2)`),
          "on Timeline: its own and the untagged ones, nothing of Import or Time clocks");
    check(draw(g).includes("Time, time off and overtime") && draw(g).includes(`${E("fieldsLink")} (4)`), "tab not known: the screen's name, and everything");
    RT.lang = "vi";
    check(draw(g, {}, { tab: "timeline" }).includes("Dòng thời gian"), "the tab's name in Vietnamese");
    RT.lang = "en";
    // Three tasks, then Show all.
    check(count(draw(g), /class="lrn-gtask"/g) === 3 && draw(g).includes("Show all (6)"), "three tasks at most, and Show all (6)");
    check(count(draw(g, { all: true }), /class="lrn-gtask"/g) === 6, "… which shows them all in place");
    check(!/<(b|p|dd)>[^<]*undefined/.test(draw(g, { all: true, task: "t_all", fold: "fields" })), "nothing prints undefined");

    // The shipped bundle drops a space at the start of a nested template
    // ("gcardstill"): SP, never "` ${x}`".
    const src = fs.readFileSync(path.join(ROOT, "pb_learn/static/src/coach/guide_panel.js"), "utf-8");
    check(!/\? ` \$\{/.test(src) && draw(g, { last: "fold" }).includes('class="lrn-gcard gcard still"'), "no class name glued to the next one once minified");

    // The drawer.
    const host = globalThis.__t9host;
    host.bundle.guide = true;
    host.sc = { get: (k) => (CONTENT.scenarios || []).find((x) => x.key === k) || null };
    host.state.screen = "wftime";
    host.state.guide = g;
    host.state.turns = [];
    const act = (name, data) => host.onClick({ preventDefault: noop, target: { closest: (sel) => (sel === "[data-act]"
        ? { dataset: Object.assign({ act: name }, data), isConnected: true, closest: () => null } : null) } });
    act("c-gtask", { key: "sc_wftime" });
    check(host.state.gCard.task === "sc_wftime", "a row pressed opens it");
    act("c-gtask", { key: "sc_wftime" });
    check(host.state.gCard.task === "", "… pressed again closes it");
    act("c-gfold", { key: "fields" });
    act("c-gfold", { key: "fits" });
    check(host.state.gCard.fold === "fits", "another fold pressed replaces the open one");
    act("c-gfold", { key: "fits" });
    check(host.state.gCard.fold === "", "… pressed again closes it");
    act("c-gpurpose", {});
    act("c-gall", {});
    check(host.state.gCard.purpose && host.state.gCard.all, "More and Show all");
    host._loadGuide = async () => {};
    host._guideCard("gcard");
    check(host.state.panel === "gcard", "the Guide uses the panel");
    const close = host.close;
    const guess = host._lessonStationFor;
    let guessed = 0;
    host.close = noop;
    host._lessonStationFor = () => { guessed += 1; return "treatment"; };
    act("c-lesson", { station: "wftime" });
    check(guessed === 0, "Open the lesson goes to the station the card named");
    act("c-lesson", {});
    check(guessed === 1, "… a lesson button without one finds the screen's, as before");
    host.close = close;
    host._lessonStationFor = guess;
    // The place: the tab's own name once, not the screen's again.
    host.state.guide = g;
    host.state.screen = "wftime";
    check(host._canReachTask("no_such_task") === true, "a walkthrough nobody knows is never hidden by a guess");
}

// ============================================================ T12
function t12() {
    console.log("T12 the More menu");
    const host = globalThis.__t9host;
    host.bundle.guide = true;
    host.menu.open = true;
    const html = String(host.menuHTML);
    const items = Array.from(html.matchAll(/role="(menuitem[a-z]*)"[^>]*data-act="([a-z-]+)"/g), (m) => m[2]);
    check(html.includes('data-act="c-lang" data-lang="en"') && html.includes('data-act="c-lang" data-lang="vi"')
          && html.includes(">English<") && html.includes(">Tiếng Việt<"), "both languages, by name");
    check(/aria-checked="true"[^>]*data-lang="en"/.test(html), "… the current one marked");
    check(items.indexOf("c-lang") === 0 && items.indexOf("c-gdock") === 2, "the language row first, then Dock / Float", items.join(","));
    check(html.includes(E("gFloat")) || html.includes(E("gDock")), "… Dock / Float labelled");
    check(!items.includes("c-practice"), "practice mode lives in the Practise panel");
    window.innerWidth = 1100;
    check(!String(host.menuHTML).includes('data-act="c-gdock"'), "under 1280 px: no Dock / Float");
    window.innerWidth = 1440;
    host.bundle.guide = false;
    check(!String(host.menuHTML).includes('data-act="c-gdock"'), "Guide off: no Dock / Float");
    host.menu.open = false;
}

t1();
t2();
t3();
t4();
t7();
t8();
await t9();
await t13();
t10();
t12();
summary();
