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
 *   D8  the rows: grouped, at most 80 a model;
 *   D9  one place to type: the chip routes to the Desk, `other` and ✕ to PayAI.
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
const REAL = ["@pb_learn/engine/runtime", "@pb_payai_desk/js/desk_words"];
const { esc } = await load("@pb_learn/engine/runtime", REAL);
const { DeskCase, readAnswer } = await load("@pb_payai_desk/js/desk_case", REAL);
const { deskCardHTML } = await load("@pb_payai_desk/js/desk_cards", REAL);
const { WORDS, say } = await load("@pb_payai_desk/js/desk_words", REAL);
const { isCreated } = await load("@pb_payai_desk/js/desk_ticket", REAL);
const { rowsByModel } = await load("@pb_payai_desk/js/desk_rows", REAL);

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
        rpc_case: { ok: true, subject: { title: "Overtime" }, question: "Why is this stuck?",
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
    const html = (card, lang = "en") => deskCardHTML(card, { lang, busy: desk.state.busy, live: (c) => desk.live(c) });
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
check(html.includes("Ticket DEMO-9 created. You will see the reply in Helpdesk.") && keys(html).join() === "helpdesk" && !solid(html), "the confirmation, with Open Helpdesk");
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
const many = Array.from({ length: 100 }, (_, i) => ({ model: "a", id: i }));
const by = rowsByModel([...many, { model: "a", id: 3 }, { model: "b", id: 1 }]);
check(by.a.length === 80 && !by.a.includes(0) && by.b.join() === "1", "80 a model, no repeats, no unsaved row");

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

summary();

function runtimeText(key) {
    return esc(say(key, "en"));
}
