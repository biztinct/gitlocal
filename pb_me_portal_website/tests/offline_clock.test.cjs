const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");
const script = readFileSync(join(__dirname, "../static/src/worker/offline_clock.js"), "utf8");
const tick = () => new Promise(resolve => setImmediate(resolve));
const key = "pbme.punch.queue.7";
const get = (store, name = key) => JSON.parse(store.get(name) || "null");

function page({ store = new Map(), owner = 7, online = false, fallback = false, home = true, state = "out",
                blocked, tracking, geo, reply, cookie = "", failed, lang = "en-US" } = {}) {
    const posts = [], events = {}, nodes = new Map();
    const element = () => ({
        children: [], dataset: {}, classList: { toggle() {} },
        append(...items) { this.children.push(...items); },
        addEventListener(name, fn) { this[name] = fn; },
    });
    const node = name => {
        if (!nodes.has(name)) nodes.set(name, element());
        return nodes.get(name);
    };
    const form = element();
    form.dataset.tracking = tracking ? "1" : "0";
    form.elements = { action: { value: state === "in" ? "out" : "in" } };
    form.closest = () => node("#clock");
    const root = node("root");
    root.dataset = { pbmeUser: String(owner), pbmeApp: "Example" };
    root.querySelector = () => home ? { dataset: {
        first: "Sample", annual: "0", shiftDay: "2026-12-24", shiftHours: "09:00–17:00",
        state, since: "0", salary: "private", requests: "secret", teammate: "another",
    } } : null;
    const listen = (name, fn) => { events[name] = fn; };
    const document = {
        readyState: "complete", cookie, documentElement: { lang }, body: { hasAttribute: () => fallback },
        querySelector: sel => ["#wrapwrap[data-pbme-shell]", "[data-pbme-user]"].includes(sel)
            ? (fallback ? null : root) : node(sel),
        querySelectorAll: () => home && !fallback ? [form] : [],
        createElement: element, addEventListener: listen,
    };
    const storage = data => ({
        getItem(k) { if (blocked) throw Error(); return data.get(k) || null; },
        setItem(k, v) { if (blocked) throw Error(); data.set(k, v); },
        removeItem(k) { if (blocked) throw Error(); data.delete(k); },
    });
    const navigator = { onLine: online, language: lang, geolocation: geo };
    const context = {
        location: { href: "https://example.org/my/home", reload() { events.reloaded = true; } },
        document, URL, navigator, setTimeout, clearTimeout,
        localStorage: storage(store), sessionStorage: storage(new Map()),
        window: { addEventListener: listen, setInterval(fn, ms) { assert.equal(ms, 60000); events.interval = fn; } },
        async fetch(url, options) {
            if (failed) throw Error("no signal");
            if (options.method === "HEAD") return { ok: true };
            assert.equal(url, "/my/work/clock/offline");
            assert.equal(options.redirect, "manual");
            const params = JSON.parse(options.body).params;
            posts.push(params);
            if (reply) return reply(params);
            return { ok: true, json: async () => ({ result: { clock: { enabled: true, state: "out" },
                results: params.punches.map(p => ({ uid: p.uid, result: "done" })) } }) };
        },
    };
    vm.runInNewContext(script, context);
    const panel = node("#clock").children[0];
    const button = panel?.children[2];
    return { store, posts, events, node, button, panel, navigator, form,
        click: async () => { await button.click(); await tick(); },
        connect: async () => { navigator.onLine = true; await events.online(); await tick(); },
        result: () => node("#pbme-clock-result").textContent };
}

