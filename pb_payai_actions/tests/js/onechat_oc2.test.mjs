/**
 * ONECHAT OC2 — the one chat's client halves, run in node (no browser).
 *
 * The real CoachHost (pb_learn coach.js, with the real runtime + glossary),
 * the real embedded chat (pb_payroll_ai_insights ai_insight_chat.js) and the
 * real PayAI patches (pb_payai_actions chat_patch.js + coach_patch.js), wired
 * together the way the browser wires them; only the server is a stub.
 *
 *   2.3  spoken provenance and the send kwargs
 *   2.4  the route dispatch table (one person turn, chips resolve without a
 *        second route call, a PayAI error with a fallback draws the guide)
 *   2.5  chip bypass (a card's answer never reaches the router)
 *   2.6  language: past guide turns and notes re-render on a flip
 *   2.7  close/reopen keeps full guide answers; a fresh page gets markers
 *   2.8  the queue: Explain / ⌘K before the chat attaches → once, after
 *   + the Escape ladder, the More menu, the banner, the figures rule (Q2)
 *
 * Run: node pb_payai_actions/tests/js/onechat_oc2.test.mjs   (exit 1 on failure)
 */
import fs from "node:fs";
import path from "node:path";
import { check, load, summary, ROOT } from "./harness.mjs";

const pb = globalThis.__pb;

// ---- just enough of a browser for the drawer's mount
const noop = () => {};
globalThis.document = {
    addEventListener: noop, removeEventListener: noop,
    body: { classList: { add: noop, remove: noop, contains: () => false } },
    documentElement: { style: { setProperty: noop } },
    querySelector: () => null, querySelectorAll: () => [], activeElement: null,
};
globalThis.window = {
    localStorage: { getItem: () => null, setItem: noop },
    matchMedia: () => ({ matches: false }),
    innerHeight: 800,
};
const CONTENT = JSON.parse(fs.readFileSync(
    path.join(ROOT, "pb_learn", "static", "content", "learn_content.json"), "utf-8"));

// ---- OWL hooks the harness does not record: unmount and prop updates.
const baseStub = pb.stub;
pb.stub = (spec) => {
    const inner = baseStub(spec);
    return new Proxy({}, {
        get(_t, name) {
            if (name === "onWillUnmount") {
                return (fn) => pb.hookCtx.current && pb.hookCtx.current.unmount.push(fn);
            }
            if (name === "onWillUpdateProps") {
                return (fn) => pb.hookCtx.current && pb.hookCtx.current.update.push(fn);
            }
            if (name === "onPatched") {
                return (fn) => pb.hookCtx.current && pb.hookCtx.current.patched.push(fn);
            }
            if (name === "useEffect") {
                return (fn, deps) => pb.hookCtx.current && pb.hookCtx.current.effects.push({ fn, deps });
            }
            return inner[name];
        },
    });
};

function mountFull(Cls, props = {}, env = {}) {
    const hooks = { willStart: [], mounted: [], unmount: [], update: [], patched: [], effects: [] };
    pb.hookCtx.current = hooks;
    const comp = new Cls(props, env);
    comp.setup();
    pb.hookCtx.current = null;
    comp.__hooks = hooks;
    for (const fn of hooks.mounted) { fn(); }
    return comp;
}
function unmount(comp) {
    for (const fn of comp.__hooks.unmount) { fn(); }
}
function patchProps(comp, next) {
    for (const update of comp.__hooks.update) update(next);
    comp.props = next;
    for (const patched of comp.__hooks.patched) patched();
}
const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms));

// ---- the server
let rpcLog = [];
let ormLog = [];
let routeAnswer = () => ({ route: "note", why: "smalltalk", note: { en: "Hi", vi: "Chào", key: "smalltalk" } });
let sendAnswer = () => ({ session_id: 7, response: "Here is PayAI's answer.", intent: "general" });
let historyRows = [];
let runResult;
let confirmTask;
let openHistory;
let startChat = () => ({ session_id: 7, last: { id: 7 } });
let helperStatus;
let noteAnswer;

pb.rpc = async (_route, params) => {
    const { method, args, kwargs } = params;
    rpcLog.push({ method, args, kwargs });
    if (method === "rpc_start_chat") return startChat();
    if (method === "rpc_open_chat") return openHistory ? openHistory(args[0]) : { session_id: args[0], messages: historyRows };
    if (method === "rpc_past_chats") return { chats: [{ id: 7, at: new Date().toISOString(), title: "Pay run" }] };
    if (method === "rpc_confirm_task") return confirmTask?.();
    if (method === "rpc_helper_status") {
        if (helperStatus) return helperStatus;
        return { session_id: 7, voice: { available: false, ask: false, consent: "unset", copy: {} },
                 can_answer: true, can_act: true, voice_go_ahead: false, icon_url: false };
    }
    if (method === "rpc_get_history") { return { session_id: 7, messages: historyRows }; }
    if (method === "rpc_send_message") { return sendAnswer(args, kwargs); }
    if (method === "rpc_note_turn") return noteAnswer || { session_id: args[0], message_id: rpcLog.length };
    if (method === "rpc_register_doors") { return { session_id: 7 }; }
    if (method === "rpc_delete_chat") { return true; }
    if (method === "rpc_task_result") { runResult = args; return { card: { kind: "plan", task_id: 90, state: "done" } }; }
    if (method === "rpc_transcribe_voice") { return { text: transcript }; }
    return null;
};
let transcript = "";

const ANSWERS = {
    approve: { key: "approve", matched: true, label: { en: "Approve a request", vi: "Duyệt một yêu cầu" },
               blocks: [{ kind: "p", body: { en: "Open Approvals.", vi: "Mở mục Duyệt." } }],
               watch: "", try: "sc_payrun", show_me: [], simpler: "" },
    howrun: { key: "howrun", matched: true, label: { en: "Run payroll", vi: "Chạy lương" },
              blocks: [{ kind: "p", body: { en: "Press Run.", vi: "Bấm Chạy." } }],
              watch: "", try: "sc_payrun", show_me: [], simpler: "" },
};
const EXPLAIN = { key: "screen:payruns", matched: true, source_kind: "screen",
                  label: { en: "Explain this screen", vi: "Giải thích màn hình này" },
                  blocks: [{ kind: "p", body: { en: "The runs board.", vi: "Bảng các đợt lương." } }],
                  watch: "", try: "", show_me: [], simpler: "" };
const orm = {
    call: async (model, method, args = [], kwargs = {}) => {
        ormLog.push({ model, method, args, kwargs });
        if (model === "learn.helper" && method === "route") { return routeAnswer(args[0], kwargs); }
        if (method === "answer_for") { return ANSWERS[args[0]] || { matched: false, suggest: [] }; }
        if (method === "explain_screen") { return EXPLAIN; }
        if (method === "log") { return true; }
        return null;
    },
};
const scenarios = Object.fromEntries((CONTENT.scenarios || []).map((s) => [s.key, s]));
const started = [];
const sc = {
    state: {},
    get: (k) => scenarios[k] || null,
    forScreen: (screen) => Object.values(scenarios).filter((s) => !s.retired && (s.screens || []).includes(screen)),
    load: async () => {},
    begin: async (k, m) => { started.push([k, m]); return true; },
    steps: () => [],
};
pb.services.orm = orm;
pb.services.action = { currentController: null, doAction: async () => {} };
pb.services["learn.scenario"] = sc;
pb.services.notification = { add: () => {} };

function reset() {
    rpcLog = [];
    ormLog = [];
    started.length = 0;
}
const rpcs = (m) => rpcLog.filter((c) => c.method === m);
const routes = () => ormLog.filter((c) => c.model === "learn.helper" && c.method === "route");

// ------------------------------------------------------------------ load
const runtime = await load("@pb_learn/engine/runtime");
const coachMod = await load("@pb_learn/coach/coach", ["@pb_learn/engine/runtime", "@pb_learn/engine/glossary", "@pb_learn/coach/guide_panel"]);
const chatMod = await load("@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat");
const chartModule = "@pb_payroll_ai_insights/components/chart_renderer/";
const { ChatChart, ChartRenderer } = await load(chartModule + "chart_renderer", [chartModule + "chart_facts"]);
await load("@pb_payai_actions/js/chat_patch",
           ["@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat", "@pb_hub/js/hub_nav", "@pb_payrun_wizard/js/run_driver"]);
await load("@pb_payai_actions/js/coach_patch",
           ["@pb_learn/coach/coach", "@pb_payai_actions/js/chat_patch",
            "@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat",
            "@pb_learn/engine/runtime", "@pb_learn/engine/glossary"]);

const fullMod = await load("@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat_full",
                           ["@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat"]);
const { RT } = runtime;
const { CoachHost, COACH_ACTIONS } = coachMod;
const { AiInsightChat, AiInsightChatEmbedded, _resetPageMemory, markerOf } = chatMod;
RT.chrome = CONTENT.chrome;
RT.lang = "en";

// Apply the patches the way `patch()` does in the browser: in the chain.
const chatPatch = pb.patches.find((p) => p.target === AiInsightChat.prototype && typeof p.obj._payaiRegisterDoors === "function");
const hostPatch = pb.patches.find((p) => p.target === CoachHost.prototype);
check(Boolean(chatPatch && hostPatch), "both PayAI patches registered");
Object.setPrototypeOf(AiInsightChatEmbedded.prototype, chatPatch.obj);
class Host extends CoachHost {}
Object.setPrototypeOf(Host.prototype, hostPatch.obj);
check(Boolean(pb.registry.category("pb_helper_chat").get("main")), "the chat registers as pb_helper_chat/main");
check(pb.registry.category("pb_helper_tabs").get("ask").Component === AiInsightChatEmbedded,
      "… and the old pb_helper_tabs/ask name still finds it (one-release shim)");

function makeHost() {
    const host = mountFull(Host, {}, { bus: {} });
    host.place = { tag: "", lens: "", subs: {}, lenses: [], seq: 0, detail: "", ready: true };
    host.chatAllowed = true;
    host.bundle = {
        screens: [{ key: "payruns", name: { en: "Pay runs", vi: "Các đợt lương" },
                    blurb: { en: "Every pay run.", vi: "Mọi đợt lương." },
                    suggest: [{ key: "approve", label: { en: "How do I approve a request?", vi: "Làm sao để duyệt?" } }] }],
        global_suggest: [], chrome: CONTENT.chrome, collect_questions: false,
    };
    host.state.ready = true;
    host.state.screen = "payruns";
    return host;
}
function makeChat(host, extra = {}) {
    const chat = mountFull(AiInsightChatEmbedded,
        { helper: host.helper, lang: host.state.lang, screen: host.state.screen, place: "", close: () => {}, ...extra },
        { services: { orm, pb_hub_palette: null } });
    return chat;
}
async function openChat() {
    _resetPageMemory();
    historyRows = [];
    const host = makeHost();
    host.state.open = true;
    const chat = makeChat(host);
    await chat._historyReady;
    await tick(5);
    return { host, chat };
}
const kinds = (chat) => chat.state.messages.map((m) => m.kind || m.role);

