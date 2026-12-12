/**
 * PAYAI CALM P2 — the calm details, run in node (handover §3, T1–T7).
 *
 *   T1  earlierGroups: 0 / 1 / 2 / 5 leading markers; a marker after a real
 *       turn is never folded; an expanded row keeps the group open.
 *   T2  the Earlier pill: count, aria-expanded, EN + VI; no pill under 2;
 *       open → one row per marker with its time and "Show again" act; the
 *       drawer's pill folds an open answer away.
 *   T3  the suggestion row: absent before the first message on the screen;
 *       ≤ 4; never the last question; NEVER "Screen guide" / "Explain this
 *       screen" (EN, VI, Guide on, Guide off, every real screen); absent in
 *       lesson mode, while recording, without room, with nothing to offer.
 *   T4  movedCardHTML: no greeting / big tiles / "Or ask" / promise; ≤ 3
 *       chips; the now strip only when something needs you; Guide off = the
 *       first two questions; Access doors filtered (C8); the drawer draws it.
 *   T5  two moves without a message → one block (guide-only stream AND the
 *       PayAI chat's `_noteScreen`); an older live block becomes a divider;
 *       a stream of only earlier conversations opens on the opening card.
 *   T6  givenName and the greeting without a name ("Hi. You are on Runs.").
 *   T7  words: the new / changed keys in EN and VI, no brand word, the old
 *       sentences gone; the dashboard lesson and the welcome tour teach the
 *       Screen guide button.
 *
 * Run: node pb_learn/tests/js/calm2.test.mjs   (exit 1 on failure)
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
const clone = (x) => JSON.parse(JSON.stringify(x));
const acts = (html) => Array.from(String(html).matchAll(/data-act="([a-z-]+)"/g), (m) => m[1]);
const count = (html, re) => (String(html).match(re) || []).length;
const inLang = (lang, fn) => {
    const saved = RT.lang;
    RT.lang = lang;
    try {
        return fn();
    } finally {
        RT.lang = saved;
    }
};

const mk = (id, extra = {}) => Object.assign({ id, kind: "marker", mkind: "guide", key: `k_${id}`,
                                               label: `Answer ${id}`, timestamp: "" }, extra);

// ============================================================ T1
function t1() {
    console.log("T1 earlierGroups");
    check(panel.earlierGroups([]) === null && panel.earlierGroups(null) === null, "0 markers: nothing folds");
    check(panel.earlierGroups([mk("a"), { id: "p", kind: "person" }]) === null, "1 leading marker: nothing folds");
    const two = panel.earlierGroups([mk("a"), mk("b"), { id: "p", kind: "person" }]);
    check(two && two.n === 2 && two.head === "a" && two.ids.join() === "a,b" && two.open === false,
          "2 leading markers: one group of 2, folded", JSON.stringify(two));
    const five = panel.earlierGroups(["a", "b", "c", "d", "e"].map((x) => mk(x)).concat([{ id: "p", kind: "person" }, mk("z")]));
    check(five && five.n === 5 && !five.ids.includes("z"), "5 leading markers: a group of 5; a marker after a real turn is not grouped");
    check(panel.earlierGroups([{ id: "p", kind: "person" }, mk("a"), mk("b")]) === null,
          "markers after a real turn: never grouped");
    check(panel.earlierGroups([mk("a"), mk("b")], { open: true }).open === true, "the drawer's fold state opens it");
    check(panel.earlierGroups([mk("a"), mk("b", { expanded: { matched: true } })]).open === true,
          "an expanded row keeps the group open");
}

// ============================================================ T2
function t2() {
    console.log("T2 the Earlier pill");
    const turns = [mk("a", { timestamp: "2026-12-05T08:40:12.123456" }), mk("b", { mkind: "practice", key: "" }), mk("c")];
    const g = panel.earlierGroups(turns);
    const ui = { line: (t) => `<span>${t.label}</span>`, again: (t) => t.mkind === "guide", lang: "en", now: Date.UTC(2026, 11, 5, 12) };
    const html = panel.earlierHTML(g, turns, ui);
    check(html.includes(runtime.esc(panel.fmt(T("earlierN"), { n: 3 }))) && html.includes("Earlier · 3 answers"),
          "folded: \"Earlier · 3 answers\"");
    check(html.includes('data-act="c-earlier"') && html.includes('aria-expanded="false"') && !html.includes("lrn-erow"),
          "… c-earlier, aria-expanded=false, no rows drawn");
    check(count(html, /class="lrn-earlier"/g) === 1, "… ONE pill");
    const open = panel.earlierHTML(Object.assign({}, g, { open: true }), turns, ui);
    check(open.includes('aria-expanded="true"') && count(open, /class="lrn-erow/g) === 3, "open: aria-expanded=true, 3 rows");
    check(count(open, /data-act="c-again"/g) === 2 && open.includes("lrn-ebtn off"),
          "… a row whose answer can come back is the Show again press; the others are plain");
    check(/<i>\d\d:\d\d<\/i>/.test(open), "… the time on the right");
    check(open.includes('data-turn="a"') && open.includes('data-turn="c"'), "… each row names its turn (the press finds it)");
    const vi = inLang("vi", () => panel.earlierHTML(g, turns, ui));
    check(vi.includes("Trước đó · 3 câu trả lời"), "Vietnamese: Trước đó · 3 câu trả lời", vi.slice(0, 200));
    check(panel.earlierHTML(null, turns, ui) === "" && panel.earlierHTML({ n: 1, ids: ["a"] }, turns, ui) === "",
          "no group (fewer than 2): no pill — never an empty one");
    check(panel.clockOf("", "en") === "" && panel.clockOf("garbage", "en") === "", "no time: nothing on the right");
    check(/^\d{1,2} [A-Z][a-z]{2}$/.test(panel.clockOf("2026-11-20T08:40:00", "en", Date.UTC(2026, 11, 5, 12))),
          "another day: the day instead of the time", panel.clockOf("2026-11-20T08:40:00", "en", Date.UTC(2026, 11, 5, 12)));
}

// ============================================================ T3
const SUGGEST = [
    { key: "whatpage", label: "What is this screen for?" },
    { key: "q1", label: "Who approves this pay run?" },
    { key: "q2", label: "Why is my run stuck waiting?" },
    { key: "q3", label: "What happens if I reject a run?" },
    { key: "q4", label: "How does the money reach people?" },
    { key: "q5", label: "Fifth question?" },
];
function rowChips(html) {
    return Array.from(String(html).matchAll(/class="lrn-schip" ([^>]*)>/g), (m) => m[1]);
}
function forbidden(html) {
    const h = String(html);
    const words = [T("screenGuide"), T("explainScreen"), "Screen guide", "Explain this screen",
                   inLang("vi", () => T("explainScreen"))];
    return /c-guide|c-explain|data-key="whatpage"/.test(h) || words.some((w) => h.includes(`>${runtime.esc(w)}<`));
}
async function t3(host) {
    console.log("T3 the suggestion row");
    check(panel.suggestRowHTML({ asked: false, suggest: SUGGEST, canAct: true }) === "",
          "before the first message on this screen: no row (the opening card offers the choices)");
    const html = panel.suggestRowHTML({ asked: true, last: "Who approves this pay run?", suggest: SUGGEST, canAct: true });
    const chips = rowChips(html);
    check(chips.length > 0 && chips.length <= 4, "at most four chips", String(chips.length));
    check(!/data-key="q1"/.test(html), "never the question just asked");
    check(/data-act="c-say" data-text="What can you do\?"/.test(html), "where PayAI may act: What can you do?");
    check(!forbidden(html), "never Screen guide / Explain this screen (nor \"What is this screen for?\")");
    check(html.includes('role="group"') && html.includes(`aria-label="${runtime.esc(T("suggestedQs"))}"`), "a labelled group");
    check(count(html, /class="lrn-srow"/g) === 1 && !/<br|lrn-schip[^>]*>[^<]*<div/.test(html),
          "one row container, chips only (one line: nowrap + sideways scroll, guide.scss)");
    const noAct = panel.suggestRowHTML({ asked: true, suggest: SUGGEST, canAct: false });
    check(rowChips(noAct).length === 4 && !noAct.includes("c-say"), "no PayAI: four of the screen's own questions");
    check(panel.suggestRowHTML({ asked: true, suggest: SUGGEST, canAct: true, lesson: true }) === "", "a lesson in front: no row");
    check(panel.suggestRowHTML({ asked: true, suggest: SUGGEST, canAct: true, choices: true }) === "",
          "a moved-screen / opening block is live: no row (never both sets of choices)");
    check(panel.suggestRowHTML({ asked: true, suggest: SUGGEST, canAct: true, recording: true }) === "", "recording: no row");
    check(panel.suggestRowHTML({ asked: true, suggest: SUGGEST, canAct: true, roomy: false }) === "", "no room: no row");
    check(panel.suggestRowHTML({ asked: true, suggest: [{ key: "whatpage", label: "What is this screen for?" }] }) === "",
          "nothing to offer: no row at all (never an empty one)");
    check(panel.suggestRowHTML({ asked: true, last: "What can you do?", suggest: [], canAct: true }) === "",
          "… also when the one offer was the last thing asked");
    // Defensive: a screen question worded exactly as the pill is still never offered.
    const sneaky = panel.suggestRowHTML({ asked: true, suggest: [{ key: "x", label: T("screenGuide") }, { key: "y", label: T("explainScreen") }] });
    check(sneaky === "", "a question worded as \"Screen guide\" / \"Explain this screen\" is dropped");
    // Room: measured, both ways the same answer.
    check(panel.rowFits(400, 0) === true && panel.rowFits(360, 0) === false && panel.rowFits(330, 40) === true
          && panel.rowFits(300, 40) === false, "room: ≥ 320 px left for the stream with the row in place");

    // Every real screen, both languages, Guide on and off, PayAI or not.
    let bad = [];
    for (const lang of ["en", "vi"]) {
        for (const guide of [true, false]) {
            host.bundle.guide = guide;
            for (const s of CONTENT.screens) {
                host.state.screen = s.key;
                for (const canAct of [true, false]) {
                    const h = inLang(lang, () => host._rowHTML({ asked: true, last: "", canAct }));
                    if (forbidden(h) || rowChips(h).length > 4) {
                        bad.push(`${lang}/${guide ? "on" : "off"}/${s.key}`);
                    }
                }
            }
        }
    }
    host.bundle.guide = true;
    check(!bad.length, `every screen × EN/VI × Guide on/off × PayAI or not: no Screen guide, no Explain, ≤ 4`, bad.slice(0, 5).join(","));

    // The guide-only stream draws it from its own turns.
    host.state.screen = "payruns";
    host.state.turns = [{ id: "h1", kind: "person", text: "hi", screen: "treatment" }];
    check(host.rowLocal === "", "guide-only: a message on ANOTHER screen does not show the row here");
    host.state.turns.push({ id: "h2", kind: "person", text: "Who approves this pay run?", screen: "payruns" });
    const local = String(host.rowLocal);
    check(local.includes("lrn-srow") && !local.includes('data-key="whoapproves"') && !local.includes("c-say"),
          "… after a message on this screen: the row, without that question, without What can you do?");
    host.state.turns.push({ id: "h3", kind: "context", live: true, screen: "payruns", label: { en: "x", vi: "x" } });
    check(host.rowLocal === "", "… back on a screen after moving: the moved block offers the choices, the row waits");
    host.state.turns.pop();
    host.state.lp = { station: "x", index: 0 };
    host.state.lpAsk = false;
    check(host.rowLocal === "", "… a lesson in front: no row");
    host.state.lp = null;
    host.state.rowRoom = false;
    check(host.rowLocal === "", "… no room: no row");
    host.state.rowRoom = true;
    host.state.turns = [];
}

// ============================================================ T4
function t4(host) {
    console.log("T4 the moved-screen block");
    const g = clone(GUIDE);
    g.right_now.items.unshift({ key: "needs_answer", severity: "warn", names: ["Loan"], text: "x", action: null });
    const html = panel.movedCardHTML(g, { guideOn: true, screen: "Runs", suggest: SUGGEST });
    check(html.includes(runtime.esc(panel.fmt(T("movedTo"), { screen: "Runs" }))) && html.includes("You moved to Runs"),
          "the divider: You moved to Runs");
    for (const part of ["lrn-hello", "lrn-big", "lrn-oask", "lrn-dpromise", "lrn-olabel", T("howHelp")]) {
        check(!html.includes(part), `no ${part}`);
    }
    const chips = Array.from(html.matchAll(/class="lrn-ochip" ([^>]*)>/g), (m) => m[1]);
    check(chips.length === 3 && /c-guide/.test(chips[0]) && /c-gfields/.test(chips[1]) && /data-key="q1"/.test(chips[2]),
          "three one-line chips: Screen guide · Fields (n) · the first own question (not whatpage)", chips.join(" | "));
    check(html.includes(`${runtime.esc(T("fieldsLink"))} (6)`), "… Fields (6)");
    check(html.includes("lrn-nowstrip") && html.indexOf("lrn-nowstrip") < html.indexOf("lrn-mchips"), "something needs you: the now strip, above the chips");
    const calm = clone(GUIDE);
    calm.right_now.items = [{ key: "ok", severity: "ok", text: "Nothing.", action: null }];
    check(!panel.movedCardHTML(calm, { guideOn: true, screen: "Runs", suggest: SUGGEST }).includes("lrn-nowstrip"),
          "nothing needs you: no strip");
    const nf = clone(calm);
    nf.fields = [];
    const h2 = panel.movedCardHTML(nf, { guideOn: true, screen: "Runs", suggest: [] });
    check(!h2.includes("c-gfields") && acts(h2).join() === "c-guide", "0 fields, no questions: Screen guide only");
    const off = panel.movedCardHTML(g, { guideOn: false, screen: "Runs", suggest: SUGGEST });
    const offActs = acts(off);
    check(offActs.length === 2 && offActs.every((a) => a === "c-suggest") && /data-key="q1"/.test(off) && /data-key="q2"/.test(off)
          && !off.includes("lrn-nowstrip") && !off.includes("c-guide"),
          "Guide off: the divider and the screen's first two questions, nothing else", offActs.join());
    // C8: a single row whose only door is Settings › Access → no button for it.
    const acc = clone(calm);
    acc.right_now.items = [{ key: "acc", severity: "warn", text: "Delegations", action: { kind: "open", xmlid: "pb_settings.action_pb_settings_hub", lens: "access" } }];
    const ah = panel.movedCardHTML(acc, { guideOn: true, screen: "Runs", suggest: [] });
    check(ah.includes("lrn-nowstrip") && !ah.includes('data-act="c-gact"'), "an Access door is never offered (C8)");
    // Escaping.
    const xs = panel.movedCardHTML(null, { guideOn: false, screen: "<b>x</b>", suggest: [{ key: "z", label: "<script>" }] });
    check(!xs.includes("<script>") && !xs.includes("<b>x</b>"), "screen name and questions are escaped");
    // A question already asked in this conversation is not offered again.
    const askedOn = panel.movedCardHTML(g, { guideOn: true, screen: "Runs", suggest: SUGGEST, asked: [`  ${SUGGEST.find((q) => q.key === "q1").label.toUpperCase()} `] });
    check(!/data-key="q1"/.test(askedOn) && /data-key="q2"/.test(askedOn),
          "Guide on: the question already asked gives way to the next one", acts(askedOn).join());
    const askedOff = panel.movedCardHTML(g, { guideOn: false, screen: "Runs", suggest: SUGGEST, asked: [SUGGEST.find((q) => q.key === "q1").label] });
    check(!/data-key="q1"/.test(askedOff) && acts(askedOff).length === 2, "Guide off: the same, still two questions", acts(askedOff).join());
    const allAsked = panel.movedCardHTML(nf, { guideOn: true, screen: "Runs", suggest: SUGGEST, asked: SUGGEST.map((q) => q.label) });
    check(acts(allAsked).join() === "c-guide", "every question asked: Screen guide only, no empty chip");
    // The drawer draws a live context turn with it.
    host.state.screen = "treatment";
    const turn = host._turnHTML({ id: "cx", kind: "context", live: true, screen: "treatment", label: { en: "x", vi: "x" } }, {});
    check(turn.includes("lrn-moved") && !turn.includes("lrn-big") && !turn.includes("lrn-hello"), "the drawer: a moved turn is the compact block");
    host.bundle.guide = false;
    const turnOff = host._turnHTML({ id: "cx", kind: "context", live: true, screen: "treatment", label: { en: "x", vi: "x" } }, {});
    check(turnOff.includes("lrn-moved") && !turnOff.includes("c-guide") && !turnOff.includes("lrn-cnotsure"),
          "… Guide off: the compact two-question block, not the old opening card");
    host.bundle.guide = true;
    const opening = host._turnHTML({ id: "cy", kind: "context", live: true, opening: true, screen: "treatment", label: { en: "x", vi: "x" } }, {});
    check(opening.includes("lrn-hello") && opening.includes("lrn-bigs"), "an opening context (only earlier conversations) is the full opening card");
}

// ============================================================ T5
async function t5(host, ChatCls) {
    console.log("T5 two moves, one block");
    host.state.screen = "treatment";
    host.state.turns = [{ id: "p1", kind: "person", text: "hi", screen: "treatment" }];
    host._ground("payruns");
    host._ground("runpayroll");
    const live = host.state.turns.filter((t) => t.kind === "context" && t.live);
    check(host.state.turns.length === 2 && live.length === 1 && live[0].screen === "runpayroll",
          "guide-only: two moves without a message → ONE block, about the screen on show",
          host.state.turns.map((t) => `${t.kind}:${t.live}`).join(","));
    host._ground("treatment");
    check(host.state.turns.length === 1 && !host.state.turns.some((t) => t.kind === "context"),
          "… moving back to where the last message was, nothing said: no 'You moved to' at all",
          host.state.turns.map((t) => `${t.kind}:${t.live}`).join(","));
    host._ground("payruns");
    check(host.state.turns.length === 2 && host.state.turns[1].live, "… and moving away again announces the move");
    host.state.turns.push({ id: "g1", kind: "gcard", screen: "payruns" });
    host._ground("runpayroll");
    const ctx = host.state.turns.filter((t) => t.kind === "context");
    check(ctx.length === 2 && ctx.filter((t) => t.live).length === 1 && ctx[0].live === false,
          "… after a card, a new block; the older one becomes its divider (never two live blocks)");
    await host.ask("What is this?");
    check(!host.state.turns.some((t) => t.kind === "context" && t.live), "sending collapses the block to its divider");
    host.state.turns = [];

    // The PayAI chat's own `_noteScreen` (the drawer hands it the label).
    const chat = Object.create(ChatCls.prototype);
    chat.state = { messages: [{ id: "u1", role: "user", content: "hi", screen: "treatment" }] };
    chat.props = { helper: { screenLabelPair: () => ({ en: "L", vi: "L" }) }, screen: "treatment" };
    chat._scrollToBottom = noop;
    chat._noteScreen("payruns");
    chat._noteScreen("runpayroll");
    const cl = chat.state.messages.filter((m) => m.kind === "context");
    check(cl.length === 1 && cl[0].live && cl[0].screen === "runpayroll" && !cl[0].opening,
          "the chat: two moves without a message → ONE block");
    chat._noteScreen("treatment");
    check(chat.state.messages.length === 1 && !chat.state.messages.some((m) => m.kind === "context"),
          "the chat: back where the last message was, nothing said → the block is gone");
    chat._noteScreen("runpayroll");
    check(chat.state.messages.filter((m) => m.kind === "context" && m.live).length === 1,
          "… moving away again announces the move");
    chat.state.messages.push({ id: "c9", role: "assistant", kind: "gcard", screen: "runpayroll" });
    chat._noteScreen("payruns");
    const cl2 = chat.state.messages.filter((m) => m.kind === "context");
    check(cl2.length === 2 && cl2.filter((m) => m.live).length === 1 && cl2[0].live === false,
          "… after a card: the older block becomes a divider, one live block");
    const fresh = Object.create(ChatCls.prototype);
    fresh.state = { messages: [mk("a", { fromHistory: true }), mk("b", { fromHistory: true })] };
    fresh.props = chat.props;
    fresh._scrollToBottom = noop;
    fresh._noteScreen("payruns");
    const op = fresh.state.messages[fresh.state.messages.length - 1];
    check(op.kind === "context" && op.live && op.opening === true,
          "only earlier conversations: the opening card (greeting and all), not \"You moved to\"");
}

// ============================================================ T6
function t6() {
    console.log("T6 the given name");
    const cases = [
        ["Nguyễn Văn An", "en", "An"], ["Nguyễn Văn An", "vi", "An"], ["Ash Mehta", "en", "Ash"],
        ["Ash Mehta", "vi", "Mehta"], ["Nguyen Van An", "vi", "An"], ["Nguyen Van An", "en", "Nguyen"],
        ["Trần Thị Đào", "en", "Đào"], ["Lê Hùng", "en", "Hùng"], ["Madonna", "vi", "Madonna"],
        ["  ", "en", ""], ["", "vi", ""], [null, "en", ""], ["  Ash   Mehta  ", "en", "Ash"],
    ];
    for (const [name, lang, want] of cases) {
        const got = panel.givenName(name, lang);
        check(got === want, `givenName(${JSON.stringify(name)}, ${lang}) = ${JSON.stringify(want)}`, JSON.stringify(got));
    }
    const hi = panel.openingCardHTML(null, { first: "", screen: "Runs" });
    check(hi.includes("Hi. You are on <em>Runs</em>."), "no name: \"Hi. You are on Runs.\"", hi.slice(0, 160));
    const viHi = inLang("vi", () => panel.openingCardHTML(null, { first: "", screen: "Đợt lương" }));
    check(viHi.includes("Xin chào.") && !viHi.includes("Chào ."), "… Vietnamese: \"Xin chào.\"");
    const named = inLang("vi", () => panel.openingCardHTML(null, { first: panel.givenName("Nguyễn Văn An", "vi"), screen: "X" }));
    check(named.includes("Chào An."), "Vietnamese greeting: Chào An.");
    const moved = panel.openingCardHTML(null, { first: "", screen: "Runs", moved: true });
    check(!moved.includes("Hi."), "… never on a moved card");
}

// ============================================================ T7
const NEW_KEYS = ["earlierN", "suggestedQs", "movedTo", "hiNoName"];
function t7() {
    console.log("T7 words");
    const ch = CONTENT.chrome;
    const bad = NEW_KEYS.filter((k) => !ch[k] || !String(ch[k].en || "").trim() || !String(ch[k].vi || "").trim()
                                     || ch[k].en === ch[k].vi);
    check(!bad.length, `the ${NEW_KEYS.length} new keys: EN and VI, non-empty, VI differs`, bad.join(","));
    const changed = { gOpenInGuide: ["See all fields in PayAI", "Xem tất cả trường trong PayAI"],
                      swGuideTitle: ["Screen guide and field cards", "Hướng dẫn màn hình và thẻ trường"],
                      capExplain: ["Screen guide: what this screen is for and what its numbers mean.", null] };
    for (const [k, [en, vi]] of Object.entries(changed)) {
        check(ch[k] && ch[k].en === en && (vi === null || ch[k].vi === vi), `${k} reads "${en}"`, JSON.stringify(ch[k]));
    }
    check(/Screen guide button/.test(ch.swGuideBody.en) && /\(i\)/.test(ch.swGuideBody.en)
          && ch.swGuideBody.en.split(/(?<=\.)\s/).length === 2 && /Hướng dẫn/.test(ch.swGuideBody.vi),
          "swGuideBody: two sentences, the Screen guide button and the (i)");
    check(ch.libGuide.en === "Guide", "libGuide stays \"Guide\" (a kind of Library row)");
    const all = [...NEW_KEYS, ...Object.keys(changed), "swGuideBody"];
    check(!all.some((k) => /odoo/i.test(`${ch[k].en} ${ch[k].vi}`)), "no brand word in any of them");
    const blob = JSON.stringify(ch);
    for (const old of ["Open in the Guide", "Guide panel and field cards", "Explain this screen: what it is for",
                       "Mở trong Hướng dẫn", "Bảng hướng dẫn và thẻ trường", "Adds the Guide to PayAI"]) {
        check(!blob.includes(old), `gone: "${old}"`);
    }
    const src = ["coach/coach.js", "coach/guide_panel.js"].map((f) =>
        fs.readFileSync(path.join(ROOT, "pb_learn", "static", "src", f), "utf-8")).join("\n");
    check(NEW_KEYS.every((k) => src.includes(`"${k}"`)), "every new key is used");
    // The two teaching sentences, one each, in both languages.
    const content = JSON.stringify(CONTENT);
    const en = "The Screen guide button at the top of PayAI says what the screen is for.";
    const vi = "Nút Hướng dẫn ở phía trên PayAI cho biết màn hình này để làm gì.";
    check(count(content, new RegExp(en.replace(/[.]/g, "\\."), "g")) >= 2 && count(content, new RegExp(vi.replace(/[.]/g, "\\."), "g")) >= 2,
          "the dashboard lesson and the welcome tour teach the Screen guide button (EN + VI)");
    const tour = (CONTENT.scenarios || []).find((s) => s.key === "sc_welcome");
    const step = tour && (tour.steps || []).find((s) => s.key === "copilot");
    check(step && JSON.stringify(step).includes(en) && step.anchor === "helper-orb", "… sc_welcome › copilot (anchor unchanged)");
}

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
                             "@pb_learn/coach/guide_panel", "@pb_learn/coach/field_info", "@pb_hub/js/hub_nav"]);
const { CoachHost, COACH_ACTIONS } = coachMod;
const chatMod = await load("@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat");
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

t1();
t2();
check(COACH_ACTIONS.has("c-earlier"), "c-earlier is a declared action (C2)");
// The drawer's own fold: the pill folds an open answer away.
host.state.turns = [mk("a"), mk("b", { expanded: { matched: true, blocks: [] } }), { id: "p", kind: "person", text: "x", screen: "treatment" }];
const fold = host.foldLocal;
check(fold && fold.open && String(fold.html).includes('aria-expanded="true"'), "the drawer: an expanded row keeps the group open");
host._toggleEarlier();
check(!host.state.earlierOpen && !host.state.turns[1].expanded && host.foldLocal && !host.foldLocal.open,
      "… pressing the pill folds it, putting the answer away");
host._toggleEarlier();
check(host.state.earlierOpen && host.foldLocal.open, "… pressing again opens it");
host.close();
check(!host.state.earlierOpen, "closing the drawer folds it (per drawer session)");
host.state.open = true;
host.state.turns = [];
await t3(host);
t4(host);
await t5(host, chatMod.AiInsightChatEmbedded);
t6();
t7();
summary();
