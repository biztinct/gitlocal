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

function page(t, view, extra = "") {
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
        <p data-guided-example hidden>Example</p></div>${extra}${form}<a data-question-link href="#next">Next</a></body>`,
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
            remove_row: "Remove row %s",
        });
    }
    const requests = [];
    w.fetch = (url, {body}) => new Promise(resolve => {
        requests.push({url, body, revision: body.get("revision"), action: body.get("action"), value: JSON.parse(body.get("value")),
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

const pause = () => new Promise(resolve => setTimeout(resolve, 450));
function payday() {
    const rule = {id: "rule", question: "When?", control: "one", choices: {fixed: "Fixed", last: "Last"}};
    const day = {id: "day", question: "Day", control: "number", choices: {min: 1}};
    const first = {step: rule, steps: [rule], value: {}, initial: {}, parts: [], edit_revision: 3};
    const next = {...first, step: day, steps: [rule, day], value: {rule: "fixed"}, edit_revision: 4};
    return {first, next};
}

test("a first payday draft keeps the selected rule until Submit", async t => {
    const {first, next} = payday();
    const {find, requests} = page(t, first);
    const fixed = find('input[value="fixed"]');
    fixed.click();
    await pause();
    assert.equal(requests[0].action, "pack_edit");
    assert.ok(!find("[data-saving]").hidden && find("[data-saved]").hidden);
    requests[0].reply({revision: 2, pack_view: next});
    await tick();
    assert.equal(find('input[value="fixed"]'), fixed);
    assert.ok(fixed.checked && !find("[data-saved]").hidden && find("[data-saving]").hidden);
    find("[data-pack-submit]").click();
    await tick();
    assert.equal(requests[1].action, "pack_submit");
    assert.deepEqual(requests[1].value.changes, {rule: "fixed"});
    requests[1].reply({revision: 3, pack_view: next});
    await tick();
    assert.equal(find("[data-pack-content] h2").textContent, "Day");
});

for (const fails of [false, true]) {
    test("Submit waits for draft " + (fails ? "failure" : "success") + " and sends the click-time value once", async t => {
        const {first, next} = payday();
        const {find, requests} = page(t, first);
        find('input[value="fixed"]').click();
        await pause();
        find('input[value="last"]').click();
        find("[data-pack-submit]").click();
        find("[data-pack-submit]").click();
        find('input[value="fixed"]').checked = true;
        assert.equal(requests.length, 1);
        requests[0].reply(fails ? {error: "Try again"} : {revision: 2, pack_view: next});
        await tick();
        assert.equal(requests.length, 2);
        assert.equal(requests[1].action, "pack_submit");
        assert.equal(requests[1].revision, fails ? "1" : "2");
        assert.equal(requests[1].value.edit_revision, fails ? 3 : 4);
        assert.deepEqual(requests[1].value.changes, {rule: "last"});
        requests[1].reply({revision: 3, pack_view: first});
        await tick();
        assert.equal(requests.length, 2);
        assert.ok(!find("[data-saved]").hidden && find("[data-saving]").hidden);
    });
}

test("a shift draft keeps the table even when the server asks about a break", async t => {
    const columns = ["name", "start", "end"].map(key => ({key, label: key}));
    const step = {id: "rows", question: "Shifts", control: "rows", choices: {columns, initial: [{}]}};
    const view = {step, steps: [step], parts: [], initial: {}, value: {}};
    const {find, requests, w} = page(t, view);
    const table = find(".cs-pack-rows");
    const row = {name: "Morning", start: "08:00", end: "15:00"};
    for (const [index, input] of [...table.querySelectorAll("input")].entries()) {
        input.value = Object.values(row)[index];
        input.dispatchEvent(new w.Event("input", {bubbles: true}));
    }
    await pause();
    assert.deepEqual(requests[0].value.changes.rows, [row]);
    const follow = {id: "break_minutes", row: 0, question: "Break", control: "number"};
    requests[0].reply({revision: 2, pack_view: {...view, step: follow, steps: [follow], value: {rows: [row]}}});
    await tick();
    assert.equal(find(".cs-pack-rows"), table);
    assert.equal(table.querySelector("input").value, "Morning");
});

test("another edit while saving is sent by the next autosave", async t => {
    const {first, next} = payday();
    const {find, requests} = page(t, first);
    find('input[value="fixed"]').click();
    await pause();
    find('input[value="last"]').click();
    await pause();
    requests[0].reply({revision: 2, pack_view: next});
    await tick();
    assert.equal(requests[1].action, "pack_edit");
    assert.deepEqual(requests[1].value.changes, {rule: "last"});
    assert.ok(!find("[data-saving]").hidden);
    requests[1].reply({revision: 3, pack_view: first});
    await tick();
    assert.ok(find("[data-saving]").hidden && !find("[data-saved]").hidden);
});

test("the server gets the displayed scheme and its refusal clears both save labels", async t => {
    const {find, requests, w} = page(t, calendar(1));
    const field = find('[data-box="reminder_offset_days"]');
    field.dispatchEvent(new w.Event("input", {bubbles: true}));
    await pause();
    find("[data-pack-submit]").click();
    find("[data-question-link]").click();
    requests[0].reply({revision: 2, pack_view: calendar(2)});
    await tick();
    assert.equal(requests[1].value.rows_scheme_id, 1);
    assert.equal(requests[1].value.changes.rows[0].pay_date, "2030-01-21");
    const error = "Check the dates for this pay scheme, then send again.";
    requests[1].reply({error});
    await tick();
    assert.equal(w.location.hash, "");
    assert.equal(find("[data-error-message]").textContent, error);
    assert.ok(find("[data-saved]").hidden && find("[data-saving]").hidden);
});

test("replacing draft words with a selection finishes saving", async t => {
    const view = leave("SG");
    const {find, requests} = page(t, {...view, draft_words: "A different list"});
    find('[data-time-step="keys"] input').click();
    await pause();
    requests[0].reply({revision: 2, pack_view: view});
    await tick();
    assert.equal(requests.length, 1);
    assert.ok(find("[data-saving]").hidden && !find("[data-saved]").hidden);
});

for (const [name, before, after, selection] of [
    ["country", leave("SG"), leave("VN"), {country: "VN"}],
    ["scheme", calendar(1), calendar(2), {scheme_id: "2"}],
]) {
    test("changing " + name + " omits the old table from both requests", async t => {
        const {find, requests} = page(t, before);
        find('input[value="' + Object.values(selection)[0] + '"]').click();
        await pause();
        find("[data-pack-submit]").click();
        requests[0].reply({revision: 2, pack_view: after});
        await tick();
        assert.deepEqual(requests.map(r => r.value.changes), [selection, selection]);
        requests[1].reply({revision: 3, pack_view: after});
        await tick();
        assert.ok(find("[data-saving]").hidden && !find("[data-saved]").hidden);
    });
}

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
    w.document.activeElement.click();
    assert.ok(find("[data-rows] textarea"));
});

test("Keep shows the returned counts, note and next revision without navigating", async t => {
    const {w, find, requests} = page(t, null, `<main>
        <section class="cs-usual" data-usual-id="1" data-area="7" data-token="one">
            <button data-usual-keep>Keep</button><button data-usual-edit>Choose</button></section>
        <p data-usual-result hidden></p><small data-topic-count>1 question</small></main>`);
    const next = w.document.body.cloneNode(true);
    next.querySelector(".cs-usual").outerHTML = "<small data-usual-kept>You kept the usual choice</small>";
    next.querySelector("[data-topic-count]").textContent = "1 of 1 answered";
    next.dataset.revision = "2";
    find("[data-usual-keep]").click();
    find("[data-usual-keep]").click();
    await tick();
    assert.equal(requests.length, 1);
    assert.equal(requests[0].action, "usual_keep");
    assert.deepEqual(requests[0].value, {area: "7", choices: [{id: 1, token: "one"}]});
    requests[0].reply({page: next.outerHTML, message: "Kept 1 usual choice."});
    await tick();
    assert.equal(find("[data-usual-keep]"), null);
    assert.equal(find("[data-topic-count]").textContent, "1 of 1 answered");
    assert.equal(find("[data-usual-result]").textContent, "Kept 1 usual choice.");
    assert.ok(find("[data-usual-kept]"));
    find("[data-add-row]").click();
    find("[data-key]").value = "Updated";
    find("[data-key]").dispatchEvent(new w.Event("input", {bubbles: true}));
    await new Promise(resolve => setTimeout(resolve, 420));
    assert.equal(requests[1].revision, "2");
    requests[1].reply({revision: 3, usual_kept: false});
    await tick();
    assert.equal(find("[data-usual-kept]"), null);
});

test("Keep all previews only this topic and cancel makes no request", async t => {
    const {find, requests} = page(t, null, `<dialog class="cs-all-questions"></dialog>
        <button data-usual-all="7">Keep all</button>
        <dialog data-usual-topic="7">
            <div data-usual-id="2" data-token="two">Two</div><div data-usual-id="3" data-token="three">Three</div>
            <button data-usual-cancel>Cancel</button><button data-usual-confirm>Keep all 2</button>
        </dialog>`);
    const dialog = find("[data-usual-topic]");
    dialog.showModal = () => dialog.open = true;
    dialog.close = () => dialog.open = false;
    find("[data-usual-all]").click();
    assert.ok(dialog.open);
    find("[data-usual-cancel]").click();
    assert.equal(dialog.open, false);
    assert.equal(requests.length, 0);
    find("[data-usual-all]").click();
    find("[data-usual-confirm]").click();
    await tick();
    assert.deepEqual(requests[0].value, {area: "7", choices: [{id: 2, token: "two"}, {id: 3, token: "three"}]});
});

test("Only the offered ticks and one answer are sent and the result replaces the button", async t => {
    const {w, find, requests} = page(t, null, `<p hidden data-usual-result></p>
        <div data-client-application><section data-application="24" data-revision="7">
        <button data-show-apply>Apply to my site</button>
        <div data-apply-panel hidden><input type="checkbox" value="first"><input type="checkbox" value="second">
        <button data-apply-now disabled>Apply now</button></div></section></div>`);
    find("[data-show-apply]").click();
    assert.equal(find("[data-apply-panel]").hidden, false);
    find("input[value=first]").click();
    assert.equal(find("[data-apply-now]").disabled, true);
    find("input[value=second]").click();
    assert.equal(find("[data-apply-now]").disabled, false);
    const next = w.document.body.cloneNode(true);
    next.querySelector("[data-client-application]").textContent = "On your site · 1 Jan · Ari";
    find("[data-apply-now]").click();
    find("[data-apply-now]").click();
    await tick();
    assert.equal(requests.length, 1);
    const {url, body, reply} = requests[0];
    assert.equal(url, "/client-setup/answers/apply");
    assert.deepEqual([...body.keys()].sort(), ["answer", "csrf_token", "revision", "ticks"]);
    assert.equal(body.get("answer"), "24");
    assert.equal(body.get("revision"), "7");
    assert.deepEqual(JSON.parse(body.get("ticks")), ["first", "second"]);
    reply({page: next.outerHTML, message: "Done. This is now on your site."});
    await tick();
    assert.equal(find("[data-apply-now]"), null);
    assert.match(find("[data-client-application]").textContent, /On your site/);
    assert.equal(find("[data-usual-result]").textContent, "Done. This is now on your site.");
    find("[data-add-row]").click();
    find("[data-key]").value = "Edited";
    find("[data-key]").dispatchEvent(new w.Event("input", {bubbles: true}));
    await new Promise(resolve => setTimeout(resolve, 420));
    requests[1].reply({revision: 8, application: '<section data-application="24" data-revision="8">Changed since it was applied.<button data-show-apply>Apply to my site</button></section>'});
    await tick();
    assert.equal(find("[data-application]").dataset.revision, "8");
    assert.match(find("[data-client-application]").textContent, /Changed since/);
    assert.ok(find("[data-show-apply]"));
});
