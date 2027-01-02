const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");
const read = path => readFileSync(join(__dirname, "../static/src", path), "utf8");
const origin = "https://example.org";

function worker(root, session = "owner") {
    const events = {}, calls = [];
    const record = key => async (...args) => { calls.push([key, ...args]); return true; };
    const self = {
        location: { origin, href: origin + root + "/app-sw.js" },
        addEventListener: (key, fn) => { events[key] = fn; },
        registration: { showNotification: record("notification"),
            pushManager: { async getSubscription() { return { endpoint: "current" }; } } },
        navigator: { setAppBadge: record("badge") },
        clients: { matchAll: async () => [], openWindow: record("open") },
    };
    const script = read("worker/app_sw.js");
    assert.ok(script.includes(String.raw`/^\/my(\/|$|\?)/`));
    assert.doesNotMatch(script, /cache\.put\(|cache\.add\(/);
    const fetch = async (url, options) => {
        if (url !== "/my/alerts/state") return record("post")(url, options);
        assert.equal(options.credentials, "same-origin");
        assert.equal(options.cache, "no-store");
        const params = JSON.parse(options.body).params;
        if (session === "offline") throw new Error("offline");
        if (session === "expired") return { json: async () => ({ error: { message: "Session expired" } }) };
        if (session === "login") return { json: async () => { throw new SyntaxError("HTML"); } };
        return { json: async () => ({ result: { recipient: session + params.device } }) };
    };
    vm.runInNewContext(script, { self, URL, fetch });
    const fire = (key, event) => {
        let task;
        events[key]({ ...event, waitUntil: promise => { task = promise; } });
        return task;
    };
    return { self, calls, fire, record };
}

for (const root of ["/my", "/vi/my"]) {
    test("push guards navigation and preserves " + root, async () => {
        const { self, calls, fire, record } = worker(root);
        for (const url of ["/my", "/my?source=app", "/my/payslips/3", "/myriad", "/my/../web",
            "//elsewhere.example/my", "https://elsewhere.example/my", "/my/%2e%2e/web", "/my/..%2fweb", "/my/\\bad", null]) {
            const safe = ["/my", "/my?source=app", "/my/payslips/3"].includes(url) ? url : "/my/alerts";
            const data = { url, title: "Example", body: "New", tag: "one", unread: 2, device: 2, recipient: "owner2" };
            await fire("push", { data: { json: () => data } });
            const [kind, title, options] = calls.shift();
            assert.equal(kind, "notification");
            assert.equal(title, data.title);
            assert.equal(options.body, data.body);
            assert.equal(options.data.url, safe);
            assert.match(options.icon, /^\/my\/app-icon\/192\.png\?v=/);
            assert.deepEqual(calls.shift(), ["badge", 2]);
            await fire("notificationclick", { notification: { ...options, close: record("close") } });
            assert.deepEqual(calls.splice(0), [["close"], ["open", origin + root + safe.slice(3)]]);
        }
        self.clients.matchAll = async () => [
            { url: origin + root + "riad" },
            { url: origin + root + "/home", focus: record("focus"), navigate: record("go") },
        ];
        await fire("notificationclick", { notification: { close: record("close"), data: { url: "/my/more" } } });
        assert.deepEqual(calls, [["close"], ["focus"], ["go", origin + root + "/more"]]);
    });
}

test("an uncontrolled tab falls back to opening the alert", async () => {
    const { self, calls, fire, record } = worker("/vi/my");
    self.clients.matchAll = async () => [{ url: origin + "/vi/my/home", focus: record("focus"),
        async navigate() { throw new Error("uncontrolled"); } }];
    await fire("notificationclick", { notification: { close: record("close"), data: { url: "/my/more" } } });
    assert.deepEqual(calls, [["close"], ["focus"], ["open", origin + "/vi/my/more"]]);
});

test("a different signed-in person gets neither the alert nor its badge", async () => {
    const { calls, fire } = worker("/my", "other");
    await fire("push", { data: { json: () => ({
        title: "Example", body: "You have a new alert.", unread: 1, device: 2, recipient: "owner2",
    }) } });
    assert.deepEqual(calls, []);
});

for (const session of ["expired", "offline", "login", "owner"]) {
    test("generic push and protected return address with session " + session, async () => {
        const { self, calls, fire, record } = worker("/vi/my", session);
        self.registration.pushManager.getSubscription = async () => null;
        const data = { title: "Example", body: "You have a new alert.", device: 1, recipient: "owner1",
            url: "/my/payslips/7", unread: 1 };
        await fire("push", { data: { json: () => data } });
        const [kind, title, options] = calls.shift();
        assert.equal(kind, "notification");
        assert.equal(title, data.title);
        assert.equal(options.body, data.body);
        assert.deepEqual(calls.shift(), ["badge", 1]);
        await fire("notificationclick", { notification: { ...options, close: record("close") } });
        assert.deepEqual(calls, [["close"], ["open", origin + "/vi/my/payslips/7"]]);
    });
}

test("renewal registers a replacement tied to the old device", async () => {
    const { self, calls, fire } = worker("/my");
    const oldSubscription = { endpoint: "old", options: { userVisibleOnly: true } };
    self.registration.pushManager = { async subscribe(options) {
        assert.equal(options, oldSubscription.options);
        return { toJSON: () => ({ endpoint: "new", keys: {} }) };
    } };
    await fire("pushsubscriptionchange", { oldSubscription });
    const [[, url, options]] = calls;
    assert.equal(url, "/my/alerts/push");
    assert.equal(options.method, "POST");
    assert.equal(options.credentials, "same-origin");
    assert.deepEqual(JSON.parse(options.body).params, { op: "subscribe", endpoint: "new", previous: "old" });
});

async function page({ permission = "granted", apple, android, standalone = true, unread = 0,
    saved, subscribed, more, home, refuseOnce, signedOut } = {}) {
    const calls = [], requests = [], nodes = new Map();
    const node = selector => {
        if (!nodes.has(selector)) nodes.set(selector, { querySelector: node });
        return nodes.get(selector);
    };
    const modes = ["offer", "on", "apple", "error", "blocked"].map(mode => ({ dataset: { mode } }));
    const card = node(".pbme-push");
    card.querySelectorAll = selector => selector === "button" ? [] : selector === "[data-mode]" ? modes :
        [node(selector), node(selector + "On"), node(selector + "Blocked")];
    node("[data-alert-status]").querySelectorAll = selector => [node(selector)];
    const el = { dataset: { pbmeScope: "/my", pbmeUnread: String(unread) },
        querySelector: selector => !home && selector === (more ? "[data-alert-status]" : ".pbme-push") ? node(selector) : null };
    if (!signedOut) el.dataset.pbmeUser = "7";
    let app;
    const subscription = { endpoint: "endpoint", toJSON: () => ({ endpoint: "endpoint", keys: {} }),
        async unsubscribe() { calls.push("unsubscribed"); } };
    const manager = {
        async getSubscription() { return subscribed === undefined ? null : subscription; },
        async subscribe(options) { assert.equal(options.userVisibleOnly, true); return subscription; },
    };
    const Notification = { permission: "default", async requestPermission() { calls.push("permission"); return permission; } };
    const context = {
        URL, atob, Notification,
        window: { Notification, PushManager: class {}, matchMedia: () => ({ matches: standalone }) },
        navigator: { userAgent: apple ? "iPhone" : android ? "Android" : "Desktop",
            serviceWorker: { ready: Promise.resolve({ scope: origin + "/my", pushManager: manager }) },
            setAppBadge: n => calls.push(n), clearAppBadge: () => calls.push("clear") },
        localStorage: { getItem: () => saved, setItem: (k, v) => { saved = v; } },
        Interaction: class { el = el; addListener(target, key, fn) { target[key] = fn; } },
        registry: { category: () => ({ add(key, App) { app = new App(); } }) },
        async rpc(url, { op }) {
            requests.push(url);
            if (url.endsWith("state")) return { subscribed };
            calls.push(op);
            if (op === "subscribe" && refuseOnce) {
                refuseOnce = false;
                return { ok: false };
            }
            return { ok: true, key: btoa(String(Math.random())) };
        },
    };
    vm.runInNewContext(read("interactions/alerts.js").replace(/^import .*$/gm, "").replace("export class", "class"), context);
    app.start();
    await new Promise(resolve => setImmediate(resolve));
    return { calls, requests, node, card, saved: () => Number(saved), click: name => node("[data-" + name + "]").click(),
        mode: () => modes.find(m => !m.hidden)?.dataset.mode };
}

test("signed-out pages make no bell requests or badge changes", async () => {
    const b = await page({ signedOut: true, subscribed: true, unread: 2 });
    assert.deepEqual(b.requests, []);
    assert.deepEqual(b.calls, []);
});

test("More, the offer and the on and blocked messages agree on the device", async () => {
    for (const device of [{}, { apple: true }, { android: true }, { apple: true, standalone: false }]) {
        const phone = Boolean(device.apple || device.android);
        for (const more of [true, false]) {
            const b = await page({ ...device, more });
            for (const suffix of more ? [""] : ["", "On", "Blocked"]) {
                assert.equal(b.node("[data-phone]" + suffix).hidden, !phone);
                assert.equal(b.node("[data-computer]" + suffix).hidden, phone);
            }
        }
    }
});

test("only Turn on asks permission, then subscribe, preview, turn off", async () => {
    const b = await page({ unread: 3 });
    assert.deepEqual(b.calls, [3]);
    assert.equal(b.mode(), "offer");
    assert.equal(b.node("[data-phone]").hidden, true);
    await b.click("enable");
    assert.deepEqual(b.calls, [3, "permission", "key", "subscribe", "test"]);
    assert.equal(b.mode(), "on");
    await b.click("disable");
    assert.equal(b.mode(), "offer");
    assert.deepEqual(b.calls.slice(-2), ["unsubscribe", "unsubscribed"]);
});

test("denial, iPhone guide, seven-day snooze and badge clearing", async () => {
    const b = await page({ permission: "denied" });
    assert.deepEqual(b.calls, ["clear"]);
    await b.click("enable");
    assert.equal(b.mode(), "blocked");
    assert.deepEqual(b.calls, ["clear", "permission"]);
    const apple = await page({ apple: true, standalone: false });
    assert.equal(apple.mode(), "apple");
    assert.deepEqual(apple.calls, []);
    const c = await page();
    await c.click("later-push");
    assert.ok(c.card.hidden);
    assert.ok(Math.abs(c.saved() - Date.now() - 7 * 86400000) < 1000);
    assert.ok((await page({ saved: c.saved() })).card.hidden);
    assert.equal((await page({ saved: Date.now() - 1 })).mode(), "offer");
});

test("More and the card check ownership even on a shared phone", async () => {
    for (const subscribed of [true, false]) {
        const b = await page({ more: true, subscribed });
        assert.equal(b.node("[data-on]").hidden, !subscribed);
        assert.equal(b.node("[data-off]").hidden, subscribed);
        assert.equal((await page({ subscribed })).mode(), subscribed ? "on" : "offer");
    }
});

test("account change retires the old subscription on Home and permits a new opt-in", async () => {
    const home = await page({ home: true, subscribed: false });
    assert.deepEqual(home.calls, ["clear", "unsubscribed"]);
    const b = await page({ subscribed: false, refuseOnce: true });
    assert.deepEqual(b.calls, ["clear", "unsubscribed"]);
    await b.click("enable");
    assert.equal(b.mode(), "on");
    assert.deepEqual(b.calls.slice(2), ["permission", "key", "subscribe", "unsubscribed", "subscribe", "test"]);
});
