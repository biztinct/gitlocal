// Run with node pb_payai_reports/tests/report_page.test.mjs.
// Use the existing PayAI loader with the real patch implementation and chats.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { check, load, mount, summary } from "../../pb_payai_actions/tests/js/harness.mjs";

const pb = globalThis.__pb;
const effects = [];
const unmounts = [];
const stub = pb.stub;
pb.stub = (spec) => new Proxy(stub(spec), {
    get(target, key) {
        if (key === "onWillUnmount") {
            return (fn) => unmounts.unshift(fn);
        }
        return key === "useEffect" ? (fn, deps) => effects.push({ fn, deps }) : target[key];
    },
});
globalThis.window = { matchMedia: () => ({ matches: false }) };
const downloads = [];
globalThis.document = {
    createElement: () => ({ click() { downloads.push(this.href); } }),
};
const calls = [];
const page = { ok: true, report_id: 7, title: "Team", html: "<article/>",
    notes: [], css: "", suggestions: [], formats: ["pdf", "xlsx"] };
let answer;
const orm = {
    async call(model, method, args, context) {
        calls.push({ model, method, args, context });
        if (method === "route") {
            return { route: "payai" };
        }
        return answer(method, args);
    },
};
pb.services.orm = { silent: orm };
const deskQuestions = [];
pb.services.payai_desk = {
    state: { case: null },
    newAsk(question) {
        deskQuestions.push(question);
        return { id: deskQuestions.length };
    },
    runAsk: async () => "stopped",
};
pb.services.notification = { add() {} };
pb.rpc = async (url, params) => {
    calls.push(params);
    return { session_id: 4, response: "Hello" };
};
const CHAT = "@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat";
const FULL = CHAT + "_full";
const PATCH = "@web/core/utils/patch";
const PAGE = "@pb_payai_reports/report_page";
const methods = () => calls.map(({ method }) => method);

async function checkChat(Chat, embedded) {
    const chat = await mount(Chat, { helper: { screenLabelPair: () => ({}) }, lang: "en" },
        { services: { orm } });
    const send = (text) => {
        chat.state.inputText = text;
        return chat.submitComposer ? chat.submitComposer() : chat.sendMessage();
    };
    for (const failure of [false, true]) {
        calls.length = 0;
        answer = () => {
            if (failure) { throw new Error(); }
            return false;
        };
        await send("Hello");
        assert.deepEqual(methods(), ["rpc_is_report", ...(embedded ? ["route"] : []), "rpc_send_message"]);
        assert.equal(calls.at(-1).args[0], "Hello");
        assert.equal(chat.state.messages.at(-2).content, "Hello");
        assert.equal(chat.state.messages.at(-1).content, "Hello");
    }

    calls.length = 0;
    answer = (method) => method === "rpc_is_report" || page;
    await send("Team report");
    assert.deepEqual(methods(), ["rpc_is_report", "rpc_ask"]);
    assert.deepEqual(calls[1].args, ["Team report", null, 4]);
    assert.equal(chat.state.messages.at(-2).content, "Team report");
    assert.equal(chat.state.messages.at(-1).reportId, 7);
    assert.equal(chat.state.messages.at(-1).html, undefined);
    assert.equal(chat.state.isLoading, false);
    await send("By month");
    assert.deepEqual(methods().slice(2), ["rpc_ask"]);
    assert.deepEqual(calls.at(-1).args, ["By month", 7, 4]);
    const before = chat.report.page;
    answer = () => ({ ok: false, messages: ["Try again"] });
    await chat.askReport("By team");
    assert.equal(chat.report.page, before);
    assert.equal(chat.state.messages.at(-1).content, "Try again");
    chat.closeReport();
    answer = () => ({ ...page, hidden: true, notes: ["Update figures"] });
    await chat.openReport(7);
    assert.equal(calls.at(-1).method, "rpc_open");
    assert.equal(chat.report.page.html, undefined);
    assert.equal(chat.report.page.formats, undefined);
    answer = () => page;
    await chat.refreshReport();
    assert.equal(calls.at(-1).method, "rpc_refresh");
    assert.deepEqual(calls.at(-1).args, [7]);
    assert.equal(chat.report.page.html, page.html);

    let finish;
    answer = () => new Promise((resolve) => { finish = resolve; });
    const pending = chat.refreshReport();
    chat.closeReport();
    finish(page);
    await pending;
    assert.equal(chat.report.page, null);
    assert.equal(chat.state.isLoading, false);
    const checking = send("New report");
    await chat.clearHistory();
    finish(true);
    await checking;
    assert.equal(chat.report.page, null);
    assert.equal(chat.state.isLoading, false);
    assert.equal(chat.state.messages.length, 0);
    if (embedded) {
        chat._payaiResolve = { task_id: 1 };
        await chat.sendSuggestion("Continue");
        assert.equal(calls.at(-1).kwargs.resolve.task_id, 1);
    }
}