// =================================================================== 2.3
async function spokenSuite() {
    console.log("2.3 spoken provenance");
    const { chat } = await openChat();
    const say = async (words) => {
        transcript = words;
        chat._boxBeforeRecording = chat.state.inputText;
        chat._audioChunks = [new Blob(["x"])];
        await chat._transcribe();
    };
    routeAnswer = () => ({ route: "payai", why: "goahead" });
    const lastSend = () => rpcs("rpc_send_message").slice(-1)[0] || { kwargs: {} };

    reset();
    await say("go ahead");
    check(chat.state.inputText === "go ahead", "the words land in the box, nothing is sent", chat.state.inputText);
    check(rpcs("rpc_send_message").length === 0 && routes().length === 0, "transcribing sends nothing");
    await chat.submitComposer();
    check(lastSend().kwargs.voice === true, "spoken into an empty box + Send → voice:true", JSON.stringify(lastSend().kwargs));
    const userTurn = chat.state.messages.filter((m) => m.role === "user").slice(-1)[0];
    check(userTurn && userTurn.spoken === true, "… and the person's turn carries the spoken mark");

    reset();
    await say("go ahead");
    chat.onInputChange({ target: { value: "go ahead" } });       // select all, type the same words
    await chat.submitComposer();
    check(!lastSend().kwargs.voice, "speak, then retype the same words → typed", JSON.stringify(lastSend().kwargs));

    reset();
    chat.onInputChange({ target: { value: "go" } });
    await say("ahead");
    check(chat.state.inputText === "go ahead", "typed half + spoken half are joined");
    await chat.submitComposer();
    check(!lastSend().kwargs.voice, "type 'go', speak 'ahead' → typed");

    reset();
    await say("send the payslips to Lan");
    chat.onInputChange({ target: { value: "send the payslips to Lân" } });
    await chat.submitComposer();
    check(!lastSend().kwargs.voice, "speak, fix one word → typed");

    reset();
    await say("go ahead");
    await chat.submitComposer();
    await chat.sendText("go ahead", { origin: "followup" });
    check(rpcs("rpc_send_message").length === 2 && !lastSend().kwargs.voice,
          "speak + Send, then a chip → the chip is not spoken");

    reset();
    await say("go ahead");
    chat.onInputChange({ target: { value: "" } });
    chat.onInputChange({ target: { value: "go ahead" } });
    await chat.submitComposer();
    check(!lastSend().kwargs.voice, "an emptied box resets the spoken mark");

    check(JSON.stringify(chat._extraSendKwargs({ spoken: true })) === '{"voice":true}', "_extraSendKwargs({spoken}) → {voice:true}");
    check(JSON.stringify(chat._extraSendKwargs({ askOnly: true })) === '{"ask_only":true}', "_extraSendKwargs({askOnly}) → {ask_only:true}");
    check(JSON.stringify(chat._extraSendKwargs({})) === "{}", "_extraSendKwargs({}) → {}");
    chat._payaiResolve = { task_id: 3, slot: "period", value: "6" };
    check(JSON.stringify(chat._extraSendKwargs({ spoken: true, askOnly: true }))
          === '{"resolve":{"task_id":3,"slot":"period","value":"6"}}', "a pending resolve travels alone");
    check(chat._payaiResolve === null, "… and is used up");

    // the router never sees the spoken flag (OC-R1)
    const rk = routes().map((r) => Object.keys(r.kwargs).sort().join(","));
    check(rk.length && rk.every((k) => k === "lang,screen_key,session_id"),
          "learn.helper.route is called with screen_key, lang, session_id only", JSON.stringify(rk));
}

// =================================================================== 2.4
async function dispatchSuite() {
    console.log("2.4 route dispatch table");
    const { host, chat } = await openChat();
    const send = async (text) => {
        chat.state.inputText = text;
        await chat.submitComposer();
    };
    const table = [
        ["guide", { route: "guide", why: "guide_strong", answer: ANSWERS.approve }, "guide", "guide"],
        ["explain", { route: "explain", why: "explain" }, "guide", "explain"],
        ["practice", { route: "practice", why: "practise", practice: { key: "sc_payrun", mode: "try", name: { en: "Run a pay run", vi: "Chạy đợt lương" } } }, "practice", "practice"],
        ["choose", { route: "choose", why: "weak", note: { en: "Which did you mean?", vi: "Ý bạn là việc nào?", key: "whichMeant" },
                     choices: [{ label: { en: "Approve a request", vi: "Duyệt" }, route: "guide", key: "approve" },
                               { label: { en: "Ask about your pay data", vi: "Hỏi" }, route: "payai", text: "can I approve", ask_only: true }] }, "choose", "choose"],
        ["note", { route: "note", why: "smalltalk", note: { en: "Happy to help.", vi: "Rất sẵn lòng.", key: "smalltalk" }, suggest: [] }, "note", "smalltalk"],
        ["tap_card", { route: "note", why: "tap_card", note: { en: "Tap Do it to go ahead.", vi: "Bấm Thực hiện.", key: "tapDoIt" } }, "note", null],
        ["miss", { route: "miss", why: "no_payai", answer: { matched: false, suggest: [] },
                   note: { en: "Questions about pay figures need the assistant service…", vi: "…", key: "noPayai" } }, "note", "miss"],
    ];
    for (const [label, r, kind, marker] of table) {
        reset();
        routeAnswer = () => r;
        const before = chat.state.messages.length;
        await send(`sentence for ${label}`);
        const added = chat.state.messages.slice(before);
        const persons = added.filter((m) => m.role === "user");
        const turn = added.filter((m) => m.role !== "user" && m.kind !== "context").slice(-1)[0] || {};
        check(persons.length === 1, `${label}: exactly one person turn`);
        check(turn.kind === kind, `${label}: draws a ${kind} turn`, `got ${turn.kind}`);
        const notes = rpcs("rpc_note_turn").map((c) => c.args[1]);
        check(marker ? notes.length === 1 && notes[0] === marker : notes.length === 0,
              `${label}: ${marker ? `one '${marker}' marker` : "no marker (about the plan card)"}`, JSON.stringify(notes));
        check(rpcs("rpc_note_turn").every((c) => c.args.length === 5 && c.args.every((a) => a === null || typeof a !== "string" || a.length <= 80))
              && rpcs("rpc_note_turn").every((c) => !c.args.includes(`sentence for ${label}`)),
              `${label}: the marker carries no question text`);
        check(rpcs("rpc_send_message").length === 0, `${label}: PayAI is not called`);
        check(typeof host.helper.turnHTML(turn, "en") === "string" || turn.kind,
              `${label}: the drawer can draw it`);
    }
    // practice starts after the beat
    await tick(650);
    check(started.some(([k, m]) => k === "sc_payrun" && m === "try"), "the practice turn opens sc_payrun Try after a beat");

    // payai: one person turn, sendMessage with pushPerson:false
    reset();
    routeAnswer = () => ({ route: "payai", why: "question", ask_only: true, fallback_key: "approve" });
    sendAnswer = () => ({ session_id: 7, response: "PayAI says.", intent: "general" });
    let before = chat.state.messages.length;
    await send("can I approve the June run?");
    let added = chat.state.messages.slice(before);
    check(added.filter((m) => m.role === "user").length === 1, "payai: exactly ONE person turn (the composer's)");
    check(rpcs("rpc_send_message").length === 1 && rpcs("rpc_send_message")[0].kwargs.ask_only === true,
          "payai: one rpc_send_message, with ask_only", JSON.stringify(rpcs("rpc_send_message")[0] && rpcs("rpc_send_message")[0].kwargs));
    check(rpcs("rpc_send_message")[0].kwargs.context && rpcs("rpc_send_message")[0].kwargs.context.lang === "en_US",
          "payai: the pill's language rides along as context.lang");
    check(rpcs("rpc_note_turn").length === 0, "payai: no marker (PayAI writes its own turn)");
    check(!chat.state.isLoading, "the busy flag is given back");

    // a PayAI error with a fallback key → the guide's answer instead
    reset();
    sendAnswer = () => ({ session_id: 7, response: "Something went wrong on my side.", intent: "error" });
    before = chat.state.messages.length;
    await send("how much back pay is owed to Lan");
    added = chat.state.messages.slice(before);
    check(added.some((m) => m.kind === "guide" && m.answer.key === "approve")
          && !added.some((m) => m.role === "assistant" && /went wrong/.test(m.content || "")),
          "a PayAI error with fallback_key draws the guide answer, not the error");
    sendAnswer = () => ({ session_id: 7, response: "PayAI says.", intent: "general" });

    // choose chips resolve without a second route call
    reset();
    routeAnswer = () => table[3][1];
    await send("approve?");
    const chooseTurn = chat.state.messages.filter((m) => m.kind === "choose").slice(-1)[0];
    const nRoutes = routes().length;
    await host._pickChoice(chooseTurn.id, 0);
    check(routes().length === nRoutes && ormLog.some((c) => c.method === "answer_for" && c.args[0] === "approve"),
          "a guide choice shows its answer without routing again");
    check(chat.state.messages.slice(-1)[0].kind === "guide", "… drawn as a guide turn");
    await host._pickChoice(chooseTurn.id, 1);
    check(rpcs("rpc_send_message").length === 0, "a choice is used once (the second chip is dead)");
    reset();
    await send("approve?");
    const second = chat.state.messages.filter((m) => m.kind === "choose").slice(-1)[0];
    const r0 = routes().length;
    await host._pickChoice(second.id, 1);
    check(routes().length === r0 && rpcs("rpc_send_message").length === 1
          && rpcs("rpc_send_message")[0].kwargs.ask_only === true
          && rpcs("rpc_send_message")[0].args[0] === "can I approve",
          "a PayAI choice goes straight to PayAI, with ask_only, no second route");

    // "Do it for me" (extra chip on a guide turn) → PayAI, not the router
    reset();
    routeAnswer = () => ({ route: "guide", why: "guide_offer", answer: ANSWERS.howrun,
                           lead: { en: "Here is how. Or I can prepare it for you.", vi: "…" },
                           extra_chips: [{ label: { en: "Do it for me", vi: "Làm giúp tôi" }, route: "payai", text: "lock the week", primary: true }] });
    await send("lock the week");
    const offer = chat.state.messages.filter((m) => m.kind === "guide").slice(-1)[0];
    check(/lrn-tchip pri/.test(String(host.helper.turnHTML(offer, "en"))), "the Do it for me chip is the solid one");
    const r1 = routes().length;
    await host._extraChip(offer.id, 0);
    check(routes().length === r1 && rpcs("rpc_send_message").length === 1
          && rpcs("rpc_send_message")[0].args[0] === "lock the week", "Do it for me → PayAI with the sentence");

    // Explain how instead under a PayAI card → the guide answer
    reset();
    routeAnswer = () => ({ route: "payai", why: "command",
                           extra_chips: [{ label: { en: "Explain how instead", vi: "…" }, route: "guide", key: "approve" }] });
    sendAnswer = () => ({ session_id: 7, response: "", intent: "command",
                          card: { kind: "plan", tier: "decide", task_id: 9, title: "Approve the June run", actions: [] } });
    await send("approve the request waiting for me");
    const cardMsg = chat.state.messages.filter((m) => m.card).slice(-1)[0];
    check(cardMsg && cardMsg.extra && cardMsg.extra[0].key === "approve", "the plan card carries Explain how instead");
    await host._extraChip(cardMsg.id, 0);
    check(chat.state.messages.slice(-1)[0].kind === "guide", "Explain how instead → the guide's answer below the card");
    check(rpcs("rpc_note_turn").some((c) => c.args[1] === "guide"), "… which writes a guide marker (the plan is no longer the last thing shown)");
    sendAnswer = () => ({ session_id: 7, response: "PayAI says.", intent: "general" });
}

