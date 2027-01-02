// Clean-window layout and guide-only behavior with the real CoachHost.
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
const clone = (x) => JSON.parse(JSON.stringify(x));
// ============================================================ main
pb.services.orm = { call: async (m, meth) => {
    if (m === "learn.guide" && meth === "rpc_guide") {
        return clone(GUIDE);
    }
    if (m === "learn.helper" && meth === "route") {
        return { route: "miss" };
    }
    return null;
} };
pb.services.action = { currentController: null, doAction: async () => {} };
pb.services["learn.scenario"] = { state: {}, load: async () => {}, forScreen: () => [], steps: () => [],
                                  get: (k) => (CONTENT.scenarios || []).find((s) => s.key === k) || null };
const coachMod = await load("@pb_learn/coach/coach",
                            ["@pb_learn/engine/runtime", "@pb_learn/engine/glossary",
                             "@pb_learn/coach/guide_panel", "@pb_learn/coach/lesson_panel", "@pb_learn/content/content_loader", "@pb_learn/coach/field_info", "@pb_hub/js/hub_nav"]);
const { CoachHost, COACH_ACTIONS } = coachMod;
pb.hookCtx.current = { willStart: [], mounted: [] };
const host = new CoachHost({}, { bus: { trigger: noop } });
host.setup();
pb.hookCtx.current = null;
host.place = { tag: "pb_mapping_studio", lens: "treatment", subs: {}, lenses: [], seq: 1, detail: "", ready: true, extra: {} };
host.bundle = { screens: CONTENT.screens, global_suggest: CONTENT.global_suggest || [], chrome: CONTENT.chrome,
                stations: CONTENT.stations || [], guide: true };
host.state.ready = true;
host.state.open = true;
host.state.screen = "treatment";
await host._loadGuide();

function press(kind, extras = {}) {
    const el = { dataset: { act: kind, ...extras }, closest: () => null };
    host.onClick({ target: { closest: (sel) => sel === "[data-act]" ? el : null }, preventDefault: noop });
}

check(String(host.localGreeting).includes("Hi. How can I help?") && !host.state.turns.length, "clean greeting before any turn");
check(panel.givenName("Nguyễn Văn An", "vi") === "An" && panel.givenName("Ash Smith", "en") === "Ash", "given names follow local order");

for (const key of ["questions", "gcard", "gfields", "gnow", "practise"]) {
    const other = host.state.panel;
    press("c-panel", { panelOpen: key });
    check(host.state.panel === key && !!host.windowPanelBody, `${key} replaces ${other || "the closed panel"}`);
    check(String(host.windowTools).includes(`data-panel-open="${key}" aria-expanded="true"`), `${key} is the selected control`);
}
press("c-panel", { panelOpen: "practise" });
check(!host.state.panel, "pressing the same panel button closes it");
press("c-panel", { panelOpen: "questions" });
press("c-panel-close");
check(!host.state.panel, "the close control dismisses the panel");
press("c-panel", { panelOpen: "questions" });
host._onKey({ key: "Escape", target: { tagName: "DIV" }, stopPropagation: noop, preventDefault: noop });
check(!host.state.panel && host.state.open, "Escape dismisses the panel and keeps the window open");
host.state.guide.right_now.items = Array.from({ length: 10 }, () => ({ severity: "warn" }));
check(String(host.windowTools).includes(">9+</b>") && String(host.windowTools).includes("10 waiting"), "large badge is capped visually, named in full");
host.state.guide.right_now.items = [];
check(!String(host.windowTools).includes("<b aria-hidden"), "zero waiting items has no badge");
host.bundle.guide = false;
check(!/data-panel-open="g(?:fields|now)"/.test(String(host.windowTools)), "Fields and To do are hidden with Guide off");
let explained = 0;
host.explainScreen = async () => { explained++; return null; };
press("c-panel", { panelOpen: "gcard" });
await Promise.resolve();
check(explained === 1 && !host.state.panel, "Guide off makes Guide explain the screen");
check(!String(host.windowTools).includes('data-panel-open="past"'), "guide-only tools have no past chats");
host.state.chatChrome.recording = true;
check(host.windowTools === null, "tools hide during recording");
host.state.chatChrome.recording = false;

