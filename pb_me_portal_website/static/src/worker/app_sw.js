"use strict";

// The server only serves this script at /my or an installed language's /<code>/my.
const scope = new URL(self.location.href).pathname.slice(0, -"/app-sw.js".length);
const prefix = "pbme-install-";
const version = "__PBME_ICON__";
const cacheName = prefix + "__PBME_BUILD__-" + version;
const offline = "/pb_me_portal_website/static/src/worker/offline.html";
const clockScript = "/pb_me_portal_website/static/src/worker/offline_clock.js";
const icons = ["180", "192", "512", "maskable-512"].map(size => `/my/app-icon/${size}.png?v=${version}`);

self.addEventListener("install", event => {
    event.waitUntil((async () => {
        const cache = await caches.open(cacheName);
        // Reject redirects (such as a login page) and never send session cookies.
        await cache.addAll([offline, clockScript, ...icons].map(url =>
            new Request(url, { credentials: "omit", redirect: "error", cache: "reload" })));
        await self.skipWaiting();
    })());
});

self.addEventListener("activate", event => {
    event.waitUntil((async () => {
        const names = await caches.keys();
        await Promise.all(names.filter(name => name.startsWith(prefix) && name !== cacheName)
            .map(name => caches.delete(name)));
        await self.clients.claim();
    })());
});

self.addEventListener("fetch", event => {
    const req = event.request;
    if (req.method !== "GET") return;
    // The public offline Home uses the same queue implementation as the live page.
    if (req.url === self.location.origin + clockScript && req.destination === "script") {
        event.respondWith(caches.open(cacheName).then(cache => cache.match(clockScript)).then(hit => hit || fetch(req)));
        return;
    }
    if (req.mode !== "navigate") return;
    const url = new URL(req.url);
    if (url.origin !== self.location.origin || (url.pathname !== scope && !url.pathname.startsWith(scope + "/"))) return;
    event.respondWith(fetch(event.request).catch(async () => {
        const cache = await caches.open(cacheName);
        return (await cache.match(offline)) || Response.error();
    }));
});

function alertPath(value) {
    if (typeof value === "string" && /^\/my(\/|$|\?)/.test(value) && !/[\\\x00-\x1f]|%2f|%5c/i.test(value)) {
        const url = new URL(value, self.location.origin);
        if (url.origin === self.location.origin && (url.pathname === "/my" || url.pathname.startsWith("/my/"))) {
            return url.pathname + url.search + url.hash;
        }
    }
    return "/my/alerts";
}

self.addEventListener("push", event => {
    if (!event.data) return;
    let data;
    try { data = event.data.json(); } catch { return; }
    if (!data || typeof data.title !== "string" || typeof data.body !== "string") return;
    event.waitUntil(showAlert(data));
});

async function showAlert(data) {
    // A session can expire while the push service holds a notification.
    // A missing session or a failed lookup says nothing about who has the phone.
    let current;
    try {
        const response = await fetch("/my/alerts/state", {
            method: "POST", credentials: "same-origin", redirect: "error", cache: "no-store",
            signal: globalThis.AbortSignal?.timeout?.(4000),
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ jsonrpc: "2.0", method: "call", id: null,
                params: { device: data.device } }),
        });
        current = (await response.json()).result?.recipient;
    } catch {
        // The payload contains only the app title and a generic line.
    }
    if (current && data.recipient && current !== data.recipient) return;
    await self.registration.showNotification(data.title, {
        body: data.body, icon: icons[1], tag: data.tag, data: { url: alertPath(data.url) },
    });
    if (Number.isSafeInteger(data.unread) && data.unread >= 0 && self.navigator.setAppBadge) {
        await self.navigator.setAppBadge(data.unread).catch(() => {});
    }
}

self.addEventListener("notificationclick", event => {
    event.notification.close();
    event.waitUntil((async () => {
        const path = alertPath(event.notification.data?.url);
        const target = new URL(scope + path.slice(3), self.location.origin).href;
        const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
        for (const client of windows) {
            const url = new URL(client.url);
            if (url.origin === self.location.origin && (url.pathname === scope || url.pathname.startsWith(scope + "/"))) {
                try {
                    await client.focus();
                    if (await client.navigate(target)) return;
                } catch {
                    // An uncontrolled or closing tab cannot navigate.
                }
                break;
            }
        }
        await self.clients.openWindow(target);
    })());
});

self.addEventListener("pushsubscriptionchange", event => {
    const old = event.oldSubscription;
    if (!old) return;
    event.waitUntil((async () => {
        const subscription = event.newSubscription || await self.registration.pushManager.subscribe(old.options);
        const { endpoint, keys } = subscription.toJSON();
        await fetch("/my/alerts/push", {
            method: "POST", credentials: "same-origin", redirect: "error",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ jsonrpc: "2.0", method: "call", id: null,
                params: { op: "subscribe", endpoint, ...keys, previous: old.endpoint } }),
        });
    })());
});