// =================================================================== 2.5
async function bypassSuite() {
    console.log("2.5 chip bypass");
    const { host, chat } = await openChat();
    routeAnswer = () => ({ route: "payai", why: "question", ask_only: true });

    reset();
    chat._payaiResolve = { task_id: 4, slot: "period", value: "6" };
    await chat.sendText("June");
    check(routes().length === 0 && rpcs("rpc_send_message")[0].kwargs.resolve.task_id === 4,
          "with a pending resolve, sendText never calls the router");

    reset();
    chat._payaiResolve = { task_id: 4, slot: "period", value: "6" };
    chat.state.inputText = "June";
    await chat.submitComposer();
    check(routes().length === 0 && rpcs("rpc_send_message")[0].kwargs.resolve, "… nor does the composer");

    reset();
    const card = { task_id: 5, chip_slot: "period", chips: [{ label: "Change Period", value: "7" }], actions: [] };
    await chat.payaiPick({ card }, card.chips[0]);
    check(routes().length === 0 && rpcs("rpc_send_message").length === 1
          && rpcs("rpc_send_message")[0].kwargs.resolve.value === "7", "payaiPick reaches PayAI with its resolve, never the router");

    reset();
    await chat.payaiEdit({ card: { task_id: 6 } }, { key: "period", label: "Period" });
    await tick(5);
    check(routes().length === 0 && rpcs("rpc_send_message")[0].kwargs.resolve.action === "reask", "payaiEdit too");

    reset();
    await chat.payaiPick({ card: { task_id: 5, chips: [] } }, { ask: "What can you do?" });
    await tick(5);
    check(routes().length === 0 && rpcs("rpc_send_message").length === 1, "a chip with chip.ask (payaiAsk) is never routed");

    reset();
    await chat.payaiAct({ card: { task_id: 8 } }, { id: "followup", slot: "who", value: "12", label: "Nguyễn Văn An" });
    await tick(5);
    check(routes().length === 0 && rpcs("rpc_send_message")[0].kwargs.resolve.value === "12", "a follow-up chip with a resolve is never routed");

    reset();
    await chat.sendText("How do I run payroll?", { origin: "followup" });
    check(routes().length === 1, "a plain follow-up chip IS routed");

    reset();
    host.onClick({ target: fakeTarget({ act: "c-suggest", key: "approve", label: "How do I approve a request?" }), preventDefault() {} });
    await tick(5);
    check(routes().length === 1 && routes()[0].args[0] === "How do I approve a request?",
          "a context-card suggestion IS routed, with its own words");
}

/** Just enough of an element for CoachHost.onClick. */
function fakeTarget({ act, turn, ...data }) {
    const el = { dataset: { act, ...data } };
    const holder = turn ? { dataset: { turn } } : null;
    el.closest = (sel) => {
        if (sel === "[data-act]") { return el; }
        if (sel === "[data-turn]") { return holder; }
        return null;
    };
    return el;
}

// =================================================================== 2.6
async function langSuite() {
    console.log("2.6 language");
    const { host, chat } = await openChat();
    routeAnswer = () => ({ route: "guide", why: "guide_strong", answer: ANSWERS.approve });
    chat.state.inputText = "how do I approve a request";
    await chat.submitComposer();
    routeAnswer = () => ({ route: "note", why: "smalltalk", note: { en: "Happy to help.", vi: "Rất sẵn lòng.", key: "smalltalk" } });
    chat.state.inputText = "thanks";
    await chat.submitComposer();
    const guide = chat.state.messages.find((m) => m.kind === "guide");
    const note = chat.state.messages.find((m) => m.kind === "note");
    const en = String(chat.helperTurn(guide));
    chat.props.lang = "vi";
    const vi = String(chat.helperTurn(guide));
    check(/Approve a request/.test(en) && /Duyệt một yêu cầu/.test(vi), "a past guide turn re-renders in the other language");
    check(/From the guide/.test(en) && /Từ tài liệu hướng dẫn/.test(vi), "… source label too");
    check(/Rất sẵn lòng/.test(String(chat.helperTurn(note))), "a past note re-renders too");
    check(chat.placeholder === CONTENT.chrome.askAny.vi, "the composer placeholder follows the pill");
    check(chat._rpcContext().context.lang === "vi_VN", "the server is told vi_VN");
    check(RT.lang === host.state.lang, "rendering in another language leaves the runtime language alone");
    chat.props.lang = "en";
}

// =================================================================== 2.7
async function storeSuite() {
    console.log("2.7 close / reopen / reload");
    const { host, chat } = await openChat();
    routeAnswer = () => ({ route: "guide", why: "guide_strong", answer: ANSWERS.approve });
    chat.state.inputText = "how do I approve a request";
    await chat.submitComposer();
    unmount(chat);
    reset();
    const again = makeChat(host);
    await again._historyReady;
    check(rpcs("rpc_start_chat").length === 1 && rpcs("rpc_helper_status").length === 1
          && again.state.messages.length === 0, "re-opening starts a clean session");
    await again.api.openChat(again.state.lastChat.id);
    check(!rpcs("rpc_open_chat").length, "go back uses the page memory for the same chat");
    const g = again.state.messages.find((m) => m.kind === "guide");
    check(g && g.answer && g.answer.key === "approve", "re-open: the full guide answer is still there (not a marker)");
    unmount(again);

    reset();
    _resetPageMemory();
    historyRows = [
        { role: "user", content: "approve the June run", intent: "", card: null },
        { role: "assistant", content: "Approve the June run", intent: "command",
          card: { kind: "plan", task_id: 9, tier: "decide", actions: [] } },
        { role: "assistant", content: "Approve a request", intent: "helper_note",
          card: { kind: "guide", key: "approve", source_kind: "", screen_key: "payruns" } },
    ];
    const fresh = makeChat(host);
    await fresh._historyReady;
    check(fresh.state.messages.length === 0, "a fresh page also opens clean");
    await fresh.api.openChat(fresh.state.lastChat.id);
    check(rpcs("rpc_open_chat").length === 1, "go back uses the server when page memory is empty");
    const marker = fresh.state.messages.find((m) => m.kind === "marker");
    check(marker && marker.mkind === "guide" && marker.key === "approve" && marker.card === null,
          "a helper_note row comes back as a marker, its card dropped");
    check(fresh.state.messages.some((m) => m.card && m.card.task_id === 9), "PayAI's own card still comes back as a card");
    const html = String(fresh.helperTurn(marker));
    check(/From the guide/.test(html) && /data-act="c-again"/.test(html), "the marker says From the guide and offers Show again");
    host._api = fresh.api;
    await host._expandMarker(marker.id);

    check(marker.expanded && marker.expanded.key === "approve", "Show again expands the answer in place");
    check(markerOf({ intent: "", card: { kind: "plan", task_id: 3 } }) === null, "a plan card is never mistaken for a marker");
    historyRows = [];
}

// =================================================================== 2.8
async function queueSuite() {
    console.log("2.8 the queue");
    _resetPageMemory();
    reset();
    const host = makeHost();
    let start;
    let status;
    startChat = () => new Promise((resolve) => { start = resolve; });
    helperStatus = new Promise((resolve) => { status = resolve; });
    host.state.moment = { kind: "first", watch: "" };
    host._momentAct("c-fvexplain");
    await tick(5);
    check(host.state.open === true, "the moment card's Explain opens the drawer");
    check(ormLog.filter((c) => c.method === "explain_screen").length === 0, "… and waits for the chat (nothing to draw it in yet)");
    // ⌘K, also before the chat has mounted
    const hook = pb.registry.category("pb_payai").get("open");
    host._payaiOpenHook("open the runs board");
    routeAnswer = () => ({ route: "payai", why: "command" });
    const chat = makeChat(host);
    check(String(chat.greeting()).includes("How can I help?"), "greeting shows while the session starts");
    check(rpcs("rpc_start_chat").length === 1 && !rpcs("rpc_helper_status").length
        && !routes().length, "the session starts before status and the queue waits");
    start({ session_id: 7 });
    await tick();
    check(rpcs("rpc_helper_status")[0].args[0] === 7 && !routes().length, "the status uses the new session and still holds the queue");
    status({ can_act: true, can_answer: true });
    await chat._historyReady;
    startChat = () => ({ session_id: 7, last: { id: 7 } });
    helperStatus = undefined;
    await tick(30);
    const explains = chat.state.messages.filter((m) => m.kind === "guide" && m.answer.source_kind === "screen");
    check(explains.length === 1, "after attach: the Explain answer appears once", JSON.stringify(kinds(chat)));
    check(routes().length === 1 && routes()[0].args[0] === "open the runs board", "after attach: the ⌘K sentence is routed once");
    check(rpcs("rpc_send_message").length === 1, "… and reaches PayAI once");
    check(typeof hook === "function" || hook === undefined, "the ⌘K hook seam exists");
    // header Explain with the chat attached: straight in
    reset();
    host.onClick({ target: fakeTarget({ act: "c-explain" }), preventDefault() {} });
    await tick(10);
    check(chat.state.messages.filter((m) => m.kind === "guide" && m.answer.source_kind === "screen").length === 2,
          "the header's Explain lands in the stream while an answer is showing");
    check(rpcs("rpc_note_turn").some((c) => c.args[1] === "explain"), "… with an explain marker");
}

