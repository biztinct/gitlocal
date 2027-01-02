// node --test pb_timeoff/tests/*.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const read = file => readFileSync(new URL("../static/src/" + file, import.meta.url), "utf8");
const code = read("js/leave_change.js").replace(/^import [^;]+;/gm, "").replace(/^export /gm, "");
function form(action = "shorten", unit = "half_day", hooks = {}) {
    const view = vm.runInNewContext(code + "\nnew LeaveChange()", {
        Component: class {}, useState: s => s, useService: () => ({}), useRef: () => ({}),
        onMounted() {}, onWillUnmount() {}, ic() {}, _t: text => text,
        clearTimeout() {}, setTimeout() {}, ...hooks,
    });
    const facts = { id: 9, unit, date_from: "2027-02-01", date_to: "2027-02-05", start: "am", end: "pm" };
    view.props = { request: { action, facts } };
    view.setup();
    view.notif.add = () => {};
    return view;
}

test("an officer must see the current preview and enter a reason before saving once", async () => {
    const v = form("cancel");
    const calls = [];
    const pv = { old: 5, new: 10 };
    let saved = 0;
    v.props.onSaved = result => { saved += 1; assert.equal(result.state, "cancel"); };
    v.orm.call = async (model, method, args) => {
        calls.push(method);
        assert.equal(model, "pb.timeoff");
        assert.equal(args[0].id, 9);
        assert.equal(JSON.stringify(args[1]), '{"action":"cancel"}');
        if (method === "preview_approved_change") { return pv; }
        assert.equal(args[2], "Plans changed");
        assert.equal(args[3], pv);
        return { state: "cancel", notified: true, alerted: true };
    };
    await v.save();
    await v.check();
    v.state.reason = "  ";
    await v.save();
    assert.equal(v.canSave, false);
    v.state.reason = " Plans changed ";
    await Promise.all([v.save(), v.save()]);
    assert.deepEqual(calls, ["preview_approved_change", "save_approved_change"]);
    assert.equal(saved, 1);
});

test("old previews cannot enable saving after an edit or overwrite a lock refusal", async () => {
    const v = form();
    v.state.reason = "Plans changed";
    let respond;
    v.orm.call = () => new Promise(resolve => { respond = resolve; });
    const first = v.check();
    v.edit("last", { target: { value: "2027-02-03" } });
    assert.equal(v.canSave, false);
    v.orm.call = async () => { throw { data: { name: "UserError", message: "Locked dates" } }; };
    await v.check();
    respond({ new: 10 });
    await first;
    assert.equal(v.state.error, "Locked dates");
    assert.equal(v.canSave, false);
    assert.equal(v.state.preview, null);
});

test("half days use the same one-day and several-day inputs as the request form", () => {
    const v = form();
    const edit = (field, value) => v.edit(field, { target: { value } });
    edit("start", "pm");
    edit("end", "am");
    assert.equal(v.change.period_from, "pm");
    assert.equal(v.change.period_to, "am");
    edit("last", v.state.first);
    assert.equal(v.change.period_from, "pm");
    assert.equal(v.change.period_to, undefined);
    edit("part", "am");
    assert.equal(v.change.period_from, "am");
    edit("part", "full");
    assert.equal(v.change.period_from, "full");
    const h = form("shorten", "hour");
    h.state.from = "09:30";
    h.state.to = "10:30";
    assert.equal(h.change.hour_from, "09:30");
    assert.equal(h.change.hour_to, "10:30");
    assert.equal(h.change.period_from, undefined);
});

test("failed saves keep the reason, hide technical errors and require a fresh check", async () => {
    const v = form();
    v.state.preview = { old: 5, new: 7 };
    v.state.reason = "Plans changed";
    v.orm.call = async () => { throw { data: { name: "UserError", message: "Odoo server error" } }; };
    await v.save();
    assert.equal(v.state.reason, "Plans changed");
    assert.equal(v.canSave, false);
    assert.doesNotMatch(v.state.error, /odoo/i);
    assert.match(v.state.error, /Reopen/);
    for (const message of ["ODOO", "oDoO", "prefixOdooBot"]) {
        assert.match(v.errorText({ data: { name: "ValidationError", message } }), /Reopen/);
    }
});

test("a saved change closes the dialog and shows one clear confirmation before refreshing", async () => {
    for (const [action, state, expected] of [
        ["cancel", "cancel", "Leave cancelled."], ["shorten", "validate", "Leave shortened."],
    ]) {
        for (const [notified, alerted, warning] of [
            [true, true, null], [false, true, /No email was queued/],
            [true, false, /No alert/], [false, false, /No email or alert/],
        ]) {
            const v = form(action);
            const events = [];
            v.dialog.el = { close: () => events.push("closed") };
            v.props.onSaved = () => events.push("refresh");
            v.notif.add = (message, options) => events.push({ message, ...options });
            v.orm.call = async () => ({ state, notified, alerted });
            v.state.preview = { old: 7, new: 9 };
            v.state.reason = "Returned early";
            await v.save();
            assert.equal(events.shift(), "closed");
            assert.equal(events.pop(), "refresh");
            assert.equal(events.length, warning ? 2 : 1);
            assert.equal(events[0].type, "success");
            assert.equal(events[0].message, expected);
            assert.equal(events[0].className, "pbto-change-notice");
            if (warning) {
                assert.equal(events[1].type, "warning");
                assert.equal(events[1].sticky, true);
                assert.match(events[1].message, warning);
            }
        }
    }
    assert.match(read("scss/pb_timeoff.scss"), /\.o_notification_manager:has\(\.pbto-change-notice\)/);
});

