const CACHE = "pb-huddle-19.0.5.0.0";
const SHELL = "/huddle";
const staticPath = (path) =>
    path.startsWith("/pb_huddle/static/") ||
    /^\/web\/assets\/[a-z\d_/.-]+\/pb_huddle\.assets_app[\w.-]*\.(css|js)$/.test(path) ||
    path === "/pb_huddle/static/fonts/InterVariable.woff2" ||
    path === "/pb_huddle/static/fonts/manrope-700.ttf";
self.addEventListener("install", (event) => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", (event) =>
    event.waitUntil(
        (async () => {
            for (const key of await caches.keys())
                if (key.startsWith("pb-huddle-") && key !== CACHE) await caches.delete(key);
            await self.clients.claim();
        })(),
    ),
);
async function rememberPage(cache, response) {
    if (response.ok && !response.redirected && new URL(response.url).pathname === SHELL) {
        await cache.put(SHELL, response.clone());
    } else if (response.redirected || [401, 403].includes(response.status)) {
        await cache.delete(SHELL);
    }
}
self.addEventListener("message", (event) => {
    if (
        event.data?.kind !== "assets" ||
        !event.source?.url ||
        new URL(event.source.url).origin !== self.location.origin
    )
        return;
    event.waitUntil(
        (async () => {
            const cache = await caches.open(CACHE);
            const shell = await fetch(SHELL, { credentials: "same-origin", cache: "no-store" });
            await rememberPage(cache, shell);
            const assets = [
                ...event.data.assets,
                "/pb_huddle/static/img/icons.svg",
                "/pb_huddle/static/img/icon-192.png",
                "/pb_huddle/static/fonts/InterVariable.woff2",
                "/pb_huddle/static/fonts/manrope-700.ttf",
            ];
            await Promise.allSettled(
                assets.map(async (address) => {
                    const url = new URL(address, self.location.origin);
                    if (url.origin === self.location.origin && staticPath(url.pathname))
                        await cache.add(url.href);
                }),
            );
        })(),
    );
});
self.addEventListener("fetch", (event) => {
    const req = event.request,
        url = new URL(req.url);
    if (req.method !== "GET" || url.origin !== self.location.origin) return;
    if (url.pathname === SHELL && req.mode === "navigate") {
        event.respondWith(
            (async () => {
                const cache = await caches.open(CACHE);
                try {
                    const response = await fetch(req);
                    await rememberPage(cache, response);
                    return response;
                } catch (e) {
                    const offline = await cache.match(SHELL);
                    if (offline) return offline;
                    throw e;
                }
            })(),
        );
    } else if (staticPath(url.pathname)) {
        event.respondWith((async () => (await (await caches.open(CACHE)).match(req)) || fetch(req))());
    }
});
