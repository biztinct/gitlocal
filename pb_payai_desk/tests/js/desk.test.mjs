/**
 * PAYAI DESK P3 — the Desk's own memory, its cards and its words.
 *
 *   D1  the switch: remembered, off by default, nothing asked when not allowed;
 *   D2  a press: two pictures, at most five questions, one case at a time;
 *   D3  every state of an answer, and which buttons it carries;
 *   D4  owner rule D7: a `setup` answer that illegally carries a fix loses it;
 *   D5  the ticket: what goes with it, who may say it is made, never twice;
 *   D6  "Yes" / "No" in order; ✕ and a new row end a case, also mid-question;
 *   D7  the words: two languages, no brand, no emoji, no promise of a fix;
 *   D8  the rows: every loaded row gets its dot, 80 a question;
 *   D9  one place to type: with a record open everything asked goes to the Desk;
 *   D10 owner decision D10: with a record open ordinary PayAI is never asked and
 *       nothing is saved; `other` is a checked lesson or the one quiet card;
 *   D11 one solid "Raise a ticket"; the server says which ticket a record has;
 *   D12 the drawer's own stream, for people without PayAI's chat;
 *   D13 a page and a drawer (P7): one button in the header, the picture of the
 *       whole drawer, and PayAI above it only while the Desk is on and PayAI open.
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
const { DeskRows, batches, clearOf, rowsByModel } = await load("@pb_payai_desk/js/desk_rows", REAL);

const LOOK = { ok: true, case_id: 7, subject: { title: "Overtime <b>", facts_line: "2 hours" }, used: 3, limit: 100,
               questions: ["Why is this stuck?", "Who is this waiting for?", "How long?", "A fourth?", "A fifth?", "A sixth?"] };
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
        learn: async (method, args) => {
            calls.push([method, ...args]);
            const out = method === "probe" ? given.probe : given.answer_for;
            if (out instanceof Error) { throw out; }
            return out;
        },
        lang: () => "en",
        store: { get: (k) => (k in memory ? memory[k] : null), set: (k, v) => { memory[k] = v; } },
        take: async () => [{ key: "picRecord", blob: "R", small: "R" }, { key: "picScreen", blob: "S" }],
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

console.log("D1b a ticket about any screen");
it = make();
await it.desk.start();
await it.desk.screenTicket();
check(!it.forms.length, "off: nothing opens");
it.desk.switchTo(true, () => "");
const askedBefore = it.calls.length;
await it.desk.screenTicket();
check(it.forms.length === 1 && it.calls.length === askedBefore && !it.desk.state.case, "the form opens: no case, no AI, nothing counted");
check(it.forms[0].caseId === 0 && !it.forms[0].prefill.payai && it.forms[0].prefill.pictures.length === 2
      && it.forms[0].prefill.pictures[1].note === "Payobook › Approvals", "the pictures and the place go with it");
check(!it.desk.state.hint && it.desk.state.screenTicket === "", "the tip is gone");
it = make({}, { rights: async () => ({ raiseTicket: false }) });
await it.desk.start();
it.desk.switchTo(true, () => "");
await it.desk.screenTicket();
check(!it.forms.length && it.desk.state.screenTicket === "denied", "may not raise tickets: it says so");
it = make({}, { rights: async () => { throw new Error("no"); } });
await it.desk.start();
it.desk.switchTo(true, () => "");
await it.desk.screenTicket();
check(it.desk.state.screenTicket === "failed", "no Helpdesk: it says so, and can be tried again");
it = await opened();
await it.desk.screenTicket();
check(!it.forms.length, "a record is open: its own ticket button is the way");
it = make();
await it.desk.start();
it.desk.switchTo(true);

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
check(card.questions.length === 5 && keys(html).filter((k) => k === "ask").length === 5, "at most five questions; the server decides how many");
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

console.log("D2b the small picture on the card");
const { cardBox } = await load("@pb_payai_desk/js/desk_pictures", [...REAL, "@pb_payai_desk/js/desk_rows"]);
const area = (left, top, width, height) => ({ left, top, right: left + width, bottom: top + height });
const small = (rect, view = 1440) => { const b = cardBox(rect, view, 900); return b && [b.x, b.y, b.width, b.height].join(); };
check(small(area(0, 0, 1020, 96)) === "0,0,460,96", "an expanded drawer: the start of its header, at a size that can be read");
check(small(area(16, 120, 358, 260), 390) === "16,120,358,150", "a page on a phone: the header's own width");
check([area(0, -40, 1020, 96), area(-60, 10, 800, 96), area(0, 880, 1020, 96), area(0, 950, 1020, 96)].every((r) => small(r) === null),
      "a header that is scrolled away, or cut: no small picture");
const strip = (r) => cardBox(r, 390, 900, 8);
check(strip(area(86, 886, 278, 119)) === null && strip(area(86, 700, 278, 119)).height === 119 && strip(area(86, 700, 278, 36)).height === 36,
      "a card that is mostly under the edge: no small picture; a whole card, or a low list row: yes");
it = await opened({}, { take: async () => [{ key: "picRecord", blob: "WHOLE", small: "HEAD" }, { key: "picScreen", blob: "S" }] });
check(it.shown[0].picture === "blob:HEAD" && it.desk._pictures(it.desk.pictures, []).map((p) => p.blob).join() === "WHOLE,S",
      "the card shows the small one, the ticket gets the whole ones");
it = await opened({}, { take: async () => [{ key: "picRecord", blob: "WHOLE", small: null }] });
check(it.shown[0].picture === "" && !it.html(it.shown[0]).includes("pdesk-pic") && it.desk.pictures.length === 1, "none that can be read: no small picture, and the ticket still has the whole one");

console.log("D2c the right record in the copy of the page");
const { twin, covered } = await load("@pb_payai_desk/js/desk_pictures", [...REAL, "@pb_payai_desk/js/desk_rows"]);
const ROW = "[data-desk-model][data-desk-id]";
const WHOLE = "[data-desk-whole]";
/** A mark on the page: a record's row, or a drawer/page around its header. */
const spot = (model, id, inner = null, own = !inner) => ({
    dataset: Object.assign({}, own ? { deskModel: model, deskId: String(id) } : {}, inner ? { deskWhole: "drawer" } : {}),
    matches: (mark) => (mark === WHOLE ? Boolean(inner) : mark === ROW && own),
    querySelector: (mark) => (mark === ROW ? inner && inner[0] || null : null),
});
const sheetOf = (...marks) => ({ querySelectorAll: (mark) => marks.filter((m) => m.matches(mark)) });
const hana = spot("hr.employee", 1), quinn = spot("hr.employee", 2);
const hanaToo = spot("hr.employee", 1), quinnToo = spot("hr.employee", 2);
const HANA = "hr.employee:1", QUINN = "hr.employee:2";
check(twin(quinn, sheetOf(hana, quinn), sheetOf(hanaToo, quinnToo), QUINN) === quinnToo, "the same place and the same record: that one");
check(twin(quinn, sheetOf(hana, quinn), sheetOf(quinnToo, hanaToo), QUINN) === null
      && twin(quinn, sheetOf(hana, quinn), sheetOf(quinnToo), QUINN) === null, "another record there, or the list moved up: none");
