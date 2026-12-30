import assert from "node:assert/strict";
import { test } from "node:test";
import { barFacts, compactConfig, shortLabel } from "../static/src/components/chart_renderer/chart_facts.js";

function bar(labels, data, backgroundColor) {
    return { type: "bar", data: { labels, datasets: [{ data, backgroundColor }] } };
}

test("keeps the biggest bars and their colours in order without changing the input", () => {
    const source = bar(["A", "B", "C", "D"], [3, 8, 8, 1], ["red", "blue", "green", "purple"]);
    source.data.datasets[0].borderColor = ["black", "grey"];
    const before = structuredClone(source);
    const { config, shown, total } = compactConfig(source, 3);
    assert.deepEqual([shown, total], [3, 4]);
    assert.equal(config.options.indexAxis, "y");
    assert.deepEqual(config.data.labels, ["B", "C", "A"]);
    assert.deepEqual(config.data.datasets[0].data, [8, 8, 3]);
    assert.deepEqual(config.data.datasets[0].backgroundColor, ["blue", "green", "red"]);
    assert.deepEqual(config.data.datasets[0].borderColor, ["grey", "black", "black"]);
    assert.deepEqual(source, before);
});

test("shows at most eight bars by default", () => {
    const labels = Array.from({ length: 9 }, (_, i) => String(i));
    const result = compactConfig(bar(labels, labels.map(Number)));
    assert.deepEqual(result.config.data.labels, ["8", "7", "6", "5", "4", "3", "2", "1"]);
    assert.deepEqual([result.shown, result.total], [8, 9]);
});

test("leaves negative, nonnumeric, sparse, multiple-series and non-bar data untrimmed", () => {
    const labels = ["A", "B", "C"];
    const plain = bar(labels, [1, 2, 3]);
    const cases = [
        bar(labels, [5, -1, 4]), bar(labels, [5, "1", 4]),
        bar(labels, [5, Infinity, 4]), bar(labels, Object.assign(new Array(3), { 0: 5 })),
        { ...plain, type: "pie" },
        { ...plain, data: { ...plain.data, datasets: [...plain.data.datasets, { data: [7, 8, 9] }] } },
        { ...plain, data: { ...plain.data, datasets: [{ type: "line", data: [1, 2, 3] }] } },
    ];
    for (const config of cases) {
        const result = compactConfig(config, 2);
        assert.equal(result.config, config);
        assert.deepEqual([result.shown, result.total], [3, 3]);
    }
});

test("fits four or more long labels horizontally without dropping signed values", () => {
    const source = bar(["Manufacturing / Assembly Line B", "B", "C", "D"], [3, -8, 8, 1]);
    const result = compactConfig(source);
    assert.equal(result.config.options.indexAxis, "y");
    assert.equal(result.config.data, source.data);
    assert.deepEqual([result.shown, result.total], [4, 4]);
    assert.equal(source.options, undefined);
});

test("shortens labels in the middle and preserves complete characters", () => {
    assert.equal(shortLabel("Sales"), "Sales");
    assert.equal(shortLabel("Manufacturing / Assembly Line B", 24), "Manufacturin…mbly Line B");
    assert.equal(shortLabel("😀abc😀", 3), "😀…😀");
    assert.equal(shortLabel("Sales", 2), "S…");
});

test("returns share and rank from the chosen series, with the better rank for ties", () => {
    const config = bar(["A", "B", "C", "D"], [5, 10, 10, 0]);
    config.data.datasets.push({ data: [2, 2, 1, 0] });
    assert.deepEqual(barFacts(config, 0), { label: "A", value: 5, share: .2, rank: 3, of: 4 });
    assert.deepEqual(barFacts(config, 2), { label: "C", value: 10, share: .4, rank: 1, of: 4 });
    assert.deepEqual(barFacts(config, 3), { label: "D", value: 0, share: 0, rank: 4, of: 4 });
    assert.deepEqual(barFacts(config, 0, 1), { label: "A", value: 2, share: .4, rank: 1, of: 4 });
});

test("omits share and rank for negative, missing, nonfinite or zero-only data", () => {
    for (const values of [[1, -1], [1, null], [1, Infinity], [0, 0]]) {
        assert.deepEqual(barFacts(bar(["A", "B"], values), 0),
            { label: "A", value: values[0], share: null, rank: null, of: 2 });
    }
});

test("handles large totals without overflow", () => {
    const value = Number.MAX_VALUE;
    assert.equal(barFacts(bar(["A", "B"], [value, value]), 0).share, .5);
});

test("a flipped bar searches along the category axis and keeps the tooltip settings", () => {
    const source = bar(["A", "B", "C"], [1, 2, 3]);
    source.options = {
        interaction: { mode: "index", intersect: false, axis: "x" },
        plugins: { tooltip: { mode: "index", intersect: false, axis: "x", enabled: true } },
    };
    const before = structuredClone(source);
    const { config } = compactConfig(source, 2);
    assert.deepEqual(config.options.interaction, { mode: "index", intersect: false, axis: "y" });
    assert.deepEqual(config.options.plugins.tooltip, {
        mode: "index", intersect: false, axis: "y", enabled: true,
    });
    assert.deepEqual(source, before);
});