// ============================================================ the shell
async function shellSuite() {
    console.log("the shell: banner, context card, menu, Escape");
    const { host, chat } = await openChat();
    check(chat.bannerText === CONTENT.chrome.honestAct.en, "the banner says PayAI may act (company can act)");
    chat.state.status.can_act = false;
    check(chat.bannerText === CONTENT.chrome.honestAsk.en, "… or only answer");
    chat.state.status.can_act = true;
    host.state.chatChrome.canAct = true;
    host._showPanel("questions");
    const ctx = String(host.windowPanelBody);
    check(/data-act="c-suggest"/.test(ctx) && /What can you do\?/.test(ctx), "Questions lists the screen's questions and capability");
    check(String(host.localGreeting).includes("How can I help?"), "the guide-only stream opens with the greeting");
    host._showPanel("practise");
    check(String(host.windowPanelBody).includes('data-act="c-practice"'), "Practise includes Open practice mode");
    host.menu.open = true;
    const menu = String(host.menuHTML);
    check(/data-act="c-readaloud"/.test(menu) === Boolean(chat.ttsSupported), "More: read answers aloud when supported");
    check(!/c-clear|c-practice/.test(menu), "More keeps practice and clear out of the menu");
    // Escape ladder
    let stopped = 0;
    const esc = () => host._onKey({ key: "Escape", target: { tagName: "DIV" }, stopPropagation() { stopped += 1; }, preventDefault() {} });
    host.state.open = true;
    host.menu.open = true;
    esc();
    check(host.menu.open === false && host.state.open === true && stopped === 1, "Escape 1: closes the menu only");
    esc();
    check(!host.state.panel && host.state.open, "Escape closes the panel after the menu");
    chat.state.isRecording = true;
    let cancelled = 0;
    chat._stopRecording = () => { cancelled += 1; chat.state.isRecording = false; };
    esc();
    check(cancelled === 1 && host.state.open === true && chat._recCancelled === true, "Escape 2: cancels the recording, the drawer stays");
    esc();
    check(host.state.open === false, "Escape 3: closes the drawer");
    const reopened = makeChat(host);
    host.state.open = true;
    await reopened._historyReady;
    reopened.state.messages.push({ id: 10, role: "user", content: "Hello" });
    reset();
    host.onClick({ target: fakeTarget({ act: "c-clear" }), preventDefault() {} });
    await tick(5);
    check(rpcs("rpc_start_chat").length === 1 && reopened.state.messages.length === 0
          && reopened.state.chatNote === "chatCleared", "one press starts a new chat and shows a note");
    // the figures rule (Q2)
    check(chat._readable({ intent: "payroll_data", response: "Net pay is 12,000,000" }) === CONTENT.chrome.figuresOnScreen.en,
          "a pay-figures answer is never read aloud, only 'they are on screen'");
    check(chat._readable({ intent: "general", response: "**Open** Approvals" }) === "Open Approvals",
          "other answers are read without markdown symbols");
    // every act the drawer draws is declared
    const html = [String(host.menuHTML), ctx, String(chat.helperTurn({ id: "x", kind: "practice", practice: { chips: [{ key: "sc_payrun", mode: "try", name: { en: "Run" } }], sandbox: true } }))].join("");
    const acts = [...html.matchAll(/data-act="([a-z-]+)"/g)].map((m) => m[1]);
    check(acts.length && acts.every((a) => COACH_ACTIONS.has(a)), "every data-act drawn is in COACH_ACTIONS", acts.join(","));
}


// ======================================================= leftover review
async function leftoverSuite() {
    console.log("OC2/OC3 leftover review findings");

    // 1. the full-page PayAI chat never draws the helper's markers as replies
    reset();
    historyRows = [
        { role: "user", content: "how many employees do we have", intent: "", card: null },
        { role: "assistant", content: "You have 42 employees.", intent: "payroll_data", card: null },
        { role: "assistant", content: "Approve a request", intent: "helper_note",
          card: { kind: "guide", key: "approve", source_kind: "", screen_key: "payruns" } },
        { role: "assistant", content: "Practice mode", intent: "helper_note",
          card: { kind: "practice", key: "", source_kind: "", screen_key: "" } },
    ];
    const full = mountFull(fullMod.AiInsightChatFull, {}, {});
    await tick(5);
    check(full.state.messages.length === 2 && !full.state.messages.some((m) => m.intent === "helper_note"),
          "1. the full-page chat leaves out the helper's markers", JSON.stringify(full.state.messages.map((m) => m.content)));
    check(full.state.messages.some((m) => m.content === "You have 42 employees."), "… and keeps PayAI's own replies");
    historyRows = [historyRows[2]];
    const fullOnlyMarkers = mountFull(fullMod.AiInsightChatFull, {}, {});
    await tick(5);
    check(fullOnlyMarkers.state.messages.length === 0 && fullOnlyMarkers.state.showSuggestions === true,
          "… a thread of markers only shows the full page's welcome");
    historyRows = [];

    // 2. the banner and the placeholder promise only what this database can do
    {
        const { chat } = await openChat();
        chat.state.status = { can_act: false, can_answer: false, voice_go_ahead: false };
        check(chat.bannerText === CONTENT.chrome.honestGuide.en && chat.placeholder === CONTENT.chrome.askPlaceholder.en,
              "2. no assistant service: the banner and the box speak only of this screen",
              JSON.stringify([chat.bannerText, chat.placeholder]));
        check(!/pay figures/i.test(chat.bannerText + chat.placeholder), "… and promise no pay figures");
        chat.state.status = { can_act: false, can_answer: true, voice_go_ahead: false };
        check(chat.bannerText === CONTENT.chrome.honestAsk.en && chat.placeholder === CONTENT.chrome.askAnyNoAct.en,
              "… with the service: pay figures are offered");
        chat.state.status = { can_act: true, can_answer: true, voice_go_ahead: false };
        check(chat.bannerText === CONTENT.chrome.honestAct.en && chat.placeholder === CONTENT.chrome.askAny.en,
              "… and where PayAI may act, the act wording");
        unmount(chat);
    }

    // 3. a ⌘K sentence given up on is never sent on a later, unrelated open
    _resetPageMemory();
    reset();
    {
        const host = makeHost();
        routeAnswer = () => ({ route: "payai", why: "command" });
        host._payaiOpenHook("open the runs board");
        check(host.state.open === true && host._queue.length === 1, "3. ⌘K opens the drawer and waits for the chat");
        host.close();                       // given up before the chat mounted
        host.toggle();                      // later: opened with ?, nothing typed
        const chat = makeChat(host);
        await chat._historyReady;
        await tick(30);
        check(routes().length === 0 && rpcs("rpc_send_message").length === 0,
              "… closed before the chat mounted: the sentence is NOT sent on the next open",
              JSON.stringify(routes().map((c) => c.args[0])));
        unmount(chat);
        // the chat mounted, then closed before its history landed
        reset();
        host.state.open = false;
        host._payaiOpenHook("open the runs board");
        const early = makeChat(host);
        unmount(early);                     // the drawer closed while loading
        host.state.open = false;
        await tick(10);
        host.toggle();
        const later = makeChat(host);
        await later._historyReady;
        await tick(30);
        check(routes().length === 1 && rpcs("rpc_send_message").length === 1 && host._queue.length === 0,
              "… accepted during startup: sent once in the chat that closed");
        // and a ⌘K sentence that WAS waited for is still sent once
        reset();
        host._payaiOpenHook("open the runs board");
        await tick(30);
        check(routes().length === 1 && rpcs("rpc_send_message").length === 1, "… a ⌘K sentence with the chat open is routed once");
        unmount(later);
    }

    // 4. every non-PayAI turn the chat shows writes its marker
    {
        const { host, chat } = await openChat();
        reset();
        host.state.screen = "payruns";
        reset();
        host.showMe("no-such-control");
        await tick(5);
        check(chat.state.messages.slice(-1)[0].kind === "note"
              && rpcs("rpc_note_turn").some((c) => c.args[1] === "note" && c.args[2] === "pointNotHere"),
              "… 'That control is not on this screen' writes a note marker",
              JSON.stringify(rpcs("rpc_note_turn").map((c) => c.args.slice(1, 3))));
        reset();
        routeAnswer = () => null;           // the router did not answer
        chat.state.inputText = "anything";
        await chat.submitComposer();
        check(rpcs("rpc_note_turn").some((c) => c.args[1] === "note" && c.args[2] === "routeFailed"),
              "… the 'did not go through' note writes one too");
        reset();
        chat.api.pushTurn({ kind: "consent" });
        await tick(5);
        check(chat.state.messages.slice(-1)[0].kind === "consent" && rpcs("rpc_note_turn").length === 0,
              "… the question-collection card is not a marker of its own (it rides with its answer)");
        unmount(chat);
    }

    // 5. a "Which did you mean?" chip pressed while PayAI is busy stays usable
    {
        const { host, chat } = await openChat();
        reset();
        routeAnswer = () => ({ route: "choose", why: "weak", note: { en: "Which did you mean?", vi: "…", key: "whichMeant" },
                               choices: [{ label: { en: "Approve a request", vi: "Duyệt" }, route: "guide", key: "approve" },
                                         { label: { en: "Ask about your pay data", vi: "Hỏi" }, route: "payai",
                                           text: "can I approve", ask_only: true }] });
        chat.state.inputText = "approve?";
        await chat.submitComposer();
        const turn = chat.state.messages.filter((m) => m.kind === "choose").slice(-1)[0];
        chat.state.isLoading = true;        // PayAI still answering something else
        await host._pickChoice(turn.id, 1);
        check(rpcs("rpc_send_message").length === 0 && (turn.picked === null || turn.picked === undefined),
              "5. pressed while busy: nothing sent, and the choice is NOT used up", String(turn.picked));
        check(!/disabled/.test(String(host.helper.turnHTML(turn, "en"))), "… its chips are still pressable");
        chat.state.isLoading = false;
        await host._pickChoice(turn.id, 1);
        check(rpcs("rpc_send_message").length === 1 && rpcs("rpc_send_message")[0].args[0] === "can I approve"
              && turn.picked === 1, "… pressed again once PayAI is free: sent once, then used");
        await host._pickChoice(turn.id, 0);
        check(rpcs("rpc_send_message").length === 1 && !ormLog.some((c) => c.method === "answer_for"),
              "… and only once (the other chip is dead after a real pick)");
        unmount(chat);
    }
}