check(twin(spot("hr.contract", 2), sheetOf(hana), sheetOf(hanaToo), "hr.contract:2") === null, "not on the page any more: none");
check(twin(hana, sheetOf(hana), sheetOf(spot("hr.contract", 1)), HANA) === null, "the same number of another kind of record: none");
check(twin(quinn, sheetOf(hana, quinn), sheetOf(hanaToo, quinnToo), HANA) === null, "pressed for Hana, and the row is Quinn's by now: none");
check(twin(hana, sheetOf(hana), sheetOf(quinnToo), HANA) === null
      && twin(quinn, sheetOf(quinn), sheetOf(hanaToo), HANA) === null, "… changed only in the copy, or only on the page: none");
check(twin(hana, sheetOf(hana), sheetOf(hanaToo), "") === null && twin(hana, sheetOf(hana), sheetOf(hanaToo)) === null, "no record was pressed: none");
const drawerOf = (id) => spot("", 0, id ? [spot("hr.employee", id)] : [null]);
const open2 = drawerOf(2), copy2 = drawerOf(2);
check(twin(open2, sheetOf(hana, open2), sheetOf(hanaToo, copy2), QUINN) === copy2, "a whole drawer: known by the record in it");
check(twin(open2, sheetOf(open2), sheetOf(drawerOf(1)), QUINN) === null && twin(drawerOf(0), sheetOf(open2), sheetOf(copy2), QUINN) === null
      && twin(open2, sheetOf(open2), sheetOf(copy2), HANA) === null, "… with another record in it: none");
const bare = drawerOf(0);
check(twin(bare, sheetOf(bare), sheetOf(drawerOf(0)), "") === null && twin(bare, sheetOf(bare), sheetOf(drawerOf(0)), ":") === null,
      "… with no record in it: none, though both are the same");
let handed = null;
it = await opened({}, { take: async (...given) => { handed = given; return []; } });
check(handed.length === 3 && `${handed[1]}:${handed[2]}` === `${it.shown[0].model}:${it.shown[0].resId}`, "the camera is told which record was pressed", String(handed));

// what lies over a row: `at(y)` says what a finger would touch there
const inside = {}, around = { contains: () => true }, bar = { contains: () => false };
const cardRow = { contains: (node) => node === inside || node === cardRow };
const under = (at) => ({ elementFromPoint: (x, y) => at(y, x) });
const BOX = { x: 10, y: 100, width: 340, height: 100 };
check(!covered(under(() => inside), cardRow, BOX) && !covered(under(() => around), cardRow, BOX) && !covered(under(() => cardRow), cardRow, BOX),
      "nothing over the row, or only what it stands in: not covered");
check(covered(under((y) => (y < 150 ? bar : inside)), cardRow, BOX), "a search bar over its top half: covered");
check(covered(under((y) => (y > 180 ? bar : inside)), cardRow, BOX), "… or over its foot");
check(!covered(under((y) => (y < 100 || y > 200 ? bar : inside)), cardRow, BOX), "a bar just above or below it: not covered");

console.log("D2d what the quiet card offers");
const MANY = Object.assign({}, LOOK, { questions: ["q1", "q2", "q3", "q4", "q5"], more: ["q6", "q7", ""] });
it = await opened({ rpc_look: MANY });
check(it.shown[0].questions.join() === "q1,q2,q3,q4,q5", "the first card keeps its five");
let quiet = it.desk.refuse("one");
check(quiet.questions.join() === "q6,q7,q1", "first the ones that card had no room for", quiet.questions.join());
let newest = it.desk.refuse("two");
check(newest.questions.join() === "q2,q3,q4" && !quiet.questions.length && !it.html(quiet).includes("I can answer"),
      "a second one in a row: three others, and the buttons are only on the newest", newest.questions.join());
