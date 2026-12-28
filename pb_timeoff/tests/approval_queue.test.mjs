// Run with node --test pb_timeoff/tests/approval_queue.test.mjs.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const source = read("../static/src/js/pb_timeoff.js")
    .replace(/^import [^;]+;/gm, "").replace(/^export /gm, "")
    .replace(/static components = [^;]+;/, "").split('registry.category("actions")')[0];

function queue(lang) {
    const po = lang === "en_US" ? "" : read("../i18n/" + lang + ".po");
    const terms = new Map([...po.matchAll(/^msgid "(.+)"\nmsgstr "(.+)"$/gm)].map(([, k, v]) => [k, v]));
    const context = vm.createContext({
        Component: class {}, user: { lang },
        _t: (key, args) => (terms.get(key) || key).replace(/%(?:\((\w+)\))?s/g,
            (_, name) => name ? args[name] : args),
    });
    vm.runInContext(read("../../web/static/lib/luxon/luxon.js"), context);
    return vm.runInContext(source + "\nnew PbTimeoff()", context);
}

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
    assert.deepEqual(messages, ["Approved. Now waiting for second approval.",
        "Approved. Now waiting for HR.", "Approved. Now waiting for the next approval.",
        "Leave approved.", "Leave refused."]);
});
