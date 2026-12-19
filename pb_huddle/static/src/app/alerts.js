import { _t } from "@web/core/l10n/translation";
import { HistoryView } from "@pb_huddle/app/history";

export class AlertsView extends HistoryView {
    get phoneHint() {
        if (this.appleInstall && !this.installed) return _t("On iPhone, add Huddle to your home screen first.");
        if (window.Notification?.permission === "denied") return _t("Alerts are blocked for this site. Allow them in your phone settings.");
        if (!("PushManager" in window) || !("serviceWorker" in navigator)) return _t("This browser does not support phone alerts.");
        return "";
    }
    async testDevice() {
        try {
            const reg=await navigator.serviceWorker.getRegistration("/huddle");
            await reg.showNotification(_t("Test alert"),{body:_t("Your phone can show alerts."),tag:"huddle-local-test"});
            this.s.alertNotice=_t("This checks this device only.");
        } catch { this.s.alertNotice=_t("Check your phone’s notification settings."); }
    }
    async checkPhone() {
        if (!this.authorized || this.alertUser === this.uid) return;
        this.alertUser = this.uid;
        this.s.alertEnabled = false;
        this.s.alertCard = false;
        try {
            this.s.alertCard = Date.now() >= Number(localStorage.getItem(this.prefix + "alert.after") || 0);
            const worker = await navigator.serviceWorker?.getRegistration("/huddle");
            if (worker?.scope.endsWith("/huddle")) {
                const sub = await worker.pushManager?.getSubscription();
                this.s.alertEnabled = !!sub && localStorage.getItem("pb.huddle.alert.user") === String(this.uid);
                if (this.s.alertEnabled) this.s.alertCard = false;
            }
        } catch { /* Storage can be unavailable in private browsing. */ }
    }
    laterAlerts() {
        this.s.alertCard = false;
        try { localStorage.setItem(this.prefix + "alert.after",String(Date.now()+7*86400000)); } catch {}
    }
    async nudge() {
        if (await this.act("nudge", {member_id:this.s.selected.id})) this.s.form.nudged = true;
    }
    async togglePhone() {
        if (this.s.alertBusy || !this.authorized) return;
        this.s.alertNotice = "";
        if (this.appleInstall && !this.installed) return this.open("install");
        if (this.phoneHint) { this.s.alertNotice = this.phoneHint; return; }
        this.s.alertBusy = true;
        let created;
        try {
            if (!this.s.alertEnabled && (await Notification.requestPermission()) !== "granted") {
                this.s.alertNotice = this.phoneHint || _t("Alerts are off on this phone.");
                return;
            }
            const worker = await navigator.serviceWorker.register("/huddle/service-worker.js", {scope:"/huddle"});
            let sub = await worker.pushManager.getSubscription();
            if (this.s.alertEnabled) {
                if (sub && !(await this.act("push_unsubscribe", {endpoint:sub.endpoint}))) return;
                if (sub) await sub.unsubscribe();
                this.s.alertEnabled = false;
                localStorage.removeItem("pb.huddle.alert.user");
            } else {
                if (sub && localStorage.getItem("pb.huddle.alert.user") !== String(this.uid)) {
                    await sub.unsubscribe();
                    sub = null;
                }
                if (!sub) {
                    const key = await this.act("push_key");
                    if (!key) return;
                    const bytes = Uint8Array.from(atob(key.replace(/-/g,"+").replace(/_/g,"/")), c=>c.charCodeAt(0));
                    created = sub = await worker.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:bytes});
                }
                const {endpoint, keys} = sub.toJSON();
                if (!(await this.act("push_subscribe", {endpoint,...keys,agent:navigator.userAgent}))) {
                    if (created) await created.unsubscribe();
                    return;
                }
                this.s.alertEnabled = true;
                localStorage.setItem("pb.huddle.alert.user", String(this.uid));
            }
            this.s.alertCard = false;
        } catch {
            this.s.alertNotice = this.phoneHint || _t("Couldn’t finish. Try again.");
        } finally {
            this.s.alertBusy = false;
        }
    }
    async launchTarget() {
        if (this.props.shell !== "page") return null;
        const current = new URL(location.href);
        let saved;
        try {
            const cache = await caches.open("pb.huddle.navigation");
            if (current.searchParams.get("profile") === "1") {
                await cache.delete("/huddle/pending-open");
                return null;
            }
            const response = await cache.match("/huddle/pending-open");
            if (response) saved = await response.json();
            if (saved && Date.now() - saved.at > 300000) {
                await cache.delete("/huddle/pending-open");
                saved = null;
            }
        } catch { /* A direct link works without local storage. */ }
        const route = current.searchParams.get("open") || current.hash.slice(1) || saved?.route;
        const match = route?.match(/^(\d+)\/(message|task|event|decision|minutes|goal|brief|room|news)\/(\d+)$/);
        return match ? {route,room:Number(match[1]),kind:match[2],id:Number(match[3]),member:saved?.route===route?saved.member:null} : null;
    }
    async openAlert(target) {
        const current = new URL(location.href);
        current.searchParams.delete("open");
        current.hash = "";
        history.replaceState(null, "", current.pathname + current.search);
        try {
            const cache = await caches.open("pb.huddle.navigation");
            const pending = await cache.match("/huddle/pending-open");
            if (pending && (await pending.json()).route === target.route) await cache.delete("/huddle/pending-open");
        } catch { /* Storage is optional. */ }
        if (target.room !== this.s.room?.id || (target.member && target.member !== this.s.me.id)) {
            this.s.error = _t("This room is private");
            return;
        }
        if (target.kind === "news") {
            await this.openProfile();
            this.s.showNews = true;
            return;
        }
        if (target.kind === "room") return this.go("today");
        if (target.kind === "brief") {
            this.s.briefTab = "plan";
            return this.go(this.desktop ? "plan" : "brief");
        }
        if (target.kind === "message") return this.sourceMessage({id:target.id});
        if (target.kind === "minutes") return this.openMinutes(target.id);
        if (this.rows(target.kind).some(row=>row.id===target.id)) this.showItem(target.kind,target.id);
        else this.s.error = _t("This item is unavailable.");
    }
}