check(it.desk.refuse("three").questions.join() === "q5,q1,q6", "then the ones shown longest ago");
check(it.shown[0].questions.length === 5, "the first card is left as it is");
for (const q of ["q1", "q2", "q3", "q4", "q5", "q6"]) { it.desk.newAsk(q); }
check(it.desk.refuse("four").questions.join() === "q7" && !it.shown[0].questions.length, "nearly all pressed: only what is left");
it.desk.newAsk("q7");
quiet = it.desk.refuse("five");
check(quiet.questions.length === 3 && keys(it.html(quiet)).join() === "ask,ask,ask,ticket,ask-payai", "all pressed: they are offered again");
quiet.was = quiet.questions;
newest = it.desk.refuse("six");
check(newest.questions.length === 3 && !newest.questions.some((q) => quiet.was.includes(q)), "… and again not the same three", newest.questions.join());
it.given.rpc_ask = { state: "unsure", headline: "x", checks: [] };
card = it.desk.newAsk("maybe?");
await it.desk.runAsk(card);
check(card.questions.length === 3 && keys(it.html(card)).join() === "ask,ask,ask,ticket,later" && !newest.questions.length, "an unsure card the same");
await it.desk.look("biz.approval.request", 9, "row9");
check(it.desk.ready.length === 7 && it.desk.ready.every((q) => !q.pressed), "another record starts afresh");
it = await opened({ rpc_look: Object.assign({}, LOOK, { questions: ["only"] }) });
quiet = it.desk.refuse("a");
newest = it.desk.refuse("b");
check(!quiet.questions.length && newest.questions.join() === "only", "one question in all: it stands on the newest card alone");

console.log("D3 the answers");
it = await asked();
html = it.html(it.card);
check(it.came === "answer" && !solid(html) && keys(html).join() === "facts,yes,no,ticket", "answer: the fold, Yes, No, a quiet way to a ticket, nothing solid", keys(html).join());
await it.desk.openTicket(it.card);
check(it.forms.length === 1 && it.card.said === "", "… and that way opens the form without pressing No first");
it.desk.state.case.ticket = "4";
check(keys(it.html(it.card)).join() === "facts,yes,no,helpdesk", "… a record with a ticket: View ticket");
it = await asked({}, { rights: async () => ({ raiseTicket: false }) });
await it.desk.openTicket(it.card);
check(keys(it.html(it.card)).join() === "facts,yes,no" && it.html(it.card).includes(say("ticketDenied", "en")), "… may not raise tickets: it says so");
it = await asked({}, { rights: async () => { throw new Error("no"); } });
await it.desk.openTicket(it.card);
check(keys(it.html(it.card)).join() === "facts,yes,no,ticket" && it.html(it.card).includes(say("ticketFailed", "en")), "… no Helpdesk: Try again");
it = await asked();
html = it.html(it.card);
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
html = it.html(it.card);
check(solid(html) === 1 && html.includes(say("unsure", "en")) && keys(html).join() === "ask,ask,ask,ticket,later", "unsure: says so, three questions it can answer, a ticket", keys(html).join());
it = await asked({ rpc_ask: { state: "other", headline: "", checks: ["Read this request"] } });
check(it.came === "other" && it.html(it.card) === "" && it.desk.state.case, "other: this card draws nothing, the case stays");
html = it.html(it.desk.newStuck(7));
check(!solid(html) && keys(html).join() === "ticket" && html.includes("Still stuck?"), "… and one quiet line under a lesson");
card = it.desk.refuse("How do I add a tax rule?");
html = it.html(card);
check(!solid(html) && keys(html).join() === "ask,ask,ask,ticket,ask-payai" && html.includes(say("onlyThis", "en")) && !html.includes(say("setup", "en")),
      "not about the record: one sentence, two quiet ways on, never \"needs a set-up change\"", keys(html).join());
check(html.includes(say("canAnswer", "en")) && it.html(card, "vi").includes(say("canAnswer", "vi")) && !html.includes("Why is this stuck?")
      && html.includes("Who is this waiting for?") && !html.includes("A fifth?"), "… never a dead end: up to three questions nobody has asked yet, in both languages");
it.desk.newAsk(card.questions[1]);
check(card.questions.length === 2 && !it.html(card).includes("How long?"), "… one that is pressed leaves the card");
for (const [model, words] of [["hr.employee", "canAnswerPerson"], ["hr.contract", "canAnswerContract"], ["hr.leave", "canAnswer"]]) {
    it.desk.state.case.model = model;
    check(it.html(it.desk.refuse("x")).includes(say(words, "en")), `… ${model}: its own words`);
}
it.desk.ready = [];
check(keys(it.html(it.desk.refuse("x"))).join() === "ticket,ask-payai" && !it.html(it.desk.refuse("x")).includes("I can answer"), "… with nothing left to offer: no empty heading");
it.desk.state.case.ticket = "4";
html = it.html(card);
check(!solid(html) && keys(html).join() === "helpdesk,ticket,ask-payai" && html.includes("Ticket #4 raised"), "… a record with a ticket shows it there too");
it.desk.end();
check(!it.desk.ready.length, "… after the case: no question is kept");
check(!keys(it.html(card)).length && it.html(card).includes(say("onlyThis", "en")), "… after the case: the words stay, the buttons go");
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
check(Object.keys(readAnswer(illegal)).join() === "state,headline,checks,limitHit,miss,facts" && !readAnswer(illegal).facts.length, "only six known keys are kept");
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

const at1440 = { view: 1440, width: 52, right: 24 };
const crosses = (columns, at) => columns.some((c) => c.left < 1440 - at && c.right > 1440 - at - 52);
for (const columns of [[], [{ left: 1380, right: 1412 }], [{ left: 1300, right: 1332 }], [{ left: 1380, right: 1412 }, { left: 1310, right: 1342 }]]) {
    const at = clearOf(columns, at1440);
    check(!crosses(columns, at) && (columns.length ? at >= 24 : at === 24), `PayAI's button is in no column of row buttons (${columns.map((c) => c.left).join() || "none"})`, String(at));
}
check(clearOf([{ left: 900, right: 932 }], at1440) === 24, "… and stays in its place when nothing is in the way");