test("Home saves only the allowlist, alternates, caps at four and replays on signal", async () => {
    const app = page();
    const home = get(app.store, "pbme.home");
    assert.deepEqual(Object.keys(home).sort(),
        ["annual", "first", "owner", "saved", "shiftDay", "shiftHours", "since", "state"]);
    assert.equal(app.button.textContent, "Clock in");
    await app.click();
    assert.equal(app.button.textContent, "Clock out");
    assert.match(app.panel.children[1].textContent, /Waiting to send/);
    assert.match(app.result(), /Saved on this phone/);
    for (let i = 0; i < 4; i++) await app.click();
    assert.equal(app.button.disabled, true);
    assert.match(app.button.textContent, /Too many/);
    assert.deepEqual(get(app.store).map(p => p.action), ["in", "out", "in", "out"]);
    assert.equal(new Set(get(app.store).map(p => p.uid)).size, 4);
    await app.connect();
    assert.equal(app.posts.length, 1);
    assert.equal(app.posts[0].owner, 7);
    assert.equal(get(app.store), null);
    assert.match(app.result(), /Sent: clock in at /);
    assert.match(app.result(), /Sent: clock out at /);
    assert.ok(app.node("#pbme-signal").hidden);
});

test("static Home restores saved fields and the last tap, even when the balance is zero", async () => {
    const app = page({ state: "in" });
    await app.click();
    const offline = page({ store: app.store, fallback: true });
    assert.equal(offline.node("#brand").textContent, "Example");
    assert.equal(offline.node("#first").textContent, "Sample");
    assert.match(offline.node("#annual").textContent, /0 days/);
    assert.match(offline.node("#shift").textContent, /09:00/);
    assert.equal(offline.button.textContent, "Clock in");
    await offline.click();
    assert.equal(get(app.store)[1].action, "in");
    const saved = get(app.store, "pbme.home");
    app.store.set("pbme.home", JSON.stringify({ ...saved, saved: Date.now() - 8 * 86400000 }));
    const expired = page({ store: app.store, fallback: true });
    assert.equal(expired.node("#first").textContent, undefined);
    assert.equal(expired.button.textContent, "Clock out"); // recent queued in still counts
    app.store.delete(key);
    assert.equal(page({ store: app.store, fallback: true }).button, undefined);
});

test("another account never replays a previous queue, logout removes the saved block", async () => {
    const a = page();
    await a.click();
    const b = page({ store: a.store, owner: 8, home: false, online: true });
    await tick();
    assert.equal(get(a.store, "pbme.home"), null);
    assert.equal(b.posts.length, 0);
    assert.equal(get(a.store).length, 1);
    const returned = page({ store: a.store, online: true });
    await tick();
    assert.equal(returned.posts.length, 1);
    returned.events.click({ target: { closest: () => ({ href: "/web/session/logout?redirect=/" }) } });
    assert.equal(get(a.store, "pbme.home"), null);
    page({ store: a.store });
    page({ store: a.store, fallback: true, cookie: "pbme_clear_home=1" });
    assert.equal(get(a.store, "pbme.home"), null);
});

test("401, sign-in redirect, expired session and network failure keep the queue", async () => {
    const app = page();
    await app.click();
    for (const reply of [() => ({ status: 401 }), () => ({ type: "opaqueredirect" }),
        () => ({ status: 303 }), () => ({ ok: true, json: async () => ({ error: {} }) }),
        () => { throw Error("offline"); }]) {
        const visit = page({ store: app.store, online: true, home: false, reply });
        await tick();
        assert.equal(visit.posts.length, 1);
        assert.equal(get(app.store).length, 1);
        visit.events.interval();
        await tick();
        assert.equal(visit.posts.length, 2);
    }
});

test("an inner page reports terminal answers once and keeps an entry added during replay", async () => {
    const app = page();
    for (let i = 0; i < 3; i++) await app.click();
    const visit = page({ store: app.store, home: false, online: true, reply({ punches }) {
        app.store.set(key, JSON.stringify([...punches, { ...punches[0], uid: "next" }]));
        return { ok: true, json: async () => ({ result: {
            results: punches.map((p, i) => ({ uid: p.uid, result: ["skipped", "expired", "conflict"][i], message: "M" + i })),
        } }) };
    } });
    await tick();
    assert.match(visit.result(), /^Clock in, .+: M0\nClock out, .+: M1\nClock in, .+: M2$/);
    assert.deepEqual(get(app.store).map(p => p.uid), ["next"]);
});

