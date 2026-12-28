// Run with node --test pb_mission/tests/weekly_close.test.mjs. No application or database.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function component(file, name) {
    const source = readFileSync(new URL("../static/src/js/" + file, import.meta.url), "utf8")
        .replace(/^import [^;]+;/gm, "").replace(/^export /gm, "");
    return vm.runInNewContext(source + "\nnew " + name + "()", {
        Component: class {}, _t: (message, n) => message.replace("%s", n),
    });
}

test("a blank page must not certify a filtered week", () => {
    const board = component("pb_close_lens.js", "PbCloseLens");
    board.wf = {};
    board.state = { data: { flagged: [], flagged_total: 3, filtered_total: 0 }, filterReviewed: "done" };
    assert.equal(board.cleanWeek, false);
    board.state.data.flagged_total = 0;
    assert.equal(board.cleanWeek, true);
    board.wf.search = "Example";
    assert.equal(board.cleanWeek, false);
    board.wf = { departmentId: 7 };
    assert.equal(board.cleanWeek, false);
});

test("clearing department, search and chips keeps the week and reloads once", () => {
    const board = component("pb_close_lens.js", "PbCloseLens");
    board.state = { data: { flagged_total: 0 }, page: 3 };
    board.wf = { departmentId: 7, search: "", weekStart: "2027-01-04" };
    let reads = 0;
    board.load = () => reads++;
    board.ctxSvc = { set(patch) {
        const changed = Object.keys(patch).some(k => patch[k] !== board.wf[k]);
        Object.assign(board.wf, patch);
        if (changed) { board.load(); }
        return changed;
    } };
    assert.equal(board.isFiltered, true);
    assert.equal(board.departmentOnly, true);
    board.wf.search = "Example";
    assert.equal(board.departmentOnly, false);
    board.wf.departmentId = false;
    assert.equal(board.isFiltered, true);
    board.wf.departmentId = 7;
    board.state.filterKind = "missing_punch";
    board.clearFilters();
    assert.equal(board.isFiltered, false);
    assert.equal(board.cleanWeek, true);
    assert.equal(board.state.page, 1);
    assert.equal(board.wf.weekStart, "2027-01-04");
    assert.equal(reads, 1);
    board.state.filterReviewed = "done";
    board.clearFilters();
    assert.equal(reads, 2);
});

test("lock labels count only past and current open days and keep the server verdict", () => {
    const board = component("pb_close_lens.js", "PbCloseLens");
    const days = [{ locked: true }, { locked: false }, { is_future: true }];
    board.state = { data: { days, stats: { flagged: 1 } } };
    assert.equal(board.checklistLabel({ key: "locks" }), "1 day still open");
    days.push({ locked: false });
    assert.equal(board.checklistLabel({ key: "locks" }), "2 days still open");
    assert.equal(board.checklistLabel({ key: "locks", done: true }), "Every day locked");
    assert.equal(board.checklistLabel({ key: "flags" }), "1 open exception");
    assert.equal(board.dayTitle({ locked: true, sublabel: "21 Jan" }), "21 Jan · locked");
    assert.equal(board.dayTitle({ locked: false, sublabel: "21 Jan" }), "21 Jan · open");
    assert.equal(board.kindLabel({ kind: "missing_punch" }), "Missing punch");
    assert.equal(board.kindLabel({ kind: "other", label: "Other" }), "Other");
});

test("no direct reports can still mean open approvals or tasks", () => {
    const dock = component("pb_dock.js", "WfDock");
    const queues = { items: [], total: 0, tasks: 0 };
    dock.state = { data: { has_team: false, queues }, removed: {} };
    assert.equal(dock.showEmpty, true);
    queues.items = [{ model: "hr.leave", res_id: 1 }];
    assert.equal(dock.showEmpty, false);
    queues.items = [];
    queues.total = 1;
    assert.equal(dock.showEmpty, false);
    queues.total = 0;
    queues.tasks = 1;
    assert.equal(dock.showEmpty, false);
    queues.tasks = 0;
    dock.state.loading = true;
    assert.equal(dock.showEmpty, false);
    dock.state.loading = false;
    dock.state.failed = true;
    assert.equal(dock.showEmpty, false);
});

test("the batch label counts only eligible overtime", () => {
    const dock = component("pb_dock.js", "WfDock");
    const items = [{ is_clean: true, res_id: 1 }, { is_clean: false, res_id: 2 }];
    dock.state = { data: { queues: { items } }, removed: {}, busy: {} };
    assert.equal(dock.approveOvertimeLabel, "Approve 1 overtime request");
    items.push({ is_clean: true, res_id: 3 });
    assert.equal(dock.approveOvertimeLabel, "Approve 2 overtime requests");
});
