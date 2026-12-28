const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const vm = require("node:vm");

const source = readFileSync(require.resolve("../static/src/wall/wall.js"), "utf8");
const calendar = source.slice(source.indexOf("export function weekLabels"), source.indexOf("const blank"));
const context = { document: { documentElement: { lang: "en-US" } } };
vm.runInNewContext(calendar.replaceAll("export function", "function"), context);

test("the employee's page language takes precedence for month and weekday names", () => {
    for (const [locale, monday, month] of [
        ["en-US", "Mon", "August"], ["vi-VN", "Th 2", "tháng 8"], ["id-ID", "Sen", "Agustus"],
    ]) {
        const week = context.weekLabels(locale);
        assert.equal(week.length, 7);
        assert.equal(week[0], monday);
        assert.equal(context.dayName("2027-08-01", { month: "long" }, locale).toLowerCase(), month.toLowerCase());
    }
    assert.equal(context.weekLabels()[0], "Mon");
});
