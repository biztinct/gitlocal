import { useUpdates } from "@pb_huddle/app/updates";
import { ConversationView } from "@pb_huddle/app/conversation";
import { VoicePlayer } from "@pb_huddle/app/voice";
import { memoryKinds } from "@pb_huddle/app/memory";
import { onMounted, onWillUnmount, useRef, useState, useEffect } from "@odoo/owl";
import { session } from "@web/session";
import { rpc } from "@web/core/network/rpc";
import { _t } from "@web/core/l10n/translation";

const COLOURS = ["#5A4BB0", "#2563EB", "#2E7D4F", "#B45309", "#DC2668", "#0F766E", "#7C3AED", "#475569"];
const call = (method, args = {}) => rpc("/huddle/api", { method, args }, { silent: true });
const readSaved = (key, fallback) => {
    try {
        return JSON.parse(localStorage.getItem(key)) ?? fallback;
    } catch {
        return fallback;
    }
};
const save = (key, value) => {
    try {
        localStorage.setItem(key, JSON.stringify(value));
    } catch {
        /* Storage is optional. */
    }
};

export class HuddleRoot extends ConversationView {
    static template = "pb_huddle.Root";
    static components = { VoicePlayer };
    static props = { shell: { type: String, optional: true }, pageUserId: { type: Number, optional: true }, "*": true };
    setup() {
        this.root = useRef("root");
        this.thread = useRef("thread");
        this.input = useRef("input");
        this.fileInput = useRef("file");
        this.s = useState({
            phase: "loading",
            room: null,
            me: null,
            members: [],
            messages: [],
            boot: {},
            place: "chat",
            sheet: "",
            draft: "",
            files: [], docProgress:{}, docPeople:null, lookingAgain:null, docReview:null, docPassage:null, docNotice:"", docId:null,
            locked: false,
            reply: null,
            edit: null,
            selected: null,
            form: {},
            invite: null,
            menu: null,
            error: "",
            offline: !navigator.onLine,
            pending: [],
            cursor: 0,
            width: document.documentElement.clientWidth,
            earlier: false,
            atEnd: true,
            older: false,
            clock: null,
            joined: false,
            fresh: false,
            busy: false,
            install: false, alertCard:false, alertEnabled:false, alertBusy:false, alertNotice:"",
        });
        this.initMemory();
        this.initVoice();
        useEffect((count)=>{
            if (this.props.shell!=="page" || !this.installed) return;
            if (count) navigator.setAppBadge?.(count)?.catch(()=>{});
            else navigator.clearAppBadge?.()?.catch(()=>{});
        },()=>[this.s.phase==="ready" ? this.s.alerts.filter(a=>!a.opened).length : 0]);
        this._t = _t;
        this.tabs = [
            ["chat", "chat", _t("Chat")],
            ["today", "sun", _t("Today")],
            ["ask", "spark", _t("Ask")],
            ["calendar", "cal", _t("Calendar")],
            ["brief", "book", _t("Brief")],
        ];
        this.sideTabs = [
            this.tabs[0],
            this.tabs[1],
            ["plan", "target", _t("Plan")],
            ["tasks", "tasks", _t("Tasks")],
            this.tabs[3],
            ["decisions", "flag", _t("Decisions")],
            ["vision", "target", _t("Vision and strategy")],
            ["minutes", "file", _t("Minutes")],
            ["files", "layers", _t("Files")],
            this.tabs[2],
        ];
        this.tabletTabs = this.sideTabs.map(tab => tab[0] === "plan" ? this.tabs[4] : tab);
        this.s.expandedRuns = {};
        this.examples = [
            _t("Pricing page draft is done"),
            _t("I’ll call the bank by Friday"),
            _t("Should we move the pilot to January?"),
        ];
        if (document.cookie.split("; ").includes("pb_huddle_signed_out=1")) {
            for (const key of Object.keys(localStorage)) {
                if (key.startsWith("pb.huddle.")) localStorage.removeItem(key);
            }
            document.cookie = "pb_huddle_signed_out=; Max-Age=0; Path=/; SameSite=Lax";
        }
        this.uid = this.props.pageUserId || session.uid;
        this.prefix = "pb.huddle." + this.uid + ".";
        this.onNotice = data => {
            if (this.authorized && data.room === this.s.room?.id && data.member === this.s.me?.id) {
                this.s.liveNotice = data;
                clearTimeout(this.liveNoticeTimer);
                this.liveNoticeTimer = setTimeout(()=>this.s.liveNotice=null,8000);
            }
        };
        useUpdates(this);
        this.onAlert = () => this.refreshAccess();
        this.onNet = async () => { await this.refreshAccess(); if (this.s.sheet?.startsWith("doc")) await this.refreshDocument(); };
        this.onOffline = () => {
            this.clearDrafts();
            this.s.pulse = {};
            this.s.docReview = null;
            this.s.docPassage = null;
            if (this.s.sheet==="docInfo") this.close();
            this.s.questions=[];
            this.s.fileMatches=null;
            this.s.offline = true;
            this.authorized = false;
        };
        this.onVisible = () => {
            if (!document.hidden) this.refreshAccess();
        };
        this.onFileProgress = (p) => {
            if (this.authorized && !this.s.offline && this.s.room?.id === p.room) {
                this.s.docProgress[p.doc] = {number:p.number, total:p.total, lookingAgain:p.looking_again};
            }
        };
        this.onPoke = (payload) => {
            if (payload.room === this.s.room?.id && !document.hidden) this.sync();
        };
        this.appleInstall = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
            (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
        this.installed = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
        this.installKey = "pb.huddle.install.dismissed";
        this.s.install = this.appleInstall && !this.installed && !readSaved(this.installKey, false);
        this.onInstall = (event) => {
            event.preventDefault();
            this.installPrompt = event;
            this.s.install = !this.installed && !readSaved(this.installKey, false);
        };
        this.onActivity = () => {
            if (Date.now() - (this.lastAlive || 0) < 60000 || !navigator.onLine) return;
            this.lastAlive = Date.now();
            rpc("/web/session/alive", {}, { silent: true }).catch((e) => this.handle(e, true));
        };
        this.onKeyboard = () => {
            this.fitComposer();
            this.s.keyboard =
                this.phone &&
                this.s.place === "chat" &&
                document.activeElement === this.input.el &&
                window.visualViewport?.height < window.innerHeight - 100;
        };
        this.onKey = (e) => {
            if (e.key === "Escape") {
                if (!this.s.sheet) this.s.highlight = null;
                this.close();
            }
        };
        useEffect(() => {
            if (!this.meeting || this.s.place !== "chat") return;
            this.s.meetingNow = Date.now();
            const timer = setInterval(() => this.s.meetingNow = Date.now(), 1000);
            return () => clearInterval(timer);
        }, () => [this.meeting?.id, this.s.place]);
        // Include restored drafts, edits, mentions and changes in wrapping width.
        useEffect(() => this.fitComposer(), () => [this.input.el, this.s.draft, this.s.width]);
        onMounted(() => {
            this.resize = new ResizeObserver(([entry]) => {
                this.s.width = entry.contentRect.width;
                if (!this.desktop && this.s.place === "plan") this.go("brief");
                else if (this.desktop && this.s.place === "brief" && this.s.briefTab === "plan") this.go("plan");
            });
            this.resize.observe(this.root.el);
            window.visualViewport?.addEventListener("resize", this.onKeyboard);
            window.addEventListener("hashchange", this.onAlert);
            window.addEventListener("online", this.onNet);
            window.addEventListener("offline", this.onOffline);
            window.addEventListener("beforeinstallprompt", this.onInstall);
            document.addEventListener("visibilitychange", this.onVisible);
            document.addEventListener("keydown", this.onKey);
            this.root.el.addEventListener("pointerdown", this.onActivity);
            this.root.el.addEventListener("keydown", this.onActivity);
            this.bus = this.env.services.bus_service;
            this.bus?.subscribe("pb_huddle/notice", this.onNotice);
            this.bus?.subscribe("pb_huddle/poke", this.onPoke);
            this.bus?.subscribe("pb_huddle/file_progress", this.onFileProgress);
            this.bus?.start?.().catch(() => {});
            this.poll = setInterval(() => {
                if (document.hidden || !navigator.onLine) return;
                this.seen();
                if (!this.authorized) this.refreshAccess();
                else if (!this.bus?.isActive || Date.now() - (this.lastSync || 0) >= 19000) this.sync();
            }, 5000);
            this.refreshAccess();
        });
        onWillUnmount(() => {
            window.visualViewport?.removeEventListener("resize", this.onKeyboard);
            this.dead = true;
            this.discardVoice();
            this.resize?.disconnect();
            clearInterval(this.poll);
            clearTimeout(this.longPress);
            clearTimeout(this.liveNoticeTimer);
            this.bus?.unsubscribe("pb_huddle/notice", this.onNotice);
            this.bus?.unsubscribe("pb_huddle/poke", this.onPoke);
            this.bus?.unsubscribe("pb_huddle/file_progress", this.onFileProgress);
            window.removeEventListener("hashchange", this.onAlert);
            window.removeEventListener("online", this.onNet);
            window.removeEventListener("offline", this.onOffline);
            window.removeEventListener("beforeinstallprompt", this.onInstall);
            document.removeEventListener("visibilitychange", this.onVisible);
            document.removeEventListener("keydown", this.onKey);
            this.root.el?.removeEventListener("pointerdown", this.onActivity);
            this.root.el?.removeEventListener("keydown", this.onActivity);
        });
        useEffect(() => {
            const now = Date.now();
            this.s.voiceNow = now;
            const deadlines = this.s.messages.filter(m => m.expires_at).map(m =>
                new Date(m.expires_at.replace(" ", "T") + "Z").getTime()).filter(n => n > now);
            if (deadlines.length) {
                const timer = setTimeout(() => { this.s.voiceNow = Date.now(); }, Math.min(...deadlines) - now + 1);
                return () => clearTimeout(timer);
            }
        }, () => [this.s.messages, this.s.messages.map(m => m.expires_at || "").join(","), this.s.messages.filter(
            m => m.expires_at && new Date(m.expires_at.replace(" ", "T") + "Z").getTime() > this.s.voiceNow).length]);
        useEffect(
            () => {
                if (this.s.atEnd && this.thread.el) this.thread.el.scrollTop = this.thread.el.scrollHeight;
            },
            () => [this.s.messages.length, this.s.pending.length, this.s.place, this.s.phase],
        );
    }
    get phone() {
        return this.s.width < 640;
    }
    get desktop() {
        return this.s.width >= 1024;
    }
    get admin() {
        return this.s.me?.role === "admin";
    }
    get people() {
        return this.s.members.filter((m) => m.active);
    }
    key(name, room = this.s.room?.id) {
        return this.prefix + room + "." + name;
    }
    colour(person) {
        return COLOURS[person?.colour || 0];
    }
    person(id) {
        return this.s.members.find((p) => p.id === id);
    }
    who(id) {
        return id === this.s.me?.id ? _t("You") : this.person(id)?.name || _t("Former member");
    }
    dateTime(stamp, options) {
        return stamp
            ? new Intl.DateTimeFormat(undefined, options).format(new Date(stamp.replace(" ", "T") + "Z"))
            : "";
    }
    dayName(stamp) {
        const date = new Date(stamp.replace(" ", "T") + "Z");
        const options = { timeZone: this.s.room.tz, year: "numeric", month: "numeric", day: "numeric" };
        const format = new Intl.DateTimeFormat(undefined, options);
        const now = new Date();
        if (format.format(date) === format.format(now)) return _t("Today");
        now.setDate(now.getDate() - 1);
        if (format.format(date) === format.format(now)) return _t("Yesterday");
        return this.dateTime(stamp, {
            weekday: "short",
            day: "numeric",
            month: "short",
            timeZone: this.s.room.tz,
        });
    }
    threadPull(e) {
        this.pullY = this.thread.el.scrollTop < 2 ? e.touches[0].clientY : null;
    }
    threadRelease(e) {
        if (this.pullY !== null && e.changedTouches[0].clientY - this.pullY > 70) this.earlier();
        this.pullY = null;
    }
    cancelPress() {
        clearTimeout(this.longPress);
    }
    open(sheet) {
        this.s.sheet = sheet;
        this.s.error = "";
        this.s.form = {};
        this.s.menu = null;
    }
    close() {
        this.s.docReview = null;
        this.s.docPassage = null;
        this.s.docId = null;
        this.s.sheet = "";
        this.s.menu = null;
        this.s.error = "";
    }
    go(place) {
        if (this.s.place === "chat" && place !== "chat" && this.authorized) {
            this.seenAt = 0;
            this.act("seen", {visible:false});
        }
        if (place !== this.s.place && this.take) this.discardVoice();
        this.close();
        this.clearDrafts();
        this.s.highlight = null;
        this.s.briefTab = "plan";
        this.s.place = place;
        this.s.atEnd = true;
        if (place === "chat") this.seen();
        if (["brief","minutes"].includes(place) && this.authorized && !this.s.offline) this.refreshMinutes();
    }
    async act(method, args = {}) {
        if (!this.authorized || !navigator.onLine) {
            this.s.error = _t("Needs a connection");
            return;
        }
        try {
            const roomId = this.s.room.id;
            const result = await call(method, { room_id: roomId, ...args });
            if (this.authorized && this.s.room?.id === roomId) return result;
        } catch (e) {
            this.handle(e);
        }
    }
    handle(e, silent = false) {
        if (e?.data?.name === "odoo.http.SessionExpiredException") {
            this.authorized = false;
            location.assign("/web/login?redirect=" + encodeURIComponent("/huddle" + location.search + location.hash));
            return;
        }
        if (e?.data?.name === "odoo.exceptions.AccessError") {
            this.refreshAccess();
            return;
        }
        if (!silent)
            this.s.error =
                e?.data?.name === "odoo.exceptions.UserError"
                    ? e.data.message
                    : _t("Couldn’t finish. Try again.");
    }
    clearRoom(id) {
        for (const key of Object.keys(localStorage))
            if (key.startsWith(this.prefix + id + ".")) localStorage.removeItem(key);
    }
    async refreshAccess(preferredRoom = null) {
        if (this.checking) return;
        this.checking = true;
        const requested = this.props.shell === "page" && Number(new URL(location.href).searchParams.get("room"));
        const previous = (Number.isInteger(preferredRoom) && preferredRoom) || requested || this.s.room?.id || readSaved(this.prefix + "last", null);
        try {
            if (!navigator.onLine) {
                const snapshot = readSaved(this.key("saved", previous), null);
                if (snapshot && this.uid) this.applyState(snapshot, false);
                else this.s.phase = "offline";
                this.s.offline = true;
                return;
            }
            const boot = await call("boot",{tz:Intl.DateTimeFormat().resolvedOptions().timeZone});
            if (this.dead) return;
            if (this.uid && this.uid !== boot.uid) {
                for (const key of Object.keys(localStorage))
                    if (key.startsWith(this.prefix)) localStorage.removeItem(key);
                this.s.phase = "loading";
                this.s.room = null;
                this.s.pending = [];
                this.s.draft = "";
                this.close();
            }
            this.uid = boot.uid;
            this.prefix = "pb.huddle." + boot.uid + ".";
            this.s.boot = boot;
            for (const key of Object.keys(localStorage)) {
                if (!key.startsWith(this.prefix)) continue;
                const id = Number(key.slice(this.prefix.length).split(".")[0]);
                if (id && !boot.rooms.some((r) => r.id === id)) this.clearRoom(id);
            }
            const target = boot.rooms.some((room) => room.id === requested) ? null : await this.launchTarget();
            let id = boot.rooms.find(r=>r.id===target?.room)?.id || boot.rooms.find((r) => r.id === previous)?.id || boot.rooms[0]?.id;
            if (id) {
                if (requested) {
                    const address = new URL(location.href);
                    address.searchParams.delete("room");
                    history.replaceState(null, "", address);
                }
                const data = await call("state", { room_id: id });
                this.authorized = true;
                this.applyState(data, true);
                this.checkPhone();
                this.s.offline = false;
                await this.flush();
                if (target) await this.openAlert(target);
                else if (this.props.shell === "page" && new URL(location.href).searchParams.get("profile") === "1") {
                    const address = new URL(location.href);
                    address.searchParams.delete("profile");
                    history.replaceState(null, "", address.pathname + address.search + address.hash);
                    await this.openProfile();
                }
                this.seen();
            } else {
                this.authorized = false;
                this.initMemory();
                this.close();
                Object.assign(this.s, {
                    room: null,
                    me: null,
                    members: [],
                    messages: [],
                    pending: [],
                    files: [],
                    draft: "",
                    phase: boot.joinable.length ? "join" : boot.can_create ? "create" : "private",
                });
                localStorage.removeItem(this.prefix + "last");
            }
            if (this.s.offline) {
                this.s.fresh = true;
                setTimeout(() => {
                    if (!this.dead) this.s.fresh = false;
                }, 2000);
            }
            this.s.offline = false;
        } catch (e) {
            this.authorized = false;
            if (e?.data?.name?.endsWith("AccessError")) {
                if (previous) this.clearRoom(previous);
                this.initMemory();
                this.close();
                Object.assign(this.s, {
                    phase: "private",
                    room: null,
                    members: [],
                    messages: [],
                    pending: [],
                    sheet: "",
                    draft: "",
                });
            } else {
                this.handle(e, true);
                if (this.s.phase === "loading") this.s.phase = "retry";
            }
        } finally {
            this.checking = false;
        }
    }
    applyState(data, persist) {
        const changed = this.s.room?.id !== data.room.id;
        if (changed) {
            this.close();
            this.initMemory();
        }
        Object.assign(this.s, {
            phase: "ready",
            followUps:data.questions||[], alerts:data.alerts||[], stars:data.stars||[], pinned:data.pinned||[],
            records: data.records || {},
            pulse: data.pulse || {},
            briefKinds: data.brief_kinds || [],
            catchUp: data.catch_up || null,
            room: data.room,
            taskGroups: data.task_groups || [],
            me: data.me,
            members: data.members,
            cursor: data.cursor,
            messages: [...data.messages].reverse(),
            older: data.messages.length >= 50,
        });
        if (changed) {
            this.s.pending = readSaved(this.key("outbox"), []);
            this.s.draft = readSaved(this.key("draft"), "");
            this.s.reply = null;
            this.s.edit = null;
            this.s.files = [];
        }
        if (persist && this.uid) {
            save(this.prefix + "last", data.room.id);
            this.persist();
        }
    }
    persist() {
        save(this.key("saved"), {
            room: this.s.room,
            task_groups:this.s.taskGroups,
            records: this.s.records,
            brief_kinds: this.s.briefKinds,
            catch_up: this.s.catchUp,
            me: this.s.me,
            members: this.s.members,
            messages: this.s.messages.slice(-100).reverse(),
            cursor: this.s.cursor,
        });
    }
    async sync() {
        if (!this.authorized || this.syncing || !this.s.room || !navigator.onLine) return;
        const room = this.s.room.id;
        this.syncing = true;
        this.lastSync = Date.now();
        try {
            const updates = await call("sync", { room_id: room, cursor: this.s.cursor });
            if (this.dead || this.s.room?.id !== room) return;
            if (updates.reload) {
                await this.refreshAccess();
                return;
            }
            const { changed, gone } = updates;
            Object.assign(this.s,{followUps:updates.questions||[],alerts:updates.alerts||[],stars:updates.stars||[],pinned:updates.pinned||[]});
            this.s.room.sample_room = updates.sample_room;
            if (updates.task_groups) this.s.taskGroups = updates.task_groups;
            this.s.pulse = updates.pulse || {};
            if (changed.brief || changed.doc || gone.doc || changed.decision || gone.decision || changed.room?.some(r => !r.ai_on)) this.clearDrafts();
            for (const row of changed.doc || []) {
                if (row.state !== "waiting" && row.state !== "reading") delete this.s.docProgress[row.id];
            }
            for (const id of gone.doc || []) delete this.s.docProgress[id];
            for (const [model, key] of [
                ["member", "members"],
                ["message", "messages"],
            ]) {
                const map = new Map(this.s[key].map((r) => [r.id, r]));
                for (const row of changed[model] || []) map.set(row.id, row);
                for (const id of gone[model] || []) map.delete(id);
                this.s[key] = [...map.values()].sort((a, b) => a.id - b.id);
            }
            const ownMembership = changed.member?.find(member => member.id === this.s.me.id);
            if (ownMembership) this.s.me = ownMembership;
            for (const kind of memoryKinds) {
                if (!changed[kind] && !gone[kind]) continue;
                const byId = new Map(this.rows(kind).map(row => [row.id, row]));
                for (const row of changed[kind] || []) byId.set(row.id, row);
                for (const id of gone[kind] || []) byId.delete(id);
                this.s.records[kind] = [...byId.values()];
            }
            const originals = new Map((changed.message || []).map((row) => [row.id, row]));
            for (const row of changed.brief || []) {
                if (!this.s.briefKinds.includes(row.kind)) this.s.briefKinds.push(row.kind);
            }
            if (originals.size) {
                for (const rows of Object.values(this.s.records)) {
                    for (const item of rows) {
                        const message = originals.get(item.source?.id);
                        if (message) {
                            item.source.body = message.body.split("\n", 1)[0];
                            item.source.removed = message.removed;
                        }
                    }
                }
            }
            for (const message of this.s.messages) {
                const original = originals.get(message.reply?.id);
                if (original) message.reply = { id: original.id, body: original.body, removed: original.removed };
            }
            if (changed.room?.length) {
                this.s.room = changed.room[0];
                if (this.take && !this.s.room.ai_on) this.take.excluded = true;
            }
            if (this.s.sheet!=="docOriginal" && this.s.sheet?.startsWith("doc") && (changed.doc || changed.find || gone.doc || changed.room)) {
                if (!this.currentDocument || !this.s.room.ai_on || this.currentDocument.state === "forgotten") {
                    this.s.docPassage = null;
                    this.s.sheet = "docReview";
                }
                await this.refreshDocument();
            }
            this.s.cursor = updates.cursor;
            this.persist();
            this.seen();
        } catch (e) {
            this.handle(e, true);
        } finally {
            this.syncing = false;
        }
    }
    seen() {
        const last = this.s.messages.at(-1);
        if (!this.authorized || document.hidden || this.s.place !== "chat" || !this.s.atEnd || this.s.sheet) return;
        if (this.seenId === last?.id && Date.now() - (this.seenAt || 0) < 30000) return;
        this.seenId = last?.id;
        this.seenAt = Date.now();
        call("seen", { room_id: this.s.room.id, message_id: last?.id || null, visible: true }).catch((e) =>
            this.handle(e, true),
        );
    }
    async switchRoom(id) {
        this.discardVoice();
        if (!this.s.boot.rooms.some((r) => r.id === id)) return;
        const state = await call("state", { room_id: id });
        this.close();
        this.applyState(state, true);
        this.go("chat");
        await this.flush();
    }
    async enter(id = null) {
        if (this.s.busy) return;
        this.s.busy = true;
        try {
            const row = id
                ? await call("admin_join", { room_id: id })
                : await call("room_create", { name: this.s.form.name?.trim() || _t("Founders"), tz:Intl.DateTimeFormat().resolvedOptions().timeZone });
            this.close();
            await this.refreshAccess(row.id);
        } catch (e) {
            this.handle(e);
        } finally {
            this.s.busy = false;
        }
    }
    fitComposer() {
        const box = this.input.el;
        if (!box || !box.clientWidth) return;
        const height = box.offsetHeight;
        const scroll = box.scrollTop;
        const atEnd = box.selectionEnd === box.value.length;
        const line = parseFloat(getComputedStyle(box).lineHeight);
        const available = (window.visualViewport?.height || window.innerHeight) * 0.36;
        const rows = Math.max(2, Math.min(8, Math.floor(available / line) - 1));
        // Measure with one row so deletion and sending also shrink the composer.
        box.style.height = "auto";
        const border = box.offsetHeight - box.clientHeight;
        const extra = box.offsetHeight - line;
        box.style.height = Math.min(box.scrollHeight + border, rows * line + extra) + "px";
        box.scrollTop = atEnd ? box.scrollHeight : scroll;
        if (height !== box.offsetHeight && this.s.atEnd && this.thread.el) {
            this.thread.el.scrollTop = this.thread.el.scrollHeight;
        }
    }
    onDraft(ev) {
        this.s.draft = ev.target.value;
        this.s.confirmAll=false;
        this.suggestTag(ev.target);
        save(this.key("draft"), this.s.draft);
    }
    composerKey(e) {
        if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !this.phone) {
            e.preventDefault();
            this.send();
        }
    }
    async send() {
        const body = this.s.draft.trim();
        if (!body && !this.s.files.length) return;
        if (this.s.edit) {
            const edited = await this.act("edit", { message_id: this.s.edit.id, body });
            if (!edited) return;
            this.readLater(edited);
            this.s.edit = null;
            await this.sync();
        } else {
            if (this.s.files.length && (!this.authorized || !navigator.onLine)) {
                this.s.error = _t("Needs a connection");
                return;
            }
            const mentions=this.s.tags.filter(t=>body.includes(t.text));
            if (/@everyone\b/i.test(body) && !mentions.some(t=>t.kind==='all')) {
                if (!body.includes('@everyone')) { this.s.error=_t("Choose @everyone from the list."); return; }
                mentions.push({kind:"all",id:0,text:"@everyone"});
            }
            if (mentions.some(t=>t.kind==="all") && !this.s.confirmAll) {
                this.s.tagQuery=null;
                this.open("everyone");
                return;
            }
            this.s.pending.push({
                mentions,
                client_uid: crypto.randomUUID(),
                body,
                reply_to_id: this.s.reply?.id || null,
                off_record: this.s.locked,
                no_read: !this.s.room.ai_on,
                attachment_ids: this.s.files.map((f) => f.id),
                versions: Object.fromEntries(this.s.files.filter(f=>f.previous).map(f=>[f.id,f.previous])),
                files_private: this.s.files.filter(f => f.locked).map(f => f.id),
            });
            save(this.key("outbox"), this.s.pending);
        }
        this.s.tags=[];
        this.s.tagQuery=null;
        this.s.confirmAll=false;
        this.s.draft = "";
        save(this.key("draft"), "");
        this.s.files = [];
        this.s.reply = null;
        this.s.locked = false;
        this.s.atEnd = true;
        await this.flush();
    }
    readLater(row) {
        if (row.ai_state !== "waiting" || !this.s.room?.ai_on) return;
        const room = this.s.room.id;
        call("read", { room_id: room, message_id: row.id })
            .then(() => { if (!this.dead && this.s.room?.id === room) this.sync(); })
            .catch(() => {});
    }
    async flush() {
        if (this.flushing || !this.authorized || !navigator.onLine) return;
        this.flushing = true;
        try {
            while (this.s.pending.length && this.authorized && navigator.onLine) {
                const next = this.s.pending[0];
                const { failed, ...payload } = next;
                const row = await call("post", { room_id: this.s.room.id, ...payload });
                this.readLater(row);
                const roomId = this.s.room.id;
                for (const docId of row.docs || []) {
                    call("doc_read", {room_id:roomId, doc_id:docId, automatic:true})
                        .then(() => { if (!this.dead && this.s.room?.id === roomId) this.sync(); }).catch(() => {});
                }
                if (!this.s.messages.some((m) => m.id === row.id)) this.s.messages.push(row);
                this.s.pending.shift();
                save(this.key("outbox"), this.s.pending);
                this.persist();
            }
        } catch (e) {
            if (this.s.pending[0]) this.s.pending[0].failed = true;
            this.handle(e, true);
        } finally {
            this.flushing = false;
        }
    }
    async pickFile(ev,previous=null) {
        const roomId=this.s.room.id;
        for (const file of ev.target.files) {
            if (!navigator.onLine) {
                this.s.error = _t("Needs a connection");
                break;
            }
            const data = new FormData();
            data.append("room_id", this.s.room.id);
            data.append("file", file);
            data.append("csrf_token", window.odoo.csrf_token);
            try {
                const resp = await fetch("/huddle/upload", { method: "POST", body: data });
                if (resp.status === 403) {
                    await this.refreshAccess();
                    break;
                }
                const result = await resp.json();
                if (result.error) this.s.error = result.error;
                else if (roomId===this.s.room?.id && this.authorized) {
                    this.s.files.push({...result,size:file.size,locked:!!previous && ["private","forgotten"].includes(previous.state),
                        previous:previous?.id, previousName:previous?.name});
                }
            } catch {
                this.s.error = _t("Couldn’t send this file. Try again.");
            }
        }
        ev.target.value = "";
    }
    messageKey(ev, row) {
        if (ev.target === ev.currentTarget && ev.key === "Enter") this.menu(row);
    }
    menu(row) {
        if (row.kind === "system" || row.removed) return;
        // A native contextmenu may arrive before the hold timer on Android.
        if (this.startX != null) {
            this.cancelPress();
            this.pressOpened = true;
            window.getSelection()?.removeAllRanges();
        }
        this.open("message");
        this.s.selected = row;
    }
    touchStart(e, row) {
        this.cancelPress();
        this.startX = null;
        this.pressOpened = false;
        if (row.removed || e.touches.length !== 1 || e.target.closest("button,a,input")) return;
        this.startX = e.touches[0].clientX;
        this.startY = e.touches[0].clientY;
        this.longPress = setTimeout(() => this.menu(row), 500);
    }
    movePress(e) {
        if (this.startX === null || e.touches.length !== 1 ||
            Math.abs(e.touches[0].clientX - this.startX) > 10 ||
            Math.abs(e.touches[0].clientY - this.startY) > 10) this.cancelPress();
    }
    touchEnd(e, row) {
        this.cancelPress();
        if (this.pressOpened) {
            // Do not let the release tap through to the picker or its backdrop.
            if (e.cancelable) e.preventDefault();
            this.pressOpened = false;
            this.startX = null;
            return;
        }
        if (this.startX !== null && !this.s.sheet && e.changedTouches[0].clientX - this.startX > 60 &&
            Math.abs(e.changedTouches[0].clientY - this.startY) < 40) this.reply(row);
        this.startX = null;
    }
    reply(row) {
        this.close();
        this.s.reply = row;
        this.input.el?.focus();
    }
    async messageAction(action) {
        const row = this.s.selected;
        if (action === "reply") return this.reply(row);
        if (action === "copy") await navigator.clipboard.writeText(row.body);
        if (action === "edit") {
            this.s.edit = row;
            this.s.draft = row.body;
            this.input.el?.focus();
        }
        if (action === "remove") {
            if (!(await this.act("remove", { message_id: row.id }))) return;
            await this.sync();
        }
        this.close();
    }
    async earlier() {
        if (!this.s.older || this.s.earlier) return;
        this.s.earlier = true;
        try {
            const rows = await this.act("messages", { before_id: this.s.messages[0]?.id });
            if (rows) {
                this.s.messages.unshift(...rows.reverse());
                this.s.older = rows.length === 50;
            }
        } finally {
            this.s.earlier = false;
        }
    }
    onScroll(e) {
        this.s.atEnd = e.target.scrollHeight - e.target.clientHeight - e.target.scrollTop < 72;
    }
    get threadRows() {
        const output = [], messages = this.s.messages;
        for (let i=0; i<messages.length;) {
            const start = i;
            while (i < messages.length && messages[i].kind === "system") i++;
            if (i === start) { output.push(messages[i++]); continue; }
            const run = messages.slice(start,i);
            if (run.length >= 3) {
                output.push({id:run[0].id, kind:"fold", at:run[0].at, run});
                if (!this.s.expandedRuns[run[0].id]) continue;
            }
            output.push(...run);
        }
        return output;
    }
    noticeSummary(run) {
        const counts = new Map();
        for (const m of run) {
            const key = m.author + "/" + (m.sys_kind || "other");
            counts.set(key,(counts.get(key) || 0) + 1);
        }
        return [...counts].map(([key,count]) => {
            const [author,kind] = key.split("/");
            const name = this.who(Number(author));
            if (kind === "task_done") return _t("%s finished %s tasks",name,count);
            if (kind === "task_add") return _t("%s added %s tasks",name,count);
            return _t("%s · %s updates",name,count);
        }).join(" · ");
    }
    get roomClock() {
        const tz = this.s.room.tz;
        const city = tz.split("/").pop().replaceAll("_"," ");
        return _t("Room clock: %s, %s now",city,new Intl.DateTimeFormat(undefined,{timeZone:tz,hour:"numeric",minute:"2-digit",hour12:true}).format(new Date()));
    }
    async jump(id) {
        while (!this.s.messages.some((r) => r.id === id) && this.s.older && this.authorized) {
            const first = this.s.messages[0]?.id;
            await this.earlier();
            if (this.s.error || this.s.messages[0]?.id === first) break;
        }
        for (const m of this.threadRows) if (m.run?.some(row=>row.id===id)) this.s.expandedRuns[m.id]=true;
        requestAnimationFrame(() => {
            const row = this.root.el?.querySelector('[data-message="' + id + '"]');
            row?.scrollIntoView({ block: "center" });
            if (row) {
                row.setAttribute("tabindex", "-1");
                row.focus({ preventScroll: true });
                row.classList.add("hud-source-flash");
                window.setTimeout(() => row.classList.remove("hud-source-flash"), 1200);
            }
        });
    }
    async roomQr(action = "show") {
        if (action === "show") this.open("roomQr");
        const form = this.s.form;
        form.busy = true;
        const result = await this.act("room_qr", {action});
        if (this.s.sheet === "roomQr" && this.s.form === form) {
            form.busy = false;
            if (result) Object.assign(form, result, {confirmOff: false, copied: false});
        }
    }
    async copyRoomQr() {
        try {
            await navigator.clipboard.writeText(this.s.form.url);
            this.s.form.copied = true;
        } catch {
            this.s.error = _t("Download the QR to share it.");
        }
    }
    async pendingInvite() {
        const invite = await this.act("invite_link", {member_id: this.s.selected.id});
        if (invite) {
            await navigator.clipboard.writeText(invite.link);
            this.s.error = _t("Invite link copied");
        }
    }
    async roomAction(action, member = null) {
        if (action === "invite") {
            const { name, email } = this.s.form;
            const result = await this.act("member_invite", { name, email });
            if (result) {
                this.s.invite = { ...result, email };
                this.open("inviteResult");
            }
            return;
        }
        if (action === "add") await this.act("member_add", { user_id: this.s.invite.user_id, notify: true });
        if (action === "copyLink") {
            await navigator.clipboard.writeText(this.s.invite.link);
            this.s.error = _t("Invite link copied");
            return;
        }
        if (action === "resend") {
            const result = await this.act("invite_link", { member_id: this.s.invite.id, resend: true });
            if (result) this.s.invite.link = result.link;
            return;
        }
        if (action === "room") {
            const { name, tz, ai_on } = this.s.form;
            if (!(await this.act("room_save", { name, tz, ai_on }))) return;
        }
        if (action === "role")
            await this.act("member_role", {
                member_id: member.id,
                role: member.role === "admin" ? "member" : "admin",
            });
        if (action === "remove") await this.act("member_remove", { member_id: member.id });
        if (action === "leave") {
            if (await this.act("leave")) await this.refreshAccess();
            return;
        }
        if (this.s.error) return;
        await this.sync();
        this.open("room");
    }
    saveRoom() {
        if (this.s.room.ai_on && !this.s.form.ai_on) this.s.sheet = "confirmOff";
        else this.roomAction("room");
    }
    roomEdit() {
        this.open("roomEdit");
        this.s.form = { name: this.s.room.name, tz: this.s.room.tz, ai_on: this.s.room.ai_on };
    }
    async pref(name, value) {
        const prefs = { alert_mode: this.s.me.alert_mode, voice_lang: this.s.me.voice_lang, [name]: value };
        const me = await this.act("prefs_save", prefs);
        if (me) this.s.me = me;
    }
    dismissInstall() {
        this.s.install = false;
        save(this.installKey, true);
    }
    async install() {
        this.dismissInstall();
        if (this.props.shell !== "page") {
            location.assign("/huddle");
            return;
        }
        if (this.installPrompt) {
            const prompt = this.installPrompt;
            this.installPrompt = null;
            await prompt.prompt();
        } else {
            this.open("install");
        }
    }
}
