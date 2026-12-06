/**
 * PLAINWORDS P2b — the Example box in lessons and answers, run in node (T3).
 *
 *   egHTML        the field card's amber box (.lrn-fc-eg): bulb, "Example",
 *                 one <p> per paragraph, escaped; nothing when empty.
 *   step surfaces linesHTML (shared by the drawer's lesson card, the
 *                 Learn page's practice copy and the walkthrough card) draws
 *                 the box right after "It affects" and before "Press";
 *                 nothing when absent (markup exactly as before); a
 *                 country variant's Example wins; escaped; the lesson card.
 *   answers       an `eg` block is the same box in the drawer's own stream
 *                 (turnMarkup) AND the PayAI chat's stream (helperTurn →
 *                 helper.turnHTML), escaped; not read aloud; an answer
 *                 without one draws no box; Vietnamese falls back to English
 *                 until it is translated.
 *   content       lesson L2 and the answers whoapproves / stuckwaiting from
 *                 the real generated content draw their Examples.
 *
 * Run: node pb_learn/tests/js/plainwords_p2b.test.mjs   (exit 1 on failure)
 */
import fs from "node:fs";
import path from "node:path";
import { check, load, summary, ROOT } from "./harness.mjs";

const pb = globalThis.__pb;
const noop = () => {};
globalThis.document = {
    addEventListener: noop, removeEventListener: noop,
    body: { classList: { add: noop, remove: noop, contains: () => false, toggle: noop }, appendChild: noop },
    documentElement: { style: { setProperty: noop } },
    querySelector: () => null, querySelectorAll: () => [], activeElement: null,
    createElement: () => ({ style: {}, setAttribute: noop, appendChild: noop, remove: noop,
                            classList: { add: noop, remove: noop, toggle: noop } }),
};
globalThis.window = {
    localStorage: { getItem: () => null, setItem: noop },
    sessionStorage: { getItem: () => null, setItem: noop, removeItem: noop },
    matchMedia: () => ({ matches: false }),
    innerHeight: 900, innerWidth: 1440,
    addEventListener: noop,
};
globalThis.requestAnimationFrame = () => 1;
globalThis.cancelAnimationFrame = noop;

const CONTENT = JSON.parse(fs.readFileSync(
    path.join(ROOT, "pb_learn", "static", "content", "learn_content.json"), "utf-8"));
const GUIDE = JSON.parse(fs.readFileSync(
    path.join(ROOT, "pb_learn", "tests", "data", "guide_treatment_en.json"), "utf-8"));
const clone = (x) => JSON.parse(JSON.stringify(x));
const runtime = await load("@pb_learn/engine/runtime");
const lp = await load("@pb_learn/coach/lesson_panel", ["@pb_learn/engine/runtime"]);
const { RT } = runtime;
RT.chrome = CONTENT.chrome;
RT.lang = "en";
const text = (p) => runtime.tx(p);
const P = (en, vi) => ({ en, vi: vi === undefined ? `VI ${en}` : vi });
const boxes = (html) => (String(html).match(/class="lrn-fc-eg[ "]/g) || []).length;
const EXAMPLE = runtime.esc(runtime.T("fhExample"));

// ============================================================ egHTML
function egSuite() {
    console.log("egHTML — the amber box");
    check(runtime.egHTML("") === "" && runtime.egHTML(null) === "" && runtime.egHTML("  \n ") === "",
          "empty → nothing at all");
    const h = runtime.egHTML("An is paid <b>10,000,000 ₫</b>.");
    check(h.startsWith('<div class="lrn-fc-eg">') && h.includes("#lrn-i-lightbulb") && h.includes(`<b>${EXAMPLE}</b>`),
          "the field card's box: lrn-fc-eg, the bulb, the Example heading", h);
    check(h.includes("&lt;b&gt;10,000,000 ₫&lt;/b&gt;") && !h.includes("<b>10,000,000"), "the text is escaped");
    const two = runtime.egHTML("One.\n\nTwo.", "lrn-lp-eg");
    check((two.match(/<p class="lrn-fc-egp">/g) || []).length === 2 && two.includes('class="lrn-fc-eg lrn-lp-eg"'),
          "two paragraphs → two <p>; an extra class is added, not swapped");
    // P1's field card draws the very same box (one look everywhere).
    check(fs.readFileSync(path.join(ROOT, "pb_learn/static/src/coach/guide_panel.js"), "utf-8")
        .includes('<div class="lrn-fc-eg">${ic("lightbulb")}<div><b>${esc(T("fhExample"))}</b>'),
          "the field card uses the same markup (no fork)");
}

