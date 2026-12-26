// Run with node --test. No server, real install prompt or browser storage needed.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");
const read = file => readFileSync(join(__dirname, "..", file), "utf8");

for (const root of ["/my", "/vi/my"]) {
    test(`worker at ${root} forwards the original navigation and only stores public assets`, async () => {
        const origin = "https://example.org";
        const events = {}, deleted = [];
        let stored, current, skipped, claimed, network, original;
        const cache = {
            addAll(requests) { stored = requests; },
            match(url) {
                if (url === stored[1].url) return "clock";
                assert.equal(url, stored[0].url);
                return "offline";
            },
        };
        const scope = {
            URL, Request: class { constructor(url, options) { Object.assign(this, options, { url }); } },
            self: {
                location: { origin, href: origin + root + "/app-sw.js" }, addEventListener(type, handler) { events[type] = handler; },
                skipWaiting() { skipped = true; }, clients: { claim() { claimed = true; } },
            },
            caches: {
                async open(key) { current = key; return cache; },
                keys() { return [current, "pbme-install-old", "training"]; },
                delete(key) { deleted.push(key); },
            },
            fetch: (...args) => {
                assert.equal(args.length, 1);
                assert.strictEqual(args[0], original);
                return network ? Promise.resolve(network) : Promise.reject(new Error("offline"));
            },
        };
        vm.runInNewContext(read("static/src/worker/app_sw.js"), scope);
        for (const type of ["install", "activate"]) {
            let task;
            events[type]({ waitUntil(promise) { task = promise; } });
            await task;
        }
        assert.ok(skipped && claimed);
        assert.deepEqual(deleted, ["pbme-install-old"]);
        assert.equal(stored.length, 6);
        assert.equal(stored[0].url, "/pb_me_portal_website/static/src/worker/offline.html");
        assert.equal(stored[1].url, "/pb_me_portal_website/static/src/worker/offline_clock.js");
        assert.equal(stored[1].credentials, "omit");
        assert.equal(stored[1].redirect, "error");
        for (const item of stored.slice(2)) {
            assert.match(item.url, /^\/my\/app-icon\/(180|192|512|maskable-512)\.png\?v=/);
            assert.equal(item.credentials, "omit");
            assert.equal(item.redirect, "error");
        }
        function navigate(path, method = "GET", mode = "navigate", destination = "document") {
            let result;
            const request = { url: new URL(path, origin).href, method, mode, destination };
            original = request;
            events.fetch({ request, respondWith(promise) { result = promise; } });
            return result;
        }
        for (const path of ["/", root + "riad", "/web", "/fake/my/home", root === "/my" ? "/vi/my" : "/my",
            "https://elsewhere.example" + root]) {
            assert.equal(navigate(path), undefined);
        }
        assert.equal(navigate(root + "/work/clock/toggle", "POST"), undefined);
        assert.equal(navigate(root + "/work/clock/offline", "POST", "cors"), undefined);
        assert.equal(navigate(root + "/work/clock/offline", "POST"), undefined);
        assert.equal(navigate(root + "/work/clock/state", "GET", "cors"), undefined);
        assert.equal(await navigate(stored[1].url, "GET", "no-cors", "script"), "clock");
        assert.equal(navigate("https://elsewhere.example" + stored[1].url, "GET", "no-cors", "script"), undefined);
        for (const path of [root, root + "/home?source=app", root + "/training"]) {
            assert.equal(await navigate(path), "offline");
        }
        // The browser owns the login redirect, including its fresh security token.
        for (const path of ["/web/login", "/vi/web/login", "/web/login?redirect=" + root + "/home"]) {
            assert.equal(navigate(path), undefined);
            assert.equal(navigate(path, "POST"), undefined);
        }
        network = { status: 302, location: "/web/login" };
        assert.strictEqual(await navigate(root + "/home"), network);
        network = undefined;
        assert.equal(await navigate(root + "/home"), "offline");
        assert.equal(stored.length, 6);
        assert.ok(stored.every(item => !item.url.includes("login") && item.redirect === "error"));
        for (const status of [200, 302, 401, 403, 500]) {
            network = { status };
            assert.equal(await navigate(root + "/home"), network);
        }
    });
}

