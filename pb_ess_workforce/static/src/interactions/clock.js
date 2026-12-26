import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";

/**
 * TIERS T3b — clock in / out from My Payobook.
 *
 * Both pages work without this file: the round button (Clock page) and the
 * home card's button are plain form POSTs, and the server draws the elapsed
 * time as it was when the page was made. This file adds what a good clock app
 * does, and holds no words (every word is in the QWeb templates):
 *
 *  - the live timer: the hours, minutes and seconds count up from the clock-in
 *    (`data-since-ms`), corrected for the gap between this device's clock and
 *    the server's (`data-server-now-ms`), and today's total with it;
 *  - the press: the ring starts closing the moment the button is pressed, and
 *    a second press is ignored (the server also checks the requested action
 *    against the displayed attendance session);
 *  - the location: only when the company keeps it (`data-tracking="1"`), the
 *    browser is asked ONCE; the punch never waits more than 4 seconds and goes
 *    through without coordinates when the person says no;
 *  - the re-sync: back on a tab after a while, the state is asked again and
 *    the page reloads only if it changed (clocked out on another device).
 */
const GEO_TIMEOUT_MS = 4000;
const RESYNC_AFTER_MS = 60 * 1000;

function splitMinutes(total) {
    const minutes = Math.max(0, Math.floor(total));
    return [Math.floor(minutes / 60), minutes % 60, Math.max(0, Math.floor(total * 60)) % 60];
}

export class PbEwClockLive extends Interaction {
    static selector = "[data-pbew-live]";

    setup() {
        const data = this.el.dataset;
        this.state = data.state || "out";
        this.sinceMs = Number(data.sinceMs) || 0;
        this.todayClosed = Number(data.todayClosed) || 0;
        this.sinceToday = data.sinceToday === "1";
        // server time minus device time, so a phone whose clock is wrong
        // still counts from the real clock-in
        const serverNow = Number(data.serverNowMs) || 0;
        this.skew = serverNow ? serverNow - Date.now() : 0;
        this.hiddenAt = 0;
        // Share the week card's clock and resync request with its phone view.
        this.phone = this.el.closest(".pbme-home")?.querySelector(".pbme-phone-clock");
        if (this.phone) {
            const timeZone = this.phone.dataset.zone || "UTC";
            const locale = document.documentElement.lang.replace("_", "-") || undefined;
            const dateOptions = { timeZone, weekday: "long", day: "numeric", month: "long" };
            const timeOptions = { timeZone, hour: "numeric", minute: "2-digit" };
            try {
                this.day = new Intl.DateTimeFormat(locale, dateOptions);
                this.time = new Intl.DateTimeFormat(locale, timeOptions);
            } catch {
                // Some older phones lack newer zone aliases. Keep the timer usable.
                this.day = new Intl.DateTimeFormat(undefined, { ...dateOptions, timeZone: undefined });
                this.time = new Intl.DateTimeFormat(undefined, { ...timeOptions, timeZone: undefined });
            }
            this.dayStart = Number(this.phone.dataset.dayStart);
            this.openStart = this.sinceMs || serverNow - Number(this.phone.dataset.openSeconds) * 1000;
        }
    }

    start() {
        if (this.phone || (this.state === "in" && this.sinceMs)) {
            this.tick();
            const every = window.setInterval(() => this.tick(), 1000);
            this.registerCleanup(() => window.clearInterval(every));
        }
        this.addListener(document, "visibilitychange", this.onVisibility);
    }

    elapsedMinutes() {
        return (Date.now() + this.skew - this.sinceMs) / 60000;
    }

    paint(prefix, total) {
        const [h, m, s] = splitMinutes(total);
        const hEl = this.el.querySelector(`[data-${prefix}-h]`);
        const mEl = this.el.querySelector(`[data-${prefix}-m]`);
        const sEl = this.el.querySelector(`[data-${prefix}-s]`);
        const wrap = this.el.querySelector(`[data-${prefix}-hwrap]`);
        if (hEl) {
            hEl.textContent = String(h);
        }
        if (mEl) {
            mEl.textContent = String(m);
        }
        if (sEl) {
            sEl.textContent = String(s).padStart(2, "0");
        }
        if (wrap) {
            wrap.classList.toggle("d-none", h === 0);
        }
    }

    tick() {
        if (this.phone) {
            const now = Date.now() + this.skew;
            const date = this.day.format(now);
            if (date !== this.lastDate) {
                this.phone.querySelector("[data-pbew-date]").textContent = date;
                if (this.lastDate) {
                    this.dayStart = now;
                    this.todayClosed = 0;
                }
                this.lastDate = date;
            }
            if (this.state === "out") {
                const clock = this.phone.querySelector("[data-pbew-now]");
                const time = this.time.format(now);
                if (clock.textContent !== time) clock.textContent = time;
                return;
            }
            const seconds = this.todayClosed * 60 + Math.max(0,
                Math.floor((now - Math.max(this.openStart, this.dayStart || 0)) / 1000));
            this.phone.querySelector("[data-pbew-worked]").textContent =
                [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
                    .map(value => String(value).padStart(2, "0")).join(":");
        }
        const live = this.elapsedMinutes();
        this.paint("pbew", live);
        if (this.sinceToday) {
            this.paint("pbew-today", this.todayClosed + live);
        }
    }

    onVisibility() {
        if (document.visibilityState === "hidden") {
            this.hiddenAt = Date.now();
            return;
        }
        if (this.phone || (this.state === "in" && this.sinceMs)) {
            this.tick();
        }
        if (!this.hiddenAt || Date.now() - this.hiddenAt < RESYNC_AFTER_MS) {
            return;
        }
        this.hiddenAt = 0;
        this.waitFor(rpc("/my/work/clock/state", {})).then((res) => {
            if (res && res.state && (res.state !== this.state || Number(res.since_ms) !== this.sinceMs)) {
                window.location.reload();
            } else if (res && res.server_now_ms) {
                this.skew = res.server_now_ms - Date.now();
                if (this.phone && res.day_start_ms) {
                    this.dayStart = res.day_start_ms;
                    this.todayClosed = res.today_closed_minutes || 0;
                }
                if (this.phone || this.state === "in") this.tick();
            }
        }).catch(() => {});
    }
}

export class PbEwClockForm extends Interaction {
    static selector = "form[data-pbew-clock-form], form[data-pbew-home-form]";
    dynamicContent = {
        _root: { "t-on-submit": this.onSubmit },
    };

