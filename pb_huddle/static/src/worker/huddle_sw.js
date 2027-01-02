const BUILD = "__HUDDLE_BUILD__";
const SHELL = "/huddle";
const RECOVERY = "/huddle/reconnect";
const META = "pb-huddle-startup";
const CACHE = "pb-huddle-" + BUILD;
const staticPath = (path) =>
    path.startsWith("/pb_huddle/static/") ||
    /^\/web\/assets\/[a-z\d_/.-]+\/pb_huddle\.assets_app[\w.-]*\.(css|js)$/.test(path);
const timeoutFetch = async (url, ms = 15000) => {
    const abort = new AbortController();
    const timer = setTimeout(() => abort.abort(), ms);
    try {
        return await fetch(url, {cache:"no-store", signal:abort.signal});
    } finally {
        clearTimeout(timer);
    }
};
self.addEventListener("install", (event) => event.waitUntil((async () => {
    const response = await timeoutFetch(RECOVERY);
    if (!response.ok || response.redirected || !(await response.clone().text()).includes('id="hud-again"'))
        throw new Error("Recovery unavailable");
    await (await caches.open(META)).put(RECOVERY,response);
    await self.skipWaiting();
})()));
// Leave uncontrolled pages alone while they are loading their initial assets.
// The next navigation uses this worker. Running apps detect updates separately.

function belongsTo(response, uid) {
    return response?.headers.get("X-Huddle-User") === String(uid);
}
async function forgetShell() {
    const meta = await caches.open(META);
    await meta.delete(SHELL);
    // The legacy worker kept a personalised shell in each bundle cache.
    for (const name of await caches.keys())
        if (name.startsWith("pb-huddle-") && name !== META) await (await caches.open(name)).delete(SHELL);
}
async function prepare(uid, confirm) {
    const page = await timeoutFetch(SHELL);
    if (page.redirected || [401,403].includes(page.status)) await forgetShell();
    if (!page.ok || !belongsTo(page,uid) || page.headers.get("X-Huddle-Version") !== BUILD)
        throw new Error("The session or release changed");
    const html = await page.clone().text();
    const assets = new Set();
    for (const [, address] of html.matchAll(/(?:src|href)="([^"]+)"/g)) {
        const url = new URL(address,self.location.origin);
        if (url.origin === self.location.origin && url.pathname.startsWith("/web/assets/") && staticPath(url.pathname))
            assets.add(url.href);
    }
    if (!["js","css"].every(ext => [...assets].some(url => url.endsWith("."+ext))))
        throw new Error("Missing application bundle");
    const cache = await caches.open(CACHE);
    await Promise.all([...assets].map(async address => {
        if (await cache.match(address)) return;
        const response = await timeoutFetch(address);
        const type = response.headers.get("content-type") || "";
        if (!response.ok || response.redirected ||
            !(address.endsWith(".js") ? /javascript/ : /text\/css/).test(type) ||
            !(await response.clone().arrayBuffer()).byteLength)
            throw new Error("Incomplete application bundle");
        await cache.put(address,response);
    }));
    if (!confirm) return;
    // Publish only after this page actually mounted the same bundle. A candidate
    // that downloaded successfully might still fail at runtime.
    if (assets.size !== confirm.length || !confirm.every(url => assets.has(url)))
        throw new Error("Mounted bundle differs from candidate");
    const meta = await caches.open(META);
    await meta.put(SHELL,page);
    for (const key of await caches.keys())
        if (key.startsWith("pb-huddle-") && key !== CACHE && key !== META) await caches.delete(key);
    await Promise.allSettled(["img/icons.svg","img/icon-192.png","fonts/InterVariable.woff2","fonts/manrope-700.ttf"]
        .map(name => cache.add("/pb_huddle/static/"+name)));
}
self.addEventListener("message", event => {
    if (!event.source?.url || new URL(event.source.url).pathname !== SHELL || event.data?.kind !== "prepare") return;
    const {uid, version, mounted} = event.data;
    const reply = ok => event.ports[0]?.postMessage({ok,version:BUILD});
    if (version !== BUILD || !Number.isSafeInteger(uid)) return reply(false);
    event.waitUntil(prepare(uid,mounted).then(() => reply(true), () => reply(false)));
});

async function navigate(req, url) {
    const meta = await caches.open(META);
    let response;
    try { response = await timeoutFetch(req,4000); } catch { /* offline or restarting */ }
    if (response?.redirected || [401,403].includes(response?.status)) {
        await forgetShell();
        return response;
    }
    const known = await meta.match(SHELL);
    if (response && response.status < 500) {
        if (known && response.ok) {
            if (!belongsTo(known,response.headers.get("X-Huddle-User"))) await forgetShell();
            else if (url.searchParams.get("recover") === "1") return known;
        }
        return response;
    }
    if (!response && known && !self.navigator.onLine) return known;
    return await meta.match(RECOVERY) || response || Response.error();
}
async function asset(req, path) {
    const match = await (await caches.open(CACHE)).match(req);
    if (match) return match;
    // Old windows may still need their hashed assets during a rolling update.
    if (path.startsWith("/web/assets/")) {
        const page = await (await caches.open(META)).match(SHELL);
        const previous = page?.headers.get("X-Huddle-Version");
        if (previous && previous !== BUILD) {
            const old = await (await caches.open("pb-huddle-"+previous)).match(req);
            if (old) return old;
        }
    }
    return fetch(req);
}
self.addEventListener("fetch", event => {
    const req = event.request, url = new URL(req.url);
    if (req.method !== "GET" || url.origin !== self.location.origin) return;
    if (url.pathname === SHELL && req.mode === "navigate")
        event.respondWith(navigate(req,url).catch(() => fetch(req)));
    else if (staticPath(url.pathname))
        event.respondWith(asset(req,url.pathname).catch(() => fetch(req)));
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
const alertLink = /^\/huddle#(\d+)\/(?:message|task|event|decision|minutes|goal|brief|room|news)\/\d+$/;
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
    if (route.includes("/news/")) {
        // Never navigate an existing window away from an unfinished message.
        return self.clients.openWindow("/huddle?open=" + encodeURIComponent(route));
    }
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