console.log("D9 one place to type");
const pb = globalThis.__pb;
await load("@pb_payai_desk/js/desk_chat", REAL);
const { target, obj } = pb.patches.find((p) => "submitComposer" in p.obj);
const content = JSON.parse(fs.readFileSync(path.join(ROOT, "pb_learn", "static", "content", "learn_content.json"), "utf-8"));
const lesson = (key, over) => ({ kind: "guide", answer: Object.assign({ matched: true, source_kind: "intent" }, content.intents.find((i) => i.key === key), over) });
/** The chat itself, as it stands under the Desk (ai_insight_chat.js, chat_patch.js). */
const talk = async (replies, { open = true, words = "Why is this stuck?", answering = false } = {}) => {
    const one = open ? await opened(replies) : make(replies);
    const log = [];
    pb.services.payai_desk = one.desk;
    Object.assign(target, {
        setup() {}, _makeApi: () => ({}), _ensureSession: async () => true, _chatIsCurrent: () => true, _runAnswer: (run) => run({ visible: () => true, screen: "approvals" }), speak: (text) => log.push(`speak:${text}`),
        async submitComposer() {
            if (this._bypassRouter()) { return this.sendMessage({}); }
            const text = this.state.inputText;
            this.state.inputText = "";
            await this._routeAndDispatch(text, { spoken: false });
        },
        async _routeAndDispatch(text) { this._pushMessage({ role: "user", content: text }); log.push(`route:${text}`); },
        async sendMessage(o) { log.push(`payai:${(o && o.text) || this.state.inputText}`); },
        async _marker(kind, key) { log.push(`marker:${kind}:${key}`); },
        _pushMessage(m) { m.id = `m${this.state.messages.length}`; this.state.messages.push(m); return m; },
        _extraSendKwargs: (o) => (o && o.spoken ? { voice: true } : {}),
    });
    Object.defineProperty(target, "placeholder", { configurable: true, get: () => "normal box" });
    Object.defineProperty(target, "suggestRow", { configurable: true, get: () => "row" });
    const quiet = Object.fromEntries(["_resizeBox", "_dropKeptAudio", "_stopSpeaking", "_collapseContext", "_scrollToBottom", "_readHelper"].map((k) => [k, () => false]));
    const chat = Object.assign(Object.create(obj), quiet, {
        props: { helper: true, lang: "en", screen: "approvals" }, state: { inputText: words, messages: [], isLoading: false },
        _bypassRouter: () => answering, _pushHelper(m) { return this._pushMessage(Object.assign({ role: "assistant", card: null }, m)); },
    });
    chat.setup();
    await chat.submitComposer();
    const last = chat.state.messages.at(-1) || {};
    return { chat, log, one, last, kinds: () => chat.state.messages.map((m) => m.kind || m.role).join(),
             html: last.kind === "desk" ? one.html(one.desk.card(last.card)) : "" };
};
let t = await talk({}, { open: false });
check(t.log.join() === "route:Why is this stuck?" && !t.one.calls.length && t.chat.placeholder === "normal box", "no case: PayAI as before");
await t.chat.sendMessage({ text: "x" });
await t.chat._marker("guide", "changeroute");
t.chat._pushHelper(lesson("changeroute"));
check(t.log.slice(1).join() === "payai:x,marker:guide:changeroute" && t.chat.state.messages.at(-1).answer.blocks.length === lesson("changeroute").answer.blocks.length
      && t.chat._extraSendKwargs({ spoken: true }).voice, "… its answers, its saved lines and its spoken words untouched", t.log.join());
t = await talk();
check(t.kinds() === "user,desk" && t.log.join() === "marker:note:deskAsked" && t.chat.placeholder === say("placeholder", "en"),
      "a case is open: the Desk answers, PayAI is not asked", t.log.join());
t.chat.state.isLoading = true;
t.chat._discarded = true;
check(!t.one.desk.chatBusy(), "C2 A: closed chats no longer keep the Desk waiting");
t = await talk({}, { answering: true });
check(t.log.join().startsWith("payai:"), "an answer to PayAI's own card is not taken by the Desk");

console.log("D10 ordinary PayAI is not asked while a record is open");
const other = { rpc_ask: { state: "other", headline: "", checks: [] } };
const probe = (key, kind = "contained", source = "intent") => ({ probe: { key, kind, source }, answer_for: key && lesson(key).answer });
const rpcs = (one) => one.calls.map((c) => c[0]).filter((name) => !["rpc_status", "rpc_look"].includes(name)).join();
t = await talk({ ...other, ...probe("seeslip") }, { words: "How do I approve this?" });
check(t.kinds() === "user,guide,desk" && t.html.includes("Still stuck?") && !t.log.length && rpcs(t.one) === "rpc_ask,probe,answer_for" && !t.one.desk.state.busy,
      "an everyday how-to: the checked lesson; PayAI hears nothing, nothing is saved", t.log.join() + rpcs(t.one));