function browser({ sessionStorage, rpc = async () => {}, root = "/my", ua = "iPhone", platform, touch,
    standalone, home = true, stored, blocked, busy, signedOut } = {}) {
    const events = new Map();
    const listen = (target, type, handler) => {
        if (!events.has(target)) events.set(target, {});
        (events.get(target)[type] ||= []).push(handler);
    };
    const fire = (target, type, event = {}) =>
        Promise.all((events.get(target)?.[type] || []).map(handler => handler(event)));
    const nodes = {};
    const node = key => nodes[key] ||= {
        dataset: {}, classList: { add() {}, remove() {} }, querySelector: node, focus() {},
    };
    const window = { addEventListener(type, fn) { listen(window, type, fn); }, matchMedia: () => ({ matches: standalone }) };
    node("root").dataset.pbmeScope = root;
    if (!signedOut) node("root").dataset.pbmeUser = "7";
    const sheet = node(".pbme-install");
    sheet.hidden = true;
    if (home) sheet.dataset.auto = "1";
    const document = {
        readyState: "complete", getElementById: node, body: node("body"),
        querySelectorAll: () => busy ? [{ getClientRects: () => [1] }] : [],
    };
    let timer, app, registration;
    const context = {
        document, window, sessionStorage, rpc, navigator: { userAgent: ua, platform, maxTouchPoints: touch,
            serviceWorker: { async register(url, options) { registration = { url, ...options }; } } },
        localStorage: {
            getItem() { if (blocked) throw new Error(); return JSON.stringify(stored); },
            setItem(key, val) { if (blocked) throw new Error(); stored = JSON.parse(val); },
        },
        setTimeout(fn, ms) { assert.equal(ms, 1500); timer = fn; },
        Interaction: class { el = node("root"); addListener = listen; registerCleanup() {} },
        registry: { category: () => ({ add(key, App) { app = new App(); } }) },
    };
    vm.runInNewContext(read("views/phone_app.xml").match(/<script[^>]*>([^]*?)<\/script>/)[1], context);
    const script = read("static/src/interactions/phone_app.js").replace(/^import .*$/gm, "").replace("export class", "class");
    vm.runInNewContext(script, context);
    app.start();
    return { node, sheet, registration, tick: () => timer?.(), choice: () => stored,
        click: key => fire(node(key), "click"), dispatch: (key, event) => fire(window, key, event) };
}

test("a signed-out shell cannot ping, start a worker or show the install guide", () => {
    const calls = [];
    const b = browser({ signedOut: true, rpc: async url => calls.push(url) });
    b.tick();
    assert.deepEqual(calls, []);
    assert.equal(b.registration, undefined);
    assert.equal(b.sheet.hidden, true);
});

test("page activity is posted once a minute per tab, even outside the guide", () => {
    const calls = [];
    const rpc = async url => calls.push(url);
    const tab = new Map();
    const sessionStorage = { getItem: k => tab.get(k), setItem: (k, v) => tab.set(k, v) };
    browser({ sessionStorage, rpc, ua: "Desktop", home: false });
    browser({ sessionStorage, rpc });
    assert.deepEqual(calls, ["/web/session/alive"]);
    tab.set("pb.me.alive", String(Date.now() - 60000));
    browser({ sessionStorage, rpc });
    tab.clear();
    browser({ sessionStorage, rpc });
    assert.equal(calls.length, 3);
});

test("Home registers the worker inside its language and opens the guide", () => {
    for (const root of ["/my", "/vi/my"]) {
        const b = browser({ root });
        assert.deepEqual(b.registration, { url: root + "/app-sw.js", scope: root, updateViaCache: "none" });
        b.tick();
        assert.equal(b.sheet.hidden, false);
    }
    assert.equal(browser({ root: "" }).registration, undefined);
});

test("automatic guide is limited to mobile Home and never stacks over clock out", () => {
    for (const options of [{ ua: "Desktop" }, { standalone: true }, { home: false }, { busy: true },
        { stored: { count: 3 } }, { stored: { added: true } }, { stored: { until: Date.now() + 60000 } }]) {
        const b = browser(options);
        b.tick();
        assert.equal(b.sheet.hidden, true);
    }
});

test("Apple devices, snoozes and manual reopening from More", async () => {
    for (const options of [{}, { ua: "iPad" }, { ua: "Desktop", platform: "MacIntel", touch: 5 }]) {
        const b = browser(options);
        b.tick();
        assert.equal(b.sheet.hidden, false);
        assert.equal(b.node("[data-android]").hidden, true);
        await b.click("[data-later]");
        assert.equal(b.choice().count, 1);
        assert.ok(Math.abs(b.choice().until - Date.now() - 14 * 86400000) < 1000);
    }
    const b = browser({ home: false, stored: { count: 3 } });
    await b.click(".pbme-install-link");
    assert.equal(b.sheet.hidden, false);
    await b.click("[data-done]");
    assert.equal(b.choice().added, true);
    const blocked = browser({ blocked: true });
    blocked.tick();
    await blocked.click("[data-later]");
    assert.equal(blocked.sheet.hidden, true);
});

test("Android switches between manual steps and a single-use prompt", async () => {
    const b = browser({ ua: "Android" });
    b.tick();
    assert.equal(b.node("details").open, true);
    assert.equal(b.node("[data-add]").hidden, true);
    let prompted = 0;
    await b.dispatch("beforeinstallprompt", {
        preventDefault() {}, prompt() { prompted++; }, userChoice: Promise.resolve({ outcome: "dismissed" }),
    });
    assert.equal(b.node("details").open, false);
    assert.equal(b.node("[data-add]").hidden, false);
    await b.click("[data-add]");
    assert.equal(prompted, 1);
    assert.equal(b.node("details").open, true);
    await b.dispatch("appinstalled");
    assert.equal(b.sheet.hidden, true);
    assert.equal(b.choice().added, true);
});
