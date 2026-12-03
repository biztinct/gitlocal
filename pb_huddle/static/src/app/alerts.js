import { _t } from "@web/core/l10n/translation";
import { HistoryView } from "@pb_huddle/app/history";

export class AlertsView extends HistoryView {
    get phoneHint() {
        if (this.appleInstall && !this.installed) return _t("On iPhone, add Huddle to your home screen first.");
        if (window.Notification?.permission === "denied") return _t("Alerts are blocked for this site. Allow them in your phone settings.");
        if (!("PushManager" in window) || !("serviceWorker" in navigator)) return _t("This browser does not support phone alerts.");
        return "";
    }
    async checkPhone() {
        if (!this.authorized || this.alertUser === this.uid) return;
        this.alertUser = this.uid;
        this.s.alertEnabled = false;
        this.s.alertCard = false;
        try {
            const key = this.prefix + "alert.visits";
            const visits = Number(localStorage.getItem(key) || 0) + 1;
            localStorage.setItem(key, String(visits));
            this.s.alertCard = visits >= 2 && !localStorage.getItem(this.prefix + "alert.asked") && this.props.shell === "page";
            if (this.s.alertCard) localStorage.setItem(this.prefix + "alert.asked", "1");
            const worker = await navigator.serviceWorker?.getRegistration("/huddle");
            if (worker?.scope.endsWith("/huddle")) {
                const sub = await worker.pushManager?.getSubscription();
                this.s.alertEnabled = !!sub && localStorage.getItem("pb.huddle.alert.user") === String(this.uid);
                if (this.s.alertEnabled) this.s.alertCard = false;
            }
        } catch { /* Storage can be unavailable in private browsing. */ }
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
    async openAlert() {
        if (this.props.shell !== "page" || !this.authorized) return;
        const match = location.hash.match(/^#(\d+)\/(message|task|event|decision|minutes)\/(\d+)$/);
        if (!match) return;
        history.replaceState(null, "", location.pathname + location.search);
        const room = Number(match[1]), kind = match[2], id = Number(match[3]);
        if (!this.s.boot.rooms.some(r=>r.id===room)) {
            this.s.error = _t("This room is private");
            return;
        }
        try {
            if (room !== this.s.room.id) await this.switchRoom(room);
            if (kind === "message") return await this.sourceMessage({id});
            if (kind === "minutes") return await this.openMinutes(id);
            if (this.rows(kind).some(row=>row.id===id)) this.showItem(kind,id);
            else this.s.error = _t("This item is unavailable.");
        } catch (error) { this.handle(error); }
    }
}
