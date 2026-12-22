"use strict";

// The server only serves this script at /my or an installed language's /<code>/my.
const scope = new URL(self.location.href).pathname.slice(0, -"/app-sw.js".length);
const prefix = "pbme-install-";
const version = "__PBME_ICON__";
const cacheName = prefix + "__PBME_BUILD__-" + version;
const offline = "/pb_me_portal_website/static/src/worker/offline.html";
const icons = ["180", "192", "512", "maskable-512"].map(size => `/my/app-icon/${size}.png?v=${version}`);

self.addEventListener("install", event => {
    event.waitUntil((async () => {
        const cache = await caches.open(cacheName);
        // Reject redirects (such as a login page) and never send session cookies.
        await cache.addAll([offline, ...icons].map(url =>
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
    if (req.method !== "GET" || req.mode !== "navigate") return;
    const url = new URL(req.url);
    if (url.origin !== self.location.origin || (url.pathname !== scope && !url.pathname.startsWith(scope + "/"))) return;
    event.respondWith(fetch(event.request).catch(async () => {
        const cache = await caches.open(cacheName);
        return (await cache.match(offline)) || Response.error();
    }));
});