for (const [what, replies] of [["a set-up how-to", probe("changeroute", "exact")], ["a pay-run lesson on a request", probe("approve", "exact")], ["a pay-run fix lesson", probe("fixerror")], ["pay figures", { probe: null }], ["only some shared words", probe("netpay", "overlap2")],
    ["a column", probe("seeslip", "contained", "column")], ["advice", probe("seeslip", "exact", "advice")], ["lessons cannot be read", { probe: new Error("net") }],
    ["a lesson a model wrote", { ...probe("seeslip"), answer_for: lesson("approve", { source_kind: "composed" }).answer }],
    ["nothing on show", { ...probe("seeslip"), answer_for: { matched: false } }]]) {
    t = await talk({ ...other, ...replies }, { words: "What about this?" });
    check(t.kinds() === "user,desk" && !t.log.length && t.html.includes(say("onlyThis", "en")) && keys(t.html).join() === "ask,ask,ask,ticket,ask-payai" && !solid(t.html)
          && t.one.desk.state.case && !t.one.desk.state.busy, `${what}: the one quiet card, nothing sent, nothing saved`, t.kinds() + t.log.join());
}
t = await talk({ ...other, ...probe("whoapproves") }, { words: "How do I set up an approval route?" });
check(t.kinds() === "user,desk" && rpcs(t.one) === "rpc_ask,rpc_step", "words that name set-up: no lesson is even looked for", rpcs(t.one));
t = await talk({ ...other, probe: null }, { words: "What about this?" });
check(t.one.calls.some((c) => c.join() === "rpc_step,7,unsolved,"), "… recorded on the case as not solved");
t.one.given.rpc_case = { ok: true, subject: { title: "Overtime" }, question: "What about this?", lines: [{ question: "What about this?", headline: "", state: "other" }] };
await t.one.desk.openTicket(t.one.desk.card(t.last.card));
const sent = t.one.forms[0].prefill;
check(sent.text === "What about this?" && sent.payai.conversation.map((l) => l.text).join("|") === `What about this?|${say("onlyThis", "en")}`,
      "… and a ticket carries the question and what they saw", JSON.stringify(sent.payai));
check(sent.payai.found === "", "… nothing was found for it, and the ticket says so");
t.one.given.rpc_case.lines.unshift({ question: "Why?", headline: SETUP.headline, state: "setup" });
await t.one.desk.openTicket(t.one.desk.card(t.last.card));
check(t.one.forms[1].prefill.payai.found === "" && t.one.forms[1].prefill.payai.conversation.length === 4,
      "… after an earlier answer about the record: that answer is in the conversation, never what was found for this question");
t.one.given.rpc_case.lines.push({ question: "And now?", headline: SETUP.headline, state: "setup" });
await t.one.desk.openTicket(t.one.desk.card(t.last.card));
check(t.one.forms[2].prefill.payai.found === SETUP.headline, "… and once a real answer is the last one, it is what was found again");
t.chat._makeApi().deskToPayai("What about this?");
check(!t.one.desk.state.case && t.chat.state.inputText === "What about this?" && !t.log.length && t.one.desk.state.on, "Close the Desk and ask PayAI: the case ends, the words are in the box, not sent");
await t.chat.submitComposer();
check(t.log.join() === "route:What about this?", "… and Send takes them to PayAI");
for (const [ai, words] of [["off", "aiOff"], ["failed", "aiFailed"], ["limit", "aiLimit"], ["", "onlyThis"], ["odd", "onlyThis"]]) {
    const why = await talk({ rpc_ask: { state: "other", headline: "", checks: [], ai }, probe: null }, { words: "What about this?" });
    why.one.given.rpc_case = { ok: true, subject: { title: "Overtime" }, question: "What about this?", lines: [{ question: "What about this?", headline: "", state: "other" }] };
    await why.one.desk.openTicket(why.one.desk.card(why.last.card));
    check(why.html.includes(say(words, "en")) && why.one.forms[0].prefill.payai.conversation[1].text === say(words, "en"),
          `… why nothing matched (${ai || "no reason"}): the card and the ticket say the same`);
}
t = await talk({ ...other, probe: null });
const asks = () => t.one.calls.filter((c) => c[0] === "rpc_ask").length;
await t.chat._routeAndDispatch("a suggestion", { spoken: false });
await t.chat.sendMessage({ text: "a chip under an older answer", askOnly: true });
check(asks() === 3 && !t.log.length, "a suggestion or an older chip is a question for the Desk too", t.log.join());
await t.chat.sendMessage({ text: "asked before the record was opened", _fromComposer: true });
check(t.log.join() === "payai:asked before the record was opened", "a question that was already on its way is still answered");
t.chat._pushHelper(lesson("delegate"));
t.chat._pushHelper({ kind: "practice", practice: { key: "sc_leavesetup" } });
await t.chat._marker("guide", "delegate");
check(t.chat.state.messages.filter((m) => m.kind === "guide" || m.kind === "practice").length === 0 && t.log.length === 1, "a button that brings set-up help: not drawn, not saved");
t.chat.state.messages.push({ role: "assistant", card: { kind: "plan" } });
check(t.chat._extraSendKwargs({ spoken: true }).voice, "a spoken go-ahead right after a plan counts");
t.chat._pushHelper(lesson("approve"));
t.one.desk.end();
t.chat._pushMessage({ role: "user", content: "go ahead" });
check(!t.chat._extraSendKwargs({ spoken: true }).voice, "… not when the Desk showed something since: it was not saved, so it is said here");
let hang;
t = await talk({}, { words: "" });
t.one.given.rpc_ask = other.rpc_ask;
t.one.desk.deps.learn = () => new Promise((ok) => { hang = ok; });
const late = t.chat.deskAsk("How do I approve this?");
await settle();
t.one.desk.end();
hang(probe("seeslip").probe);
await late;
check(t.last && t.chat.state.messages.at(-1).kind === "note" && !t.chat.state.messages.some((m) => m.kind === "guide"), "✕ while the lessons are read: no late answer", t.kinds());