test("all three entry points use server access and the same actions", () => {
    for (const [file, row] of [["timeoff_tabs", "r"], ["pb_timeoff", "q"], ["timeoff_fix", "b"]]) {
        const xml = read("xml/" + file + ".xml");
        assert.match(xml, new RegExp('t-(?:if|elif)="' + row + '\\.change"'));
        assert.equal(xml.match(/ev\.currentTarget/g)?.length >= 2, true);
        assert.match(xml, /Cancel leave/);
        assert.match(xml, /Change dates/);
    }
    assert.match(read("xml/leave_change.xml"), /t-att-disabled="!canSave"/);
});

test("Approved leave dialog styles stay out of the balance correction drawer", () => {
    assert.match(read("xml/leave_change.xml"), /<dialog class="pbto-modal pbto-change"/);
    assert.match(read("xml/timeoff_records.xml"), /<aside class="pbto-person pbto-change"/);
    for (const [sheet, scope] of [["pb_timeoff", ".pbto-change.pbto-modal"], ["timeoff_records", ".pbto-person.pbto-change"]]) {
        const rules = read("scss/" + sheet + ".scss").split("\n").filter(line => /\.pbto-change(?!-)/.test(line));
        assert.ok(rules.length);
        for (const rule of rules) assert.doesNotMatch(rule.replaceAll(scope, ""), /\.pbto-change\b/);
    }
});

test("Escape belongs to the modal, respects saving and returns focus to the opener", () => {
    let mount, unmount, key, closed = 0, restored = 0, prevented = 0, stopped = 0;
    const v = form("shorten", "day", {
        onMounted(fn) { mount = fn; }, onWillUnmount(fn) { unmount = fn; },
        window: {
            addEventListener(name, fn, capture) {
                assert.equal(name, "keydown"); assert.equal(capture, true); key = fn;
            },
            removeEventListener(name, fn, capture) {
                assert.equal(name, "keydown"); assert.equal(capture, true); assert.equal(key, fn); key = null;
            },
        },
    });
    v.dialog.el = { showModal() { this.open = true; }, close() { this.open = false; } };
    v.props.request.opener = { isConnected: true, focus() { assert.equal(v.dialog.el.open, false); restored++; } };
    v.props.onClose = () => { closed++; unmount(); };
    mount();
    const escape = { key: "Escape", preventDefault() { prevented++; }, stopImmediatePropagation() { stopped++; } };
    key({ key: "Tab" });
    v.state.saving = true;
    key(escape);
    assert.equal(closed, 0);
    v.state.saving = false;
    key(escape);
    assert.deepEqual([closed, restored, prevented, stopped, key], [1, 1, 2, 2, null]);
    assert.match(read("xml/pb_timeoff.xml"), /blocked="state.applyOpen or !!state.approved"/);
    assert.match(read("js/timeoff_tabs.js"), /ev.key === "Escape" && !this.props.blocked/);
    assert.match(read("scss/pb_timeoff.scss"), /button.pbto-btn:focus-visible, .m-b input:focus[^{}]+\{\s*outline: 3px/);
});

test("holiday downloads can be imported across all three screen languages", async () => {
    const source = read("js/pb_holidays.js").replace(/^import [^;]+;/gm, "").replace(/^export /gm, "")
        .split('registry.category("actions")')[0];
    let download;
    const board = vm.runInNewContext(source + "\nnew PbHolidays()", {
        Component: class {}, PbtoHolidayFix: class {}, Blob,
        document: { createElement: () => ({ click() {} }) },
        URL: { createObjectURL(blob) { download = blob; }, revokeObjectURL() {} },
        _t: text => ({ Name: "Tên", Start: "Bắt đầu", End: "Kết thúc", Type: "Loại" })[text] || text,
    });
    board.state = { country: "VN", year: 2027, data: { companies: [{ country_code: "VN",
        rows: [{ name: "Ngày lễ", date: "2027-01-01", date_to: "", kind: "public" }] }] } };
    board.downloadYear();
    const csv = await download.text();
    assert.ok(csv.startsWith('"Tên","Bắt đầu","Kết thúc","Loại"'));
    for (const header of [csv.split("\r\n")[0], "Name,Start,End,Type", "Nama,Mulai,Selesai,Jenis"]) {
        board.state.importing = {};
        const file = { name: "test.csv", text: async () => header + "\r\n" + csv.split("\r\n")[1] };
        await board.importCsv({ target: { files: [file] } });
        assert.equal(board.state.importing.lines, "Ngày lễ | 2027-01-01 |  | public");
    }
});