async function checkClose(Chat) {
    const helper = { screenLabelPair: () => ({}), detach() {} };
    unmounts.length = 0;
    const chat = await mount(Chat, { helper }, { services: { orm } });
    const closes = [() => chat.closeReport(), () => unmounts.forEach((fn) => fn())];
    if (chat.closePanel) {
        closes.unshift(() => chat.closePanel());
    }
    for (const close of closes) {
        calls.length = 0;
        let finish;
        answer = () => new Promise((resolve) => { finish = resolve; });
        const before = chat.state.messages.length;
        chat.state.inputText = "Team report";
        const pending = chat.submitComposer ? chat.submitComposer() : chat.sendMessage();
        assert.equal(chat.state.messages.at(-1).content, "Team report");
        assert.equal(chat.state.messages.at(-1).role, "user");
        assert.deepEqual(methods(), ["rpc_is_report"]);
        close();
        // The protected check may never resolve after unmount.
        await new Promise((resolve) => setImmediate(resolve));
        assert.equal(methods().filter((method) => method === "rpc_send_message").length, 1);
        finish(true);
        await pending;
        assert.equal(methods().filter((method) => method === "rpc_send_message").length, 1);
        assert.equal(calls.at(-1).args[0], "Team report");
        assert.equal(chat.state.messages.slice(before).filter((m) => m.role === "user").length, 1);
        assert.equal(chat.report.page, null);
        assert.ok(!methods().includes("rpc_ask"));
    }
}

async function checkDesk(Chat, ReportPage, DeskBar) {
    assert.equal(Chat.components.ReportPage, ReportPage);
    assert.equal(Chat.components.DeskBar, DeskBar);
    const helper = { screenLabelPair: () => ({}) };
    effects.length = 0;
    const chat = await mount(Chat, { helper }, { services: { orm } });
    answer = (method) => method === "rpc_is_report" || page;
    chat.state.inputText = "Team report";
    await chat.submitComposer();
    assert.ok(chat.report.page);
    const ready = chat.state.messages.at(-1);
    assert.equal(ready.reportId, 7);
    calls.length = 0;
    const desk = pb.services.payai_desk;
    desk.state.case = { id: 5 };
    try {
        const watch = effects.find(({ deps }) => deps()[0] === true);
        watch.fn(...watch.deps());
        assert.equal(chat.report.page, null);
        assert.equal(chat.reportBlocked, true);
        assert.equal(chat.state.messages.at(-1), ready);
        await chat.openReport(ready.reportId);
        await chat.askReport("By month");
        chat.state.inputText = "Show this report";
        await chat.submitComposer();
        await chat.sendText("Make slides");
        await chat.sendSuggestion("Make a report");
        assert.deepEqual(deskQuestions, ["Show this report", "Make slides", "Make a report"]);
        assert.deepEqual(methods(), []);
        assert.equal(chat.state.messages.filter((m) => m.reportId).length, 1);
        assert.ok(!ready.underDesk);
    } finally {
        desk.state.case = null;
    }
    await chat.openReport(ready.reportId);
    assert.equal(chat.report.page.report_id, 7);
    assert.deepEqual(methods(), ["rpc_open"]);

    // A reply already on its way cannot redraw the sheet over a new case.
    let finish;
    answer = () => new Promise((resolve) => { finish = resolve; });
    const loading = chat.refreshReport();
    desk.state.case = { id: 6 };
    try {
        const watch = effects.find(({ deps }) => deps()[0] === true);
        watch.fn(...watch.deps());
        finish(page);
        await loading;
        assert.equal(chat.report.page, null);
        assert.equal(chat.report.pending, "");
        assert.equal(chat.state.messages.find((m) => m.reportId), ready);
    } finally {
        desk.state.case = null;
    }
}

