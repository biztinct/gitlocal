/**
 * PAYAI DESK P1 — the Screen guide on a tab of a tab, with the REAL place
 * store (pb_hub hub_place.js) and the REAL reach map (engine/places.js):
 *
 *   T1  the Time screen names its tab as it changes, after the shell takes
 *       the place over; "" for a tab that speaks for itself; nothing on the
 *       standalone page; nothing left behind when it goes;
 *   T2  the drawer's card: "Time · Timeline", that tab's fields only;
 *   T3  a walkthrough is offered only when every screen it visits opens.
 *   T4  a slow Right now (`lazy`) is asked for alone, only while a card shows
 *       it; late or failed = no strip; other screens are as before;
 *   T5  one press of Show sets the Time screen once, not on every return;
 *   T6  coming back to Time with a card open counts again (PAYAI DESK P3).
 *
 * Run: node pb_learn/tests/js/guide_tab.test.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { check, load, summary, ROOT } from "./harness.mjs";

const pb = globalThis.__pb;
const noop = () => {};
globalThis.odoo = { debug: "" };
globalThis.localStorage = { getItem: () => null, setItem: noop };
globalThis.sessionStorage = { getItem: () => null, setItem: noop };
globalThis.window = { innerWidth: 1440, innerHeight: 900, addEventListener: noop, removeEventListener: noop,
                      matchMedia: () => ({ matches: false }) };
globalThis.document = { activeElement: null, body: null, documentElement: { lang: "en" },
                        querySelector: () => null, querySelectorAll: () => [], addEventListener: noop, removeEventListener: noop };
const CONTENT = JSON.parse(fs.readFileSync(path.join(ROOT, "pb_learn", "static", "content", "learn_content.json"), "utf-8"));
const REAL = ["@pb_hub/js/hub_place", "@pb_learn/engine/places", "@pb_learn/engine/runtime", "@pb_learn/engine/glossary",
              "@pb_learn/coach/guide_panel", "@pb_learn/coach/field_info", "@pb_hub/js/hub_nav"];
const runtime = await load("@pb_learn/engine/runtime", REAL);
runtime.RT.chrome = CONTENT.chrome;
runtime.RT.lang = "en";
const placeMod = await load("@pb_hub/js/hub_place", REAL);
const places = await load("@pb_learn/engine/places", REAL);
const { PbTimeHub } = await load("@pb_time_hub/js/time_hub", REAL);
const { CoachHost } = await load("@pb_learn/coach/coach", REAL);
const tick = () => new Promise((r) => setTimeout(r, 0));
const shell = {};
const publish = (lens) => placeMod.publishPlace(shell, {
    tag: "pb_workforce", hubLabel: "Workforce", lens, ready: true, lenses: [{ key: lens, label: lens }] });

console.log("T1 the Time screen names its tab");
const screen = (embedded, lens) => Object.assign(Object.create(PbTimeHub.prototype), { props: { embedded }, state: { lens } });
const time = screen(true, "timeline");
time._publishTab("timeline");
publish("time");                       // the shell takes ownership after its children
await tick();
check(placeMod.placeSub() === "timeline", "Timeline is named, though the shell spoke after it", placeMod.placeSub());
time.state.lens = "exceptions";
time._publishTab("exceptions");
await tick();
check(placeMod.placeSub() === "exceptions", "… then Exceptions");
time.state.lens = "clocks";
time._publishTab("clocks");
placeMod.setPlaceSub("pb_workforce", "time", "clocks");
await tick();
check(placeMod.placeSub() === "clocks", "Time clocks names itself, and is not overwritten");
time.state.lens = "grid";
time._publishTab("grid");
time._gone = true;
placeMod.setPlaceSub("pb_workforce", "time", "");
await tick();
check(placeMod.placeSub() === "", "a screen that has gone says nothing more");
const alone = screen(false, "grid");
alone._publishTab("grid");
await tick();
check(placeMod.placeSub() === "", "the standalone page is no hub tab");

console.log("T2 the card on Time · Timeline");
const field = (key, tab) => ({ key, column: `Field ${key}`, filled_by: "How.", derived: true, used_by: [], tab });
const guide = {
    screen: { key: "wftime", name: "Time, time off and overtime", line: "Check hours.", purpose: "Check hours. Then more.",
              tabs: { timeline: { en: "Timeline", vi: "Dòng thời gian" }, exceptions: { en: "Exceptions", vi: "Ngoại lệ" } },
              path: [{ label: "Workforce" }, { label: "Time" }], before: [], after: [] },
    right_now: { ok: true, provider: true, items: [] }, fields: [field("a", "timeline"), field("b", "exceptions"), field("c")],
    doors: { station: "wftime", lesson: null, tasks: [{ key: "sc_wftime", name: "Approve overtime", modes: ["watch"] }], terms: [] },
    lang: "en_US", missing: [],
};
pb.services.orm = { call: async (m, meth) => (meth === "rpc_guide" ? guide : null) };
pb.services.action = { currentController: { action: { tag: "pb_workforce" } }, doAction: async () => {} };
pb.services["learn.scenario"] = { state: {}, load: async () => {}, forScreen: () => [], steps: () => [],
                                  get: (k) => CONTENT.scenarios.find((s) => s.key === k) || null };
pb.hookCtx.current = { willStart: [], mounted: [] };
const host = new CoachHost({}, { bus: { trigger: noop } });
host.setup();
pb.hookCtx.current = null;
host.place = placeMod.hubPlace;
host.bundle = { screens: CONTENT.screens, global_suggest: [], chrome: CONTENT.chrome, stations: CONTENT.stations, guide: true };
Object.assign(host.state, { ready: true, open: true, screen: "wftime", guide });
publish("time");
placeMod.setPlaceSub("pb_workforce", "time", "timeline");
check(host.screenLabel.endsWith("Time · Timeline"), "the screen label includes Time · Timeline", host.screenLabel);
await host._loadGuide();
host._guideCard("gcard");
const card = () => String(host.windowPanelBody);
host.state.gCard = Object.assign({}, host.state.gCard, { fold: "fields" });
let html = card();
check(host.windowPanelTitle.includes("Time · Timeline"), "the card's head: Time · Timeline");
check(html.includes("Field a") && html.includes("Field c") && !html.includes("Field b"), "Timeline's field and the untagged one, not Exceptions'");
placeMod.setPlaceSub("pb_workforce", "time", "exceptions");
html = card();
check(host.windowPanelTitle.includes("Time · Exceptions") && html.includes("Field b") && !html.includes("Field a"), "another tab: its own name and fields");

console.log("T3 only what this person can open");
const reach = (map) => { places.learnReach.stations = map; };
const all = Object.fromEntries(["wftime", "wftimeoff", "wfovertime"].map((k) => [k, { visible: true }]));
reach(all);
check(host._canReachTask("sc_wftime") && card().includes("Approve overtime"), "every screen opens: the row is drawn");
reach(Object.assign({}, all, { wfovertime: { visible: false } }));
check(!host._canReachTask("sc_wftime") && !card().includes("Approve overtime"), "Overtime does not open: the row is not drawn");
reach(null);
check(host._canReachTask("sc_wftime"), "not known yet: drawn, as before");

console.log("T4 a slow Right now is asked for on its own");
const lazyGuide = () => Object.assign({}, guide, { right_now: { ok: false, items: [], provider: true, lazy: true }, missing: [] });
const show = { kind: "open", xmlid: "pb_mission.action_pb_workforce", lens: "time", lens_key: "pb_shell_lens",
               focus: "this_week", context: { pb_lens: "exceptions" } };
const nine = { right_now: { ok: true, provider: true, items: [{ key: "to_fix", count: 9, severity: "warn",
               text: "9 entries need fixing this week", action: show }] }, missing: [] };
let calls = [];
let give = null;                    // resolves the slow call
host.orm = { call: (m, meth) => { calls.push(meth);
    return meth === "rpc_right_now" ? new Promise((ok, no) => { give = { ok, no }; }) : Promise.resolve(lazyGuide()); } };
const fresh = () => { calls = []; host._guideCache.clear(); host.state.panel = ""; host.state.turns = []; host.state.gKey = ""; };
const opening = () => String(host.localGreeting);
await tick();                       // the reads begun above are done
fresh();
host.state.open = false;
await host._loadGuide();
check(calls.join() === "rpc_guide", "drawer closed: the Guide only, no count", calls.join());
host.state.open = true;
await host._loadGuide({ refresh: true });
check(calls.filter((c) => c === "rpc_right_now").length === 1 && !host.windowTools.includes("<b aria-hidden"),
      "5: opening fetches the slow To do count without showing a badge yet");
host._guideCard("gcard");
const slowCard = () => String(host.windowPanelBody);
check(calls.filter((c) => c === "rpc_right_now").length === 1, "the Screen guide card asks for it, once", calls.join());
html = slowCard();
check(html.includes("lrn-gpurpose") && html.includes("lrn-gfolds") && !/lrn-nowstrip|lrn-gskel|c-gnow/.test(html),
      "until it is here: the whole card, no strip, no waiting sign");
const tickBefore = host.state.gTick;
give.ok(nine);
await tick();
check(slowCard().includes("9 entries need fixing this week") && host.state.gTick !== tickBefore, "then the strip appears, and the chat hears of it");
check(host.windowTools.includes(">1</b>"), "5: the badge appears only when the slow list returns");
check(slowCard() === slowCard(), "the panel body stays stable between updates");
await host._loadGuide({ refresh: true });
check(slowCard().includes("9 entries need fixing"), "read again: the last answer stays until the new one");
give.no(new Error("slow"));
await tick();
check(!/lrn-nowstrip|c-gnow/.test(slowCard()) && slowCard().includes("lrn-gfolds"), "a failure: simply no strip");
host._guideCard("gnow");
check(String(host.windowPanelBody).includes("lrn-gskel"), "the Right now card, asked for: waiting, never \"nothing to do\"");
give.no(new Error("no"));
await tick();
check(String(host.windowPanelBody).includes(runtime.esc(runtime.T("gReadFailed"))), "… and it says when it could not be read");
// Another screen's list still comes with its Guide, opening card included.
fresh();
host.orm = { call: async (m, meth) => { calls.push(meth); return Object.assign({}, guide, { right_now: nine.right_now }); } };
await host._loadGuide();
check(!opening().includes("lrn-nowstrip") && host.windowTools.includes(">1</b>"), "ready items appear as a badge, outside the greeting");
host._guideCard("gcard");
await tick();
check(!calls.includes("rpc_right_now"), "… and never asked for apart");

console.log("T6 coming back to Time counts again");
fresh();
host.orm = { call: (m, meth) => { calls.push(meth);
    return meth === "rpc_right_now" ? new Promise((ok, no) => { give = { ok, no }; }) : Promise.resolve(lazyGuide()); } };
await host._loadGuide();
host._guideCard("gcard");
const backCard = () => String(host.windowPanelBody);
const counts = () => calls.filter((c) => c === "rpc_right_now").length;
give.ok(nine);
await tick();
check(counts() === 1 && backCard().includes("9 entries need fixing"), "the first count is on the card");
await host._loadGuide();
check(counts() === 1, "any other redraw of the same screen: no new count");
await host._loadGuide({ entered: true });
await host._loadGuide({ entered: true });          // screen and tab both report the move
check(counts() === 2 && backCard().includes("9 entries need fixing"), "back on the tab: counted once more, the old number stays meanwhile", counts());
const two = JSON.parse(JSON.stringify(nine).replace("9 entries need", "2 entries need"));
give.ok(two);
await tick();
check(backCard().includes("2 entries need fixing") && !backCard().includes("9 entries"), "… then the new number");
host.state.open = false;
await host._loadGuide({ entered: true });
check(counts() === 2, "drawer closed: never");
host.state.open = true;
host.state.panel = "";
await host._loadGuide({ entered: true });
check(counts() === 3, "5: an open window reads the count even with every panel closed");
give.ok(two);
await tick();

// Each panel asks for current numbers, even when the screen stayed the same.
host._guideCard("gcard");
check(counts() === 4 && String(host.windowPanelBody).includes("2 entries need fixing"),
      "Fix 2: Guide refreshes the same screen and keeps the old list on show");
give.ok(nine);
await tick();
host._guideCard("gnow");
check(counts() === 5 && String(host.windowPanelBody).includes("9 entries need fixing"),
      "Fix 2: To do also refreshes the same screen");
give.ok(nine);
await tick();

console.log("T5 one press of Show is one arrival");
const store = {};
globalThis.window.sessionStorage = { getItem: (k) => store[k] || null, setItem: (k, v) => { store[k] = v; } };
const kept = {};
globalThis.window.localStorage = { getItem: (k) => kept[k] || null, setItem: (k, v) => { kept[k] = v; } };
const opened = [];
host.action = { currentController: null, doAction: (a, o) => opened.push(o.additionalContext) };
host._guideAct(0);
await tick();
const focus = opened[0].pb_focus;
check(/^this_week:\d+$/.test(focus) && opened[0].pb_lens === "exceptions" && opened[0].pb_shell_lens === "time", "Show names its press", focus);
const set = [];
const mount = (context) => {
    const hub = Object.assign(Object.create(PbTimeHub.prototype), { props: { action: { context } }, ctxSvc: { set: (v) => set.push(v) } });
    Object.defineProperty(hub, "lensKeys", { value: ["timeline", "grid", "exceptions", "import"] });
    const a = hub._arrival();
    if (a.thisWeek) { hub._takeThisWeek(a); }
    return a.lens || hub._restoreLens();
};
const ctx = { pb_lens: "exceptions", pb_focus: focus };
check(mount(ctx) === "exceptions" && set.length === 1 && set[0].departmentId === false && set[0].personId === false && "day" in set[0],
      "first mount: Exceptions, this week, everybody");
check(mount(ctx) === "exceptions" && set.length === 1, "second mount of the same press: the week, department and person are left alone");
kept["pbth.lens.v1"] = "timeline";
check(mount(ctx) === "timeline" && set.length === 1, "… and the tab chosen since is kept");
check(mount({ pb_lens: "exceptions", pb_focus: `${focus}9` }) === "exceptions" && set.length === 2, "a new press applies again");
check(mount({ pb_lens: "exceptions", pb_focus: "queue" }) === "exceptions" && set.length === 2, "the Today board's own hand-over is untouched");

summary();