const anchors = JSON.parse(fs.readFileSync(path.join(ROOT, "pb_learn", "static", "src", "anchors.json"), "utf-8")).product;
const SETUP_SCREENS = ["formula", "structures", "statutory", "integrations", "blueprint", "blueprint_rules", "mapping", "mapping_sheet",
    "treatment", "matrix", "matrix_builder", "records", "schemes", "hiringsetup", "hiringcareers", "leavesetup", "formbuilder", "reportbuilder",
    "excellayout", "reportpdf", "docstudio", "docdesigner", "offerletters", "contractdocs", "access", "hub_settings", "hub_settings_first",
    "hub_mapping"];
const known = new Set(content.intents.map((i) => i.key));
check([...guard.LESSONS].every((k) => known.has(k)), "every lesson on the list exists", [...guard.LESSONS].filter((k) => !known.has(k)).join());
check([...guard.WALKS].every((k) => content.scenarios.some((s) => s.key === k && !s.screens.some((x) => SETUP_SCREENS.includes(x)))),
      "no walkthrough on the list plays on a set-up screen");
check(!guard.WALKS.has("sc_welcome") && !guard.LESSONS.has("firstday"), "the welcome tour opens a settings screen: not on the list, nor the lesson that sends people to it");
check(!SETUP_SCREENS.some((k) => guard.SCREENS.has(k)) && [...guard.SCREENS].every((k) => content.screens.some((s) => s.key === k)), "no set-up screen on the list of screens");
const leaks = Object.entries(anchors).filter(([name, a]) => [].concat(a.screen).some((x) => SETUP_SCREENS.includes(x)) && guard.everydayTarget(name));
check(!leaks.length, "no control of a set-up screen may be pointed at", leaks.map((x) => x[0]).join());
const texts = (v) => (typeof v === "string" ? [v] : v && typeof v === "object" ? Object.values(v).flatMap(texts) : []);
const shownLessons = [...guard.LESSONS].map((k) => [k, judge(lesson(k))]);
check(shownLessons.every(([, v]) => v.turn), "every everyday lesson still has something to say", shownLessons.filter(([, v]) => v.refuse).map(([k]) => k).join());
const said = shownLessons.flatMap(([k, v]) => texts([v.turn.answer.blocks.map((b) => [b.body, b.steps.map((s) => s.text)]), v.turn.answer.simpler]).map((x) => [k, guard.fold(x)]));
const named = said.filter(([, x]) => /approval matrix|\bsettings?\b|ma tran phe duyet|cai dat|set-? ?up/.test(x));
check(!named.length, "… and none of it names a settings screen", named.map(([k]) => k).join());
check([...known].filter((k) => !guard.LESSONS.has(k)).every((k) => judge(lesson(k)).refuse), "every other lesson is held back, a new one too");
check(judge(lesson("approve", { try: "sc_matrix", watch: "sc_access", show_me: ["am-table", "ai-approve"], guide_door: true })).turn.answer.show_me.join() === "ai-approve"
      && !judge(lesson("approve", { try: "sc_matrix" })).turn.answer.try, "a Practise or Show me inside settings goes");
const own = judge(lesson("askdesk")).turn.answer;
const steps = own.blocks.find((b) => b.kind === "steps").steps;
check(steps.length === 7 && steps[0].anchor === "desk-switch" && steps[1].anchor === "desk-row" && steps[6].anchor === "helpdesk-menu"
      && own.show_me.join() === "desk-switch,desk-row" && own.blocks.map((b) => b.kind).join() === "p,steps,p,eg,eg,ok,warn,source",
      "the Desk's own lesson: every step and Show me stays, only the line that names set-up goes", own.blocks.map((b) => b.kind).join());
check(lesson("askdesk").answer.blocks.some((b) => b.kind === "ok" && b.body.en.startsWith("Set-up changes are made by the support team.") && b.body.vi.includes("đội hỗ trợ làm")),
      "… and with no record open it says who makes set-up changes");
check(judge(lesson("sendticket")).turn && !guard.LESSONS.has("desksettings") && judge(lesson("desksettings")).refuse,
      "sending a ticket is everyday work; turning the Desk on for a company is not");
const screen = (key) => judge({ kind: "guide", answer: { matched: true, key: `screen:${key}`, source_kind: "screen", blocks: [{ kind: "p", body: "What waits for you." }] } });
check(screen("matrix").refuse && screen("approvals").turn, "Explain this screen: a settings screen is held back, the inbox is not");
check(judge({ kind: "practice", practice: { key: "sc_leavesetup" } }).refuse && judge({ kind: "practice", practice: { key: "sc_payrun" } }).turn, "practice: everyday only");
check(judge({ kind: "choose", choices: [] }).refuse && judge({ kind: "note", note: {} }).turn, "a choice of roads is not offered; a short fixed line is");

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
check(!("tickets" in it.memory), "… and nothing about it is kept in the browser");
it.given.rpc_look = Object.assign({}, LOOK, { ticket_ref: "1" });
await it.desk.look("biz.approval.request", 5, "row");
html = it.html(it.shown.at(-1));
check(html.includes("Ticket #1 raised") && html.includes("View ticket") && html.includes("Raise another ticket") && !solid(html), "the same record: its ticket, and a quiet way to another", keys(html).join());
card = it.desk.newAsk("Why?");
await it.desk.runAsk(card);
html = it.html(card);
check(html.includes("Ticket #1 raised") && !solid(html) && keys(html).join() === "helpdesk,ticket", "an answer about it offers no fresh solid button", keys(html).join());
await it.desk.openTicket(card);
check(it.forms.length === 2, "another ticket can still be raised");
again = await opened({ rpc_look: Object.assign({}, LOOK, { ticket_ref: "#1" }) });
check(again.html(again.shown[0]).includes("Ticket #1 raised"), "the server says it: also on another computer");
again.given.rpc_look = LOOK;
await again.desk.look("biz.approval.request", 6, "row");
check(!again.html(again.shown.at(-1)).includes("Ticket #"), "another record: nothing of it");
it = await opened({ rpc_look: new Error("net") });
check(it.shown[0].el === "row", "the row is kept for Try again");
it.given.rpc_look = LOOK;
await it.desk.look("biz.approval.request", 5, "row");
check(it.shown.every((c) => !c.el), "… and let go after that");