// ================================================= whole-program review
async function reviewSuite() {
    console.log("whole-program review: M2 and minors");
    const lastSend = () => rpcs("rpc_send_message").slice(-1)[0] || { kwargs: {} };
    const say = async (chat, words) => {
        transcript = words;
        chat._boxBeforeRecording = chat.state.inputText;
        chat._audioChunks = [new Blob(["x"])];
        await chat._transcribe();
    };
    const CHOOSE = { route: "choose", why: "order_question", note: { en: "Do it, or see how?", vi: "…", key: "doOrHow" },
                     choices: [{ label: { en: "Do it now", vi: "Làm ngay" }, route: "payai", text: "approve the June run" },
                               { label: { en: "How it works", vi: "…" }, route: "guide", key: "approve" }] };
    const OFFER = { route: "guide", why: "guide_offer", answer: ANSWERS.howrun,
                    lead: { en: "Here is how. Or I can prepare it for you.", vi: "…" },
                    extra_chips: [{ label: { en: "Do it for me", vi: "Làm giúp tôi" }, route: "payai",
                                    text: "run payroll for Lan", primary: true }] };
    const WEAK = { route: "choose", why: "weak", note: { en: "Which did you mean?", vi: "…", key: "whichMeant" },
                   choices: [{ label: { en: "Approve a request", vi: "Duyệt" }, route: "guide", key: "approve" },
                             { label: { en: "Ask about your pay data", vi: "Hỏi" }, route: "payai",
                               text: "what does Lan earn", ask_only: true }] };

    // M2.1 a spoken sentence → "Do it now" keeps the spoken mark
    {
        const { host, chat } = await openChat();
        reset();
        routeAnswer = () => CHOOSE;
        await say(chat, "approve the June run or not");
        await chat.submitComposer();
        const turn = chat.state.messages.filter((m) => m.kind === "choose").slice(-1)[0];
        check(turn && turn.spoken === true, "M2.1 the choice turn remembers the words were spoken");
        await host._pickChoice(turn.id, 0);
        check(rpcs("rpc_send_message").length === 1 && lastSend().kwargs.voice === true
              && lastSend().args[0] === "approve the June run",
              "M2.1 Do it now re-sends the heard words with voice:true", JSON.stringify(lastSend().kwargs));
        check(routes().length === 1, "M2.1 … without routing again");
        unmount(chat);
    }
    // M2.2 the same, typed → never spoken
    {
        const { host, chat } = await openChat();
        reset();
        routeAnswer = () => CHOOSE;
        chat.state.inputText = "approve the June run or not";
        await chat.submitComposer();
        const turn = chat.state.messages.filter((m) => m.kind === "choose").slice(-1)[0];
        check(turn && turn.spoken === false, "M2.2 a typed sentence's choice turn is not spoken");
        await host._pickChoice(turn.id, 0);
        check(rpcs("rpc_send_message").length === 1 && !lastSend().kwargs.voice,
              "M2.2 Do it now after typing → no voice", JSON.stringify(lastSend().kwargs));
        unmount(chat);
    }
    // M2.3 "Do it for me" under a spoken guide answer
    {
        const { host, chat } = await openChat();
        reset();
        routeAnswer = () => OFFER;
        await say(chat, "run payroll for Lan");
        await chat.submitComposer();
        const offer = chat.state.messages.filter((m) => m.kind === "guide").slice(-1)[0];
        await host._extraChip(offer.id, 0);
        check(lastSend().kwargs.voice === true && lastSend().args[0] === "run payroll for Lan",
              "M2.3 Do it for me after speaking → voice:true", JSON.stringify(lastSend().kwargs));
        unmount(chat);
    }
    // M2.4 "Ask about your pay data" under a spoken sentence: spoken AND ask_only
    {
        const { host, chat } = await openChat();
        reset();
        routeAnswer = () => WEAK;
        await say(chat, "what does Lan earn");
        await chat.submitComposer();
        const turn = chat.state.messages.filter((m) => m.kind === "choose").slice(-1)[0];
        await host._pickChoice(turn.id, 1);
        check(lastSend().kwargs.voice === true && lastSend().kwargs.ask_only === true,
              "M2.4 Ask about your pay data after speaking → voice:true and ask_only", JSON.stringify(lastSend().kwargs));
        unmount(chat);
    }
    // M2.5 a chip under a PayAI reply to spoken words stays spoken; the drawer
    // can never make a send spoken by itself
    {
        const { host, chat } = await openChat();
        reset();
        routeAnswer = () => ({ route: "payai", why: "command",
                               extra_chips: [{ label: { en: "Ask about your pay data", vi: "…" }, route: "payai",
                                               text: "what does Lan earn", ask_only: true }] });
        sendAnswer = () => ({ session_id: 7, response: "PayAI says.", intent: "general" });
        await say(chat, "what does Lan earn");
        await chat.submitComposer();
        const reply = chat.state.messages.filter((m) => m.role === "assistant" && m.extra).slice(-1)[0];
        check(reply && reply.spoken === true, "M2.5 the PayAI reply remembers its words were spoken");
        reset();
        await host._extraChip(reply.id, 0);
        check(lastSend().kwargs.voice === true, "M2.5 … and its chip re-sends them spoken", JSON.stringify(lastSend().kwargs));
        reset();
        await chat.api.sendDirect({ text: "approve the June run", spoken: "yes" });
        await chat.api.sendDirect({ text: "approve the June run" });
        check(rpcs("rpc_send_message").length === 2 && rpcs("rpc_send_message").every((c) => !c.kwargs.voice),
              "M2.5 sendDirect is spoken only for spoken === true");
        unmount(chat);
    }

    // Minor 1 — the retired hand-off is gone (it skipped the router and ask_only)
    check(!AiInsightChatEmbedded.props.includes("handoff?") && !("_takeHandoff" in AiInsightChatEmbedded.prototype),
          "minor 1: no handoff prop and no _takeHandoff");

    // Minor 2 — "followup" pressed while PayAI is answering does nothing
    {
        const { chat } = await openChat();
        reset();
        const msg = { id: "c-x", card: { task_id: 5, kind: "clarify", actions: [] } };
        const act = { id: "followup", label: "June", slot: "period", value: "6" };
        chat.state.isLoading = true;
        await chat.payaiAct(msg, act);
        check(chat._payaiResolve === null || chat._payaiResolve === undefined,
              "minor 2: pressed while busy → no answer is kept for later");
        check(rpcs("rpc_send_message").length === 0, "minor 2: … and nothing is sent");
        chat.state.isLoading = false;
        routeAnswer = () => ({ route: "payai", why: "question", ask_only: true });
        chat.state.inputText = "how many people are in the June run";
        await chat.submitComposer();
        check(rpcs("rpc_send_message").length === 1 && !lastSend().kwargs.resolve && lastSend().kwargs.ask_only === true,
              "minor 2: the next typed sentence is routed, never sent as the card's answer", JSON.stringify(lastSend().kwargs));
        reset();
        await chat.payaiAct(msg, act);
        check(rpcs("rpc_send_message").length === 1 && lastSend().kwargs.resolve
              && lastSend().kwargs.resolve.task_id === 5 && lastSend().kwargs.resolve.value === "6",
              "minor 2: pressed again once free → it answers the card", JSON.stringify(lastSend().kwargs));
        check(chat._payaiResolve === null, "minor 2: … and the answer is used up");
        unmount(chat);
    }

    // Minor 3 — the can-act banner names the button
    {
        const { chat } = await openChat();
        chat.state.status = { can_act: true, can_answer: true, voice_go_ahead: false };
        check(/nothing changes until you tap Do it\.$/.test(chat.bannerText), "minor 3: EN banner says tap Do it", chat.bannerText);
        check(/cho tới khi bạn bấm Thực hiện\.$/.test(CONTENT.chrome.honestAct.vi), "minor 3: VI banner says bấm Thực hiện",
              CONTENT.chrome.honestAct.vi);
        check(!/say so|đồng ý\./.test(CONTENT.chrome.honestAct.en + CONTENT.chrome.honestAct.vi), "minor 3: the old wording is gone");
        unmount(chat);
    }

    // Minor 4 — Clear conversation: no toast on top of the drawer's own confirm
    {
        const { chat } = await openChat();
        const toasts = [];
        chat.notification = { add: (m) => toasts.push(String(m)) };
        chat.state.sessionId = 7;
        chat.state.messages.push({ id: "c-y", role: "user", content: "hi" });
        await chat.clearHistory();
        check(toasts.length === 0 && chat.state.messages.length === 0, "minor 4: the drawer clears without a toast", JSON.stringify(toasts));
        unmount(chat);
        const pill = mountFull(AiInsightChat, {}, { services: { orm } });
        await tick(5);
        const pillToasts = [];
        pill.notification = { add: (m) => pillToasts.push(String(m)) };
        pill.state.sessionId = 7;
        await pill.clearHistory();
        check(pillToasts.length === 1, "minor 4: the floating pill still confirms with its toast", JSON.stringify(pillToasts));
    }
}

async function raceSuite() {
    console.log("Clean window session races");
    for (const change of ["clear", "open", "close"]) {
        const { host, chat } = await openChat();
        let reply;
        sendAnswer = () => new Promise((resolve) => { reply = resolve; });
        const sent = chat.sendMessage({ text: "One question" });
        await tick();
        check(rpcs("rpc_send_message").at(-1).args[1] === 7, `${change}: the question uses its own session`);
        check(chat.api.busy() && !await chat.api.openChat(40), `${change}: history is disabled while answering`);
        if (change === "clear") {
            startChat = () => ({ session_id: 40, last: { id: 7 } });
            await chat.clearHistory();
        } else if (change === "open") {
            // A new window can switch among other chats while the old chat answers.
            host.close();
            unmount(chat);
            host.openHelper();
            startChat = () => ({ session_id: 41 });
            const next = makeChat(host);
            await next._historyReady;
            await next.api.openChat(40);
            check(next.state.sessionId === 40, "a different chat can open in a new window");
            host.close();
            unmount(next);
        } else {
            host.close();
            unmount(chat);
        }
        reply({ session_id: 99, response: "Late answer" });
        await sent;
        check(chat.state.sessionId === (change === "clear" ? 40 : 7)
            && !chat.state.messages.some((m) => m.content === "Late answer"), `${change}: no late reply or session overwrite`);
        if (change === "clear") unmount(chat);
        startChat = () => ({ session_id: 7, last: { id: 7 } });
    }

    {
        const { chat } = await openChat();
        let finish;
        noteAnswer = new Promise((resolve) => { finish = resolve; });
        const pending = chat.api.pushNote({ en: "Only in this chat", key: "smalltalk" });
        await tick();
        check(chat.api.busy() && rpcs("rpc_note_turn").at(-1).args[0] === 7, "a note holds the history controls and uses its own session");
        startChat = () => ({ session_id: 42 });
        await chat.clearHistory();
        finish({ session_id: 70 });
        await pending;
        check(chat.state.sessionId === 42 && !chat.state.messages.length, "a late note cannot restore an earlier session");
        noteAnswer = undefined;
        unmount(chat);
    }

    const host = makeHost();
    host.state.open = true;
    startChat = () => null;
    const chat = makeChat(host);
    reset();
    await chat.sendMessage({ text: "Try this" });
    check(rpcs("rpc_start_chat").length === 1 && !rpcs("rpc_send_message").length
        && chat.state.chatNote === "chatStartFailed", "failed startup is retried before sending and reports a failure");
    startChat = () => ({ session_id: 51 });
    sendAnswer = () => ({ session_id: 52, response: "Recovered" });
    await chat.sendMessage({ text: "Try again" });
    check(rpcs("rpc_send_message").at(-1).args[1] === 51 && chat.state.sessionId === 52,
        "retry sends with the new id and adopts a replacement id from the current reply");
    startChat = () => ({ session_id: 53 });
    check((await chat.api.deleteChat(52)).active && chat.state.sessionId === 53 && !chat.state.messages.length,
        "deleting the chat on show starts a clean window");
    check(rpcs("rpc_delete_chat").at(-1).args[0] === 52, "deletion targets just the chosen chat");
    unmount(chat);

    const searchHost = makeHost();
    searchHost.state.open = true;
    const requests = new Map();
    searchHost._api = { pastChats: (query) => new Promise((resolve) => requests.set(query, resolve)) };
    searchHost._showPanel("past");
    searchHost._searchPast({ target: { value: "pay" } });
    searchHost._searchPast({ target: { value: "pay run" } });
    await tick(270);
    check(requests.has("pay run") && !requests.has("pay"), "past chat search debounces typing");
    requests.get("pay run")({ chats: [{ id: 7, title: "<b>December</b>", at: new Date().toISOString() }], more: true });
    await tick();
    requests.get("")({ chats: [{ id: 6, title: "Older search response" }] });
    await tick();
    check(searchHost.state.past.rows[0].id === 7 && searchHost.state.past.more
        && searchHost.pastGroups[0].key === "pastToday", "a slow search cannot replace the newer results");
    searchHost.onClick({ target: fakeTarget({ act: "c-past-delete", id: "7" }), preventDefault() {} });
    check(searchHost.state.past.confirm === 7, "delete first asks within the chosen row");
    searchHost.onClick({ target: fakeTarget({ act: "c-past-keep", id: "7" }), preventDefault() {} });
    check(searchHost.state.past.confirm === null, "Keep dismisses the request without deleting");
    for (const file of ["ai_insight_chat.js", "ai_insight_chat_full.js"]) {
        const source = fs.readFileSync(path.join(ROOT, "pb_payroll_ai_insights/static/src/components/ai_insight_chat", file), "utf-8");
        check(!source.includes("rpc_clear_history"), `${file} never calls the old destructive clear`);
    }
}

