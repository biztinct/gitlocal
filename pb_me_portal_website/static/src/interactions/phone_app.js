import { Interaction } from "@web/public/interaction";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";

const installKey = "pb.me.install";
const fortnight = 14 * 24 * 60 * 60 * 1000;

function savedChoice() {
    try {
        return JSON.parse(localStorage.getItem(installKey)) || {};
    } catch {
        return {};
    }
}

function remember(choice) {
    try {
        localStorage.setItem(installKey, JSON.stringify(choice));
    } catch {
        // Private browsing may disable storage. The guide still works.
    }
}

function standalone() {
    return navigator.standalone === true || window.matchMedia("(display-mode: standalone)").matches;
}

function pageActivity() {
    const now = Date.now();
    try {
        const last = Number(sessionStorage.getItem("pb.me.alive"));
        if (last && now >= last && now - last < 60000) return;
        sessionStorage.setItem("pb.me.alive", String(now));
    } catch {
        // Storage may be unavailable. Still count this page as activity.
    }
    rpc("/web/session/alive", {}, { silent: true }).catch(() => {});
}

export class EmployeePhoneApp extends Interaction {
    static selector = "#wrapwrap[data-pbme-shell]";

    start() {
        if (!this.el.dataset.pbmeUser) return;
        pageActivity();
        const scope = this.el.dataset.pbmeScope;
        if (!scope) return;
        try {
            navigator.serviceWorker?.register(`${scope}/app-sw.js`, {
                scope, updateViaCache: "none",
            }).catch(() => {});
        } catch {
            // Browsers can also block access to the API itself.
        }

        const apple = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
            (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
        this.manifest = document.getElementById("pbme-manifest");
        // Some base versions add their own touch icon (the website favicon). Keep only the app's.
        if (this.manifest) {
            for (const link of document.head?.querySelectorAll('link[rel="apple-touch-icon"]') || []) {
                if (!(link.getAttribute("href") || "").includes("/my/app-icon/")) link.remove();
            }
        }
        if (!this.manifest || (!apple && !/Android/i.test(navigator.userAgent)) || standalone()) return;

        this.addListener(window, "appinstalled", () => this.installed());
        this.sheet = this.el.querySelector(".pbme-install");
        if (!this.sheet) return;
        this.dialog = this.sheet.querySelector('[role="dialog"]');
        this.link = this.el.querySelector(".pbme-install-link");
        this.later = this.sheet.querySelector("[data-later]");
        this.done = this.sheet.querySelector("[data-done]");
        this.add = this.sheet.querySelector("[data-add]");
        this.sheet.querySelector("[data-apple]").hidden = !apple;
        this.sheet.querySelector("[data-android]").hidden = apple;
        this.done.hidden = !apple;
        if (!apple) {
            this.updatePrompt();
            this.addListener(window, "beforeinstallprompt", () => this.updatePrompt());
            this.addListener(this.add, "click", () => this.install());
        }
        this.addListener(this.done, "click", () => this.installed());
        this.addListener(this.later, "click", () => this.snooze());
        this.addListener(this.sheet, "click", ev => {
            if (ev.target === this.sheet) this.snooze();
        });
        this.addListener(this.sheet, "keydown", ev => this.onKey(ev));
        this.addListener(document, "focusin", ev => {
            if (!this.sheet.hidden && !this.dialog.contains(ev.target)) this.dialog.focus();
        });
        if (this.link) {
            this.link.classList.remove("d-none");
            this.addListener(this.link, "click", () => this.open());
            this.addListener(this.link, "keydown", ev => {
                if (ev.key === " " || ev.key === "Enter") {
                    ev.preventDefault();
                    this.open();
                }
            });
        }
        if (this.sheet.dataset.auto) {
            const schedule = () => {
                this.timer = setTimeout(() => {
                    const choice = savedChoice();
                    const busy = [...document.querySelectorAll('[aria-modal="true"], .modal.show')]
                        .some(dialog => dialog.getClientRects().length);
                    if (!this.finished && !choice.added && (choice.count || 0) < 3 &&
                        (choice.until || 0) <= Date.now() && !document.hidden && !busy) {
                        this.open();
                    }
                }, 1500);
            };
            if (document.readyState === "complete") schedule();
            else this.addListener(window, "load", schedule, { once: true });
        }
        this.registerCleanup(() => {
            clearTimeout(this.timer);
            this.link?.classList.add("d-none");
            this.close(false);
        });
    }

    updatePrompt() {
        const available = Boolean(this.manifest.installPrompt);
        this.add.hidden = !available;
        this.sheet.querySelector("summary").hidden = !available;
        this.sheet.querySelector("details").open = !available;
    }

    async install() {
        const prompt = this.manifest.installPrompt;
        if (!prompt) return;
        this.manifest.installPrompt = null;
        this.add.disabled = true;
        try {
            await prompt.prompt();
            const choice = await prompt.userChoice;
            if (choice?.outcome === "accepted") this.installed();
        } catch {
            // The browser can withdraw the prompt. Leave the manual steps open.
        } finally {
            this.add.disabled = false;
            this.updatePrompt();
            if (!this.sheet.hidden) this.dialog.focus();
        }
    }

    installed() {
        this.finished = true;
        this.manifest.installPrompt = null;
        remember({ added: true });
        if (this.sheet) {
            this.close();
            this.updatePrompt();
        }
    }

    snooze() {
        const choice = savedChoice();
        if (!choice.added) remember({ count: (choice.count || 0) + 1, until: Date.now() + fortnight });
        this.close();
    }

    open() {
        if (standalone() || !this.sheet.hidden) return;
        this.previous = this.link || document.activeElement;
        document.body.classList.add("pbme-install-open");
        this.sheet.hidden = false;
        this.dialog.scrollTop = 0;
        this.dialog.focus();
    }

    close(restore = true) {
        if (this.sheet.hidden) return;
        this.sheet.hidden = true;
        document.body.classList.remove("pbme-install-open");
        if (restore) this.previous?.focus();
    }

    onKey(ev) {
        if (ev.key === "Escape") {
            ev.preventDefault();
            this.snooze();
        } else if (ev.key === "Tab") {
            const items = [...this.dialog.querySelectorAll("button:enabled, summary")]
                .filter(item => item.getClientRects().length);
            const first = items[0], last = items[items.length - 1];
            if (ev.target === this.dialog || ev.target === (ev.shiftKey ? first : last)) {
                ev.preventDefault();
                (ev.shiftKey ? last : first).focus();
            }
        }
    }
}

registry.category("public.interactions").add("pb_me_portal_website.phone_app", EmployeePhoneApp);