console.log("D12 the drawer's own stream");
const stub = pb.stub;
pb.stub = (spec) => (spec === "@pb_learn/coach/coach" ? { COACH_ACTIONS: new Set(), CoachHost: class { static components = {}; } } : stub(spec));
await load("@pb_payai_desk/js/desk_coach", REAL);
const coach = pb.patches.find((p) => "explainScreen" in p.obj);
const drawer = async (replies, words = "How?") => {
    const one = await opened(replies);
    const log = [];
    pb.services.payai_desk = one.desk;
    Object.assign(coach.target, {
        setup() {}, _pushTurn(turn) { turn.id = `t${this.state.turns.length}`; this.state.turns.push(turn); return turn; },
        async ask(q) { log.push(`route:${q}`); }, async explainScreen() { log.push("explain"); },
        async startScenario(key) { log.push(`start:${key}`); }, showMe(name) { log.push(`show:${name}`); },
        _onKey() { this.state.open = false; },
    });
    const self = Object.assign(Object.create(coach.obj), { state: { turns: [], open: true, question: words, screen: "approvals" }, env: {}, desk: one.desk, _api: null,
        inputRef: {}, _findTurn: () => null, _turnId: () => "p", _closePanel() {}, _sameChat: () => true, _markScreen() {}, _scrollFallback() {}, _answerFor: async (key) => lesson("approve", { key }).answer });
    await self.ask(self.state.question);
    return { self, one, log, kinds: () => self.state.turns.map((x) => x.kind).join() };
};
let d = await drawer({ ...other, ...probe("delegate", "exact") });
const quietCard = () => d.one.html(d.one.desk.card(d.self.state.turns.at(-1).card));
check(d.kinds() === "person,desk" && !d.log.length && keys(quietCard()).join() === "ask,ask,ask,ticket,ask-payai", "a set-up how-to: the quiet card, the router is not asked", d.kinds());
await d.self.startScenario("sc_matrix", "watch", "");
await d.self.startScenario("sc_welcome", "watch", "");
d.self.showMe("am-table");
check(!d.log.length && d.kinds() === "person,desk", "no walkthrough and no Show me into settings; one card is enough");
await d.self.startScenario("sc_payrun", "watch", "");
d.self.showMe("ai-approve");
check(d.log.join() === "start:sc_payrun,show:ai-approve", "everyday ones go on", d.log.join());
check((await d.self.explainScreen()).key === "screen:approvals" && d.log.length === 2, "Explain this screen: the written one, no model");
d.self.state.screen = "matrix";
check(!(await d.self.explainScreen()).matched, "… and none for a settings screen");
d.self._deskToPayai("How?");
check(!d.one.desk.state.case && d.self.state.question === "How?" && d.log.length === 2, "Close the Desk and ask PayAI: in the box, not sent");
await d.self.ask("How?");
d.self.showMe("am-table");
await d.self.explainScreen();
check(d.log.slice(2).join() === "route:How?,show:am-table,explain", "no record open: as before", d.log.join());
d = await drawer({ ...other, ...probe("seeslip") });
check(d.kinds() === "person,guide,desk" && !d.log.length, "an everyday lesson is shown", d.kinds());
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

// An ordinary PayAI answer still on its way lands before the record opens (check 3).
{
    const late = make();
    await late.desk.start();
    late.desk.switchTo(true);
    let busy = true;
    late.desk.chatBusy = () => busy;
    const going = late.desk.look("biz.approval.request", 5, "row");
    await new Promise((done) => setTimeout(done, 200));
    const before = Boolean(late.desk.state.case) || late.calls.some((c) => c[0] === "rpc_look");
    busy = false;
    await going;
    check(!before && late.desk.state.case && late.desk.state.case.id, "a record opens only after PayAI's own answer has landed");
}