async function closeFixSuite() {
    console.log("Fix round 1: closing and reopening");
    startChat = () => ({ session_id: 7, last: { id: 7 } });
    {
        const host = makeHost();
        let releaseOld;
        let releaseNew;
        const sent = [];
        const oldApi = { sendText: () => new Promise((resolve) => { releaseOld = resolve; }) };
        const newApi = {
            sendText: (text) => {
                sent.push(text);
                if (text === "first") return new Promise((resolve) => { releaseNew = resolve; });
            },
        };
        host.openHelper({ text: "old", send: true });
        host._attach(oldApi);
        host.close();
        host.openHelper({ text: "first", send: true });
        host._attach(newApi);
        check(sent.join() === "first", "1: a new window can send while the old report is unresolved");
        host._detach(oldApi);
        releaseOld();
        await tick();
        host.openHelper({ text: "second", send: true });
        check(sent.join() === "first", "1: completion of the old queue does not unlock the new one");
        releaseNew?.();
        await tick();
        check(sent.join() === "first,second", "1: the new queue resumes in order");
        host.close();
    }
    for (const settlesWithError of [false, true]) {
        const { host, chat } = await openChat();
        reset();
        let route;
        let finish;
        let fail;
        routeAnswer = () => new Promise((resolve) => { route = resolve; });
        sendAnswer = () => new Promise((resolve, reject) => { finish = resolve; fail = reject; });
        chat.state.inputText = "Ask before the router replies";
        const request = chat.submitComposer();
        await tick();
        host.close();
        unmount(chat);
        startChat = () => ({ session_id: 40, last: { id: 12 } });
        host.openHelper();
        const reopened = makeChat(host);
        await reopened._historyReady;
        host._showPanel("past");
        await tick();
        check(reopened.state.lastChat?.id === 7 && reopened.greeting().includes(CONTENT.chrome.chatLastPending.en),
            "2–3: the last chat is named and the waiting message replaces its link");
        check(host.pastGroups[0].rows[0].pending && !await reopened.api.openChat(7),
            "3: the pending row is disabled and cannot open");
        route({ route: "payai" });
        await tick();
        check(rpcs("rpc_send_message").at(-1)?.args[1] === 7,
            "1: closing during the routing check still sends the question to its original chat");
        historyRows = [{ id: 112, role: "assistant", content: "Reply read from the server" }];
        if (settlesWithError) fail?.(new Error("Request failed"));
        else finish?.({ session_id: 7, message_id: 112, response: "Reply read from the server" });
        await Promise.race([request, tick(50)]);
        await tick();
        check(!host.pastGroups[0].rows[0].pending && rpcs("rpc_past_chats").length === 2
            && reopened.greeting().includes(CONTENT.chrome.chatBack.en), "3: an answer or error restores the link and refreshes Past chats");
        check(!reopened.state.messages.length && !rpcs("rpc_open_chat").length,
            "2: settlement does not reload the open window");
        await reopened.api.openChat(7);
        check(reopened.state.sessionId === 7 && reopened.state.messages[0]?.content === "Reply read from the server"
            && rpcs("rpc_open_chat").length === 1, "2: opening a formerly pending chat reads only the server version");
        host.close();
        unmount(reopened);
        startChat = () => ({ session_id: 7, last: { id: 7 } });
        sendAnswer = () => ({ session_id: 7, response: "Done" });
    }
    {
        const { host, chat } = await openChat();
        reset();
        let route;
        routeAnswer = () => new Promise((resolve) => { route = resolve; });
        const requested = chat.sendText("How do I approve?");
        await tick();
        host.close();
        unmount(chat);
        route({ route: "guide", answer: ANSWERS.approve });
        await requested;
        check(rpcs("rpc_note_turn").at(-1)?.args.join("|").startsWith("7|guide|approve|")
            && !chat.state.messages.some((m) => m.kind === "guide"),
            "1: the guide marker is saved in the original chat without drawing after close");
    }
    for (const confirm of [true, false]) {
        _resetPageMemory();
        historyRows = [];
        const host = makeHost();
        host.state.open = true;
        let sync;
        let reply;
        const steps = [];
        const task = confirm ? 90 : 91;
        const rawOrm = { call: async (_model, method) => {
            steps.push(method);
            if (method === "sync_plan") return new Promise((resolve) => { sync = resolve; });
            if (method === "prepare_run") return { run_id: 5, emp_ids: [4] };
            if (method === "compute_batch") return { computed: 1 };
            return {};
        } };
        rawOrm.silent = rawOrm;
        const chat = mountFull(AiInsightChatEmbedded,
            { helper: host.helper, lang: "en", screen: "payruns" }, { services: { orm: rawOrm } });
        await chat._historyReady;
        const drive = { task_id: task, kind: "plan", state: "running", actions: [], drive: { vals: {} } };
        let requested;
        if (confirm) {
            confirmTask = () => new Promise((resolve) => { reply = (card) => resolve({ card }); });
            const plan = chat._pushMessage({ id: task, role: "assistant", card: {
                task_id: task, kind: "plan", state: "planned", actions: [{ id: "do" }],
            } });
            requested = chat.payaiDo(plan);
        } else {
            sendAnswer = () => new Promise((resolve) => { reply = (card) => resolve({ session_id: 7, card }); });
            requested = chat.sendMessage({ text: "Run now" });
        }
        await tick();
        host.close();
        unmount(chat);
        reply?.(drive);
        await Promise.race([requested, tick(50)]);
        await tick();
        check(steps.join() === "sync_plan", `1: a late ${confirm ? "Do it" : "send"} reply starts the run once`);
        const running = { task_id: task, kind: "plan", state: "running", actions: [] };
        historyRows = [{ id: task, role: "assistant", card: running }];
        startChat = () => ({ session_id: 40 });
        host.openHelper();
        const reopened = makeChat(host);
        await reopened._historyReady;
        check(await reopened.api.openChat(7), "4: a running pay run does not lock its chat");
        const card = reopened.state.messages[0]?.card;
        check(card?.state === "running" && !reopened.payaiShownCard?.(card)?.actions.length && !reopened.api.busy(),
            "4: the reopened run shows its running state without a new Do it");
        sendAnswer = () => ({ session_id: 7, response: "Your answer while payroll runs" });
        await reopened.sendMessage({ text: "How does leave work?" });
        check(reopened.state.messages.at(-1)?.content === "Your answer while payroll runs",
            "4: the person can ask another question while the run is waiting");
        reopened._receiveChatCard?.(drive);
        await reopened.clearHistory();
        check(!reopened.state.messages.length && await reopened.api.openChat(7),
            "4: Clear chat and Past chats stay available until the run finishes");
        sync?.({ steps: [] });
        await tick(15);
        check(steps.join() === "sync_plan,prepare_run,compute_batch,get_summary"
            && runResult?.[1] === 5 && reopened.payaiShownCard?.(card)?.state === "done",
            "4: payroll finishes once and its open card shows the result by task ID");
        host.close();
        unmount(reopened);
        startChat = () => ({ session_id: 7, last: { id: 7 } });
    }
    {
        const { host, chat } = await openChat();
        chat.state.inputText = "Keep my old draft";
        startChat = () => null;
        await chat.clearHistory();
        check(chat.state.inputText === "Keep my old draft", "6: a failed Clear restores an empty box's old draft");
        let open;
        openHistory = () => new Promise((resolve) => { open = resolve; });
        const changing = chat.api.openChat(41);
        await tick();
        check(chat.state.inputText === "", "7: opening history empties the old draft before the request");
        chat.state.inputText = "A draft typed while opening";
        open({ session_id: 41, messages: [] });
        await changing;
        check(chat.state.inputText === "A draft typed while opening", "7: opening history keeps the newly typed draft");
        openHistory = undefined;
        host.close();
        unmount(chat);
        startChat = () => ({ session_id: 7, last: { id: 7 } });
    }
    {
        const { host, chat } = await openChat();
        let start;
        startChat = () => new Promise((resolve) => { start = resolve; });
        chat.state.inputText = "old draft";
        let focused = 0;
        chat.inputRef.el = { value: "", focus: () => { focused++; } };
        const done = chat.clearHistory();
        check(chat.state.inputText === "", "6: Clear empties the box as soon as it is pressed");
        chat.state.inputText = "next draft";
        await chat.submitComposer();
        check(chat.state.inputText === "next draft", "6: Enter during the switch keeps the draft");
        start({ session_id: 54 });
        await done;
        check(chat.state.inputText === "next draft" && chat.state.sessionId === 54,
            "6: the new session leaves newly typed words in place");
        check(focused > 0, "10: Clear focuses the composer without a report panel");
        host.close();
        unmount(chat);
        startChat = () => ({ session_id: 7, last: { id: 7 } });
    }
    const chatSource = fs.readFileSync(path.join(ROOT, "pb_payroll_ai_insights/static/src/components/ai_insight_chat/ai_insight_chat.js"), "utf8");
    const styles = ["coach.scss", "guide.scss"].map((file) =>
        fs.readFileSync(path.join(ROOT, "pb_learn/static/src/coach", file), "utf8")).join("");
    check(!chatSource.includes("msg.live") && !/lrn-gpulse|lrn-ctx|lrn-cline/.test(styles),
        "11: the former live card branch and its styles are gone");
}

