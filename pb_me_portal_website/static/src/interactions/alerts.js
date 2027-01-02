import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";

const laterKey = "pb.me.alerts.later";
const week = 7 * 86400000;

function push(op, data = {}) {
    return rpc("/my/alerts/push", { op, ...data }, { silent: true });
}

function publicKey(value) {
    const base64 = value.replace(/-/g, "+").replace(/_/g, "/");
    return Uint8Array.from(atob(base64), char => char.charCodeAt(0));
}

export class EmployeeAlerts extends Interaction {
    static selector = "#wrapwrap[data-pbme-shell]";

    start() {
        if (!this.el.dataset.pbmeUser) return;
        const standalone = navigator.standalone || window.matchMedia("(display-mode: standalone)").matches;
        const unread = Number(this.el.dataset.pbmeUnread);
        if (standalone && Number.isInteger(unread)) {
            const update = () => unread ? navigator.setAppBadge?.(unread) : navigator.clearAppBadge?.();
            Promise.resolve().then(update).catch(() => {});
        }
        this.status = this.el.querySelector("[data-alert-status]");
        this.card = this.el.querySelector(".pbme-push");
        const apple = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
            (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
        const phone = apple || /Android/i.test(navigator.userAgent);
        for (const box of [this.status, this.card]) {
            if (!box) continue;
            for (const label of box.querySelectorAll("[data-phone]")) label.hidden = !phone;
            for (const label of box.querySelectorAll("[data-computer]")) label.hidden = phone;
        }
        if (!this.el.dataset.pbmeScope) return;
        if (apple && !standalone) {
            this.show("apple");
            return;
        }
        if (!("Notification" in window) || !("PushManager" in window) || !("serviceWorker" in navigator)) return;
        if (this.card) {
            const click = (selector, action) => this.addListener(this.card.querySelector(selector), "click", action);
            click("[data-later-push]", () => {
                try { localStorage.setItem(laterKey, String(Date.now() + week)); } catch { /* private tab */ }
                this.card.hidden = true;
            });
            click("[data-enable]", () => this.run(() => this.enable()));
            click("[data-disable]", () => this.run(() => this.disable()));
            click("[data-retry]", () => this.run(() => this.check()));
        }
        this.run(() => this.check());
    }

    show(mode) {
        if (this.status) {
            this.status.querySelector("[data-on]").hidden = mode !== "on";
            this.status.querySelector("[data-off]").hidden = mode === "on";
        }
        if (!this.card) return;
        this.card.hidden = !mode;
        for (const section of this.card.querySelectorAll("[data-mode]")) {
            section.hidden = section.dataset.mode !== mode;
        }
    }

    async run(action) {
        if (this.busy) return;
        this.busy = true;
        const buttons = this.card?.querySelectorAll("button") || [];
        for (const button of buttons) button.disabled = true;
        try {
            await action();
        } catch {
            this.show(Notification.permission === "denied" ? "blocked" : "error");
        } finally {
            this.busy = false;
            for (const button of buttons) button.disabled = false;
        }
    }

    async check() {
        if (Notification.permission === "denied") return this.show("blocked");
        let later = false;
        try { later = Number(localStorage.getItem(laterKey)) > Date.now(); } catch { /* private tab */ }
        const registration = await navigator.serviceWorker.ready;
        if (new URL(registration.scope).pathname !== this.el.dataset.pbmeScope || !registration.pushManager) return;
        this.manager = registration.pushManager;
        this.subscription = await this.manager.getSubscription();
        if (this.subscription) {
            const state = await rpc("/my/alerts/state", { endpoint: this.subscription.endpoint }, { silent: true });
            if (state.subscribed) return this.show("on");
            // Do not transfer a subscription by presenting another user's
            // endpoint. Retire it in the browser, even on an ordinary Home visit.
            if (state.off || state.subscribed === false) {
                await this.subscription.unsubscribe();
                this.subscription = null;
                for (const notification of await registration.getNotifications?.() || []) {
                    notification.close();
                }
                if (state.off) return this.show(null);
            }
        }
        this.show(later ? null : "offer");
    }

    async enable() {
        // Keep the permission prompt directly inside the button gesture.
        const permission = await Notification.requestPermission();
        if (permission !== "granted") return this.show(permission === "denied" ? "blocked" : "offer");
        const { key } = await push("key");
        if (!key) throw new Error();
        const options = { userVisibleOnly: true, applicationServerKey: publicKey(key) };
        for (let attempt = 0; attempt < 2; attempt++) {
            const subscription = await this.manager.subscribe(options);
            const { endpoint, keys } = subscription.toJSON();
            const result = await push("subscribe", { endpoint, ...keys });
            if (result.ok) {
                this.subscription = subscription;
                break;
            }
            if (result.limited || result.off) throw new Error();
            // Another tab may have registered between the check and the tap.
            await subscription.unsubscribe();
            if (attempt) throw new Error();
        }
        this.show("on");
        // An unavailable preview must not undo a successful registration.
        await push("test").catch(() => {});
    }

    async disable() {
        const { endpoint } = this.subscription;
        if (!(await push("unsubscribe", { endpoint })).ok) throw new Error();
        await this.subscription.unsubscribe();
        this.subscription = null;
        this.show("offer");
    }
}

registry.category("public.interactions").add("pb_me_portal_website.alerts", EmployeeAlerts);