function element(tagName, dataset = {}, parent = null) {
    return {
        tagName, dataset, textContent: "Team", attrs: {},
        setAttribute(key, value) { this.attrs[key] = value; },
        closest(selector) { return selector.includes(".brk-chart") ? parent : this; },
    };
}

async function checkPage(ReportPage) {
    const refusal = [];
    const report = { page };
    effects.length = 0;
    const view = await mount(ReportPage, {
        report, full: true, refuse: (messages) => refusal.push(messages),
        call: (method, args, model = "pb.payai.report") => orm.call(model, method, args),
    });
    assert.deepEqual(view.availableFormats, ["pdf", "xlsx"]);
    view.details.el = { showModal() {}, close() {} };
    const dialog = { open: false, showModal() { this.open = true; }, close() { this.open = false; } };
    view.shell.el = dialog;
    const focus = effects.find(({ deps }) => deps()[0] === false);
    let focused = "composer";
    view.sheetTitle.el = { focus() { focused = "title"; } };
    const cleanup = focus.fn(false);
    assert.ok(dialog.open);
    assert.equal(focused, "composer");
    cleanup();
    focus.fn(true);
    assert.equal(focused, "title");
    view.ui.sheet = true;
    view.props.close = () => dialog.close();
    view.onEscape({ key: "Escape", preventDefault() {}, stopPropagation() {} });
    assert.equal(dialog.open, false);

    const chart = element("FIGURE");
    const scroll = element("DIV");
    const table = element("TABLE", { ds: "teams" }, scroll);
    const figure = element("SPAN", { fig: "total" });
    const points = ["rect", "text", "circle", "path"].map((tag) => element(tag, { ds: "teams" }, chart));
    const extra = element("text", { fig: "total" }, chart);
    const marks = [figure, ...points, extra, table];
    view.body.el = { querySelectorAll: () => marks };
    const pageEffect = effects.find(({ deps }) => deps()[0] === page);
    pageEffect.fn(page);
    assert.equal(figure.attrs.tabindex, "0");
    assert.equal(figure.attrs.role, "button");
    assert.equal(chart.attrs["aria-label"], "See what is behind this chart");
    assert.equal(scroll.attrs["aria-label"], "See what is behind this table");
    assert.deepEqual([chart, scroll, ...marks].filter((m) => m.attrs.tabindex === "0"),
        [chart, scroll, figure, extra]);
    const { setInterval, clearInterval } = globalThis;
    let tick;
    globalThis.setInterval = (fn) => { tick = fn; };
    globalThis.clearInterval = () => { tick = null; };
    try {
        report.pending = "rpc_ask";
        const progress = effects.find(({ deps }) => deps()[0] === "rpc_ask");
        const stop = progress.fn(report.pending);
        const steps = [];
        while (tick && steps.length <= view.steps.length) {
            steps.push(view.progressText);
            tick();
        }
        assert.deepEqual(steps, view.steps);
        assert.equal(view.progressText, view.steps.at(-1));
        stop();
        report.pending = "";
    } finally {
        Object.assign(globalThis, { setInterval, clearInterval });
    }
    const inspect = (target, key) => view.inspect({
        type: key ? "keydown" : "click", key, preventDefault() {}, target,
    });
    answer = () => ({ ok: true, rows: [{ Team: "Sales" }, { Month: "June" }], more: true });
    await inspect(figure, "Enter");
    assert.deepEqual(calls.at(-1).args, [7, "fig:total"]);
    assert.deepEqual(view.ui.detail.keys, ["Team", "Month"]);
    assert.equal(view.ui.detail.more, true);
    view.closeDetails();
    const rows = [{ value: "Formatted by server", employee: "Team" }, { other: "June" }];
    answer = () => ({ ok: true, rows, about: { columns: [["employee", "Person"], ["value", "Total"]] } });
    for (const mark of [chart, scroll, ...points, table]) {
        await inspect(mark, mark === chart || mark === scroll ? "Enter" : undefined);
        assert.deepEqual(calls.at(-1).args, [7, "ds:teams"]);
        assert.deepEqual(view.ui.detail.keys, ["employee", "value", "other"]);
        assert.equal(view.ui.detail.titles.get("employee"), "Person");
        assert.equal(view.ui.detail.rows[0].value, "Formatted by server");
        view.closeDetails();
    }
    answer = () => ({ ok: false, messages: ["No details"] });
    await inspect(scroll, " ");
    assert.deepEqual(calls.at(-1).args, [7, "ds:teams"]);
    assert.equal(view.ui.detail.message, "No details");
    assert.equal(refusal.length, 1);
    answer = () => [{ report_id: 7, title: "Team" }];
    await view.toggleMenu("mine");
    assert.equal(calls.at(-1).method, "rpc_mine");
    assert.equal(view.ui.mine[0].report_id, 7);

    const timers = new Map();
    const { setTimeout, clearTimeout } = globalThis;
    globalThis.setTimeout = (fn, ms) => timers.set(ms, fn) && ms;
    globalThis.clearTimeout = (ms) => timers.delete(ms);
    try {
        answer = (method) => method === "rpc_file" ? { job_id: 9, ok: true }
            : { state: "running", step: "Working" };
        await view.startFile(null, "pdf");
        assert.deepEqual(calls.at(-2).args, [7, "pdf"]);
        assert.equal(calls.at(-1).model, "biz.report.job");
        assert.equal(calls.at(-1).method, "rpc_status");
        assert.deepEqual(calls.at(-1).args, [9]);
        assert.equal(view.ui.fileStep, "Working");
        const ready = { state: "done", download_url: "/web/content/9?download=true" };
        answer = () => ready;
        await timers.get(1500)();
        assert.deepEqual(downloads, [ready.download_url]);
        assert.equal(timers.size, 0);
        let finish;
        answer = () => new Promise((resolve) => { finish = resolve; });
        const pending = view.startFile({ job_id: 9 });
        timers.get(300000)();
        finish(ready);
        await pending;
        assert.equal(downloads.length, 1);
        assert.equal(view.ui.preparing, false);
        assert.match(view.ui.fileStep, /too long/);
        assert.equal(timers.size, 0);
        answer = () => ready;
        pageEffect.fn({ ...page, file: { job_id: 10 } });
        await Promise.resolve();
        assert.deepEqual(calls.at(-1).args, [10]);
        assert.equal(downloads.length, 2);
        assert.equal(timers.size, 0);
    } finally {
        Object.assign(globalThis, { setTimeout, clearTimeout });
    }
}