    setup() {
        this.sent = false;
        this.sheet = this.el.querySelector(".pbme-confirm-backdrop");
    }

    start() {
        if (this.sheet) {
            this.ask = this.el.querySelector("[data-pbew-ask]");
            this.ask.setAttribute("aria-haspopup", "dialog");
            this.cancel = this.sheet.querySelector("[data-pbew-cancel]");
            this.confirm = this.sheet.querySelector("[data-pbew-confirm]");
            this.addListener(this.cancel, "click", () => this.closeSheet());
            this.addListener(this.sheet, "click", (ev) => {
                if (ev.target === this.sheet) this.closeSheet();
            });
            this.addListener(this.sheet, "keydown", (ev) => {
                if (ev.key === "Escape") {
                    ev.preventDefault();
                    this.closeSheet();
                } else if (ev.key === "Tab") {
                    ev.preventDefault();
                    (ev.target === this.cancel ? this.confirm : this.cancel).focus();
                }
            });
            this.addListener(document, "focusin", (ev) => {
                if (!this.sheet.hidden && !this.sheet.contains(ev.target)) this.cancel.focus();
            });
            this.addListener(window, "resize", () => {
                if (window.innerWidth >= 768) this.closeSheet(false);
            });
            this.registerCleanup(() => this.closeSheet(false));
        }
        // the one-off `done` key is dropped from the address bar once shown,
        // so a reload does not say "You are clocked in" again
        const url = new URL(window.location.href);
        if (url.searchParams.has("done")) {
            url.searchParams.delete("done");
            window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
        }
    }

    closeSheet(restoreFocus = true) {
        if (this.sheet.hidden) return;
        this.sheet.hidden = true;
        this.el.appendChild(this.sheet);
        document.body.classList.remove("pbme-confirm-open");
        this.ask.disabled = false;
        if (restoreFocus) this.ask.focus();
    }

    field(name) {
        return this.el.querySelector(`input[name="${name}"]`);
    }

    onSubmit(ev) {
        if (this.sent) {
            ev.preventDefault();
            return;
        }
        // The first submit works directly without JS. With JS only the
        // confirmation button can submit while the sheet is open.
        if (this.sheet && this.sheet.hidden) {
            ev.preventDefault();
            // Escape the home layout's containing block. The submit button
            // stays associated with this form through its form attribute.
            document.body.appendChild(this.sheet);
            document.body.classList.add("pbme-confirm-open");
            this.sheet.hidden = false;
            this.ask.disabled = true;
            this.cancel.focus();
            return;
        }
        // Once confirmed, don't offer cancellation while waiting for location.
        if (this.sheet) this.closeSheet();
        // The website can take over if the connection just dropped. On a
        // working connection keep the original CSRF form and its redirect.
        if (this.el.closest("#wrapwrap[data-pbme-shell]")) {
            const tap = new CustomEvent("pbme-clock-tap", { bubbles: true, cancelable: true,
                detail: { resume: () => this.sendOnline() } });
            if (!this.el.dispatchEvent(tap)) {
                ev.preventDefault();
                return;
            }
        }
        this.sendOnline(ev);
    }

    sendOnline(ev) {
        const button = this.ask || this.el.querySelector("button[type=submit]");
        if (button) {
            button.classList.add("is-pressing");
        }
        const wantsPlace = this.el.dataset.tracking === "1" && "geolocation" in navigator;
        const lat = this.field("lat");
        if (!wantsPlace || !lat || lat.value) {
            this.sent = true;
            if (!ev) this.el.submit();
            return;
        }
        // ask for the place once, never longer than GEO_TIMEOUT_MS, and send
        // either way
        ev?.preventDefault();
        this.sent = true;
        let done = false;
        const send = () => {
            if (done) {
                return;
            }
            done = true;
            this.el.submit();
        };
        const timer = window.setTimeout(send, GEO_TIMEOUT_MS + 250);
        try {
            navigator.geolocation.getCurrentPosition(
                (pos) => {
                    window.clearTimeout(timer);
                    lat.value = String(pos.coords.latitude);
                    const lng = this.field("lng");
                    const acc = this.field("accuracy");
                    if (lng) {
                        lng.value = String(pos.coords.longitude);
                    }
                    if (acc) {
                        acc.value = String(Math.round(pos.coords.accuracy || 0));
                    }
                    send();
                },
                () => {
                    window.clearTimeout(timer);
                    send();
                },
                { enableHighAccuracy: true, timeout: GEO_TIMEOUT_MS, maximumAge: 0 }
            );
        } catch {
            window.clearTimeout(timer);
            send();
        }
    }
}

registry.category("public.interactions").add("pb_ess_workforce.clock_live", PbEwClockLive);
registry.category("public.interactions").add("pb_ess_workforce.clock_form", PbEwClockForm);
