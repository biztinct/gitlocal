// Run with node --test pb_timeoff/tests/approval_queue.test.mjs.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const source = read("../static/src/js/pb_timeoff.js")
    .replace(/^import [^;]+;/gm, "").replace(/^export /gm, "")
    .replace(/static components = [^;]+;/, "").split('registry.category("actions")')[0];

test("refusing a blocked request refreshes Needs you only after a successful decision", async () => {
    const fix = read("../static/src/js/timeoff_fix.js")
        .replace(/^import [^;]+;/gm, "").replace(/^export /gm, "");
    const panel = vm.runInNewContext(fix + "\nnew PbtoHolidayFix()", {
        Component: class {}, LeaveChange: class {}, _t: text => text,
    });
    const calls = [];
    const item = { leave_id: 12 };
    panel.env = { bus: { trigger: event => calls.push(event) } };
    panel.notif = { add() {} };
    panel.state = { notes: {}, busy: 0 };
    panel.load = async () => calls.push("load");
    panel.orm = { call: async () => { throw new Error("Refusal failed"); } };
    await panel.refuse(item);
    panel.state.notes[12] = " Check dates ";
    await panel.refuse(item);
    assert.deepEqual(calls, []);
    panel.orm.call = async (model, method, [id, action], options) => {
        calls.push([model, method, id, action, options.note]);
    };
    await panel.refuse(item);
    assert.deepEqual(calls, [["pb.timeoff", "act", 12, "refuse", "Check dates"],
        "pb:approvals-changed", "load"]);
});

function queue(lang, hooks = {}) {
    const po = lang === "en_US" ? "" : read("../i18n/" + lang + ".po");
    const terms = new Map([...po.matchAll(/^msgid "(.+)"\nmsgstr "(.+)"$/gm)].map(([, k, v]) => [k, v]));
    const context = vm.createContext({
        Component: class {}, user: { lang },
        ...hooks,
        _t: (key, args) => (terms.get(key) || key).replace(/%(?:\((\w+)\))?s/g,
            (_, name) => name ? args[name] : args),
    });
    vm.runInContext(read("../../web/static/lib/luxon/luxon.js"), context);
    return vm.runInContext(source + "\nnew PbTimeoff()", context);
}

test("a dock decision refreshes the visible rows, tabs and totals once, including a partial batch", async () => {
    const listeners = [];
    const pending = [];
    const bus = {
        trigger(name, detail) {
            for (const listener of listeners) {
                if (listener.name === name) pending.push(listener.fn({ detail }));
            }
        },
    };
    let ids = [1, 2, 5];
    const calls = [];
    const orm = {
        async call(model, method, args) {
            calls.push(method);
            if (method === "act") {
                const id = args[1];
                if (id === 5) return { ok: false };
                if (args[0] === "hr.leave") ids = ids.filter(current => current !== id);
                return { ok: true, state: args[2] === "refuse" ? "refused" : "approved" };
            }
            if (method === "get_queue_page") {
                return { cards: ids.map(id => ({ id, in_queue: true, can_approve: true })), total: ids.length };
            }
            if (method === "get_kpis") return { pending: ids.length };
            if (method === "get_team_data") return { queues: { items: [], total: 0 } };
            throw new Error(method);
        },
    };
    const hooks = {
        Component: class {}, ic() {}, kic() {}, when() {}, useState: state => state,
        useService: name => name === "orm" ? orm : { add() {} },
        useBus: (target, name, fn) => listeners.push({ name, fn }),
        useFilterKit: ({ onChange }) => ({
            query: {}, isCurrent: () => true,
            refresh() { calls.push("tabs"); return onChange(); },
        }),
        window: { setInterval() {}, localStorage: { getItem() {} } },
        onWillStart() {}, onMounted() {}, onWillUnmount() {}, onWillUpdateProps() {},
    };
    const dockSource = read("../../pb_mission/static/src/js/pb_dock.js")
        .replace(/^import [^;]+;/gm, "").replace(/^export /gm, "");
    const dock = vm.runInNewContext(dockSource + "\nnew WfDock()", { ...hooks, _t: text => text });
    const page = queue("vi_VN", hooks);
    dock.env = page.env = { bus };
    dock.setup();
    page.setup();
    page.state.data = {};
    const card = id => ({ model: "hr.leave", res_id: id, employee: { name: "Sample" }, takes_note: true });
    const checkRefresh = async () => {
        await Promise.all(pending.splice(0));
        assert.deepEqual(calls.splice(0).filter(m => m !== "act").sort(),
            ["get_kpis", "get_queue_page", "get_team_data", "tabs"]);
        assert.deepEqual(page.state.queue.map(row => row.id), ids);
        assert.equal(page.state.queueTotal, ids.length);
        assert.equal(page.state.data.kpis.pending, ids.length);
    };
    await page.loadQueue();
    page.state.sel = { 1: true };
    calls.length = 0;
    await dock.approve(card(1));
    await checkRefresh();
    assert.equal(page.selCount, 0);
    dock.state.refuseNote = "Check dates";
    await dock.confirmRefuse(card(2));
    await checkRefresh();
    for (const batch of [[3, 4], [6, 5]]) {
        dock.state.data = { queues: { items: batch.map(id => ({
            ...card(id), model: "hr.overtime.request", is_clean: true,
        })) } };
        await dock.approveAllClean();
        await checkRefresh();
    }
    assert.deepEqual(ids, [5]);
    await dock.approve(card(5));
    assert.deepEqual(calls.splice(0), ["act"]);
    bus.trigger("pb:approvals-changed");
    await Promise.all(pending);
    assert.deepEqual(calls, ["get_team_data"], "a list decision must not refresh the list twice");
});

test("a single date appears once and ranges keep both years", () => {
    const page = queue("en_US");
    assert.equal(page.leaveDates("2027-01-21", "2027-01-21"), "21 Jan 2027");
    assert.equal(page.leaveDates("2026-12-31", "2027-01-02"), "31 Dec 2026 – 2 Jan 2027");
    assert.equal(page.leaveDates("", ""), "—");
    assert.equal(page.leaveDuration(1), "1 day");
    assert.equal(page.leaveDuration(2), "2 days");
});

test("dates and fractional days use the active language", () => {
    for (const [lang, unit, month] of [["vi_VN", "ngày", "thg"], ["id_ID", "hari", "Agu"]]) {
        const page = queue(lang);
        assert.ok(page.leaveDates("2027-08-21", "2027-08-21").includes(month));
        assert.equal(page.leaveDuration(1), "1 " + unit);
        assert.equal(page.leaveDuration(0.5), "0,5 " + unit);
        assert.equal(page.leaveDuration(2), "2 " + unit);
    }
});

test("only the final approval confirms leave", async () => {
    const page = queue("en_US");
    const events = [];
    page.env = { bus: { trigger: name => events.push(name) } };
    page.state = {};
    page.kit = { refresh() {} };
    page._reloadKpis = () => {};
    const messages = [];
    page.notif = { add: (text) => messages.push(text) };
    for (const result of [{ state: "validate1", next_step: "second approval" },
        { state: "confirm", next_step: "HR" }, { state: "confirm" },
        { state: "validate" }, { state: "refuse" }]) {
        page.orm = { call: async () => result };
        await page._act(1, result.state === "refuse" ? "refuse" : "approve");
    }
    assert.deepEqual(events, Array(5).fill("pb:approvals-changed"));
    assert.deepEqual(messages, ["Approved. Now waiting for second approval.",
        "Approved. Now waiting for HR.", "Approved. Now waiting for the next approval.",
        "Leave approved.", "Leave refused."]);
});
