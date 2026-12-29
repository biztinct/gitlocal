/** @odoo-module ignore **/
// One classic script for the live frontend and the public, cached offline page.
// The latter has no translation service, session data or other bundles.
(() => {
    "use strict";
    const words = {
        "signal": ["No internet. Some things will not load.", "Không có mạng. Một số mục sẽ không tải được.", "Tidak ada internet. Beberapa bagian tidak dapat dimuat."],
        "retry": ["Try again", "Thử lại", "Coba lagi"],
        "in": ["Clock in", "Chấm công vào", "Absen masuk"],
        "out": ["Clock out", "Chấm công ra", "Absen pulang"],
        "since": ["Clocked in at %s", "Đã chấm công vào lúc %s", "Absen masuk pukul %s"],
        "waiting": ["Waiting to send", "Đang chờ gửi", "Menunggu pengiriman"],
        "saved": ["Saved on this phone. Open the app when you have signal to send it.", "Đã lưu trên điện thoại này. Hãy mở ứng dụng khi có mạng để gửi.", "Tersimpan di ponsel ini. Buka aplikasi saat ada sinyal untuk mengirimnya."],
        "full": ["Too many waiting. Find a signal first.", "Có quá nhiều lần chờ gửi. Hãy tìm nơi có sóng trước.", "Terlalu banyak yang menunggu. Cari sinyal dulu."],
        "unavailable": ["No internet. Try again when you have signal.", "Không có mạng. Hãy thử lại khi có sóng.", "Tidak ada internet. Coba lagi saat ada sinyal."],
        "sent_in": ["Sent: clock in at %s.", "Đã gửi giờ vào lúc %s.", "Terkirim: absen masuk pukul %s."],
        "sent_out": ["Sent: clock out at %s.", "Đã gửi giờ ra lúc %s.", "Terkirim: absen pulang pukul %s."],
        "at": ["Saved at %s", "Đã lưu lúc %s", "Disimpan pukul %s"],
        "shift": ["Next shift: %s", "Ca tiếp theo: %s", "Sif berikutnya: %s"],
        "leave": ["Annual leave left: %s days", "Phép năm còn lại: %s ngày", "Sisa cuti tahunan: %s hari"],
        "login": ["Sign in again to send your saved clock times.", "Đăng nhập lại để gửi giờ chấm công đã lưu.", "Masuk lagi untuk mengirim waktu absen yang tersimpan."],
        "tracking": ["Your company keeps the place of each punch. If you say no when your browser asks, the punch still goes through.", "Công ty lưu vị trí mỗi lần chấm công. Bạn vẫn có thể chấm công nếu từ chối chia sẻ vị trí.", "Perusahaan menyimpan lokasi setiap kali Anda absen. Jika Anda menolak permintaan lokasi, absen tetap dicatat."]
    };
    const HOME = "pbme.home";
    const ACCOUNT = "pbme.account";
    const WEEK = 7 * 86400000;
    const CAP = 4;
    const read = key => {
        try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
    };
    function store(key, value) {
        try {
            if (value === null) localStorage.removeItem(key);
            else localStorage.setItem(key, JSON.stringify(value));
            return true;
        } catch { return false; }
    }
    function clearHome() {
        store(HOME, null);
        store(ACCOUNT, null);
    }
    function savedHome(owner) {
        const home = read(HOME);
        if (!home || home.owner !== owner || !(Date.now() - home.saved >= 0 && Date.now() - home.saved <= WEEK)) {
            return null;
        }
        return home;
    }
    function saveHome(owner, data) {
        // Never serialize the page, the full Home response or a clock response.
        store(HOME, { owner, saved: Date.now(), first: data.first, state: data.state, since: Number(data.since) || 0,
            shiftDay: data.shiftDay, shiftHours: data.shiftHours, annual: data.annual });
    }
    function id() {
        if (globalThis.crypto?.randomUUID) return crypto.randomUUID();
        const bytes = new Uint8Array(16);
        if (globalThis.crypto?.getRandomValues) crypto.getRandomValues(bytes);
        else return Date.now() + "-" + Math.random().toString(36).slice(2);
        return Array.from(bytes, n => n.toString(16).padStart(2, "0")).join("");
    }
    function locate(tracking) {
        if (!tracking || !navigator.geolocation) return Promise.resolve({});
        return new Promise(resolve => {
            const timer = setTimeout(() => resolve({}), 4000);
            function finish(coords) {
                clearTimeout(timer);
                resolve(coords || {});
            }
            try {
                navigator.geolocation.getCurrentPosition(
                    p => finish({ lat: p.coords.latitude, lng: p.coords.longitude }), () => finish(),
                    { enableHighAccuracy: true, timeout: 4000, maximumAge: 0 });
            } catch { finish(); }
        });
    }
    function start() {
        const shell = document.querySelector("#wrapwrap[data-pbme-shell]");
        const fallback = document.body.hasAttribute("data-pbme-offline");
        const login = Number(document.querySelector("[data-pbme-user]")?.dataset.pbmeUser);
        try {
            if (/(^|;\s*)pbme_clear_home=1(?:;|$)/.test(document.cookie)) {
                clearHome();
                document.cookie = "pbme_clear_home=; Path=/; Max-Age=0; SameSite=Lax";
            }
        } catch { clearHome(); }
        if (login && read(ACCOUNT)?.owner !== login) clearHome();
        document.addEventListener("click", event => {
            const link = event.target.closest?.("a[href]");
            if (link && new URL(link.href, location.href).pathname.endsWith("/web/session/logout")) clearHome();
        }, true);
        if (!shell && !fallback) return;

        const account = read(ACCOUNT);
        const owner = fallback ? account?.owner : login;
        const locale = (fallback ? account?.lang || navigator.language : document.documentElement.lang || navigator.language)
            .replace("_", "-");
        const lang = ({ vi: 1, id: 2 })[locale.split("-")[0]] || 0;
        const text = (key, value) => words[key][lang].replace("%s", () => value);
        const time = ms => {
            const date = new Date(ms);
            const hour = date.getHours();
            if (lang) {
                const separator = lang === 2 ? "." : ":";
                return [hour, date.getMinutes()].map(n => String(n).padStart(2, "0")).join(separator);
            }
            return `${String(hour % 12 || 12).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")} ${hour < 12 ? "AM" : "PM"}`;
        };
        const show = (selector, value) => {
            const node = document.querySelector(selector);
            if (node) {
                node.textContent = value || "";
                node.hidden = !value;
            }
        };
        const announce = message => show("#pbme-clock-result", message);
        const key = "pbme.punch.queue." + owner;
        const flash = key + ".result";
        const queue = () => {
            const entries = read(key);
            return Array.isArray(entries) ? entries : [];
        };
        const own = () => owner && read(ACCOUNT)?.owner === owner;
        const data = shell?.querySelector("[data-pbme-home]")?.dataset;
        const forms = Array.from(document.querySelectorAll("form[data-pbew-home-form], form[data-pbew-clock-form]"));
        let tracking = forms.length ? forms[0].dataset.tracking === "1" : Boolean(account?.tracking);
        let writable = false;
        if (owner && shell) {
            writable = store(ACCOUNT, { owner, app: shell.dataset.pbmeApp || account?.app, lang: locale, tracking });
            if (data && writable) saveHome(owner, data);
        } else if (owner && fallback) {
            writable = store(ACCOUNT, account);
        }
        let home = savedHome(owner);
        let state = data?.state || (forms.length ? forms[0].elements.action.value === "in" ? "out" : "in" : home?.state);
        let since = Number(data?.since || forms[0]?.closest("[data-pbew-live]")?.dataset.sinceMs || home?.since);
        if (fallback && !home && own()) {
            // A recent tap can outlive the seven-day Home snapshot.
            const last = queue().slice(-1)[0];
            if (last && Date.now() - last.captured_ms <= 86400000) state = last.action;
        }
        if (!data && forms.length && home && writable) store(HOME, { ...home, state, since });
        let offline = fallback || navigator.onLine === false;
        let busy = false, sending = false, signedOut = false;
        const cards = [];

        function forgetSession() {
            signedOut = true;
            writable = false;
            state = null;
            if (fallback) {
                document.querySelector("#saved").hidden = true;
                document.querySelector("#clock").hidden = true;
            }
            announce(text("login"));
            render();
        }

        function card(container, original) {
            const panel = document.createElement("div");
            panel.className = "pbme-queued-clock";
            const status = document.createElement("p");
            const waiting = document.createElement("div");
            waiting.className = "pbme-waiting";
            const button = document.createElement("button");
            button.type = "button";
            button.addEventListener("click", () => enqueue(Date.now()));
            panel.append(status, waiting, button);
            if (fallback && tracking) {
                const note = document.createElement("p");
                note.textContent = text("tracking");
                panel.append(note);
            }
            container.append(panel);
            cards.push({ panel, original, status, waiting, button });
        }
        if (fallback) {
            document.documentElement.lang = locale;
            document.title = account?.app || text("signal");
            show("#brand", account?.app);
            show("#retry", text("retry"));
            document.querySelector("#retry").addEventListener("click", () => location.reload());
            if (home) {
                document.querySelector("#saved").hidden = false;
                show("#first", home.first);
                show("#saved-at", text("at", time(home.saved)));
                if (home.shiftDay && home.shiftHours) {
                    const day = new Date(home.shiftDay + "T12:00:00").toLocaleDateString(locale,
                        { weekday: "short", day: "numeric", month: "short" });
                    show("#shift", text("shift", day + " · " + home.shiftHours));
                }
                if (home.annual != null) show("#annual", text("leave", Number(home.annual).toLocaleString(locale)));
            }
            if (state || !writable) {
                const clock = document.querySelector("#clock");
                clock.hidden = false;
                card(clock);
            }
        } else {
            for (const form of forms) {
                const panel = form.closest(".pbme-phone-clock, .pbme-clock, .pbew-clock");
                if (panel) card(panel, form);
            }
            try {
                const notice = sessionStorage.getItem(flash);
                sessionStorage.removeItem(flash);
                if (notice) announce(notice);
            } catch { /* A private tab may have no session storage. */ }
        }
        function render() {
            show("#pbme-signal", offline && text("signal"));
            const pending = own() ? queue() : [];
            const last = pending[pending.length - 1];
            const current = last?.action || state;
            const action = current === "in" ? "out" : "in";
            for (const { panel, original, status, waiting, button } of cards) {
                const visible = fallback || offline || signedOut || pending.length > 0;
                panel.hidden = !visible;
                original?.classList.toggle("pbme-clock-replaced", visible);
                original?.closest("[data-pbew-live]")?.classList.toggle("pbme-queued", visible);
                status.hidden = current !== "in" || !(last || since);
                status.textContent = status.hidden ? "" : text("since", time(last?.captured_ms || since));
                waiting.hidden = !last;
                waiting.textContent = last ? text("waiting") + " · " + pending.map(p => time(p.captured_ms)).join(", ") : "";
                const unavailable = signedOut || !writable || !own() || !current;
                const full = pending.length >= CAP;
                button.disabled = unavailable || full || busy;
                button.dataset.action = action;
                button.textContent = text(signedOut ? "login" : unavailable ? "unavailable" : full ? "full" : action);
            }
        }
        async function enqueue(captured_ms) {
            if (busy || !writable || !own() || !state) return;
            const entries = queue();
            if (entries.length >= CAP) return;
            const current = entries.length ? entries[entries.length - 1].action : state;
            const entry = { uid: id(), action: current === "in" ? "out" : "in", captured_ms, lat: null, lng: null };
            // Persist before asking for location. Closing the app at the prompt
            // must not lose the tap, and a late callback must not revive it.
            writable = store(key, [...entries, entry]);
            announce(text(writable ? "saved" : "unavailable"));
            busy = writable;
            render();
            if (!writable) return;
            const place = await locate(tracking);
            if (own() && place.lat != null) {
                const latest = queue();
                const saved = latest.find(p => p.uid === entry.uid);
                if (saved) {
                    Object.assign(saved, place);
                    store(key, latest);
                }
            }
            busy = false;
            render();
            if (navigator.onLine !== false) replay();
        }
        async function replay() {
            if (signedOut || sending || busy || !own() || navigator.onLine === false) return;
            const batch = queue();
            if (!batch.length) return;
            sending = true;
            try {
                const response = await fetch("/my/work/clock/offline", {
                    method: "POST", credentials: "same-origin", cache: "no-store", redirect: "manual",
                    signal: globalThis.AbortSignal?.timeout?.(15000),
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ jsonrpc: "2.0", method: "call", id: null,
                        params: { punches: batch, owner, page_lang: locale } }),
                });
                if (!own()) return;
                offline = false;
                if (response.status === 401 || response.type === "opaqueredirect" || response.redirected ||
                    (response.status >= 300 && response.status < 400)) {
                    announce(text("login"));
                    return;
                }
                if (!response.ok) return;
                const { result, error } = await response.json();
                if (!own()) return;
                if (result?.signed_out) {
                    clearHome();
                    return forgetSession();
                }
                if (error) {
                    announce(text("login"));
                    return;
                }
                if (!Array.isArray(result?.results)) {
                    if (result?.message) announce(result.message);
                    return;
                }
                const answers = new Map(result.results.map(r => [r.uid, r]));
                const messages = [];
                // Re-read after the request. Another tab may have added a tap or
                // already reported this batch. Never remove an unanswered uid.
                const remaining = queue().filter(p => {
                    const answer = answers.get(p.uid);
                    if (!answer || !["done", "expired", "skipped", "conflict"].includes(answer.result)) return true;
                    messages.push(answer.result === "done" ? text("sent_" + p.action, time(p.captured_ms)) :
                        text(p.action) + ", " + time(p.captured_ms) + ": " + answer.message);
                    return false;
                });
                if (!store(key, remaining.length ? remaining : null)) return;
                if (result.clock) {
                    state = result.clock.enabled ? result.clock.state : null;
                    since = result.clock.since_ms || 0;
                    tracking = Boolean(result.clock.tracking);
                    home = savedHome(owner);
                    if (home) store(HOME, { ...home, state, since });
                    store(ACCOUNT, { ...read(ACCOUNT), tracking });
                    if (fallback && !state) document.querySelector("#clock").hidden = true;
                }
                if (messages.length) {
                    const message = messages.join("\n");
                    announce(message);
                    // Refresh the live timer and the guarded attendance id together.
                    if (forms.length && !remaining.length && !busy) {
                        try {
                            sessionStorage.setItem(flash, message);
                            location.reload();
                        } catch { /* Keep the result visible. */ }
                    }
                }
            } catch {
                offline = true;
            } finally {
                sending = false;
                render();
            }
        }
        async function check() {
            if (navigator.onLine === false) return false;
            try {
                // A connected Wi-Fi network may have no internet. Probe a public
                // asset without extending the sign-in or caching any response.
                const r = await fetch("/pb_me_portal_website/static/src/worker/offline.html", {
                    method: "HEAD", cache: "no-store", credentials: "omit", redirect: "error",
                    signal: globalThis.AbortSignal?.timeout?.(3000),
                });
                return r.ok;
            } catch { return false; }
        }
        async function reconnect() {
            if (own() && queue().length && navigator.onLine !== false) return replay();
            offline = !(await check());
            render();
        }
        document.addEventListener("pbme-clock-tap", async event => {
            event.preventDefault();
            if (busy) return;
            const captured = Date.now();
            busy = true;
            const online = await check();
            busy = false;
            if (signedOut || (writable && !own())) return forgetSession();
            if (online && !queue().length) return event.detail.resume();
            offline = !online;
            render();
            await enqueue(captured);
        });
        window.addEventListener("offline", () => { offline = true; render(); });
        window.addEventListener("online", reconnect);
        window.addEventListener("storage", event => {
            if (event.key === ACCOUNT && writable && !own()) {
                // Don't reload a stale signed-in page while logout is still in flight.
                forgetSession();
            }
            if (event.key === key) render();
        });
        window.addEventListener("pageshow", event => {
            if (event.persisted && owner && !own()) location.reload();
        });
        window.setInterval(() => {
            if (own() && queue().length) replay();
            else if (!document.hidden) reconnect();
        }, 60000);
        render();
        if (navigator.onLine !== false) reconnect();
    }

    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start, { once: true });
    else start();
})();
