const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const vm = require("node:vm");

function element() {
    return {
        hidden: false, attrs: {},
        setAttribute(key, value) { this.attrs[key] = value; },
        removeAttribute(key) { delete this.attrs[key]; },
    };
}

function page({ phone = true, storage = new Map(), blocked = false, empty = false, user = "7" } = {}) {
    const real = element(), mask = element(), show = element(), hide = element();
    const button = Object.assign(element(), { hidden: true, querySelector: sel => ({
        ".pbme-amount-show": show, ".pbme-amount-hide": hide,
    })[sel] });
    const amount = { querySelector: sel => ({
        ".pbme-amount-real": real, ".pbme-amount-mask": mask,
    })[sel] };
    let change, cleanup, masked;
    const media = {
        matches: phone,
        addEventListener(type, cb) { change = cb; },
        removeEventListener() { change = undefined; },
    };
    const ctx = {
        Interaction: class { registerCleanup(cb) { cleanup = cb; } },
        registry: { category: () => ({ add() {} }) },
        window: { matchMedia: () => media },
        document: {
            querySelector: () => ({ dataset: { pbmeUser: user } }),
            documentElement: { classList: { remove() {} } },
        },
        sessionStorage: {
            getItem(key) { if (blocked) throw Error(); return storage.get(key); },
            setItem(key, value) { if (blocked) throw Error(); storage.set(key, value); },
        },
    };
    const source = readFileSync(require.resolve("../static/src/interactions/pay_amounts.js"), "utf8")
        .replace(/^import .*;$/gm, "").replace("export class", "class");
    const Type = vm.runInNewContext(source + "\nPbMePayAmounts", ctx);
    const app = new Type();
    app.el = {
        querySelectorAll: () => empty ? [] : [amount],
        querySelector: () => button,
        classList: { toggle(name, value) { masked = value; } },
    };
    app.start();
    return {
        real, mask, show, hide, button, app, storage,
        resize(width) { media.matches = width < 768; change(); },
        masked: () => masked,
        cleanup: () => cleanup(),
    };
}

test("phone hides by default, exposes accessible mask and switches the one button", () => {
    const p = page();
    assert.equal(p.real.hidden, true);
    assert.equal(p.real.attrs["aria-hidden"], "true");
    assert.equal(p.mask.hidden, false);
    assert.equal(p.show.hidden, false);
    assert.equal(p.hide.hidden, true);
    assert.equal(p.button.hidden, false);
    assert.equal(p.masked(), true);
    p.app.toggle();
    assert.equal(p.real.hidden, false);
    assert.equal(p.real.attrs["aria-hidden"], undefined);
    assert.equal(p.mask.hidden, true);
    assert.equal(p.show.hidden, true);
    assert.equal(p.hide.hidden, false);
    p.app.toggle();
    assert.equal(p.real.hidden, true);
});

test("session choice follows navigation and resets in a fresh session", () => {
    const p = page();
    p.app.toggle();
    const next = page({ storage: p.storage });
    assert.equal(next.real.hidden, false);
    next.app.toggle();
    assert.equal(page({ storage: p.storage }).real.hidden, true);
    assert.equal(page().real.hidden, true);
});

test("another person on the same phone starts hidden", () => {
    const p = page();
    p.app.toggle();
    assert.equal(page({ storage: p.storage }).real.hidden, false);
    assert.equal(page({ storage: p.storage, user: "8" }).real.hidden, true);
});

test("desktop and resizing keep values visible at 768px and restore phone choice", () => {
    const p = page({ phone: false });
    assert.equal(p.real.hidden, false);
    assert.equal(p.button.hidden, true);
    p.resize(767);
    assert.equal(p.real.hidden, true);
    p.resize(768);
    assert.equal(p.real.hidden, false);
    p.resize(390);
    assert.equal(p.real.hidden, true);
    p.cleanup();
    assert.equal(p.real.hidden, false);
    assert.equal(p.button.hidden, true);
});

test("storage failure and empty pages still work", () => {
    const p = page({ blocked: true });
    p.app.toggle();
    assert.equal(p.real.hidden, false);
    assert.equal(page({ empty: true }).button.hidden, true);
});