host.state.turns = [{ id: "hello", kind: "person", text: "First question", screen: "treatment" }];
host.close();
host.openHelper();
check(!host.state.turns.length && String(host.localGreeting).includes("Go back to your last chat"), "guide-only reopen keeps the old turns behind Go back");
await host._goBack();
check(host.state.turns[0].id === "hello", "Go back restores the guide turns");
host._clearConversation();
check(!host.state.turns.length && host.localChatNote === "Chat cleared.", "guide-only Clear opens a fresh stream");
await host._goBack();
check(host.state.turns[0].id === "hello", "a cleared guide turn remains available");
host.state.screen = "payruns";
check(host.state.turns.length === 1, "changing screen alone writes no turn");
await host.ask("A question on the new screen");
check(host.state.turns[1].kind === "context" && host.state.turns[2].kind === "person", "the next question gets the screen divider");

const wait = (ms = 0) => new Promise((resolve) => setTimeout(resolve, ms));
let cancelled = 0;
host._api = { busy: () => false, isRecording: () => true, cancelRecording: () => { cancelled++; } };
press("c-panel", { panelOpen: "questions" });
host.helper.updateChrome({ ...host.state.chatChrome, recording: true });
host._onKey({ key: "Escape", target: { tagName: "DIV" }, stopPropagation: noop, preventDefault: noop });
check(cancelled === 1 && !host.state.panel && host.state.open, "4: starting the mic shuts Questions, so the first Escape cancels the recording");
host.helper.updateChrome({ ...host.state.chatChrome, recording: false });
host._api = null;
host.state.panel = "gcard";
host._lpShow = noop;
host.startPanelLesson("treatment", 0);
check(!host.state.panel, "4: starting a lesson dismisses the open panel");
host.state.lp = null;

let targetReady = false;
let focusCount = 0;
const originalQuery = document.querySelector;
document.querySelector = (selector) => targetReady && (selector.endsWith(".lrn-window-panel") || selector.endsWith("#lrn-window-panel-questions") || selector.includes('data-panel-open="questions"'))
    ? { focus() { focusCount++; } } : null;
press("c-panel", { panelOpen: "questions" });
await wait(5);
targetReady = true;
await wait(55);
check(focusCount === 1, "7: focus moves into the panel even if it takes another redraw");
targetReady = false;
press("c-panel-close");
await wait(5);
targetReady = true;
await wait(55);
check(focusCount === 2, "7: focus returns to the Questions control after a redraw");
document.querySelector = originalQuery;

let deleted;
host._api = { busy: () => false, deleteChat: () => new Promise((resolve) => { deleted = resolve; }) };
host.state.panel = "past";
const deleting = host._deletePast(7);
host.close();
check(!host.state.past.busy, "8: closing during a delete clears the pending flag");
deleted(false);
await deleting;
host.openHelper();
host.state.panel = "questions";
host.state.busy = true;
const rows = [...String(host.windowPanelBody).matchAll(/<button[^>]*data-act="c-(?:suggest|say)"[^>]*>/g)].map((match) => match[0]);
check(rows.length > 0 && rows.every((row) => /\bdisabled\b/.test(row)), "9: every Questions row is disabled while waiting for the answer");
host.state.busy = false;

const words = Object.entries(CONTENT.chrome).filter(([key]) => /^(window|chatCleared|past)/.test(key));
check(words.length >= 30 && words.every(([, pair]) => pair.en && pair.vi && !/\bodoo\b/i.test(pair.en + pair.vi)),
    "all new chrome has clear English and Vietnamese copy");
const content = JSON.stringify(CONTENT);
check(content.includes("The Guide icon above the typing box explains what the screen is for.")
    && !content.includes("The Screen guide button at the top"), "lessons teach the Guide icon");
check(COACH_ACTIONS.has("c-panel") && !COACH_ACTIONS.has("c-earlier"), "only the new history controls remain");
summary();