async function suite(label, run) {
    try {
        await run();
        check(true, label);
    } catch (error) {
        check(false, label, error.stack);
    }
}

try {
    const { AiInsightChat, AiInsightChatEmbedded } = await load(CHAT);
    const { AiInsightChatFull } = await load(FULL, [CHAT]);
    await load("@pb_payai_actions/js/chat_patch", [CHAT, PATCH]);
    // Use a fresh module cache in the second process so both patch orders
    // exercise the real static component lists and super chains.
    const deskLast = process.argv.includes("--desk-last");
    const loadDesk = () => load("@pb_payai_desk/js/desk_chat", [
        CHAT, PATCH, "@pb_payai_desk/js/desk_switch", "@pb_payai_desk/js/desk_guard",
    ]);
    if (!deskLast) { await loadDesk(); }
    await load("@pb_payai_reports/chat_patch", [CHAT, FULL, PAGE, PATCH]);
    if (deskLast) { await loadDesk(); }
    const { ReportPage } = await load(PAGE);
    const { DeskBar } = await load("@pb_payai_desk/js/desk_switch");
    await suite(deskLast ? "Desk last" : "Desk first",
        () => checkDesk(AiInsightChatEmbedded, ReportPage, DeskBar));
    if (!deskLast) {
        const child = spawnSync(process.execPath, [process.argv[1], "--desk-last"], { encoding: "utf8" });
        check(child.status === 0, "Desk last", child.stdout + child.stderr);
        for (const Chat of [AiInsightChatFull, AiInsightChat, AiInsightChatEmbedded]) {
            await suite(Chat.name, () => checkChat(Chat, Chat === AiInsightChatEmbedded));
            await suite(Chat.name + " closes mid-check", () => checkClose(Chat));
        }
        await suite("Page focus, progress, source rows, saved reports and downloads", () => checkPage(ReportPage));
    }
} finally {
    summary();
}