test("flipping keeps integer ticks and the baseline on the value axis", () => {
    const source = bar(["Manufacturing / Assembly Line B", "B", "C", "D"], [1, 2, 3, 4]);
    const category = { grid: { display: false }, ticks: { color: "#000" } };
    const value = { beginAtZero: true, ticks: { precision: 0, format: { maximumFractionDigits: 0 } } };
    const secondary = { display: false };
    source.options = { scales: { x: category, y: value, secondary } };
    assert.deepEqual(compactConfig(source).config.options.scales, { x: value, y: category, secondary });
    assert.deepEqual(source.options.scales, { x: category, y: value, secondary });

    source.options = { indexAxis: "y", scales: { x: value, y: category } };
    assert.deepEqual(compactConfig(source).config.options.scales, source.options.scales);
});

test("missing chart data can leave the chart blank without throwing", () => {
    const invalid = [
        undefined, { type: "bar" }, { type: "bar", data: { labels: ["A"], datasets: [null] } },
        { type: "bar", data: { labels: ["A"], datasets: [{}] } },
        { type: "bar", data: { datasets: [{ data: [1] }] }, options: { indexAxis: "y" } },
    ];
    for (const source of invalid) {
        const { config, shown, total } = compactConfig(source, 0);
        assert.equal(config, source);
        assert.equal(shown, total);
        const result = barFacts(source, 0);
        if (result.of === 0) {
            assert.equal(result.value, undefined);
            assert.equal(result.share, null);
            assert.equal(result.rank, null);
        } else {
            assert.deepEqual(result, { label: undefined, value: 1, share: 1, rank: 1, of: 1 });
        }
    }
    assert.deepEqual(barFacts(bar(["A", "B"], ["bad", 2]), 0),
        { label: "A", value: "bad", share: null, rank: null, of: 2 });
});

test("keeps all twelve months in order and skips the long-label flip", () => {
    const labels = ["Jan", "February 2026", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "Sep", "Oktober", "Tháng 11", "Thg 12 2026"];
    const source = bar(labels, labels.map((_, index) => 12 - index));
    assert.deepEqual(compactConfig(source), { config: source, shown: 12, total: 12 });

    const long = bar(["January staff count", "February staff count", "Another category", "Last category"], [1, 2, 3, 4]);
    assert.equal(compactConfig(long).config, long);
});

test("recognizes years, dates, quarters and weeks on their own", () => {
    for (const labels of [["2025", "2026"], ["2025-12", "2026/01/05"], ["Q1 2026", "2026 Q2"], ["W01", "Week 2"]]) {
        const source = bar(labels, [1, 9]);
        assert.equal(compactConfig(source, 1).config, source);
    }
});

test("keeps the top eight out of 36 departments with no month-name fragments mistaken for dates", () => {
    const labels = Array.from({ length: 36 }, (_, index) => `Marching and Janitorial Department ${index + 1}`);
    const source = bar(labels, labels.map((_, index) => index + 1));
    const { config, shown, total } = compactConfig(source);
    assert.deepEqual([shown, total], [8, 36]);
    assert.deepEqual(config.data.labels, labels.slice(-8).reverse());
    assert.deepEqual(config.data.datasets[0].data, [36, 35, 34, 33, 32, 31, 30, 29]);
});

for (const [name, makeLabel] of [
    ["numeric years", (i) => 2100 - i],
    ["zero-padded Vietnamese months", (i) => `Tháng ${String(i + 1).padStart(2, "0")}`],
    ["Vietnamese month/year shorthand", (i) => `T${i + 1}/2026`],
    ["month/year", (i) => `${i + 1}/2026`],
    ["day/month/year", (i) => `01/${String(i + 1).padStart(2, "0")}/2026`],
    ["year joined to quarter", (i) => `2026Q${i % 4 + 1}`],
    ["year and hyphenated quarter", (i) => `2026-Q${i % 4 + 1}`],
    ["Vietnamese quarter and year", (i) => `Quý ${i % 4 + 1} 2026`],
    ["Vietnamese quarter without accents", (i) => `Quy ${i % 4 + 1}`],
    ["Sept abbreviation", (i) => `Sept ${i + 1}`],
    ["full fiscal years", (i) => `FY${2026 + i}`],
    ["short fiscal years", (i) => `FY ${26 + i}`],
    ["half years", (i) => `H${i % 2 + 1} ${2026 + Math.floor(i / 2)}`],
    ["Indonesian quarters with Kuartal", (i) => `Kuartal ${i % 4 + 1}`],
    ["Indonesian quarters with Triwulan", (i) => `Triwulan ${i % 4 + 1}`],
    ["Indonesian weeks", (i) => `Minggu ${i + 1}`],
    ["Vietnamese weeks", (i) => `Tuần ${i + 1}`],
]) {
    test(`keeps all twelve labels in order for ${name}`, () => {
        const labels = Array.from({ length: 12 }, (_, index) => makeLabel(index));
        const source = bar(labels, labels.map((_, index) => index + 1));
        assert.deepEqual(compactConfig(source), { config: source, shown: 12, total: 12 });
    });
}

test("keeps a chart when exactly half the labels are time periods", () => {
    const labels = [1900, 2100, "2026Q1", "Tuần 3", "FY 26", "Tháng 01", "A", "B", "C", "D", "E", "F"];
    const source = bar(labels, labels.map((_, index) => index + 1));
    assert.equal(compactConfig(source).config, source);
});

test("does not count out-of-range or fractional numeric labels as years", () => {
    const labels = [1899, 2101, ...Array.from({ length: 10 }, (_, index) => 1900.5 + index)];
    const source = bar(labels, labels.map((_, index) => index + 1));
    const result = compactConfig(source);
    assert.deepEqual([result.shown, result.total], [8, 12]);
});
