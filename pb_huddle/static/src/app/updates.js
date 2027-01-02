import { onMounted, onWillUnmount, useEffect } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";

const PERIOD = 5 * 60 * 1000;
const RESUME = "huddle.resume";
const pause = ms => new Promise(resolve => setTimeout(resolve,ms));

async function prepare(reg, version, uid, mounted) {
    // Registration may still be handing off from the previous version.
    for (let attempt = 0; attempt < 24; attempt++) {
        const worker = reg.active;
        if (worker?.state === "activated") {
            const channel = new MessageChannel();
            const reply = await new Promise(resolve => {
                const timer = setTimeout(() => resolve(null), 18000);
                channel.port1.onmessage = ({data}) => {
                    clearTimeout(timer);
                    resolve(data);
                };
                worker.postMessage({kind:"prepare",version,uid,mounted},[channel.port2]);
            });
            channel.port1.close();
            if (!reply) return false;
            if (reply.version === version) return reply.ok;
        }
        await pause(250);
    }
    return false;
}

export function useUpdates(app) {
    if (app.props.shell !== "page") return;
    const s = app.s;
    const version = document.getElementById("huddle-root").dataset.build;
    const url = new URL(location.href);
    const recovered = url.searchParams.has("recover");
    if (recovered) {
        url.searchParams.delete("recover");
        history.replaceState(null,"",url.href);
    }
    Object.assign(s,{version,updateNote:"",updated:false,checkingUpdate:false,showNews:false,
        snoozed:false,profileDirty:false,recovered});
    let alive = true, ready = false, checking = false, registration, confirmed = false;
    let timer, resumeTimer, retryTimer, issue, lastActivity = Date.now(), waking = false;
    const activity = () => { lastActivity = Date.now(); waking = false; };
    const observe = ["keydown","pointerdown","input","scroll"];
    const safe = (manual=false) => s.phase === "ready" && !s.offline && navigator.onLine &&
        !s.busy && !s.recording && !app.take && !s.edit && !s.reply && !s.draft &&
        !s.pending.length && !s.files.length && !s.question && !s.questions?.some(q => q.thinking) &&
        !s.locked && !app.meeting && (!s.sheet || (manual && s.sheet === "profile" &&
        !s.profileDirty && !s.form.photoLoading && s.form.photoDraft === undefined));
    app.safeToUpdate = safe;
    app.reloadHuddle = () => {
        if (!safe(true)) {
            s.updateNote = _t("Finish what you’re working on before refreshing.");
            return;
        }
        try {
            sessionStorage.setItem(RESUME,JSON.stringify({uid:app.uid,room:s.room.id,at:Date.now(),
                place:s.place,tab:s.briefTab,top:s.atEnd ? null : app.thread.el?.scrollTop}));
        } catch { /* A refresh still works without session storage. */ }
        window.huddleStart?.update();
        location.reload();
    };
    function restore() {
        try {
            const entry = JSON.parse(sessionStorage.getItem(RESUME));
            sessionStorage.removeItem(RESUME);
            if (!entry || entry.uid !== app.uid || entry.room !== s.room?.id || Date.now()-entry.at > 60000 ||
                url.hash || url.searchParams.has("open") || s.sheet) return;
            if ([...app.tabs,...app.sideTabs].some(t => t[0] === entry.place) && entry.place !== s.place)
                app.go(entry.place);
            if (entry.tab && s.place === "brief") s.briefTab = entry.tab;
            if (Number.isFinite(entry.top)) requestAnimationFrame(() => {
                if (app.thread.el) app.thread.el.scrollTop = entry.top;
            });
        } catch { /* Optional storage. */ }
    }
    function report(code) {
        if (!app.authorized || !s.room || !navigator.onLine) return;
        try {
            const key = "huddle.health."+version+"."+code;
            if (sessionStorage.getItem(key)) return;
            sessionStorage.setItem(key,"1");
        } catch { return; }
        rpc("/huddle/api",{method:"startup_health",args:{room_id:s.room.id,code}},{silent:true}).catch(()=>{});
    }
    async function check(manual=false) {
        if (!alive || document.hidden) return;
        if (checking) {
            if (manual) s.updateNote = _t("Checking for updates…");
            return;
        }
        checking = true;
        if (manual) {
            s.snoozed = false;
            s.checkingUpdate = true;
            s.updateNote = _t("Checking for updates…");
        }
        const abort = new AbortController();
        const timeout = setTimeout(()=>abort.abort(),8000);
        try {
            const response = await fetch("/huddle/version",{cache:"no-store",signal:abort.signal});
            if (!response.ok || response.redirected) throw new Error();
            const data = await response.json();
            if (!alive || data.uid !== app.uid || !data.version) throw new Error();
            const changed = data.version !== version;
            if (!changed && !manual && confirmed && !s.updated && !s.updateNote) return;
            if (changed) report("version");
            if (navigator.serviceWorker) {
                registration ||= await navigator.serviceWorker.register("/huddle/service-worker.js",
                    {scope:"/huddle",updateViaCache:"none"});
                if (changed || manual) await registration.update();
                // Never promote a shell which mounted without a visible screen.
                if (!changed && window.huddleStart?.visible && !window.huddleStart.visible()) return;
                const mounted = changed ? null : [...document.querySelectorAll("script[src],link[rel=stylesheet]")]
                    .map(el=>el.src || el.href).filter(address=>address.includes("/pb_huddle.assets_app"));
                if (!await prepare(registration,data.version,app.uid,mounted)) throw new Error();
                if (!changed) confirmed = true;
            } else if (changed) {
                // Without cache support, allow a manual refresh but never force it.
                waking = false;
            }
            if (!alive) return;
            s.updated = changed;
            s.updateNote = changed ? _t("An update is ready.") : _t("You’re up to date.");
            if (changed && !manual && !s.snoozed && !recovered && registration &&
                !document.hidden && (waking || Date.now()-lastActivity > 90000) && safe()) app.reloadHuddle();
        } catch {
            if (manual || s.sheet === "profile")
                s.updateNote = _t("Couldn’t check for updates. Try again when you’re connected.");
            if (navigator.onLine) report("download");
        } finally {
            clearTimeout(timeout);
            checking = false;
            waking = false;
            s.checkingUpdate = false;
        }
    }
    app.checkUpdates = () => check(true);
    app.later = () => { s.snoozed = true; };
    function resume(event) {
        if (document.hidden || (event.type === "pageshow" && !event.persisted)) return;
        waking = event.type !== "online";
        clearTimeout(resumeTimer);
        resumeTimer = setTimeout(()=>check(),400);
    }
    const events = [[window,"pageshow"],[window,"online"],[document,"visibilitychange"]];
    onMounted(()=>{
        for (const [node,type] of events) node.addEventListener(type,resume);
        for (const type of observe) document.addEventListener(type,activity,true);
        timer = setInterval(()=>check(),PERIOD);
    });
    useEffect(()=>{
        if (ready || s.phase === "loading") return;
        if (s.phase === "retry") {
            retryTimer = setTimeout(()=>app.refreshAccess(),3000);
            window.huddleStart?.failed();
            return;
        }
        ready = true;
        clearTimeout(retryTimer);
        issue = window.huddleStart?.ready();
        if (s.phase === "ready") restore();
        if (issue) report(issue);
        if (recovered) report("fallback");
        if (navigator.onLine) check();
    },()=>[s.phase]);
    onWillUnmount(()=>{
        alive = false;
        for (const [node,type] of events) node.removeEventListener(type,resume);
        for (const type of observe) document.removeEventListener(type,activity,true);
        clearInterval(timer);
        clearTimeout(resumeTimer);
        clearTimeout(retryTimer);
    });
}
