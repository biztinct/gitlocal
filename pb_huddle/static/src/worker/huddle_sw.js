const CACHE = "pb-huddle-19.0.16.0.0";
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

async function roomRequest(method, args) {
    const response = await fetch("/huddle/api", {
        method:"POST", credentials:"same-origin", cache:"no-store",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({jsonrpc:"2.0",id:1,method:"call",params:{method,args}}),
    });
    if (!response.ok || response.redirected) return false;
    return (await response.json()).result;
}
const alertLink = /^\/huddle#(\d+)\/(?:message|task|event|decision|minutes|goal|brief|room)\/\d+$/;
self.addEventListener("push", event => event.waitUntil((async () => {
    const data = event.data?.json();
    const match = typeof data?.url === "string" && data.url.match(alertLink);
    if (!match || !Number.isSafeInteger(data.member)) return;
    if (!(await roomRequest("push_check", {room_id:Number(match[1]),member_id:data.member,alert_id:data.alert}))) return;
    await self.registration.showNotification(data.title, {
        body:data.body, tag:data.tag, data:{url:data.url,member:data.member}, icon:"/pb_huddle/static/img/icon-192.png",
    });
})()));
self.addEventListener("notificationclick", event => event.waitUntil((async () => {
    event.notification.close();
    const url = event.notification.data?.url;
    if (typeof url !== "string" || !alertLink.test(url)) return;
    const route = url.split("#")[1];
    const destination = "/huddle?open=" + encodeURIComponent(route);
    try {
        const cache = await caches.open("pb.huddle.navigation");
        await cache.put("/huddle/pending-open", new Response(JSON.stringify({
            route, member:event.notification.data.member || null, at:Date.now(),
        })));
    } catch { /* The destination URL also carries the route. */ }
    const clients = await self.clients.matchAll({type:"window",includeUncontrolled:true});
    const page = clients.find(client => new URL(client.url).pathname === SHELL);
    if (page) {
        try {
            const opened = await page.navigate(destination);
            if (opened) return await opened.focus();
        } catch { /* The app may have closed while the notification was open. */ }
    }
    return self.clients.openWindow(destination);
})()));
self.addEventListener("pushsubscriptionchange", event => event.waitUntil((async () => {
    const old = event.oldSubscription;
    if (!old?.options.applicationServerKey) return;
    const sub = event.newSubscription || await self.registration.pushManager.subscribe(old.options);
    const {endpoint, keys} = sub.toJSON();
    if (!(await roomRequest("push_subscribe", {endpoint,...keys,previous:old.endpoint,agent:self.navigator.userAgent})))
        await sub.unsubscribe();
})()));