console.log("D13 pages and drawers");
{
    const { DRAWER } = await load("@pb_payai_desk/js/desk_rows", REAL);
    const { levelOf, settleLayers } = await load("@pb_payai_desk/js/desk_layers", [...REAL, "@pb_payai_desk/js/desk_rows"]);
    const plain = { on: true, helper: true, dialog: false, drawers: [{ overlay: false, z: 1041 }] };
    check(levelOf(plain) === "page" && levelOf({ ...plain, drawers: [{ overlay: true, z: 1041 }] }) === "overlay"
          && levelOf({ ...plain, drawers: [{ overlay: false, z: 1400 }] }) === "high", "PayAI goes just above the drawer that is open");
    check(!levelOf({ ...plain, on: false }) && !levelOf({ ...plain, helper: false }) && !levelOf({ ...plain, drawers: [] }),
          "Desk off, PayAI shut or no drawer: nothing is lifted");
    check(!levelOf({ ...plain, dialog: true }), "a dialog on top stays on top");

    // the mark on PayAI's host, written and taken away
    const host = { dataset: {} };
    const drawer = { closest: () => null, parentElement: null };
    let open = [drawer];
    let modal = null;
    document.querySelector = (what) => (what === ".lrn-coachhost" ? host : what.includes("o_dialog") ? modal : null);
    document.querySelectorAll = (what) => (what === DRAWER ? open : []);
    globalThis.getComputedStyle = () => ({ zIndex: "1041" });
    settleLayers({ on: true, helper: true });
    const lifted = host.dataset.deskOver;
    modal = {};
    settleLayers({ on: true, helper: true });
    const under = "deskOver" in host.dataset;
    modal = null;
    settleLayers({ on: true, helper: true });
    settleLayers({ on: false, helper: true });
    const off = "deskOver" in host.dataset;
    open = [];
    settleLayers({ on: true, helper: true });
    check(lifted === "page" && !under && !off && !("deskOver" in host.dataset), "the mark comes and goes with the drawer, a dialog and the switch");
    document.querySelector = query;
    document.querySelectorAll = () => [];

    // the button: in a header it is one of the header's things, before the last one
    const node = (over = {}) => {
        const it = {
            dataset: {}, classes: [], kids: [], on: {}, style: {},
            classList: { add: (c) => it.classes.push(c) }, setAttribute: (k, v) => { it[k] = v; },
            addEventListener: (name, fn) => { it.on[name] = fn; }, append: (kid) => it.kids.push(kid),
            insertBefore: (kid, before) => it.kids.splice(it.kids.indexOf(before), 0, kid),
            get firstElementChild() { return (it.button = it.button || node()); },
            get lastElementChild() { return it.kids[it.kids.length - 1]; },
            matches: () => false, querySelector: () => null, closest: () => null, ...over,
        };
        return it;
    };
    document.createElement = () => node();
    const pressed = [];
    const placer = new DeskRows({ words: (key) => key, press: (...args) => pressed.push(args) });
    const whole = node();
    const cross = node();
    const slot = node();
    slot.kids = [node(), cross];
    const head = node({ dataset: { deskModel: "hr.contract", deskId: "9" },
                        querySelector: (what) => (what === "[data-desk-slot]" ? slot : null), closest: () => whole });
    placer._place(head);
    const spot = slot.kids[1];
    check(slot.kids.length === 3 && slot.kids[2] === cross && spot.className === "pdesk-spot pdesk-inline" && !slot.classes.length && !head.kids.length,
          "a header: one button, in line, before the X");
    const click = { stopPropagation() {}, preventDefault() {} };
    spot.button.on.click(click);
    check(pressed[0].slice(0, 2).join() === "hr.contract,9" && pressed[0][2] === whole && spot.button["aria-label"] === "askRecord",
          "pressed in a drawer: the picture is of the whole drawer, and the label says record");
    const card = node({ dataset: { deskModel: "hr.employee", deskId: "4" }, closest: () => whole });
    placer._place(card);
    card.kids[0].button.on.click(click);
    check(card.kids[0].className === "pdesk-spot" && card.classes.join() === "pdesk-host" && pressed[1][2] === card, "a card: as before, its own picture");

    // what is watched: rows on the page, and only marked drawers in the overlay container
    const row = (inOverlay, inDrawer) => ({ dataset: { deskModel: "m", deskId: "1" },
        closest: (what) => (what === DRAWER ? inDrawer : what === ".o-overlay-container" ? inOverlay : null) });
    const finder = new DeskRows({ asks: () => true });
    finder.roots = [{ querySelectorAll: () => [row(false, false), row(false, true)] }, { querySelectorAll: () => [row(true, true), row(true, false)] }];
    check(finder.count() === 3, "a drawer from the overlay container is seen, a list in a pop-up is not");
    delete document.createElement;

    // the templates: every place names its record, and a header says where the button goes
    const read = (...at) => fs.readFileSync(path.join(ROOT, ...at), "utf-8");
    const places = [
        ["pb_people", "people", "hr.employee", 'data-desk-id="p.id"', 0], ["pb_people", "employee_detail", "hr.employee", 'data-desk-id="d.id"', 1],
        ["pb_employee_vault", "employee_360", "hr.employee", 'data-desk-id="props.empId"', 1],
        ["pb_contracts", "contracts", "hr.contract", 'data-desk-id="c.id"', 0], ["pb_contracts", "contract_detail", "hr.contract", 'data-desk-id="d.id"', 1],
        ["pb_contracts", "contract_360", "hr.contract", 'data-desk-id="props.contractId"', 1],
        ["pb_contract_lifecycle", "contractlife_board", "hr.contract", 'data-desk-id="row.id"', 1],
        ["pb_probation", "probation_board", "hr.employee", 'data-desk-id="row.id"', 1],
    ];
    const wrong = places.filter(([module, file, model, id, slots]) => {
        const text = read(module, "static", "src", "xml", `${file}.xml`);
        return !text.includes(`data-desk-model="${model}"`) || !text.includes(id)
            || (text.match(/data-desk-slot=/g) || []).length !== slots || (text.match(/data-desk-whole=/g) || []).length !== slots;
    });
    check(!wrong.length, "every screen of the pack is bound, one button to a header", wrong.map((w) => w[1]).join());
    check(["pb_employee_vault/static/src/js/employee_360.js", "pb_contracts/static/src/js/contract_360.js"]
        .every((file) => read(...file.split("/")).includes(".lrn-coachhost[data-desk-over]")), "Escape: a drawer under PayAI stands aside");
    check(!/\brow\b/.test(WORDS.hintRow.en) && !WORDS.hintRow.vi.includes("dòng"), "the first tip is true for a page and a drawer too");
}

summary();

function runtimeText(key) {
    return esc(say(key, "en"));
}