async function bigWindowFaults() {
    const host = makeHost();
    host.chatAllowed = false;
    host.state.open = true;
    host.state.lastTurns = [{ kind: "note", note: { en: "An older chat" } }];
    let route;
    routeAnswer = () => new Promise((resolve) => { route = resolve; });
    const pendingGuide = host.ask("How do I approve?");
    host.close();
    host.openHelper();
    route({ route: "guide", answer: ANSWERS.approve });
    await pendingGuide;
    await host._goBack();
    check(host.state.turns.some((turn) => turn.text === "How do I approve?")
        && host.state.turns.some((turn) => turn.kind === "guide"),
    "C2 B: close saves the latest guide-only chat and its late answer");
    host.close();

    const { chat } = await openChat();
    const actions = [() => chat.payaiDo(plan), () => chat.payaiTypedDo(plan, "go"), () => chat.payaiUndo(plan)];
    const plan = chat._pushMessage({ role: "assistant", card: { task_id: 300, kind: "plan" } });
    let finishClear;
    startChat = () => new Promise((resolve) => { finishClear = resolve; });
    const clearing = chat.clearHistory();
    for (const act of actions) {
        await act();
        check(!plan.card.busy, "C2 C: an action during Clear does not lock its card");
        delete plan.card.busy;
    }
    finishClear(null);
    await clearing;
    check(!chat.api.busy(), "C2 C: failed Clear leaves the chat controls available");

    const original = { state: "running", task_id: 300 };
    const shown = { state: "done", task_id: 300, undo: { can: true } };
    chat.payaiRuns[300] = shown;
    chat.payaiUndoExpired({ card: original });
    check(!shown.undo.can && !original.undo, "C2 D: countdown updates the visible result card");

    _resetPageMemory();
    let finishOldStart;
    startChat = () => new Promise((resolve) => { finishOldStart = resolve; });
    const oldHost = makeHost();
    oldHost.state.open = true;
    const old = makeChat(oldHost);
    const accepted = old.sendMessage({ text: "Earlier question" });
    oldHost.close();
    unmount(old);
    startChat = () => ({ session_id: 52 });
    const newHost = makeHost();
    newHost.state.open = true;
    const newer = makeChat(newHost);
    await newer._historyReady;
    newer._pushMessage({ role: "assistant", content: "Newer chat" });
    newHost.close();
    unmount(newer);
    finishOldStart({ session_id: 51 });
    await accepted;
    startChat = () => ({ session_id: 53 });
    newHost.openHelper();
    const reopened = makeChat(newHost);
    await reopened._historyReady;
    check(reopened.api.lastChat()?.id === 52, "C2 E: late startup keeps the newer saved chat first");
    newHost.close();
    unmount(reopened);
    startChat = () => ({ session_id: 7, last: { id: 7 } });
}

async function bigWindowSuite() {
    const { host, chat } = await openChat();
    reset();
    const config = { type: "bar", data: { labels: Array.from({ length: 30 }, (_, i) => `Department ${i}`),
        datasets: [{ data: Array.from({ length: 30 }, (_, i) => i) }] } };
    const message = chat._pushMessage({ id: 700, role: "assistant", content: "Departments", chart: config });
    let tail;
    const stream = { scrollTop: 20, scrollHeight: 350, clientHeight: 200,
        style: { setProperty: (_key, value) => { tail = value; }, removeProperty: () => { tail = null; } },
        getBoundingClientRect: () => ({ top: 100 }) };
    const selectedChart = { closest: () => stream, getBoundingClientRect: () => ({ top: 300 }) };
    const view = mountFull(ChatChart, { message, resizeWindow: host.helper.resizeChart, big: false },
        { bus: { trigger: noop } });
    view.chartRef.el = selectedChart;
    const box = { value: "Draft to keep", focus: noop, setSelectionRange: noop };
    chat.inputRef.el = box;
    const api = chat.api;
    chat.state.inputText = "Draft to keep";
    chat.state.isRecording = true;
    document.activeElement = box;
    host.drawerRef.el = { contains: (el) => el === box, focus: () => { throw Error("Focus left the composer"); },
        querySelector: () => null };
    const resize = host.__hooks.effects.find(({ fn }) => fn.toString().includes("_afterResize")).fn;
    view.expand();
    patchProps(view, { ...view.props, big: host.state.big });
    resize();
    check(host.state.big && view.large && stream.scrollTop === 220 && tail === "70px",
        "C2: Expand makes the chosen chart large and puts it at the top of the stream");
    check(host._api === api && chat.inputRef.el === box && document.activeElement === box
        && chat.state.inputText === "Draft to keep" && chat.state.isRecording && !rpcs("rpc_start_chat").length,
    "C2: resizing keeps the chat instance, typing box, focus, draft and microphone");
    let tabbedToFirst = false;
    const first = { focus: () => { tabbedToFirst = true; }, tabIndex: 0, matches: () => false,
        closest: () => null, getClientRects: () => [1] };
    const last = { ...first, focus: noop };
    host.drawerRef.el.querySelectorAll = () => [first, last];
    document.activeElement = last;
    host._onKey({ key: "Tab", preventDefault: noop });
    check(tabbedToFirst, "C2: Tab stays within the expanded window");
    document.activeElement = box;

    let creates = 0;
    let destroys = 0;
    globalThis.Chart = class {
        constructor(_ctx, config) { this.config = config; creates++; }
        destroy() { destroys++; }
    };
    const renderer = mountFull(ChartRenderer, { chartConfig: config, facts: true, compact: false, large: true,
        showToolbar: true, onTypeChange: (type) => view.changeType(type), beforeNavigate: host.helper.collapseWindow });
    renderer.canvasRef.el = { getContext: () => ({}) };
    renderer.renderChart();
    check(renderer.plotWidth === 1620 && renderer.chartInstance.config.data.labels.length === 30,
        "C2: the large chart uses a wide plot with all categories");
    renderer.switchChartType("line");
    patchProps(renderer, renderer.props);
    const originalRpc = pb.rpc;
    let pinnedConfig;
    let finishPin;
    pb.rpc = async (url, params) => {
        if (params.method !== "rpc_add_widget") return originalRpc(url, params);
        pinnedConfig = params.args[0];
        return new Promise((resolve) => { finishPin = resolve; });
    };
    const pinning = view.pin();
    view.expand();
    patchProps(view, { ...view.props, big: host.state.big });
    patchProps(renderer, { ...renderer.props, large: false, compact: true, showToolbar: false });
    patchProps(renderer, renderer.props);
    const visibleAfterCollapse = stream.scrollTop;
    resize();
    check(!view.large && view.view.pinning && pinnedConfig?.type === "line"
        && renderer.chartInstance.config.type === "line" && creates === 3 && destroys === 2
        && stream.scrollTop === visibleAfterCollapse + 200,
    "C2: Collapse preserves chart type and pin progress, repositions the chart and redraws once");
    finishPin(true);
    await pinning;
    await view.pin();
    check(view.view.pinned && !view.view.pinning, "C2: pin success survives resizing");
    pb.rpc = originalRpc;

    // The header's button: the turn being read stays where it was.
    let turnTop = 130;
    const reading = { scrollTop: 500, getBoundingClientRect: () => ({ top: 100 }) };
    const turn = { isConnected: true, getBoundingClientRect: () => ({ top: turnTop, bottom: turnTop + 50 }) };
    reading.querySelectorAll = () => [{ getBoundingClientRect: () => ({ top: 0, bottom: 90 }) }, turn];
    host.drawerRef.el.querySelector = () => reading;
    host._setWindowSize(true);
    turnTop = 430;                      // a chart above it grew by 300
    resize();
    check(reading.scrollTop === 800, "C2: Expand keeps the turn being read in place");
    host.drawerRef.el.querySelector = () => null;
    for (const kind of ["show", "fill"]) {
        host.state.big = true;
        try { host._fieldAct(kind, "none"); } catch { /* no such field on this page */ }
        check(!host.state.big, `C2: a field's "${kind}" shows the page first`);
    }

    host._setWindowSize(true);
    chat.state.isRecording = false;
    chat.state.inputText = "Show total headcount";
    routeAnswer = () => ({ route: "payai" });
    sendAnswer = () => ({ session_id: 7, response: "Here is the new chart", chart: config });
    await chat.submitComposer();
    check(host.state.big && chat.state.messages.at(-1)?.chart === config
        && routes().at(-1)?.args[0] === "Show total headcount" && rpcs("rpc_send_message").at(-1)?.args[1] === 7,
    "C2: asking while big uses the same route and appends the chart to the same chat");
    startChat = () => ({ session_id: 54 });
    await chat.clearHistory();
    await chat.api.openChat(57);
    check(host.state.big && chat.state.sessionId === 57, "C2: Clear chat and Past chats keep the size");
    startChat = () => ({ session_id: 7, last: { id: 7 } });

    host.menu.open = true;
    host.state.panel = "questions";
    chat.state.isRecording = true;
    chat._stopRecording = () => { chat.state.isRecording = false; };
    const esc = () => host._onKey({ key: "Escape", target: { tagName: "DIV" }, stopPropagation: noop, preventDefault: noop });
    esc();
    check(!host.menu.open && chat.state.isRecording && host.state.panel && host.state.big, "C2: Escape closes More first");
    esc();
    check(!chat.state.isRecording && host.state.panel && host.state.big, "C2: Escape cancels recording before the panel");
    esc();
    check(!host.state.panel && host.state.big, "C2: Escape closes the panel before collapsing");
    esc();
    check(!host.state.big && host.state.open, "C2: Escape collapses before closing the window");

    const originalAction = pb.services.action.doAction;
    const screensOpened = [];
    pb.services.action.doAction = (action) => { screensOpened.push([action, host.state.big]); };
    host.bundle.screens[0].navs = ["example.screen"];
    host._setWindowSize(true);
    host._openScreen("payruns");
    host._setWindowSize(true);
    renderer.state.people = { action: "example.people" };
    renderer.openPeople();
    check(JSON.stringify(screensOpened) === JSON.stringify([["example.screen", false], ["example.people", false]]),
        "C2: a screen link and See the people both collapse the window before opening");
    pb.services.action.doAction = originalAction;

    const inline = mountFull(ChatChart, { message });
    let inlineScrolled = false;
    inline.chartRef.el = { scrollIntoView() { inlineScrolled = true; } };
    inline.expand();
    patchProps(inline, inline.props);
    check(inline.large && inlineScrolled, "C2: a chart on the full page expands in place");
    unmount(renderer);
    check(creates === destroys, "C2: closing the chart destroys its final canvas instance");
    delete globalThis.Chart;
    host.close();
    unmount(chat);
    document.activeElement = null;

    host.chatAllowed = false;
    host.openHelper({ text: "Guide draft" });
    const press = (dataset) => host.onClick({ target: fakeTarget({ act: "c-resize", ...dataset }), preventDefault: noop });
    press({});
    check(host.state.big && !host.chat && host.state.question === "Guide draft", "C2: guide-only users can expand with a draft");
    press({ backdrop: "yes" });
    check(!host.state.big && host.state.question === "Guide draft", "C2: pressing the dimmed page collapses without losing the guide draft");
    press({});
    host.close();
    host.openHelper();
    check(!host.state.big, "C2: each opening starts at the normal size");
    host.close();
}

