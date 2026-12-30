// Run with node --test in an environment with jsdom. Exercise the shipped
// page script, controlling when each simulated server reply arrives.
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {JSDOM} = require("jsdom");
const script = readFileSync(join(__dirname, "../../../pb_client_setup/static/src/answers_page.js"), "utf8")
    .replaceAll("export function", "function");
const tick = () => new Promise(resolve => setTimeout(resolve, 10));

function page(t, view) {
    const form = view ? `<section data-pack-view>
        <div data-pack-content></div><div data-pack-suggestions></div><div data-pack-labels></div>
        <div data-pack-words-box><textarea data-pack-words></textarea></div>
        <button data-pack-submit></button><button data-pack-change></button>
        <button data-pack-keep></button><button data-pack-none></button></section>`
        : `<fieldset class="cs-answer-editor" data-shape="list"><div data-rows></div>
        <template id="cs-new-row"><div class="cs-answer-row"><textarea data-key="0"></textarea>
        <button data-remove-row>×</button></div></template><button data-add-row>Add a row</button></fieldset>`;
    const {window: w} = new JSDOM(`<body class="cs-answers" data-help-keys="1" data-question="1" data-revision="1">
        <input type="hidden" name="csrf_token"><button data-retry></button><button data-close-all></button>
        <input type="checkbox" data-help-all="example"><input type="checkbox" data-help-all="detail">
        <form data-language></form><div data-network-message></div><span data-saved></span><span data-saving></span>
        <div data-error><span data-error-message></span></div><div class="pbgs-q"><h1>Question</h1>
        <p data-guided-example hidden>Example</p></div>${form}<a data-question-link href="#next">Next</a></body>`,
        {runScripts: "outside-only", pretendToBeVisual: true, url: "https://test.invalid/"});
    t.after(() => w.close());
    const find = selector => w.document.querySelector(selector);
    w.ResizeObserver = class { observe() {} disconnect() {} };
    w.HTMLElement.prototype.scrollIntoView = () => {};
    w.HTMLElement.prototype.getClientRects = () => [{}];
    if (view) {
        find("[data-pack-view]").dataset.packView = JSON.stringify(view);
        find("[data-pack-labels]").dataset.labels = JSON.stringify({
            submit: "Submit", confirm: "Confirm", review: "Review", today: "Today: %s",
            checkScheme: "Check this scheme", checkAnswers: "Check these answers",
        });
    }
    const requests = [];
    w.fetch = (_, {body}) => new Promise(resolve => {
        requests.push({action: body.get("action"), value: JSON.parse(body.get("value")),
            reply(result) { resolve({ok: true, json: async () => result}); }});
    });
    w.eval(script);
    return {w, find, requests};
}

function calendar(id) {
    const rows = [{month: "2030-01-01", cutoff_date: "2030-01-10", pay_date: "2030-01-2" + id, reminder_offset_days: "5"}];
    return {editing: true, value: {scheme_id: id, rows}, initial: {}, steps: [
        {id: "scheme_id", question: "Scheme", control: "one", choices: {1: "A", 2: "B"}},
        {id: "rows", question: "Dates", control: "pay_month_dates", choices: {scheme: String(id), schemeId: id}},
    ]};
}
function leave(country) {
    return {editing: true, value: {country, keys: [country]}, initial: {}, steps: [
        {id: "country", question: "Country", control: "one", choices: {SG: "Singapore", VN: "Vietnam"}},
        {id: "keys", question: "Kinds", control: "leave_starters", choices: [{name: country, key: country}]},
    ]};
}

for (const [name, before, after, omitted, message] of [
    ["pay scheme", calendar(1), calendar(2), "rows", "Check this scheme"],
    ["leave country", leave("SG"), leave("VN"), "keys", "Check these answers"],
]) {
    test(name + " changes during a draft save never submit the old controls", async t => {
        const {find, requests, w} = page(t, before);
        find('input[value="' + after.value[before.steps[0].id] + '"]').click();
        await new Promise(resolve => w.setTimeout(resolve, 450));
        assert.equal(requests[0].action, "pack_edit_many");
        assert.ok(!(omitted in requests[0].value.changes));
        find("[data-pack-submit]").click();
        find("[data-question-link]").click();
        requests[0].reply({revision: 2, pack_view: after});
        await tick();
        assert.equal(requests.length, 1);
        assert.equal(w.location.hash, "");
        assert.equal(find("[data-error-message]").textContent, message);
        find("[data-pack-submit]").click();
        await tick();
        assert.deepEqual(requests[1].value.changes[omitted], after.value[omitted]);
        if (omitted === "rows") assert.equal(requests[1].value.rows_scheme_id, 2);
    });
}

test("a changed set of questions stops a queued submit even with the same country", async t => {
    const view = leave("SG");
    const {find, requests, w} = page(t, view);
    find('[data-time-step="keys"] input').click();
    await new Promise(resolve => w.setTimeout(resolve, 450));
    find("[data-pack-submit]").click();
    requests[0].reply({revision: 2, pack_view: {...view, steps: view.steps.slice(0, 1)}});
    await tick();
    assert.equal(requests.length, 1);
    assert.equal(find('[data-time-step="keys"]'), null);
    assert.equal(find("[data-error-message]").textContent, "Check these answers");
});

test("a link waits for the queued submit with the click-time value and latest revision", async t => {
    const view = calendar(1);
    const {find, requests, w} = page(t, view);
    const field = find('[data-box="reminder_offset_days"]');
    field.value = "3";
    field.dispatchEvent(new w.Event("input", {bubbles: true}));
    await new Promise(resolve => w.setTimeout(resolve, 450));
    field.value = "2";
    field.dispatchEvent(new w.Event("input", {bubbles: true}));
    find("[data-pack-submit]").click();
    field.value = "9";
    find("[data-question-link]").click();
    requests[0].reply({revision: 2, pack_view: {...view, edit_revision: 8}});
    await tick();
    assert.equal(w.location.hash, "");
    assert.equal(requests[1].action, "pack_submit_many");
    assert.equal(requests[1].value.edit_revision, 8);
    assert.equal(requests[1].value.changes.rows[0].reminder_offset_days, "2");
    requests[1].reply({revision: 3, pack_view: view});
    await tick();
    assert.equal(w.location.hash, "#next");
});

test("approval example follows the checkbox and disappears during review", async t => {
    const {find, requests} = page(t, {routes: [{id: 1, name: "Leave", group: "Team", value: {mode: "keep"},
        options: {mode: {keep: "Keep"}, who: {}, roles: {}}}]});
    const example = find("[data-guided-example]");
    assert.ok(example.hidden);
    find("[data-help-all=example]").click();
    assert.ok(!example.hidden);
    find("[data-pack-submit]").click();
    await tick();
    assert.equal(requests[0].action, "routes_preview");
    requests[0].reply({lines: [["Leave", "Keep"]]});
    await tick();
    assert.ok(example.hidden);
    find("[data-pack-change]").click();
    assert.ok(!example.hidden);
});

test("adding a supplier focuses its first text box, away from Remove", t => {
    const {find, w} = page(t);
    find("[data-add-row]").click();
    assert.equal(w.document.activeElement, find("[data-rows] textarea"));
    for (const key of ["Enter", " "]) {
        w.document.activeElement.dispatchEvent(new w.KeyboardEvent("keydown", {key, bubbles: true}));
        assert.ok(find("[data-rows] textarea"));
    }
});