test("storage denied disables offline clock, failed probe catches a nominally connected tap", async () => {
    const denied = page({ blocked: true });
    assert.equal(denied.button.disabled, true);
    assert.match(denied.button.textContent, /Try again when you have signal/);
    const app = page({ online: true, failed: true });
    await app.events["pbme-clock-tap"]({ preventDefault() {}, detail: { resume() { assert.fail(); } } });
    assert.equal(get(app.store).length, 1);
    assert.equal(app.node("#pbme-signal").hidden, false);
});

test("only enabled tracking asks for location, captures tap time first and tolerates refusal", async () => {
    let calls = 0;
    const geo = { getCurrentPosition(yes, no, options) {
        assert.equal(options.timeout, 4000);
        if (++calls === 1) yes({ coords: { latitude: 4, longitude: 7 } });
        else no();
    } };
    const app = page({ geo });
    await app.click();
    assert.equal(calls, 0);
    const tracked = page({ geo, tracking: true });
    await tracked.click();
    await tracked.click();
    assert.deepEqual(get(tracked.store).map(p => [p.lat, p.lng]), [[4, 7], [null, null]]);
});

test("working connection leaves the ordinary form in charge", async () => {
    const app = page({ online: true });
    let submitted = 0;
    await app.events["pbme-clock-tap"]({ preventDefault() {}, detail: { resume() { submitted++; } } });
    assert.equal(submitted, 1);
    assert.equal(get(app.store), null);
    assert.equal(app.panel.hidden, true);
});

test("tap survives closing the page before the location prompt is answered", async () => {
    let accept;
    const app = page({ tracking: true, geo: { getCurrentPosition(yes) { accept = yes; } } });
    const tapped = app.click();
    assert.equal(get(app.store)[0].action, "in");
    assert.equal(get(app.store)[0].lat, null);
    const next = page({ store: app.store, online: true, home: false });
    await tick();
    assert.equal(next.posts.length, 1);
    accept({ coords: { latitude: 4, longitude: 7 } });
    await tapped;
    assert.equal(get(app.store), null);
});

test("a session mismatch hides the offline details without losing the owner's queue", async () => {
    const app = page();
    await app.click();
    const stale = page({ store: app.store, fallback: true,
        reply: () => ({ ok: true, json: async () => ({ result: { signed_out: true } }) }) });
    assert.equal(stale.node("#saved").hidden, false);
    await stale.connect();
    assert.equal(stale.node("#saved").hidden, true);
    assert.equal(stale.node("#clock").hidden, true);
    assert.match(stale.result(), /Sign in again/);
    assert.equal(get(app.store, "pbme.home"), null);
    assert.equal(get(app.store).length, 1);
    await stale.connect();
    assert.equal(stale.posts.length, 1);
});

test("a tab cannot resume an online form after the account changes", async () => {
    const app = page({ online: true });
    page({ store: app.store, owner: 8 });
    app.events.storage({ key: "pbme.account" });
    await app.events["pbme-clock-tap"]({ preventDefault() {}, detail: { resume() { assert.fail(); } } });
    assert.equal(app.button.disabled, true);
    assert.equal(get(app.store, "pbme.home").owner, 8);
});

test("snapshot source excludes private facts and worker returns before any POST", () => {
    const writer = script.slice(script.indexOf("function saveHome"), script.indexOf("function id()"));
    assert.doesNotMatch(writer, /pay|salary|wage|request|team|amount/i);
    const sw = readFileSync(join(__dirname, "../static/src/worker/app_sw.js"), "utf8");
    assert.match(sw, /if \(req.method !== "GET"\) return;/);
    assert.doesNotMatch(sw, /clock\/offline/);
});


test("offline clock text follows the page language", async () => {
    // A saved tap at a local, single-digit afternoon hour, on a phone with signal.
    const captured = new Date();
    captured.setHours(13, 25, 0, 0);
    if (captured > new Date()) captured.setDate(captured.getDate() - 1);
    for (const lang of ["en-US", "vi-VN", "id-ID"]) {
        const app = page({ lang });
        app.store.set(key, JSON.stringify([{ uid: "format", action: "out", captured_ms: +captured }]));
        await app.connect();
        assert.match(app.result(), { "en-US": /01:25 PM/, "vi-VN": /13:25/, "id-ID": /absen pulang pukul 13\.25/ }[lang]);
    }
});
