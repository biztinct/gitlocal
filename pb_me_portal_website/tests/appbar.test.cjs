const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const vm = require("node:vm");

const source = readFileSync(require.resolve("../static/src/interactions/appbar.js"), "utf8")
    .replace(/^import .*;$/gm, "").replace("export class", "class");

function click(referrer, length = 2, modifiers = {}) {
    let back = 0, prevented = 0;
    const Type = vm.runInNewContext(source + "\nPbMeAppbar", {
        Interaction: class {},
        registry: { category: () => ({ add() {} }) },
        URL, location: { origin: "https://demo.example" },
        document: { referrer },
        history: { length, back() { back++; } },
    });
    new Type().goBack({ preventDefault() { prevented++; }, ...modifiers });
    return [back, prevented];
}

test("back returns to the same site's employee pages, including language prefixes", () => {
    for (const path of ["/my", "/my/home?done=in", "/vi/my/payslips", "/id_ID/my/more"]) {
        assert.deepEqual(click("https://demo.example" + path), [1, 1]);
    }
});

test("back leaves the More link alone for external, unrelated and invalid referrers", () => {
    for (const referrer of ["", "invalid", "https://other.example/my", "https://demo.example/web",
        "https://demo.example/myriad", "https://demo.example/foo/bar/my"]) {
        assert.deepEqual(click(referrer), [0, 0]);
    }
    assert.deepEqual(click("https://demo.example/my", 1), [0, 0]);
    for (const modifier of ["ctrlKey", "metaKey", "shiftKey", "altKey", "defaultPrevented"]) {
        assert.deepEqual(click("https://demo.example/my", 2, { [modifier]: true }), [0, 0]);
    }
    assert.deepEqual(click("https://demo.example/my", 2, { button: 1 }), [0, 0]);
});


test("the inner-page heading fills an empty app bar title", () => {
    const title = { textContent: "" };
    const Type = vm.runInNewContext(source + "\nPbMeAppbar", {
        Interaction: class {}, registry: { category: () => ({ add() {} }) },
    });
    const app = new Type();
    app.el = { querySelector: selector => ({
        ".o_pbme_page_title": title, "main h1": { textContent: "  Alerts  " },
    })[selector] };
    app.start();
    assert.equal(title.textContent, "Alerts");
    title.textContent = "My Profile";
    app.start();
    assert.equal(title.textContent, "My Profile");
});

test("the phone language button can wrap a long name without clipping it", () => {
    const scss = readFileSync(require.resolve("../static/src/scss/pbme_appbar.scss"), "utf8");
    const rule = scss.match(/\.o_header_language_selector \.nav-link\s*\{([\s\S]*?)\n            \}/);
    assert.ok(rule);
    assert.match(rule[1], /max-width:\s*21vw/);
    assert.match(rule[1], /white-space:\s*normal/);
    assert.match(rule[1], /overflow:\s*visible/);
    assert.match(rule[1], /span\s*\{[^}]*overflow-wrap:\s*anywhere/);
});

test("a long page title can shrink and wrap without shrinking the controls", () => {
    const scss = readFileSync(require.resolve("../static/src/scss/pbme_appbar.scss"), "utf8");
    const title = scss.match(/^ +\.o_pbme_page_title \{([^}]+)\}/m)[1];
    assert.match(title, /min-width: 0/);
    assert.match(title, /white-space: normal/);
    assert.match(title, /overflow-wrap: break-word/);
    assert.match(title, /clamp\(12px, 3\.4vw, 16px\)\/1\.2 /);
    assert.doesNotMatch(title, /ellipsis|nowrap/);
    assert.match(scss, /\.navbar-nav \{ flex: none; gap: 2px !important/);
});
