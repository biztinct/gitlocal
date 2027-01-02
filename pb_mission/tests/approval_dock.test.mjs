// Run with node --test pb_mission/tests/approval_dock.test.mjs.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const source = readFileSync(new URL("../static/src/js/pb_dock.js", import.meta.url), "utf8")
    .replace(/^import [^;]+;/gm, "").replace(/^export /gm, "");

test("a decision updates the dock and a slow poll cannot restore the old buttons or count", async () => {
    const bus = new Map();
    const reads = [];
    const Dock = vm.runInNewContext(source + "\nWfDock", {
        Component: class {}, _t: text => text, when: () => "", useState: state => state,
        useService: () => ({ call: () => new Promise(resolve => reads.push(resolve)) }),
        useBus: (target, name, fn) => target.set(name, fn),
        onWillStart() {}, onWillUnmount() {},
        window: { setInterval() {}, innerWidth: 1440, localStorage: { getItem: () => null } },
    });
    const dock = new Dock();
    dock.env = { bus };
    dock.setup();
    const original = { queues: { items: [{ model: "hr.leave", res_id: 12 }], total: 1 } };
    const first = dock.load();
    reads.shift()(original);
    await first;
    assert.equal(dock.total, 1);
    const poll = dock.load(true);
    const stale = reads.shift();
    const refreshed = bus.get("pb:approvals-changed")();
    reads.shift()({ queues: { items: [], total: 0 } });
    await refreshed;
    assert.equal(dock.total, 0);
    assert.equal(dock.items.length, 0);
    stale(original);
    await poll;
    assert.equal(dock.total, 0);
    assert.equal(dock.items.length, 0);
});