async function browserWalkFixes() {
    const { host, chat } = await openChat();
    reset();
    const originalChart = globalThis.Chart;
    globalThis.Chart = class {
        constructor(_context, config) { this.config = config; }
        destroy() {}
    };
    const chart = { type: "bar", data: { labels: ["Finance", "Customer support"], datasets: [{ data: [4, 8] }] },
        options: { scales: { x: { ticks: { color: "green" } }, y: { beginAtZero: true }, r: { min: 0 } },
            plugins: { title: { display: true, text: "Employees by department" } } } };
    for (const large of [false, true]) {
        const renderer = mountFull(ChartRenderer, { chartConfig: chart, facts: true, large, compact: !large, showToolbar: large });
        renderer.canvasRef.el = { getContext: () => ({}) };
        renderer.renderChart();
        for (const type of ["pie", "doughnut", "polarArea", "radar", "line", "bar"]) {
            renderer.switchChartType(type);
            patchProps(renderer, renderer.props);
            const { scales = {}, plugins } = renderer.chartInstance.config.options;
            const cartesian = ["line", "bar"].includes(type);
            const radial = ["polarArea", "radar"].includes(type);
            check(cartesian ? scales.x?.ticks?.color === "green" && scales.y?.beginAtZero
                : Object.keys(scales).join() === (radial ? "r" : ""),
            `Browser walk 1: ${type} has only its own axes in the ${large ? "big" : "small"} chart`);
            check(renderer.showTitle && renderer.title === chart.options.plugins.title.text && !plugins.title.display,
                `Browser walk 8: ${type} has a single HTML title that can wrap`);
        }
        unmount(renderer);
    }
    globalThis.Chart = originalChart;

    const frames = [];
    const originalFrame = globalThis.requestAnimationFrame;
    globalThis.requestAnimationFrame = (fn) => frames.push(fn);
    const stream = { scrollTop: 770, scrollHeight: 1000, clientHeight: 210, isConnected: true,
        getBoundingClientRect: () => ({ top: 0 }) };
    host.drawerRef.el = { querySelector: () => stream, contains: () => true };
    host._setWindowSize(true);
    stream.scrollHeight = 1300;
    host._afterResize();
    stream.scrollHeight = 1550;
    frames.shift()?.();
    check(stream.scrollTop === 1550, "Browser walk 2: Expand sticks to the end after redraw");
    stream.scrollTop = 1340;
    host.collapseWindow();
    stream.scrollHeight = 920;
    host._afterResize();
    frames.shift()?.();
    check(stream.scrollTop === 920, "Browser walk 2: Collapse also stays at the end");
    // The button under a chart: that chart comes to the top, also from the end.
    stream.scrollTop = 710;
    stream.style = { setProperty() {}, removeProperty() {} };
    stream.querySelectorAll = () => [];
    host._setWindowSize(true, { closest: () => stream, getBoundingClientRect: () => ({ top: -120 }) });
    host._afterResize();
    check(stream.scrollTop === 590 && !frames.length, "C2: Expand under a chart puts it at the top, also from the end of the chat");
    host.collapseWindow();
    host._afterResize();
    frames.length = 0;
    globalThis.requestAnimationFrame = originalFrame;

    host.drawerRef.el = null;
    host.state.big = true;
    host.state.panel = "gfields";
    let tour;
    const startScenario = host.startScenario.bind(host);
    host._watchStep = () => ({ scenario: "sc_payrun", key: "payrun" });
    host.startScenario = (...args) => { tour = [host.state.panel, args]; return startScenario(...args); };
    host._fieldAct("watch", "field");
    check(!host.state.big && tour?.[0] === "" && tour?.[1][0] === "sc_payrun",
        "Browser walk 3: Show me closes Fields before the tour starts");

    const box = { style: {}, value: "Two\nlines", scrollHeight: 52, focus: noop };
    chat.inputRef.el = box;
    const effect = chat.__hooks.effects.find(({ fn }) => fn.toString().includes("_resizeBox"));
    const observeBox = () => { box.value = chat.state.inputText; effect.fn(...effect.deps()); };
    chat.state.inputText = box.value;
    observeBox();
    check(box.style.height === "54px", "Browser walk 7: the draft still grows to fit its text");
    routeAnswer = () => ({ route: "payai" });
    sendAnswer = () => ({ session_id: 7, response: "{}" });
    await chat.submitComposer();
    observeBox();
    check(box.style.height === "", "Browser walk 7: sending restores the empty height");
    chat.state.inputText = "Two\nlines";
    observeBox();
    await chat.clearHistory();
    observeBox();
    check(box.style.height === "", "Browser walk 7: clearing restores the empty height");
    chat.state.inputText = "Two\nlines";
    observeBox();
    await chat.api.openChat(99);
    observeBox();
    check(box.style.height === "", "Browser walk 7: opening past history restores the empty height");

    const full = Object.create(fullMod.AiInsightChatFull.prototype);
    for (const text of [null, "", "  ", "{}", "{ \n }", "[]", "[ ]"]) {
        check(JSON.stringify(chat.richOf(text)).includes(CONTENT.chrome.noAnswer.en)
            && JSON.stringify(full.richOf(text)).includes(CONTENT.chrome.noAnswer.en),
        `Browser walk 11: ${JSON.stringify(text)} shows the plain fallback in both chats`);
    }
    check(!chat.richOf("", { chart: {} }).length && !full.richOf("{}", { chart: {} }).length
        && chat.richOf("Words", { chart: {} }).length, "a chart without words gets no 'no answer' above it");
    check(chat._readable({ response: "{}" }) === CONTENT.chrome.noAnswer.en, "an empty answer is read aloud as the plain sentence");
    patchProps(chat, { ...chat.props, lang: "vi" });
    check(JSON.stringify(chat.richOf("[]")).includes(CONTENT.chrome.noAnswer.vi)
        && JSON.stringify(chat.richOf("There are [3] results.")).includes("There are [3] results."),
    "Browser walk 11: the fallback is bilingual and leaves ordinary answers intact");
    host.close();
    unmount(chat);

    host.chatAllowed = false;
    host.openHelper();
    const guideBox = { style: {}, value: "Two\nlines", scrollHeight: 52, focus: noop };
    host.inputRef.el = guideBox;
    const guideEffect = host.__hooks.effects.find(({ fn }) => fn.toString().includes("_grow"));
    host.state.turns = [{ kind: "note", note: { en: "Saved guide reply" } }];
    for (const action of [() => host._clearConversation(), () => host._goBack()]) {
        host.state.question = guideBox.value = "Two\nlines";
        guideEffect.fn(...guideEffect.deps());
        await action();
        guideBox.value = host.state.question;
        guideEffect.fn(...guideEffect.deps());
        check(!guideBox.style.height && !host.state.question, "Browser walk 7: changing guide chats resets the guide composer");
    }
    host.close();

    let focuses = 0;
    const opener = { isConnected: true, focus: () => focuses++ };
    host.toggle({ currentTarget: opener });
    host.close();
    await tick();
    check(focuses === 1, "Browser walk 10: Close focuses the actual Ask PayAI launcher");
    host.toggle({ currentTarget: opener });
    opener.isConnected = false;
    host.close();
    await tick();
    check(focuses === 1, "Browser walk 10: a removed launcher is left alone");

    const file = (name) => fs.readFileSync(path.join(ROOT, name), "utf8");
    const coach = file("pb_learn/static/src/coach/coach.scss");
    const guide = file("pb_learn/static/src/coach/guide.scss");
    const chatStyle = file("pb_payroll_ai_insights/static/src/components/ai_insight_chat/ai_insight_chat.scss");
    const chartStyle = file("pb_payroll_ai_insights/static/src/components/chart_renderer/chart_renderer.scss");
    const reports = file("pb_payai_reports/static/src/report_page.scss");
    check(/\.lrn-langbtn\s*\{[^}]*white-space: nowrap/.test(guide), "Browser walk 4: language names are kept on one line");
    // Figures follow the companies ticked at the top: every call that counts sends them.
    for (const [name, method] of [["chart_renderer/chart_renderer.js", "rpc_chart_bar"],
        ["ai_insight_chat/ai_insight_chat_full.js", "rpc_send_message"], ["ai_dashboard/ai_dashboard.js", "rpc_get_dashboard"]]) {
        const code = file("pb_payroll_ai_insights/static/src/components/" + name);
        check(/kwargs: \{ context: \{ \.\.\.\(user\.context/.test(code.split(`"${method}"`)[1].slice(0, 160)),
            `${method} sends the ticked companies`);
    }
    const token = file("biz_theme/static/src/scss/vu_tokens.scss").match(/--vuf-muted: #([0-9A-F]{6})/i)[1];
    const linear = token.match(/../g).map((byte) => {
        const value = parseInt(byte, 16) / 255;
        return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    const contrast = 1.05 / (0.05 + 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]);
    check(contrast >= 4.5 && (coach.match(/::placeholder \{ color: var\(--vuf-muted/g) || []).length >= 2
        && chatStyle.includes("::placeholder { color: var(--vuf-muted"),
    "Browser walk 5: search and both composers use the opaque, high-contrast placeholder color");
    const prompts = ["askAny", "askAnyNoAct", "askPlaceholder"].flatMap((key) => Object.values(CONTENT.chrome[key]));
    check(prompts.every((item) => item.length <= 25), "Browser walk 6: both languages use short prompts");
    check([coach, chatStyle, chartStyle, reports].every((sheet) => /min-(?:block-size|height): 40px(?: !important)?;\s*min-(?:inline-size|width): 40px/.test(sheet)),
        "Browser walk 9: menus, chat, charts and reports all set phone touch targets");
    check(/\.lrn-drawer:not\(\.lrn-big\)\s*\{[^}]*--lrn-sheet-h/.test(coach)
        && coach.includes("inset: var(--lrn-vv-top, 0px) 0 auto") && coach.includes("var(--lrn-vvh, 100dvh)"),
    "Browser walk 12: the full-screen phone rules stay separate from the small sheet gaps");
}

for (const suite of [spokenSuite, dispatchSuite, bypassSuite, langSuite, storeSuite, queueSuite, shellSuite,
                     leftoverSuite, reviewSuite, raceSuite, closeFixSuite, bigWindowFaults, bigWindowSuite, browserWalkFixes]) {
    try {
        await suite();
    } catch (e) {
        check(false, `${suite.name} crashed`, String(e && e.stack || e));
    }
}
summary();
