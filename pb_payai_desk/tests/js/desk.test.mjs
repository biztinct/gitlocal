/**
 * PAYAI DESK P3 — the Desk's own memory, its cards and its words.
 *
 *   D1  the switch: remembered, off by default, nothing asked when not allowed;
 *   D2  a press: two pictures, at most three questions, one case at a time;
 *   D3  every state of an answer, and which buttons it carries;
 *   D4  owner rule D7: a `setup` answer that illegally carries a fix loses it;
 *   D5  the ticket: what goes with it, who may say it is made, never twice;
 *   D6  "Yes" / "No" in order; ✕ and a new row end a case, also mid-question;
 *   D7  the words: two languages, no brand, no emoji, no promise of a fix;
 *   D8  the rows: every loaded row gets its dot, 80 a question;
 *   D9  one place to type: the chip routes to the Desk, `other` and ✕ to PayAI;
 *   D10 owner decision D10: with a record open PayAI never explains a set-up change
 *       or points to a settings screen; the person gets the way to a ticket;
 *   D11 one solid "Raise a ticket"; a record remembers its ticket;
 *   D12 the drawer's own stream, for people without PayAI's chat.
 *
 * Run: node pb_payai_desk/tests/js/desk.test.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { check, load, summary, ROOT } from "../../../pb_learn/tests/js/harness.mjs";

globalThis.odoo = { debug: "" };
globalThis.localStorage = { getItem: () => null, setItem: () => {} };
globalThis.document = { querySelector: () => null, querySelectorAll: () => [], documentElement: {} };
globalThis.window = { addEventListener() {}, removeEventListener() {}, matchMedia: () => ({ matches: false }) };
const REAL = ["@pb_learn/engine/runtime", "@pb_payai_desk/js/desk_words", "@pb_payai_desk/js/desk_guard"];
const { esc } = await load("@pb_learn/engine/runtime", REAL);
const { DeskCase, readAnswer } = await load("@pb_payai_desk/js/desk_case", REAL);
const { deskCardHTML } = await load("@pb_payai_desk/js/desk_cards", REAL);
const { WORDS, say } = await load("@pb_payai_desk/js/desk_words", REAL);
const guard = await load("@pb_payai_desk/js/desk_guard", REAL);
const { judge } = guard;
const { isCreated } = await load("@pb_payai_desk/js/desk_ticket", REAL);
const { DeskRows, batches, rowsByModel } = await load("@pb_payai_desk/js/desk_rows", REAL);

const LOOK = { ok: true, case_id: 7, subject: { title: "Overtime <b>", facts_line: "2 hours" }, used: 3, limit: 100,
               questions: ["Why is this stuck?", "Who is this waiting for?", "How long?", "A fourth?"] };
const ANSWER = { state: "answer", headline: "It waits for DEMO Lead.", checks: ["Read this request", "Read who is asked"],
                 facts: [{ label: "Waiting for", value: "DEMO Lead" }], used: 4, limit: 100 };
const SETUP = { state: "setup", headline: "Nobody can decide the next step yet.", checks: ["Read this request"] };

function make(replies = {}, over = {}) {
    const calls = [];
    const memory = over.memory || {};
    const forms = [];
    const dropped = [];
    const given = Object.assign({
        rpc_status: { enabled: true, subjects: ["biz.approval.request"], used: 0, limit: 100 },
        rpc_look: LOOK, rpc_ask: ANSWER, rpc_step: { ok: true },
        rpc_case: { ok: true, subject: { model: "biz.approval.request", id: 5, title: "Overtime" }, question: "Why is this stuck?",
                    lines: [{ question: "Why is this stuck?", headline: SETUP.headline }] },
    }, replies);
    const desk = new DeskCase(Object.assign({
        state: {},
        call: async (method, args) => {
            calls.push([method, ...args]);
            const got = given[method];
            const out = typeof got === "function" ? await got(...args) : got;
            if (out instanceof Error) { throw out; }
            return out;
        },
        store: { get: (k) => (k in memory ? memory[k] : null), set: (k, v) => { memory[k] = v; } },
        take: async () => [{ key: "picRecord", blob: "R" }, { key: "picScreen", blob: "S" }],
        path: () => ["Payobook", "Approvals"], words: (key) => say(key, "en"),
        rights: async () => ({ raiseTicket: true, company: 1 }),
        openForm: (args) => { forms.push(args); return true; },
        wait: async () => {}, still: () => false,
        links: { make: (blob) => `blob:${blob}`, drop: (url) => dropped.push(url) },
    }, over));
    const shown = [];
    desk.view = { show: (card) => shown.push(card) };
    const html = (card, lang = "en") => deskCardHTML(card, desk.ui(lang));
    return { desk, calls, forms, shown, memory, dropped, html, given };
}
const opened = async (replies, over) => {
    const it = make(replies, over);
    await it.desk.start();
    it.desk.switchTo(true);
    await it.desk.look("biz.approval.request", 5, "row");
    return it;
};
const asked = async (replies, over) => {
    const it = await opened(replies, over);
    it.card = it.desk.newAsk("Why is this stuck?");
    it.came = await it.desk.runAsk(it.card);
    return it;
};
const keys = (html) => [...html.matchAll(/data-key="([\w-]+)"/g)].map((m) => m[1]);
const solid = (html) => (html.match(/lrn-btn sm pri/g) || []).length;

console.log("D1 the switch");
let it = make();
await it.desk.start();
check(it.desk.state.enabled && !it.desk.state.on && it.calls.length === 1, "off until switched on; one question to the server");
await it.desk.look("biz.approval.request", 5, "row");
check(it.calls.length === 1 && !it.shown.length, "off: a press asks nothing and opens nothing");
it.desk.switchTo(true);
check(it.memory.on === "1" && it.desk.state.hint === "hintRow", "on: remembered, with the first-time tip");
it.desk.switchTo(false);
it.desk.switchTo(true);
check(!it.desk.state.hint, "the tip is shown once");
it.desk.switchTo(true, () => "");
check(it.desk.state.hint === "hintNone", "nothing to ask about here: it says so");
it.desk.switchTo(true, () => "form");
check(it.desk.state.hint === "hintForm", "a form: it says where to ask");
let again = make({}, { memory: it.memory });
await again.desk.start();
check(again.desk.state.on, "a reload keeps it on");
again = make({ rpc_status: { enabled: false } }, { memory: { on: "1" } });
await again.desk.start();
again.desk.switchTo(true);
check(!again.desk.state.enabled && !again.desk.state.on, "not enabled in the settings: never on, whatever was remembered");
again = make({ rpc_status: new Error("no") }, { memory: { on: "1" } });
await again.desk.start();
check(!again.desk.state.enabled && !again.desk.state.on, "not for this person: never on");

console.log("D2 a press");
let cases = 6;
it = await opened({ rpc_look: () => Object.assign({}, LOOK, { case_id: ++cases }) });
let card = it.shown[0];
let html = it.html(card);
check(it.desk.pictures.length === 2 && html.includes('src="blob:R"'), "two pictures, the record's on the card");
check(card.questions.length === 3 && keys(html).filter((k) => k === "ask").length === 3, "at most three questions");
check(html.includes("Overtime &lt;b&gt;") && !html.includes("Overtime <b>"), "values are escaped");
check(it.desk.state.case.id === 7 && it.desk.state.used === 3 && it.desk.state.looking === "", "the case is open, the count is read");
await it.desk.look("biz.approval.request", 6, "row2");
check(it.shown.length === 2 && it.dropped.includes("blob:R") && keys(it.html(card)).length === 0 && it.html(card).includes("Looked at:"),
      "a second row ends the first: its card stays, without buttons or picture");
await it.desk.look("hr.employee", 6, "x");
check(it.shown.length === 2, "a record the Desk does not know: nothing");
it = await opened({}, { take: async () => [] });
check(it.desk.state.case && !it.html(it.shown[0]).includes("<img"), "no picture is no reason to stop");
for (const state of ["no_access", "gone", "unknown"]) {
    it = await opened({ rpc_look: { ok: false, state, text: "" } });
    html = it.html(it.shown[0]);
    check(!it.desk.state.case && !solid(html) && html.includes(say("wayOn", "en")) && html.includes(say({ no_access: "noAccess" }[state] || state, "en")),
          `${state}: one line and a way on, no case`);
}
it = await opened({ rpc_look: new Error("net") });
check(keys(it.html(it.shown[0])).join() === "look-again", "a failure: Try again");

console.log("D3 the answers");
it = await asked();
html = it.html(it.card);
check(it.came === "answer" && !solid(html) && keys(html).join() === "facts,yes,no", "answer: the fold, Yes, No, nothing solid", keys(html).join());
check(html.includes('aria-expanded="false"') && html.includes(" hidden>") && html.includes("What I found (1)"), "the fold starts closed");
it.desk.toggleFacts(it.card);
check(it.html(it.card).includes('aria-expanded="true"') && !it.html(it.card).includes(" hidden>"), "… and opens");
it = await asked({ rpc_ask: SETUP });
html = it.html(it.card);
check(it.came === "setup" && solid(html) === 1 && keys(html).join() === "ticket,later" && html.includes(SETUP.headline) && html.includes(say("setup", "en")),
      "setup: the reason, the second line, ONE solid button", keys(html).join());
it.desk.notNow(it.card);
check(!solid(it.html(it.card)) && keys(it.html(it.card)).join() === "ticket", "Not now: a quiet way stays");
it = await asked({ rpc_ask: { state: "unsure", headline: "x", checks: [] } });
check(solid(it.html(it.card)) === 1 && it.html(it.card).includes(say("unsure", "en")), "unsure: says so, offers a ticket");
it = await asked({ rpc_ask: { state: "other", headline: "", checks: ["Read this request"] } });
check(it.came === "other" && it.html(it.card) === "" && it.desk.state.case, "other: the Desk draws nothing, the case stays");
html = it.html(it.desk.newStuck(7));
check(!solid(html) && keys(html).join() === "ticket" && html.includes("Still stuck?"), "… and one quiet line under PayAI's answer");
for (const state of ["no_access", "gone"]) {
    it = await asked({ rpc_ask: { state, headline: "Not for you.", checks: [] } });
    check(!it.desk.state.case && it.html(it.card).includes("Not for you.") && !keys(it.html(it.card)).length, `${state}: the server's line, the case ends`);
}
it = await asked({ rpc_ask: Object.assign({ limit_hit: true }, SETUP) });
check(it.html(it.card).includes(runtimeText("limitHit")), "limit reached: one quiet line");
it = await asked({ rpc_ask: new Error("net") });
check(it.came === "error" && keys(it.html(it.card)).join() === "retry" && !it.desk.state.busy, "an error: Try again");
it.given.rpc_ask = ANSWER;
check(await it.desk.runAsk(it.card) === "answer", "… and it can be asked again");
const seen = [];
it = await opened();
card = it.desk.newAsk("Why?");
await it.desk.runAsk(card, () => seen.push(card.stage + card.ticked));
check(seen.join() === "reading0,ticking1,ticking2,done2", "the checks tick one by one", seen.join());

console.log("D4 owner rule D7");
const illegal = Object.assign({}, SETUP, { fix_steps: ["SECRETFIX open Settings"], facts: [{ label: "SECRETFIX", value: "SECRETFIX" }],
                                           doors: ["SECRETFIX"], findings: ["SECRETFIX"], fix: "SECRETFIX" });
it = await asked({ rpc_ask: illegal });
const everything = () => JSON.stringify([it.desk.state, [...it.desk.cards.values()], it.memory, it.desk.pictures]);
check(it.came === "setup" && !it.html(it.card).includes("SECRETFIX") && !it.html(it.card, "vi").includes("SECRETFIX"), "not on the card, in either language");
check(!everything().includes("SECRETFIX"), "not in the state, not in the browser's memory");
await it.desk.openTicket(it.card);
check(!JSON.stringify(it.forms[0].prefill).includes("SECRETFIX"), "not in the ticket form");
check(Object.keys(readAnswer(illegal)).join() === "state,headline,checks,limitHit,facts" && !readAnswer(illegal).facts.length, "only five known keys are kept");
check(readAnswer({ state: "fix", headline: "SECRETFIX" }) === null, "an unknown kind of answer is an error, not a card");

console.log("D5 the ticket");
it = await asked({ rpc_ask: SETUP });
await it.desk.openTicket(it.card);
const form = it.forms[0];
check(form.prefill.text === "Why is this stuck?" && form.prefill.payai.found === SETUP.headline && form.prefill.payai.case_id === 7
      && form.prefill.payai.record === "Overtime" && form.prefill.payai.tried.length === 0, "the question, the reason, the record");
check(form.prefill.payai.conversation.map((l) => l.who).join() === "user,payai", "the conversation");
check(form.prefill.pictures.map((p) => p.label).join() === "The record,The whole screen" && form.prefill.pictures[0].note === "Payobook › Approvals", "the two pictures");
check(it.desk.live(it.card) && it.html(it.card).includes("Raise a ticket"), "closing the form without sending: the case goes on");
await form.onCreated({ reference: "DEMO-9", reply: false });
check(it.calls.some((c) => c.join() === "rpc_step,7,ticket,DEMO-9"), "the reference is kept with the case");
check(!it.desk.state.case && !keys(it.html(it.card)).includes("ticket"), "every Raise a ticket of that case is gone");
html = it.html(it.shown[it.shown.length - 1]);
check(html.includes("Ticket #DEMO-9 created. You will see the reply in Helpdesk.") && keys(html).join() === "helpdesk" && !solid(html), "the confirmation, with Open Helpdesk");
const before = it.calls.length;
await it.desk.openTicket(it.card);
check(it.forms.length === 1 && it.calls.length === before, "no second ticket for that case");
it = await asked({ rpc_ask: SETUP });
await Promise.all([it.desk.openTicket(it.card), it.desk.openTicket(it.card)]);
check(it.forms.length === 1, "two quick presses: one form");
it = await asked({ rpc_ask: SETUP }, { rights: async () => { throw new Error("down"); } });
await it.desk.openTicket(it.card);
check(it.html(it.card).includes(say("ticketFailed", "en")) && keys(it.html(it.card)).join() === "ticket", "Helpdesk down: it says so, with a Retry");
it = await asked({ rpc_ask: SETUP }, { rights: async () => ({ raiseTicket: false }) });
await it.desk.openTicket(it.card);
check(it.html(it.card).includes(say("ticketDenied", "en")) && !it.forms.length, "may not raise tickets: it says so");
const win = {};
const news = (over) => Object.assign({ origin: "https://a", source: win, data: { type: "pb-desk-created", case_id: 7, reference: "9" } }, over);
const frame = { contentWindow: win };
check(isCreated(news(), frame, 7, "https://a"), "the form's own news is believed");
check(!isCreated(news({ origin: "https://b" }), frame, 7, "https://a"), "another origin is not");
check(!isCreated(news({ source: {} }), frame, 7, "https://a"), "another frame is not");
check(!isCreated(news(), null, 7, "https://a") && !isCreated(news({ source: undefined }), {}, 7, "https://a"), "no form open: nothing is");
check(!isCreated(news(), frame, 8, "https://a") && !isCreated(news({ data: { type: "x" } }), frame, 7, "https://a"), "another case or message is not");

console.log("D6 what they said, and the end of a case");
it = await asked();
await it.desk.helped(it.card, false);
html = it.html(it.card);
check(solid(html) === 1 && html.includes(say("offer", "en")) && it.desk.state.case, "No: the ticket offer, the case stays");
const next = it.desk.newAsk("And this?");
await it.desk.runAsk(next);
await it.desk.helped(next, true);
await it.desk.helped(next, false);
check(it.calls.filter((c) => c[0] === "rpc_step").map((c) => c[2]).join() === "unsolved,solved", "both are recorded in order, once");
check(!it.desk.state.case && it.html(next).includes("Glad that helped.") && !solid(it.html(it.card)), "Yes: the case ends, nothing left to press");
let give;
it = await opened({ rpc_ask: () => new Promise((ok) => { give = ok; }) });
card = it.desk.newAsk("Why?");
const running = it.desk.runAsk(card);
it.desk.end();
give(ANSWER);
check(await running === "stopped" && it.html(card).includes(say("stopped", "en")) && !it.html(card).includes(ANSWER.headline) && !it.desk.state.busy,
      "✕ while reading: no late answer");
check(!it.desk.pictures.length && it.dropped.length === 1, "the pictures are let go");
it.desk.switchTo(false);
check(it.memory.on === "0" && !it.desk.state.case, "off: remembered, no case");

console.log("D7 the words");
const emoji = /[\u{1F000}-\u{1FAFF}\u2600-\u27BF]/u;
const holes = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
for (const [key, pair] of Object.entries(WORDS)) {
    const both = `${pair.en}\n${pair.vi}`;
    if (!pair.en || !pair.vi || holes(pair.en) !== holes(pair.vi) || /odoo/i.test(both) || emoji.test(both) || /\bfix|settings/i.test(pair.en)) {
        check(false, `${key}: two languages, same holes, no brand, no emoji, no fix`, both);
    }
}
check(Object.keys(WORDS).length > 40, "every pair is complete and clean");
const src = path.join(ROOT, "pb_payai_desk", "static", "src");
const js = fs.readdirSync(path.join(src, "js")).map((f) => fs.readFileSync(path.join(src, "js", f), "utf-8")).join("\n");
const xml = fs.readFileSync(path.join(src, "xml", "desk.xml"), "utf-8");
const used = [...(js + xml).matchAll(/(?:\bt|say|words)\((?:'|")(\w+)(?:'|")/g)].map((m) => m[1]);
check(used.length > 20 && used.every((k) => k in WORDS), "every word that is used exists", used.filter((k) => !(k in WORDS)).join());
check(!/odoo/i.test(xml) && !/>[A-Za-z][^<{]*</.test(xml.replace(/<!--[\s\S]*?-->/g, "").replace(/<attribute[\s\S]*?<\/attribute>/g, "")), "no loose text in the templates");
const cardsSrc = fs.readFileSync(path.join(src, "js", "desk_cards.js"), "utf-8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*/g, "");
check(!/\} [^`]*`/.test((cardsSrc.match(/`[^`]*`/g) || []).filter((t) => /\} (?=[\w$])/.test(t)).join("")), "no space after a brace in a template (the minifier eats it)");

console.log("D8 the rows");
const many = Array.from({ length: 200 }, (_, i) => ({ model: "a", id: i }));
const by = rowsByModel([...many, { model: "a", id: 3 }, { model: "b", id: 1 }]);
check(by.a.length === 199 && !by.a.includes(0) && by.b.join() === "1", "every row, no repeats, no unsaved row");
check(batches(by.a).map((some) => some.length).join() === "80,80,39", "80 at a time");
const spots = [];
const drawn = [];
const rows = new DeskRows({ spot: async (model, ids) => { spots.push(ids); return ids.includes(150) ? { 150: "Stuck." } : {}; } });
rows._drawDots = (model, notes) => drawn.push(notes[150] || "");
rows._dots(many.slice(1));
const settle = () => new Promise((resolve) => setTimeout(resolve, 5));
await settle();
check(spots.length === 3 && spots.every((ids) => ids.length <= 80) && new Set(spots.flat()).size === 199 && drawn.at(-1) === "Stuck.",
      "every loaded row is asked about, past the first 80", spots.map((ids) => ids.length).join());
rows._dots([...many.slice(1), { model: "a", id: 777 }]);
await settle();
check(spots.length === 4 && spots[3].join() === "777", "a longer list asks only about its new rows");

console.log("D9 one place to type");
const pb = globalThis.__pb;
await load("@pb_payai_desk/js/desk_chat", REAL);
const { target, obj } = pb.patches.find((p) => "submitComposer" in p.obj);
const talk = async (replies, { open = true, answering = false } = {}) => {
    const one = open ? await opened(replies) : make(replies);
    const log = [];
    pb.services.payai_desk = one.desk;
    Object.assign(target, { setup() {}, async submitComposer() { log.push("normal"); }, _makeApi: () => ({}) });
    Object.defineProperty(target, "placeholder", { configurable: true, get: () => "normal box" });
    Object.defineProperty(target, "suggestRow", { configurable: true, get: () => "row" });
    const quiet = Object.fromEntries(["_takeSpoken", "_resizeBox", "_dropKeptAudio", "_stopSpeaking", "_collapseContext", "_scrollToBottom", "speak"].map((k) => [k, () => false]));
    const chat = Object.assign(Object.create(obj), quiet, {
        props: { helper: true, lang: "en" }, state: { inputText: "Why is this stuck?", messages: [], isLoading: false },
        _bypassRouter: () => answering, _route: async (text) => { log.push(`route:${text}`); return { do: 1 }; },
        _dispatch: async (text, route) => { log.push(`dispatch:${text}:${Boolean(route)}`); },
        _marker: async (kind, key) => { log.push(`marker:${key}`); },
        _pushMessage: (m) => chat.state.messages.push(Object.assign({ id: `u${chat.state.messages.length}` }, m)),
        _pushHelper: (m) => { const turn = Object.assign({ id: `h${chat.state.messages.length}` }, m); chat.state.messages.push(turn); return turn; },
    });
    chat.setup();
    await chat.submitComposer();
    return { chat, log, one, kinds: chat.state.messages.map((m) => m.kind || m.role).join() };
};
let t = await talk({}, { open: false });
check(t.log.join() === "normal" && !t.one.calls.length && t.chat.placeholder === "normal box" && t.chat.suggestRow === "row", "no case: PayAI as before");
t = await talk();
check(!t.log.includes("normal") && t.kinds === "user,desk" && t.log.join() === "marker:deskAsked" && t.chat.placeholder === say("placeholder", "en") && t.chat.suggestRow === null,
      "a case is open: the Desk answers, PayAI's router is not asked", t.log.join());
t = await talk({ rpc_ask: { state: "other", headline: "", checks: [] } });
check(t.log.join() === "route:Why is this stuck?,dispatch:Why is this stuck?:true" && t.kinds === "user,desk" && t.one.desk.state.case && !t.chat.state.isLoading,
      "other: the same words go PayAI's way, once; the chip stays", t.log.join());
t.one.desk.end();
t.chat.state.inputText = "open the pay runs board";
await t.chat.submitComposer();
check(t.log[t.log.length - 1] === "normal", "after ✕: PayAI again");
t = await talk({}, { answering: true });
check(t.log.join() === "normal", "an answer to PayAI's own question is not taken by the Desk");

console.log("D10 no set-up in PayAI's answers while a record is open");
const content = JSON.parse(fs.readFileSync(path.join(ROOT, "pb_learn", "static", "content", "learn_content.json"), "utf-8"));
const anchors = JSON.parse(fs.readFileSync(path.join(ROOT, "pb_learn", "static", "src", "anchors.json"), "utf-8")).product;
const SETUP_SCREENS = ["formula", "structures", "statutory", "integrations", "blueprint", "blueprint_rules", "mapping", "mapping_sheet",
    "treatment", "matrix", "matrix_builder", "records", "schemes", "hiringsetup", "hiringcareers", "leavesetup", "formbuilder", "reportbuilder",
    "excellayout", "reportpdf", "docstudio", "docdesigner", "offerletters", "contractdocs", "access", "hub_settings", "hub_settings_first",
    "hub_mapping"];
const lesson = (key, over) => ({ kind: "guide", answer: Object.assign({ matched: true, source_kind: "intent" }, content.intents.find((i) => i.key === key), over) });
const known = new Set(content.intents.map((i) => i.key));
check([...guard.LESSONS].every((k) => known.has(k)), "every lesson on the list exists", [...guard.LESSONS].filter((k) => !known.has(k)).join());
check([...guard.WALKS].every((k) => content.scenarios.some((s) => s.key === k && !s.screens.some((x) => SETUP_SCREENS.includes(x) && k !== "sc_welcome"))),
      "no walkthrough on the list plays on a set-up screen");
check(!SETUP_SCREENS.some((k) => guard.SCREENS.has(k)) && [...guard.SCREENS].every((k) => content.screens.some((s) => s.key === k)), "no set-up screen on the list of screens");
const leaks = Object.entries(anchors).filter(([name, a]) => [].concat(a.screen).some((x) => SETUP_SCREENS.includes(x)) && guard.everydayTarget(name));
check(!leaks.length, "no control of a set-up screen may be pointed at", leaks.map((x) => x[0]).join());
const texts = (v) => (typeof v === "string" ? [v] : v && typeof v === "object" ? Object.values(v).flatMap(texts) : []);
const shownLessons = [...guard.LESSONS].map((k) => [k, judge(lesson(k))]).filter(([k]) => !["whatnext", "whatpage"].includes(k));
check(shownLessons.every(([, v]) => v.turn), "every everyday lesson still has something to say", shownLessons.filter(([, v]) => v.refuse).map(([k]) => k).join());
const said = shownLessons.flatMap(([k, v]) => texts([v.turn.answer.blocks.map((b) => [b.body, b.steps.map((s) => s.text)]), v.turn.answer.simpler]).map((x) => [k, guard.fold(x)]));
const named = said.filter(([, x]) => /approval matrix|\bsettings?\b|ma tran phe duyet|cai dat|set-? ?up/.test(x));
check(!named.length, "… and none of it names a settings screen", named.map(([k]) => k).join());
check([...known].filter((k) => !guard.LESSONS.has(k)).every((k) => judge(lesson(k)).refuse === "setup"), "every other lesson is held back, a new one too");
for (const key of ["changeroute", "delegate", "leavewho", "stuckwaiting", "hiringsetup"]) {
    check(judge(lesson(key)).refuse === "setup", `${key}: a ticket instead`);
}
check(judge(lesson("approve", { try: "sc_matrix", watch: "sc_access", show_me: ["am-table", "ai-approve"], guide_door: true })).turn.answer.show_me.join() === "ai-approve"
      && !judge(lesson("approve", { try: "sc_matrix" })).turn.answer.try, "a Practise or Show me inside settings goes");
check(judge({ kind: "guide", answer: { matched: true, key: "screen:matrix", source_kind: "screen", blocks: [{ kind: "p", body: "x" }] } }).refuse === "setup"
      && judge({ kind: "guide", answer: { matched: true, key: "screen:approvals", source_kind: "screen", blocks: [{ kind: "p", body: "What waits for you." }] } }).turn,
      "Explain this screen: a settings screen is held back, the inbox is not");
check(judge({ kind: "guide", answer: { matched: true, source_kind: "composed", key: "composed", blocks: [{ kind: "p", body: "Press Approve." }] } }).refuse === "unsure", "a lesson a model wrote is never shown");
check(judge({ kind: "practice", practice: { key: "sc_leavesetup" } }).refuse && judge({ kind: "practice", practice: { key: "sc_payrun" } }).turn, "practice: everyday only");
check(judge({ kind: "choose", choices: [{ route: "guide", key: "delegate" }, { route: "payai", text: "x" }] }).refuse === "setup", "a choice that leads to set-up is no choice");
const reply = (over) => judge(Object.assign({ role: "assistant", content: "It waits for DEMO Lead.", intent: "payroll_data" }, over), () => null);
check(reply().turn && reply({ intent: "payroll_knowledge" }).refuse === "unsure" && reply({ intent: "onboarding" }).refuse === "unsure" && reply({ intent: "brand-new" }).refuse === "unsure",
      "PayAI's own words: figures only");
check(reply({ intent: "error" }).refuse === "failed" && reply({ intent: "" }).refuse === "failed", "no answer came: that is said, not called set-up");
for (const words of ["Open Settings, then Approval Matrix.", "Go to **Access & delegation**.", "Choose a manager on the employee's record.", "Ask an administrator to link her login.",
    "This person has no manager.", "Change the approval path so HR decides.", "Mở Cài đặt › Ma trận phê duyệt.", "Hãy chọn người quản lý trên hồ sơ nhân viên.", "Nhờ quản trị viên cấp quyền.",
    "You can set the approval path up in a minute."]) {
    check(reply({ content: words }).refuse === "setup", `held back: ${words}`);
}
const cardOf = (act) => reply({ intent: "command", card: { kind: "open", title: "Here", actions: [act] } });
check(cardOf({ id: "door", door_id: "x", hub: { tag: "pb_settings_hub" } }).refuse === "setup" && cardOf({ id: "door", door_id: "nobody_knows" }).refuse === "setup"
      && cardOf({ id: "door", door_id: "a", hub: { tag: "pb_workforce", lens: "policies" } }).refuse === "setup" && cardOf({ id: "learn", scenario: "sc_access" }).refuse === "setup"
      && cardOf({ id: "door", door_id: "a", hub: { xmlid: "pb_payhub.action_pb_pay_hub", lens: "runs" } }).turn, "PayAI's cards: only known everyday doors open");
for (const q of ["How do I approve a request?", "How do I apply for leave?", "Làm sao để xin nghỉ phép?", "Làm thế nào để duyệt đơn này?"]) {
    check(!guard.tellsSetup(q), `an everyday question: ${q}`);
}
const other = { rpc_ask: { state: "other", headline: "", checks: [] } };
const handed = async (route, send) => {
    const one = await opened(other);
    const log = [];
    pb.services.payai_desk = one.desk;
    const chat = Object.create(obj);
    // The chat itself, as it stands under the Desk (ai_insight_chat.js).
    Object.assign(target, {
        setup() {}, async submitComposer() { log.push("normal"); }, _makeApi: () => ({}), speak: (text) => log.push(`speak:${text}`),
        _marker: async (kind, key) => { log.push(`marker:${kind}:${key}`); },
        _pushMessage(m) { m.id = `m${this.state.messages.length}`; this.state.messages.push(m); return m; },
        async _dispatch(text, r) {
            if (r.route === "payai") {
                log.push("asked");
                const turn = this._pushMessage(Object.assign({ role: "assistant" }, send));
                this.speak(send.content, turn && turn.id);
            } else {
                this._pushHelper({ kind: r.route, answer: r.answer });
                await this._marker("guide", r.answer.key);
            }
        },
    });
    const quiet = Object.fromEntries(["_takeSpoken", "_resizeBox", "_dropKeptAudio", "_stopSpeaking", "_collapseContext", "_scrollToBottom"].map((k) => [k, () => false]));
    Object.assign(chat, quiet, {
        props: { helper: true, lang: "en" }, state: { inputText: "What now?", messages: [], isLoading: false, ttsOn: true },
        _bypassRouter: () => false, _route: async () => route, _pushHelper(m) { return this._pushMessage(Object.assign({ role: "assistant" }, m)); },
        _fallbackAnswer: async (key) => { log.push(`lesson:${key}`); chat._pushHelper(lesson(key)); return true; },
    });
    chat.setup();
    if (route.ask) { chat.state.inputText = route.ask; }
    await chat.submitComposer();
    const last = chat.state.messages.at(-1);
    return { chat, one, log, last, kinds: chat.state.messages.map((m) => m.kind || m.role).join(), html: last.kind === "desk" ? one.html(one.desk.card(last.card)) : "" };
};
let h = await handed({ route: "guide", answer: lesson("changeroute").answer });
check(h.kinds === "user,desk" && h.html.includes(say("setup", "en")) && keys(h.html).join() === "ticket,later" && solid(h.html) === 1,
      "a set-up lesson: one quiet card, Raise a ticket and Not now", h.kinds + keys(h.html).join());
check(!JSON.stringify(h.chat.state.messages).includes("Matrix") && h.log.includes("marker:note:deskAsked") && h.log.includes(`speak:${say("setup", "en")}`)
      && !h.log.some((x) => /guide|Matrix/.test(x)),
      "… not kept, not read aloud, not named in the conversation", h.log.join());
check(h.one.calls.some((c) => c.join() === "rpc_step,7,unsolved,"), "… recorded as not solved");
h.one.given.rpc_case = { ok: true, subject: { title: "Overtime" }, question: "What now?", lines: [{ question: "What now?", headline: "", state: "other" }] };
await h.one.desk.openTicket(h.one.desk.card(h.last.card));
const sent = h.one.forms[0].prefill;
check(sent.text === "What now?" && sent.payai.found === say("setup", "en") && sent.payai.conversation.map((l) => l.text).join("|") === `What now?|${say("setup", "en")}`,
      "… and the ticket carries the question and what they saw", JSON.stringify(sent.payai));
h = await handed({ route: "guide", answer: lesson("approve").answer });
check(h.kinds === "user,guide,desk" && h.html.includes("Still stuck?") && h.log.includes("marker:guide:approve"), "how do I approve a request: the answer, as before", h.kinds);
h = await handed({ route: "payai", ask: "How do I change the approver?" }, { intent: "payroll_data", content: "x" });
check(!h.log.includes("asked") && h.html.includes(say("setup", "en")), "a question about set-up is not even sent to PayAI");
h = await handed({ route: "payai" }, { intent: "payroll_data", content: "Open Settings and choose a manager." });
check(h.log.includes("asked") && h.kinds === "user,desk" && !h.log.some((x) => x.includes("Open Settings")), "PayAI's own set-up advice: not drawn, not read aloud", h.log.join());
h = await handed({ route: "payai", fallback_key: "approve" }, { intent: "onboarding", content: "Press the green button." });
check(h.kinds === "user,guide,desk" && h.log.includes("lesson:approve"), "PayAI's own how-to: the checked lesson instead", h.kinds);
h = await handed({ route: "payai", fallback_key: "delegate" }, { intent: "onboarding", content: "Press the green button." });
check(h.kinds === "user,desk" && h.html.includes(say("unsure", "en")) && solid(h.html) === 1, "… and with no everyday lesson, a ticket");
h = await handed({ route: "payai" }, { intent: "payroll_data", content: "12 people were paid." });
check(h.kinds === "user,assistant,desk" && h.log.includes("speak:12 people were paid."), "an answer with figures is shown", h.kinds);
target._dispatch = async function () { h.one.desk.state.case = { id: 99 }; this._pushHelper(lesson("changeroute")); };
await h.chat._dispatch("What now?", { route: "guide" }, {});
check(h.chat.state.messages.at(-1).kind === "note" && !h.one.desk.refused.length, "another record was opened meanwhile: nothing is put in its ticket");
h.one.desk.end();
h.chat.state.messages = [];
h.chat._pushHelper(lesson("changeroute"));
await h.chat._marker("guide", "changeroute");
check(h.chat.state.messages.length === 1 && h.chat.state.messages[0].answer.blocks.length === lesson("changeroute").answer.blocks.length && h.log.at(-1) === "marker:guide:changeroute",
      "no record open: PayAI answers exactly as before");

console.log("D11 one solid button, and the ticket a record has");
it = await asked({ rpc_ask: SETUP });
const first = it.card;
const second = it.desk.newAsk("And now?");
await it.desk.runAsk(second);
check(!solid(it.html(first)) && keys(it.html(first)).join() === "ticket" && solid(it.html(second)) === 1, "a newer offer: the older one goes quiet, but stays");
it.desk.newStuck(7);
check(!solid(it.html(first)) && !solid(it.html(second)), "under an ordinary answer nothing older is solid");
await it.desk.openTicket(first);
await it.forms[0].onCreated({ reference: "#1", reply: false });
check(it.html(it.shown.at(-1)).includes("Ticket #1 created."), "Ticket #1, once and one way");
it.given.rpc_case = { ok: true, subject: { model: "biz.approval.request", id: 5 }, question: "", lines: [], ticket_ref: "1" };
await it.desk.look("biz.approval.request", 5, "row");
html = it.html(it.shown.at(-1));
check(html.includes("Ticket #1 raised") && html.includes("View ticket") && html.includes("Raise another ticket") && !solid(html), "the same record: its ticket, and a quiet way to another", keys(html).join());
card = it.desk.newAsk("Why?");
await it.desk.runAsk(card);
html = it.html(card);
check(html.includes("Ticket #1 raised") && !solid(html) && keys(html).join() === "helpdesk,ticket", "an answer about it offers no fresh solid button", keys(html).join());
await it.desk.openTicket(card);
check(it.forms.length === 2, "another ticket can still be raised");
again = make({ rpc_case: it.given.rpc_case }, { memory: it.memory });
await again.desk.start();
await again.desk.look("biz.approval.request", 5, "row");
check(again.html(again.shown[0]).includes("Ticket #1 raised"), "after a reload too");
await again.desk.look("biz.approval.request", 6, "row");
check(!again.html(again.shown.at(-1)).includes("Ticket #"), "another record: nothing of it");
again.given.rpc_case = { ok: false };
await again.desk.look("biz.approval.request", 5, "row");
check(!again.html(again.shown.at(-1)).includes("Ticket #"), "the server no longer says so: nor does the card");
it = await opened({ rpc_look: new Error("net") });
check(it.shown[0].el === "row", "the row is kept for Try again");
it.given.rpc_look = LOOK;
await it.desk.look("biz.approval.request", 5, "row");
check(it.shown.every((c) => !c.el), "… and let go after that");

console.log("D12 the drawer's own stream");
const stub = pb.stub;
pb.stub = (spec) => (spec === "@pb_learn/coach/coach" ? { COACH_ACTIONS: new Set(), CoachHost: class { static components = {}; } } : stub(spec));
await load("@pb_payai_desk/js/desk_coach", REAL);
const coach = pb.patches.find((p) => "_fallbackDispatch" in p.obj);
const drawer = async (answer) => {
    const one = await opened(other);
    const log = [];
    pb.services.payai_desk = one.desk;
    Object.assign(coach.target, {
        setup() {}, _pushTurn(turn) { turn.id = `t${this.state.turns.length}`; this.state.turns.push(turn); return turn; },
        async _fallbackDispatch(q, r) { this._pushTurn({ kind: "guide", answer: r.answer }); },
        async startScenario(key) { log.push(`start:${key}`); }, showMe(name) { log.push(`show:${name}`); },
        _onKey() { this.state.open = false; },
    });
    const self = Object.assign(Object.create(coach.obj), { state: { turns: [], open: true }, env: {}, desk: one.desk, _api: null, _findTurn: () => null });
    self.state.turns.push({ id: "p", kind: "person", text: "How?" });
    await self._fallbackDispatch("How?", { route: "guide", answer });
    return { self, one, log, kinds: self.state.turns.map((x) => x.kind).join() };
};
let d = await drawer(lesson("delegate").answer);
check(d.kinds === "person,desk" && d.one.html(d.one.desk.card(d.self.state.turns[1].card)).includes(say("setup", "en")), "a set-up lesson: the card", d.kinds);
await d.self.startScenario("sc_matrix", "watch", "");
d.self.showMe("am-table");
check(!d.log.length && d.kinds === "person,desk" && d.self.state.turns.length === 2, "no walkthrough and no Show me into settings; one card is enough");
await d.self.startScenario("sc_payrun", "watch", "");
d.self.showMe("ai-approve");
check(d.log.join() === "start:sc_payrun,show:ai-approve", "everyday ones go on", d.log.join());
d.one.desk.end();
d.self.showMe("am-table");
check(d.log.at(-1) === "show:am-table", "no record open: as before");
d = await drawer(lesson("approve").answer);
check(d.kinds === "person,guide", "an everyday lesson is shown", d.kinds);
const focused = [];
const button = (name) => ({ focus: () => focused.push(name) });
const query = document.querySelector;
document.querySelector = (what) => (what.includes('data-desk-id="5"') ? button("row") : what === ".pdesk-pill" ? button("switch") : null);
document.activeElement = document.body = {};
d.self._onKey({ key: "Escape" });
await new Promise((resolve) => setTimeout(resolve, 80));
check(focused.join() === "row", "Escape: the keyboard is back on the row's button");
d.one.desk.used = { model: "x", resId: 99 };
d.self.state.open = true;
d.self._onKey({ key: "Escape" });
await new Promise((resolve) => setTimeout(resolve, 80));
check(focused.join() === "row,switch", "… or on the switch when the row is gone");
document.querySelector = query;
const scss = fs.readFileSync(path.join(src, "scss", "desk.scss"), "utf-8");
check(!scss.includes(":has("), "no :has() in the styles");

summary();

function runtimeText(key) {
    return esc(say(key, "en"));
}
