/** @odoo-module **/

const nonnegative = (value) => Number.isFinite(value) && value >= 0;
const datedLabel = /^(?:\d{4}$|\d{4}[-/]\d{1,2}|t?(?:0?[1-9]|1[0-2])\/\d{4}$|\d{1,2}\/\d{1,2}\/\d{4}$)/i;
const periodLabel = /^(?:\d{4}-?q[1-4]\b|fy\s*(?:\d{4}|\d{2})\b|h[12]\s+\d{4}\b|(?:quý|quy|kuartal|triwulan)\s+[1-4]\b|(?:minggu|tuần|w(?:eek)?)\s*\d+\b)|\bq[1-4]\b/iu;
const monthLabel = /(?<![\p{L}\p{N}_])(?:jan(?:uary|uari)?|feb(?:ruar[yi])?|mar(?:ch|et)?|apr(?:il)?|may|mei|jun(?:e|i)?|jul(?:y|i)?|aug(?:ust)?|agu(?:stus)?|sep(?:t(?:ember)?)?|oct(?:ober)?|okt(?:ober)?|nov(?:ember)?|dec(?:ember)?|des(?:ember)?|(?:tháng|thg)\s+(?:1[0-2]|0?[1-9]))(?![\p{L}\p{N}_])/iu;

function isTimeLabel(label) {
    if (typeof label === "number" && (!Number.isInteger(label) || label < 1900 || label > 2100)) {
        return false;
    }
    if (typeof label !== "number" && typeof label !== "string") return false;
    const text = String(label).trim();
    return datedLabel.test(text) || periodLabel.test(text) || monthLabel.test(text);
}

function asArray(value) {
    return Array.isArray(value) ? value : [];
}

export function compactConfig(config, max = 8) {
    const labels = asArray(config?.data?.labels);
    const datasets = asArray(config?.data?.datasets);
    const total = labels.length;
    const unchanged = { config, shown: total, total };
    if (config?.type !== "bar" || datasets.length !== 1 || !total) return unchanged;

    const [dataset] = datasets;
    if (!Array.isArray(dataset?.data) || (dataset.type && dataset.type !== "bar")) return unchanged;

    const dated = labels.filter(isTimeLabel).length;
    if (dated * 2 >= total) return unchanged;

    const values = dataset.data;
    const trim = total > max && values.length === total && Array.from(values).every(nonnegative);
    const horizontal = total >= 4 && labels.some((label) => String(label).length > 14);
    if (!trim && !horizontal) return unchanged;

    const previous = config.options || {};
    const options = {
        ...previous,
        indexAxis: "y",
        interaction: { ...previous.interaction, axis: "y" },
        plugins: {
            ...previous.plugins,
            tooltip: previous.plugins?.tooltip === false ? false : { ...previous.plugins?.tooltip, axis: "y" },
        },
    };
    if (previous.indexAxis !== "y" && previous.scales) {
        const { x, y, ...other } = previous.scales;
        options.scales = { ...other };
        if (x !== undefined) options.scales.y = x;
        if (y !== undefined) options.scales.x = y;
    }
    const next = { ...config, options };
    if (!trim) return { config: next, shown: total, total };

    const indices = labels.map((_, index) => index)
        .sort((a, b) => values[b] - values[a])
        .slice(0, max);
    const pick = (items) => indices.map((index) => items[index]);
    const series = { ...dataset, data: pick(values) };
    for (const key of ["backgroundColor", "borderColor", "hoverBackgroundColor", "hoverBorderColor"]) {
        const colors = dataset[key];
        if (Array.isArray(colors) && colors.length) {
            series[key] = indices.map((index) => colors[index % colors.length]);
        }
    }
    next.data = { ...config.data, labels: pick(labels), datasets: [series] };
    return { config: next, shown: indices.length, total };
}

export function shortLabel(text, max = 24) {
    const chars = Array.from(String(text));
    if (chars.length <= max) return chars.join("");
    if (max < 2) return max === 1 ? "…" : "";
    const front = Math.ceil((max - 1) / 2);
    const back = max - 1 - front;
    return chars.slice(0, front).join("") + "…" + chars.slice(chars.length - back).join("");
}

export function barFacts(config, index, datasetIndex = 0) {
    const dataset = asArray(config?.data?.datasets)[datasetIndex];
    const values = asArray(dataset?.data);
    const label = asArray(config?.data?.labels)[index];
    const value = values[index];
    const of = values.length;
    let share = null;
    let rank = null;
    if (nonnegative(value) && Array.from(values).every(nonnegative)) {
        const total = values.reduce((sum, item) => sum + item, 0);
        if (total > 0) {
            if (Number.isFinite(total)) {
                share = value / total;
            } else {
                const largest = values.reduce((max, item) => Math.max(max, item), 0);
                const scaled = values.reduce((sum, item) => sum + item / largest, 0);
                share = (value / largest) / scaled;
            }
            rank = 1 + values.filter((item) => item > value).length;
        }
    }
    return { label, value, share, rank, of };
}
