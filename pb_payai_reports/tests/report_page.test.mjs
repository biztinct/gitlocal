// Run with node --test pb_payai_reports/tests/report_page.test.mjs.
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
    notes: [], css: "", suggestions: [], insights: [], formats: ["pdf", "xlsx"] };
const explained = { ...page, explained: true, session_id: 9, insights: [
    { kind: "check", text: "Check leave cover." },
    { kind: "unusual", text: "Support has 16 new starters." },
    { kind: "finding", text: "Mina <West> & An joined." },
    { kind: "finding", text: "The team has 30 people." },
] };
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
orm.silent = orm;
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
const CHART = "@pb_payroll_ai_insights/components/chart_renderer/chart_renderer";
const CHART_PATCH = "@pb_payai_reports/chart_explain_patch";
const PROVIDERS = "@pb_payroll_ai_insights/components/provider_settings/provider_settings";
const methods = () => calls.map(({ method }) => method);
const settle = () => new Promise((resolve) => setImmediate(resolve));

async function checkChat(Chat, embedded) {
    let big = embedded;
    const chat = await mount(Chat, { helper: { screenLabelPair: () => ({}), collapseWindow: () => { big = false; } }, lang: "en" },
        { services: { orm } });
    if (embedded) chat._onMountLoad();
    else chat._historyReady = chat._loadHistory();
    await chat._historyReady;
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
    answer = (method) => {
        if (method === "rpc_is_report") return true;
        assert.equal(big, false, "the big window collapses before showing a report");
        return page;
    };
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
    const messageCount = chat.state.messages.length;
    answer = () => ({ ok: false, messages: ["Try again"] });
    await chat.askReport("By team");
    assert.equal(chat.report.page, before);
    assert.equal(chat.report.error, "Try again");
    assert.equal(chat.state.messages.length, messageCount + 1);
    assert.equal(chat.state.messages.at(-1).role, "user");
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
    await chat.reportCall("rpc_status", [23], "biz.report.job");
    assert.equal(calls.at(-1).model, "biz.report.job");

    let finish;
    answer = () => new Promise((resolve) => { finish = resolve; });
    const pending = chat.refreshReport();
    chat.closeReport();
    finish(page);
    await pending;
    assert.equal(chat.report.page, null);
    assert.equal(chat.state.isLoading, false);
    const checking = send("New report");
    await new Promise((resolve) => setImmediate(resolve));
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

async function checkExplanation(Chat) {
    const chat = await mount(Chat, { helper: { screenLabelPair: () => ({}) } }, { services: { orm } });
    if (chat.api) chat._onMountLoad();
    await chat._historyReady;
    chat.state.sessionId = 4;
    answer = () => page;
    await chat.openReport(7);
    calls.length = 0;
    let finish;
    answer = () => new Promise((resolve) => { finish = resolve; });
    const pending = chat.explainReport();
    await settle();
    assert.equal(chat.report.pending, "rpc_explain");
    await chat.explainReport();
    await settle();
    assert.deepEqual(methods(), ["rpc_explain"]);
    assert.deepEqual(calls[0].args, [7, null, 4]);
    finish(explained);
    await pending;
    assert.equal(chat.report.page.explained, true);
    assert.equal(chat.report.page.focusInsights, true);
    assert.equal(chat.state.messages.at(-2).content, "Explain this report");
    assert.equal(chat.state.messages.at(-1).content, "I have explained your report: Team");
    assert.equal(chat.state.messages.at(-1).reportId, 7);
    assert.equal(chat.state.sessionId, 9);

    chat.state.sessionId = null;
    answer = () => explained;
    await chat.askReport("Give me insights on this report");
    assert.equal(calls.at(-1).method, "rpc_ask");
    assert.deepEqual(calls.at(-1).args, ["Give me insights on this report", 7, 4]);
    assert.deepEqual(chat.report.page.insights, explained.insights);
    assert.equal(chat.report.page.focusInsights, false);
    assert.equal(chat.state.sessionId, 9);

    const before = chat.report.page;
    const messageCount = chat.state.messages.length;
    answer = () => ({ ok: false, messages: ["The setting is off.", "Ask your administrator."] });
    await chat.explainReport();
    assert.equal(chat.report.page, before);
    assert.deepEqual(chat.report.error.split("\n"), ["The setting is off.", "Ask your administrator."]);
    assert.equal(chat.state.messages.length, messageCount);

    answer = () => ({ ...page, stale: true });
    await chat.openReport(7);
    calls.length = 0;
    await chat.explainReport();
    assert.deepEqual(methods(), []);
    answer = () => page;
    await chat.refreshReport();
    assert.deepEqual(chat.report.page.insights, []);
    answer = () => ({ ...page, hidden: true, notes: ["Update figures"], insights: explained.insights });
    await chat.explainReport();
    assert.equal(chat.report.page.hidden, true);
    assert.equal(chat.report.page.insights, undefined);
    assert.equal(chat.state.messages.length, messageCount);

    const previousRpc = pb.rpc;
    pb.rpc = async (_url, { method, args }) => {
        assert.equal(method, chat.api ? "rpc_open_chat" : "rpc_get_history");
        return { session_id: chat.api ? args[0] : 9, messages: [{
            role: "assistant", content: "I have explained your report: Team",
            intent: "payai_report", card: { kind: "report", report_id: 7 },
        }] };
    };
    try {
        if (chat.api) await chat.api.openChat(91);
        else await chat._loadHistory();
        assert.equal(chat.state.messages[0].reportId, 7);
        assert.equal(chat.state.messages[0].card, null);
        assert.equal(chat.state.messages[0].content, "I have explained your report: Team");
    } finally {
        pb.rpc = previousRpc;
    }
}

async function checkClose(Chat) {
    const helper = { screenLabelPair: () => ({}), detach() {} };
    for (const close of ["report", "unmount"]) {
        unmounts.length = 0;
        const chat = await mount(Chat, { helper }, { services: { orm } });
        if (chat.api) chat._onMountLoad();
        await chat._historyReady;
        calls.length = 0;
        let finish;
        answer = (method) => method === "rpc_is_report" ? new Promise((resolve) => { finish = resolve; }) : page;
        chat.state.inputText = "Team report";
        const pending = chat.submitComposer ? chat.submitComposer() : chat.sendMessage();
        await new Promise((resolve) => setImmediate(resolve));
        assert.equal(chat.state.messages.at(-1).content, "Team report");
        assert.deepEqual(methods(), ["rpc_is_report"]);
        if (close === "unmount") {
            chat.api?.leave();
            unmounts.forEach((fn) => fn());
        } else {
            chat.closeReport();
        }
        finish(true);
        await pending;
        assert.equal(methods().filter((method) => method === "rpc_send_message").length, close === "report" ? 1 : 0);
        assert.equal(chat.state.messages.filter((m) => m.role === "user").length, 1);
        assert.equal(chat.report.page, null);
        assert.equal(methods().includes("rpc_ask"), close === "unmount" && !!chat.api);
        if (close === "unmount" && chat.api) {
            assert.deepEqual(calls.at(-1).args, ["Team report", null, 4]);
        }
    }
}

async function checkTypedChart(Chat, ChatChart) {
    const chat = await mount(Chat, { helper: { screenLabelPair: () => ({}) }, lang: "en" },
        { services: { orm } });
    if (chat.api) chat._onMountLoad();
    await chat._historyReady;
    const chart = { type: "bar" };
    const previousRpc = pb.rpc;
    pb.rpc = async (_url, params) => {
        calls.push(params);
        if (["rpc_get_history", "rpc_open_chat"].includes(params.method)) {
            return { session_id: params.method === "rpc_open_chat" ? params.args[0] : 4, messages: [
                { role: "assistant", id: 27, chart, explained: explained.insights },
            ] };
        }
        return { session_id: 4, message_id: 28, response: "Hello", chart };
    };
    const send = (text) => {
        chat.state.inputText = text;
        return chat.submitComposer ? chat.submitComposer() : chat.sendMessage();
    };
    try {
        if (chat.api) await chat.api.openChat(27);
        else await chat._loadHistory();
        const saved = chat.state.messages[0];
        assert.equal(saved.id, 27);
        assert.deepEqual(saved.explained, explained.insights);
        if (chat.api) {
            assert.equal(chat.api.findTurn("27"), saved);
            assert.equal(saved.id, 27);
        }

        for (const failure of [false, true]) {
            calls.length = 0;
            answer = (method) => {
                if (failure && method === "rpc_wants_insight") {
                    throw new Error();
                }
                return false;
            };
            await send("Another chart");
            assert.equal(chat.state.messages.at(-1).id, 28);
            assert.deepEqual(methods().slice(0, 2), ["rpc_wants_insight", "rpc_is_report"]);
            assert.equal(methods().at(-1), "rpc_send_message");
            // Reuse the same fake answer id without leaving duplicate turns.
            if (!failure) {
                chat.state.messages.pop();
            }
        }

        const newest = chat.state.messages.at(-1);
        chat.state.messages.push({ role: "assistant", id: "c123", chart });
        calls.length = 0;
        const cleanup = [];
        chat._stopSpeaking = () => cleanup.push("stop");
        chat._dropKeptAudio = () => cleanup.push("drop");
        chat.state.voiceHint = "Old hint";
        chat.state.voiceError = "Old error";
        newest.explainNote = "Old refusal";
        const button = await mount(ChatChart, { message: newest }, { services: { orm } });
        let finish;
        answer = (method) => {
            if (method === "rpc_wants_insight") {
                return true;
            }
            return new Promise((resolve) => { finish = resolve; });
        };
        const start = chat.state.messages.length;
        let scrolled;
        const explanation = { scrollIntoView(options) { scrolled = options; } };
        chat.chatBodyRef.el = {
            querySelector(selector) {
                return selector === '[data-par-chart-id="28"]' ? explanation : null;
            },
        };
        const typed = send("What stands out?");
        await new Promise((resolve) => setImmediate(resolve));
        assert.deepEqual(cleanup, ["stop", "drop"]);
        if (Chat.name !== "AiInsightChatFull") {
            assert.equal(chat.state.voiceHint, "");
            assert.equal(chat.state.voiceError, "");
        }
        assert.ok(newest.explaining);
        assert.equal(button.chartExplainLabel, "Explaining…");
        await button.explainChatChart();
        assert.deepEqual(methods(), ["rpc_wants_insight", "rpc_explain_chart"]);
        assert.deepEqual(calls.at(-1).args, [28, "What stands out?"]);
        finish({ ok: true, insights: explained.insights });
        await typed;
        assert.equal(newest.explaining, false);
        assert.equal(newest.explainNote, "");
        assert.equal(button.chartExplainLabel, "Explain again");
        assert.deepEqual(chat.state.messages.slice(start).map(({ role, content }) => [role, content]), [
            ["user", "What stands out?"], ["assistant", "I have explained the chart above."],
        ]);
        assert.deepEqual(newest.explained, explained.insights);
        assert.deepEqual(saved.explained, explained.insights);
        await new Promise((resolve) => setTimeout(resolve, 150));
        assert.deepEqual(scrolled, { block: "nearest" });

        for (const refuses of [true, false]) {
            answer = (method) => {
                if (method === "rpc_wants_insight") { return true; }
                if (refuses) { return { ok: false, messages: ["Please ask again.", "Second note."] }; }
                throw new Error();
            };
            await send("Explain this chart");
            assert.equal(chat.state.messages.at(-1).content, refuses
                ? "Please ask again.\nSecond note."
                : "I could not explain this chart this time. Please try again.");
            assert.equal(newest.explainNote, chat.state.messages.at(-1).content);
            assert.deepEqual(newest.explained, explained.insights);
        }

        calls.length = 0;
        answer = (method) => method === "rpc_wants_insight" || new Promise((resolve) => { finish = resolve; });
        const buttonFirst = button.explainChatChart();
        const finishButton = finish;
        const typedNext = send("What is unusual?");
        await new Promise((resolve) => setImmediate(resolve));
        assert.deepEqual(methods(), ["rpc_explain_chart", "rpc_wants_insight"]);
        finishButton({ ok: true, insights: explained.insights });
        await buttonFirst;
        await new Promise((resolve) => setImmediate(resolve));
        assert.equal(button.chartExplainLabel, "Explaining…");
        assert.deepEqual(calls.at(-1).args, [28, "What is unusual?"]);
        finish({ ok: true, insights: explained.insights });
        await typedNext;
        assert.equal(newest.explaining, false);

        calls.length = 0;
        chat.report.page = page;
        answer = () => page;
        await send("Explain this chart");
        assert.deepEqual(methods(), ["rpc_ask"]);
    } finally {
        pb.rpc = previousRpc;
    }
}

async function checkChartButton(ChatChart) {
    unmounts.length = 0;
    calls.length = 0;
    const message = { id: 27, chart: { type: "bar" }, explained: [explained.insights[0]] };
    const view = await mount(ChatChart, { message }, { services: { orm } });
    assert.equal(view.chartExplainLabel, "Explain again");
    assert.deepEqual(view.chartInsightGroups.map(({ kind }) => kind), ["check"]);
    assert.deepEqual(calls, []);
    let finish;
    answer = () => new Promise((resolve) => { finish = resolve; });
    const explaining = view.explainChatChart();
    assert.ok(message.explaining);
    assert.equal(view.chartExplainLabel, "Explaining…");
    await view.explainChatChart();
    assert.deepEqual(methods(), ["rpc_explain_chart"]);
    assert.deepEqual(calls[0].args, [27]);
    finish({ ok: true, insights: explained.insights });
    await explaining;
    assert.equal(message.explaining, false);
    assert.deepEqual(message.explained, explained.insights);
    assert.deepEqual(view.chartInsightGroups.map(({ title }) => title),
        ["Main findings", "Unusual values", "Worth checking"]);
    assert.equal(view.chartInsightGroups[0].items[0].text, "Mina <West> & An joined.");

    answer = () => ({ ok: false, messages: ["<First>", "Second"] });
    await view.explainChatChart();
    assert.equal(message.explainNote, "<First>\nSecond");
    answer = () => { throw new Error(); };
    await view.explainChatChart();
    assert.equal(message.explainNote, "I could not explain this chart this time. Please try again.");
    assert.deepEqual(message.explained, explained.insights);

    const unsaved = await mount(ChatChart, { message: { id: "c12", chart: message.chart } },
        { services: { orm } });
    assert.equal(unsaved.canExplainChart, false);
    assert.equal(unsaved.chartExplainLabel, "Explain this chart");
    calls.length = 0;
    await unsaved.explainChatChart();
    assert.deepEqual(calls, []);
}

async function checkPendingReportSurvivesUnmount(Chat, resetPageMemory) {
    resetPageMemory();
    const origOrm = pb.services.orm;
    const origRpc = pb.rpc;
    const helper = { screenLabelPair: () => ({}), detach() {} };
    let lostComponent = false;
    let finish;
    let opened = 0;
    let next = 30;
    let saved = [];
    const raw = { silent: { call: async (_model, method) => {
        if (method === "rpc_is_report") return true;
        return new Promise((resolve) => { finish = resolve; });
    } } };
    // The component service would never deliver an answer after teardown.
    pb.services.orm = { silent: { call: async (...args) => {
        const result = await raw.silent.call(...args);
        if (lostComponent) return new Promise(() => {});
        return result;
    } } };
    pb.rpc = async (_url, { method, args }) => {
        if (method === "rpc_start_chat") return { session_id: next++, last: { id: 12 } };
        if (method === "rpc_open_chat") {
            opened++;
            return { session_id: args[0], messages: saved };
        }
        return {};
    };
    try {
        unmounts.length = 0;
        const chat = await mount(Chat, { helper }, { services: { orm: raw } });
        chat._onMountLoad();
        await chat._historyReady;
        const request = chat.sendText("A team report");
        await settle();
        assert.equal(chat.report.pending, "rpc_ask");
        lostComponent = true;
        unmounts.splice(0).forEach((fn) => fn());
        const reopened = await mount(Chat, { helper }, { services: { orm: raw } });
        reopened._onMountLoad();
        await reopened._historyReady;
        assert.equal(await reopened.api.openChat(30), false);
        saved = [{ id: 61, role: "user", content: "A team report" }, {
            id: 62, role: "assistant", content: "Saved team report", intent: "payai_report",
            card: { kind: "report", report_id: 7 },
        }];
        finish({ ...page, session_id: 30 });
        assert.equal(await Promise.race([request.then(() => true), new Promise((resolve) => setTimeout(() => resolve(false), 100))]), true);
        await settle();
        assert.equal(opened, 0);
        assert.equal(await reopened.api.openChat(30), true);
        assert.equal(reopened.state.messages.at(-1).reportId, 7);
        assert.equal(opened, 1);
    } finally {
        resetPageMemory();
        pb.rpc = origRpc;
        pb.services.orm = origOrm;
    }
}

async function checkChartDrawerClose(Chat, ChatChart, resetPageMemory) {
    const helper = { screenLabelPair: () => ({}), detach() {} };
    for (const mode of ["button", "typed", "replaced"]) {
        unmounts.length = 0;
        resetPageMemory();
        let next = 4;
        const originalRpc = pb.rpc;
        const message = { id: 81, chatSessionId: 4, role: "assistant", chart: { type: "bar" } };
        pb.rpc = async (url, params) => {
            if (params.method === "rpc_start_chat") return { session_id: next++ };
            if (params.method === "rpc_open_chat") {
                return { session_id: params.args[0], messages: [{ ...message, explained: explained.insights }] };
            }
            return originalRpc(url, params);
        };
        const chat = await mount(Chat, { helper }, { services: { orm } });
        chat._onMountLoad();
        await chat._historyReady;
        chat.state.messages = [message];
        const view = await mount(ChatChart, { message }, { services: { orm } });
        let finish;
        answer = (method) => method === "rpc_wants_insight" || new Promise((resolve) => { finish = resolve; });
        chat.state.inputText = "What stands out?";
        const pending = mode === "button" ? view.explainChatChart() : chat.submitComposer();
        await new Promise((resolve) => setImmediate(resolve));
        assert.ok(message.explaining);
        unmounts.forEach((fn) => fn());
        chat._scrollToBottom = () => assert.fail("A closed drawer must not scroll");
        chat.chatBodyRef.el = { querySelector: () => assert.fail("A closed drawer must not query its body") };

        const reopened = await mount(Chat, { helper }, { services: { orm } });
        reopened._onMountLoad();
        await reopened._historyReady;
        assert.deepEqual(reopened.state.messages, []);
        if (mode === "replaced") {
            chat.state.messages = reopened.state.messages = [];
        }
        finish({ ok: true, insights: explained.insights });
        await pending;
        assert.equal(message.explaining, false);
        assert.deepEqual(reopened.state.messages, []);
        if (mode !== "replaced") {
            await reopened.api.openChat(4);
            assert.deepEqual(reopened.state.messages[0].explained, explained.insights);
            assert.equal(reopened.state.messages.length, 1);
        }
        pb.rpc = originalRpc;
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
    chat.state.messages.unshift({ role: "assistant", id: 27, chart: { type: "bar" } });
    calls.length = 0;
    const desk = pb.services.payai_desk;
    desk.state.case = { id: 5 };
    try {
        const watch = effects.find(({ deps }) => deps().length === 1 && deps()[0] === true);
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
        const watch = effects.find(({ deps }) => deps().length === 1 && deps()[0] === true);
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

async function checkInsightsPanel(ReportPage) {
    effects.length = 0;
    const report = { page, pending: "" };
    let clicks = 0;
    const view = await mount(ReportPage, { report, full: true, explain: () => clicks++ });
    assert.deepEqual(view.insightGroups, []);
    assert.equal(view.canSuggestExplanation, true);
    view.props.explain();
    assert.equal(clicks, 1);

    report.pending = "rpc_explain";
    assert.equal(view.progressText, "Reading the report…");
    assert.equal(view.showExplain, true);
    assert.equal(view.canSuggestExplanation, false);
    report.pending = "";
    report.page = explained;
    assert.equal(view.showExplain, true);
    assert.equal(view.canSuggestExplanation, false);
    assert.deepEqual(view.insightGroups.map((group) => group.title),
        ["Main findings", "Unusual values", "Worth checking"]);
    assert.deepEqual(view.insightGroups[0].items, explained.insights.slice(2));

    const actions = [];
    view.body.el = { querySelectorAll: () => [] };
    view.details.el = { close() {} };
    view.insightsTitle.el = {
        focus: () => actions.push("focus heading"),
        scrollIntoView: () => actions.push("show panel"),
    };
    view.explainButton.el = { focus: () => actions.push("focus explain button") };
    const pageEffect = effects.find(({ deps }) => deps()[0] === explained);
    pageEffect.fn(explained);
    assert.deepEqual(actions, ["show panel"]);
    assert.equal(view.ui.insightStatus, "Report explained");

    actions.length = 0;
    report.page = { ...explained, focusInsights: true };
    pageEffect.fn(report.page);
    assert.deepEqual(actions, ["focus heading", "show panel"]);
    assert.equal(view.ui.insightStatus, "Report explained");
    view.closeInsights();
    assert.equal(actions.at(-1), "focus explain button");
    assert.deepEqual(view.insightGroups, []);
    assert.equal(view.canSuggestExplanation, false);
    report.page = { ...page, insights: [explained.insights[0]] };
    assert.deepEqual(view.insightGroups.map((group) => group.kind), ["check"]);
    report.page = { ...page, stale: true };
    assert.equal(view.showExplain, false);
    assert.equal(view.canSuggestExplanation, false);
}

async function checkProviderSwitch() {
    const { ProviderConnections } = await load(PROVIDERS);
    await load("@pb_payai_reports/provider_settings_patch", [PROVIDERS, PATCH]);
    const { FormData } = globalThis;
    globalThis.FormData = class {
        constructor(fields) {
            this.fields = fields;
        }
        get(name) {
            return this.fields[name] ?? null;
        }
    };
    let saved = true;
    let argumentsSent;
    const originalOrm = pb.services.orm;
    pb.services.orm = {
        call: async (_model, method, args) => {
            if (method === "settings_provider_panel") {
                return { rows: [{
                    id: 6, provider: "openai", ready: true, enabled: true, revision: "today",
                    desk: { enabled: false, model: "gpt-6-luna", hard_model: "", limit: 20 },
                    report_insights: saved,
                }], report_insights_field: { string: "Explain reports with AI", help: "How this works" } };
            }
            assert.equal(method, "settings_save_provider");
            argumentsSent = args;
            saved = args.at(-1)?.report_insights;
            return 6;
        },
    };
    try {
        const view = await mount(ProviderConnections, { purpose: "insights" });
        await view.load();
        view.edit(view.state.rows[0]);
        assert.equal(view.state.reportInsights, true);
        const event = { currentTarget: {
            model: "gpt-6-luna", timeout: "120", tokens: "2000", temperature: "0.7",
        } };
        for (const enabled of [false, true]) {
            view.edit(view.state.rows[0]);
            view.state.reportInsights = enabled;
            await view.save(event);
            assert.equal(argumentsSent[1], 6);
            assert.equal(argumentsSent[2], "today");
            assert.deepEqual(argumentsSent.at(-1), {
                enabled: false, model: "gpt-6-luna", hard_model: "", limit: 20, report_insights: enabled,
            });
            view.edit(view.state.rows[0]);
            assert.equal(view.state.reportInsights, enabled);
            view.add("anthropic");
            assert.equal(view.state.reportInsights, enabled);
        }
        view.state.rows = [];
        view.add("anthropic");
        assert.equal(view.state.reportInsights, false);
        const other = await mount(ProviderConnections, { purpose: "doc_ocr" });
        other.edit({ id: 8, provider: "openai", ready: true });
        await other.save(event);
        assert.equal(argumentsSent.at(-1), null);
    } finally {
        globalThis.FormData = FormData;
        pb.services.orm = originalOrm;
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
    const { AiInsightChat, AiInsightChatEmbedded, _resetPageMemory } = await load(CHAT, [CHART]);
    const { AiInsightChatFull } = await load(FULL, [CHAT, CHART]);
    await load("@pb_payai_actions/js/chat_patch", [CHAT, PATCH]);
    // Use a fresh module cache in the second process so both patch orders
    // exercise the real static component lists and super chains.
    const deskLast = process.argv.includes("--desk-last");
    const loadDesk = () => load("@pb_payai_desk/js/desk_chat", [
        CHAT, PATCH, "@pb_payai_desk/js/desk_switch", "@pb_payai_desk/js/desk_guard",
    ]);
    if (!deskLast) { await loadDesk(); }
    await load("@pb_payai_reports/chat_patch", [CHAT, FULL, PAGE, PATCH, CHART_PATCH, CHART]);
    if (deskLast) { await loadDesk(); }
    const { ReportPage } = await load(PAGE);
    const { ChatChart } = await load(CHART);
    const { DeskBar } = await load("@pb_payai_desk/js/desk_switch");
    await suite(deskLast ? "Desk last" : "Desk first",
        () => checkDesk(AiInsightChatEmbedded, ReportPage, DeskBar));
    if (!deskLast) {
        const child = spawnSync(process.execPath, [process.argv[1], "--desk-last"], { encoding: "utf8" });
        check(child.status === 0, "Desk last", child.stdout + child.stderr);
        for (const Chat of [AiInsightChatFull, AiInsightChat, AiInsightChatEmbedded]) {
            await suite(Chat.name, () => checkChat(Chat, Chat === AiInsightChatEmbedded));
            await suite(Chat.name + " explains a report", () => checkExplanation(Chat));
            await suite(Chat.name + " closes mid-check", () => checkClose(Chat));
            await suite(Chat.name + " explains the latest saved chart", () => checkTypedChart(Chat, ChatChart));
        }
        await suite("Chart button restores, groups and explains a saved chart", () => checkChartButton(ChatChart));
        await suite("Chart explanations survive closing and reopening the helper drawer",
            () => checkChartDrawerClose(AiInsightChatEmbedded, ChatChart, _resetPageMemory));
        await suite("A report outlives its component and refreshes the reopened chat",
            () => checkPendingReportSurvivesUnmount(AiInsightChatEmbedded, _resetPageMemory));
        await suite("Page focus, progress, source rows, saved reports and downloads", () => checkPage(ReportPage));
        await suite("Explanation panel groups, focus and dismissal", () => checkInsightsPanel(ReportPage));
        await suite("Administrator switch saves, reloads and follows the company for a new connection", checkProviderSwitch);
    }
} finally {
    summary();
}