// ============================================================ steps
function stepSuite() {
    console.log("step surfaces — It affects, then the Example");
    const step = { kicker: P("K"), title: P("Title"), look: P("Look here."), means: P("It means."),
                   affects: P("It affects."), press: P("Press it."), eg: { en: "Hà <earns> 12,000,000 ₫.", vi: "" } };
    const ui = { text };
    const html = lp.linesHTML(lp.stepView(step, "VN"), ui);
    const ia = html.indexOf("lrn-lp-line affects");
    const ie = html.indexOf("lrn-fc-eg");
    const ip = html.indexOf("lrn-lp-line press");
    check(boxes(html) === 1 && ia > 0 && ie > ia && ip > ie, "the box sits after It affects and before Press",
          `${ia} ${ie} ${ip}`);
    check(html.includes("Hà &lt;earns&gt; 12,000,000 ₫.") && !html.includes("<earns>"), "… escaped");
    check(!/<dl[^>]*>[^]*lrn-fc-eg[^]*<\/dl>/.test(html.replace(/<\/dl>[^]*$/, "</dl>"))
          && html.includes('</dl><div class="lrn-fc-eg lrn-lp-eg">'),
          "… outside the <dl> (a list holds only term / detail groups)");
    const noPress = lp.linesHTML(lp.stepView(Object.assign({}, step, { press: "" }), "VN"), ui);
    check(boxes(noPress) === 1 && !noPress.includes("lrn-lp-after"), "no Press: the box ends the lines, no empty list");
    const plain = Object.assign({}, step);
    delete plain.eg;
    const before = lp.linesHTML(lp.stepView(plain, "VN"), ui);
    check(boxes(before) === 0 && (before.match(/<dl/g) || []).length === 1
          && before.includes("lrn-lp-line press"), "absent → no box, one list as before");
    RT.lang = "vi";
    const vi = lp.linesHTML(lp.stepView(step, "VN"), ui);
    RT.lang = "en";
    check(vi.includes("Hà &lt;earns&gt; 12,000,000 ₫."), "Vietnamese reader, Example not translated yet → the English");
    const withVi = Object.assign({}, step, { eg: P("English example.", "Ví dụ tiếng Việt.") });
    RT.lang = "vi";
    const vi2 = lp.linesHTML(lp.stepView(withVi, "VN"), ui);
    RT.lang = "en";
    check(vi2.includes("Ví dụ tiếng Việt.") && !vi2.includes("English example."), "… and the Vietnamese once it is");
    const varied = Object.assign({}, step, { variants: { ID: { eg: P("BPJS example.") }, generic: { eg: P("Generic example.") } } });
    check(lp.linesHTML(lp.stepView(varied, "ID"), ui).includes("BPJS example.")
          && lp.linesHTML(lp.stepView(varied, "BR"), ui).includes("Generic example."),
          "a country variant's Example wins; others read the generic one");
    check(lp.VARIANT_FIELDS.includes("eg"), "eg is a field a variant may set");
    const card = lp.lessonCardHTML(lp.stepView(step, "VN"), { index: 0, total: 3, text });
    check(boxes(card) === 1, "the drawer's lesson card draws it");
    // The Learn page's practice copy and the walkthrough card call linesHTML
    // with the step view — proved by source, since both are OWL components.
    for (const f of ["pb_learn/static/src/journey/journey.js", "pb_learn/static/src/scenario/scenario_overlay.js"]) {
        const src = fs.readFileSync(path.join(ROOT, f), "utf-8");
        check(/linesHTML\(view,/.test(src) && /stepView\(/.test(src), `${path.basename(f)} draws steps through linesHTML(stepView(…))`);
    }
}

// ============================================================ answers
async function answerSuite() {
    console.log("answers — the Example block, both streams");
    pb.services.orm = { call: async (m, meth) => {
        if (m === "learn.guide" && meth === "rpc_guide") {
            return clone(GUIDE);
        }
        return null;
    } };
    pb.services.action = { currentController: null, doAction: async () => {} };
    pb.services["learn.scenario"] = { state: {}, load: async () => {}, forScreen: () => [], steps: () => [],
                                      get: (k) => (CONTENT.scenarios || []).find((s) => s.key === k) || null };
    const coachMod = await load("@pb_learn/coach/coach",
                                ["@pb_learn/engine/runtime", "@pb_learn/engine/glossary",
                                 "@pb_learn/coach/guide_panel", "@pb_learn/coach/field_info",
                                 "@pb_learn/coach/lesson_panel", "@pb_hub/js/hub_nav"]);
    const chatMod = await load("@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat");
    pb.hookCtx.current = { willStart: [], mounted: [] };
    const host = new coachMod.CoachHost({}, { bus: { trigger: noop } });
    host.setup();
    pb.hookCtx.current = null;
    host.place = { tag: "pb_pay_hub", lens: "runs", subs: {}, lenses: [], seq: 1, detail: "", ready: true, extra: {} };
    host.bundle = { screens: CONTENT.screens, global_suggest: CONTENT.global_suggest || [], chrome: CONTENT.chrome,
                    stations: CONTENT.stations || [], guide: true };
    host.state.ready = true;
    host.state.screen = "payruns";

    const answer = (blocks) => ({ matched: true, key: "probe", label: P("Who approves?"), show_me: ["pk-route"],
                                  source_kind: "", blocks });
    const withEg = answer([
        { kind: "p", body: P("A paragraph."), steps: [], capability: "any" },
        { kind: "eg", body: { en: "Ms <Hà> has it now.", vi: "" }, steps: [], capability: "any" },
        { kind: "steps", body: "", steps: [{ text: P("Look at the card"), anchor: "pk-route" }], capability: "any" },
    ]);
    const local = String(host.turnMarkup({ id: "g1", kind: "guide", answer: withEg }));
    check(boxes(local) === 1 && local.includes("lrn-cblock-eg"), "the drawer's own stream (no PayAI): the box");
    check(local.indexOf("A paragraph.") < local.indexOf("lrn-fc-eg") && local.indexOf("lrn-fc-eg") < local.indexOf("lrn-csteps"),
          "… between the paragraph and the steps, as authored");
    check(local.includes("Ms &lt;Hà&gt; has it now.") && !local.includes("<Hà>"), "… escaped");
    check(local.includes('data-act="c-show"') && local.includes('data-anchor="pk-route"'), "… Show me still there");

    const chat = Object.create(chatMod.AiInsightChatEmbedded.prototype);
    chat.state = { status: { can_act: true }, messages: [] };
    chat.props = { helper: host.helper, lang: "en" };
    const payai = String(chat.helperTurn({ id: "g2", kind: "guide", answer: withEg }));
    check(boxes(payai) === 1 && payai.includes("Ms &lt;Hà&gt; has it now."), "the PayAI chat's stream: the same box, escaped");
    chat.props = { helper: host.helper, lang: "vi" };
    const payaiVi = String(chat.helperTurn({ id: "g3", kind: "guide", answer: withEg }));
    check(payaiVi.includes("Ms &lt;Hà&gt; has it now."), "… a Vietnamese reader sees the English until it is translated");
    const without = answer([{ kind: "p", body: P("Only words."), steps: [], capability: "any" }]);
    check(boxes(host.turnMarkup({ id: "g4", kind: "guide", answer: without })) === 0
          && boxes(chat.helperTurn({ id: "g5", kind: "guide", answer: without })) === 0,
          "no Example block → no box, in either stream");
    const spoken = host._answerSpeech(withEg);
    check(spoken.includes("A paragraph.") && !spoken.includes("has it now"), "the Example is not read aloud (figures stay on screen)");

    // The real content.
    const intent = (key) => CONTENT.intents.find((i) => i.key === key);
    for (const key of ["whoapproves", "stuckwaiting"]) {
        const it = intent(key);
        const a = { matched: true, key, label: it.label, show_me: it.show_me, blocks: it.blocks, source_kind: "" };
        const h = String(host.turnMarkup({ id: `r-${key}`, kind: "guide", answer: a }));
        check(boxes(h) === 1 && h.includes('data-act="c-show"'), `${key}: the Example box, Show me still offered`);
    }
}

// ============================================================ content
function contentSuite() {
    console.log("content — lesson L2 draws an Example on every step");
    const L2 = CONTENT.stations.find((s) => s.key === "payruns").lessons[0];
    const drawn = L2.steps.map((s) => boxes(lp.linesHTML(lp.stepView(s, "VN"), { text })));
    check(drawn.every((n) => n === 1), "every L2 step draws one Example box", drawn.join(","));
    const field = L2.steps.find((s) => s.field === "payruns.stage");
    const fh = lp.linesHTML(lp.stepView(field, "VN"), { text });
    check(fh.includes("A pay run is the job of paying one group of staff for one month.")
          && fh.includes("You get the December pay ready on the 26th."),
          "a field step: the field's plain first paragraph and its example");
}

egSuite();
stepSuite();
await answerSuite();
contentSuite();
summary();
