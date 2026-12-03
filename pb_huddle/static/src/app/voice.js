import { _t } from "@web/core/l10n/translation";
import { Component, onWillUnmount, useRef, useState } from "@odoo/owl";
import { CaptureView } from "@pb_huddle/app/capture";

export class VoicePlayer extends Component {
    static template = "pb_huddle.VoicePlayer";
    static props = {message:Object};
    setup() {
        this.audio = useRef("audio");
        this.s = useState({playing:false, position:0, failed:false});
        this._t = _t;
        onWillUnmount(() => {
            const audio = this.audio.el;
            if (audio) { audio.pause(); audio.removeAttribute("src"); audio.load(); }
        });
    }
    get bars() {
        const peaks = this.props.message.waveform || "444444444444444444444444";
        return Array.from(peaks, c => 3 + parseInt(c,16) * 1.65);
    }
    async play() {
        const player = this.audio.el;
        if (this.s.playing) { player.pause(); return; }
        this.s.failed = false;
        try { await player.play(); } catch { this.s.failed = true; }
    }
    seek(ev) {
        const target = Number(ev.target.value);
        const player = this.audio.el;
        if (player.readyState) player.currentTime = target;
        else {
            player.addEventListener("loadedmetadata", () => { player.currentTime = target; }, {once:true});
            player.load();
        }
        this.s.position = target;
    }
}

export class VoiceView extends CaptureView {
    initVoice() {
        this.s.recording = "";
        this.s.voiceSeconds = 0;
        this.s.voiceLevels = Array(18).fill(3);
        this.s.voiceBusy = {};
        this.s.showOriginal = {};
        this.s.voiceNow = Date.now();
        this.endPress = ev => {
            if (!this.micPress || ev.pointerId !== this.micPress.id) return;
            const press = this.micPress;
            this.micPress = null;
            if (ev.type === "pointercancel" || ev.clientX < press.x - 60) this.stopVoice(false);
            else if (performance.now() - press.start >= 350) this.stopVoice(true);
        };
    }
    voiceTime(seconds) {
        const n = Math.max(0, Math.floor(seconds || 0));
        return Math.floor(n / 60) + ":" + String(n % 60).padStart(2, "0");
    }
    micClick(ev) {
        if (ev.detail === 0) this.startVoice();
    }
    pressMic(ev) {
        if (!ev.isPrimary || ev.button !== 0 || this.s.recording) return;
        this.micPress = {id: ev.pointerId, x: ev.clientX, start: performance.now()};
        window.addEventListener("pointerup", this.endPress);
        window.addEventListener("pointercancel", this.endPress);
        this.startVoice();
    }
    releaseMic() {
        this.micPress = null;
        window.removeEventListener("pointerup", this.endPress);
        window.removeEventListener("pointercancel", this.endPress);
    }
    async startVoice() {
        if (this.s.recording) return;
        if (!this.authorized || !navigator.onLine) {
            this.releaseMic();
            this.s.error = _t("Needs a connection");
            return;
        }
        const take = {uid: crypto.randomUUID(), room: this.s.room.id, ask: this.s.place === "ask",
            private: this.s.place === "chat" && this.s.locked, peaks:[],
            excluded: !this.s.room.ai_on, pieces: [], cancelled: false};
        this.take = take;
        this.s.recording = "requesting";
        try {
            const stream = await navigator.mediaDevices.getUserMedia({audio:true});
            if (this.take !== take || this.dead) {
                stream.getTracks().forEach(track => track.stop());
                return;
            }
            take.stream = stream;
            const mimeType = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"]
                .find(type => MediaRecorder.isTypeSupported(type));
            take.recorder = new MediaRecorder(stream, mimeType ? {mimeType} : undefined);
            take.recorder.ondataavailable = ev => { if (ev.data.size) take.pieces.push(ev.data); };
            take.recorder.onstop = () => this.recorded(take);
            take.recorder.onerror = () => {
                this.stopVoice(false);
                this.s.error = _t("Couldn’t record this voice note. Try again.");
            };
            try {
                take.context = new (window.AudioContext || window.webkitAudioContext)();
                take.analyser = take.context.createAnalyser();
                take.analyser.fftSize = 256;
                take.context.createMediaStreamSource(stream).connect(take.analyser);
                take.samples = new Uint8Array(take.analyser.fftSize);
            } catch { /* Recording also works without the level display. */ }
            take.started = performance.now();
            this.s.voiceSeconds = 0;
            this.s.voiceLevels = Array(18).fill(3);
            this.s.recording = "recording";
            take.recorder.start(250);
            take.timer = setInterval(() => {
                const elapsed = (performance.now() - take.started) / 1000;
                this.s.voiceSeconds = Math.min(180, Math.floor(elapsed));
                if (take.analyser && take.samples) {
                    take.analyser.getByteTimeDomainData(take.samples);
                    const level = Math.max(...take.samples.map(n => Math.abs(n - 128)));
                    take.peaks.push(level);
                    this.s.voiceLevels = [...this.s.voiceLevels.slice(1), 3 + Math.min(22, level / 2)];
                }
                if (elapsed >= 180) this.stopVoice(true);
            }, 100);
        } catch (err) {
            this.discardVoice();
            this.s.error = err?.name === "NotAllowedError"
                ? _t("Microphone is blocked. Allow it in your browser settings.")
                : _t("Microphone is unavailable. Check your browser settings.");
        }
    }
    stopVoice(send) {
        this.releaseMic();
        const take = this.take;
        if (!take) return;
        if (take.recorder?.state !== "recording") {
            if (!send || this.s.recording === "requesting") this.discardVoice();
            return;
        }
        take.duration = Math.min(180, (performance.now() - take.started) / 1000);
        take.cancelled = !send || take.duration < 1;
        this.s.recording = "stopping";
        clearInterval(take.timer);
        take.recorder.stop();
    }
    releaseStream(take) {
        if (!take) return;
        clearInterval(take.timer);
        take.stream?.getTracks().forEach(track => track.stop());
        if (take.context && take.context.state !== "closed") take.context.close().catch(() => {});
        take.context = null;
    }
    discardVoice() {
        const take = this.take;
        this.releaseMic();
        this.take = null;
        if (take) {
            take.cancelled = true;
            if (take.recorder?.state === "recording") take.recorder.stop();
            this.releaseStream(take);
        }
        this.s.recording = "";
    }
    async recorded(take) {
        this.releaseStream(take);
        if (take !== this.take || this.dead) return;
        if (take.cancelled) return this.discardVoice();
        const type = take.recorder.mimeType || take.pieces[0]?.type;
        take.blob = new Blob(take.pieces, {type});
        take.pieces = [];
        await this.uploadVoice();
    }
    async uploadVoice() {
        const take = this.take;
        if (!take?.blob || this.s.recording === "sending") return;
        if (this.s.room?.id !== take.room || !this.authorized) return this.discardVoice();
        this.s.recording = "sending";
        const data = new FormData();
        const extension = take.blob.type.includes("mp4") ? "mp4" : take.blob.type.includes("ogg") ? "ogg" : "webm";
        if (take.peaks.length) {
            const steps = Math.min(32, take.peaks.length);
            const peaks = Array.from({length:steps}, (_, i) => Math.max(...take.peaks.slice(
                Math.floor(i*take.peaks.length/steps), Math.floor((i+1)*take.peaks.length/steps))));
            data.append("waveform", peaks.map(v => Math.min(15, Math.round(v / 5)).toString(16)).join(""));
        }
        data.append("audio", take.blob, "voice." + extension);
        for (const [key,value] of Object.entries({csrf_token:window.odoo.csrf_token, room_id:take.room,
            client_uid:take.uid, duration:take.duration, off_record:take.private, no_read:take.excluded})) {
            data.append(key, String(value));
        }
        try {
            const response = await fetch(take.ask ? "/huddle/question-voice" : "/huddle/voice", {method:"POST", body:data});
            if (response.status === 403) {
                this.discardVoice();
                return this.refreshAccess();
            }
            const row = await response.json();
            if (this.take !== take || this.dead || this.s.room?.id !== take.room) return;
            if (take.ask) {
                if (row.question) this.s.question = row.question;
                else this.s.error = row.error || _t("Couldn’t write this up.");
                this.discardVoice();
                return;
            }
            if (!response.ok || !row.id) throw new Error(row.error || "");
            this.discardVoice();
            this.s.locked = false;
            this.s.atEnd = true;
            this.replaceVoiceRow(row);
            if (row.voice_state === "waiting") this.writeUp(row);
        } catch {
            if (this.take === take) this.s.recording = "retry";
        }
    }
    replaceVoiceRow(row) {
        const index = this.s.messages.findIndex(m => m.id === row.id);
        if (index >= 0) this.s.messages.splice(index, 1, row);
        else this.s.messages.push(row);
        this.persist();
    }
    async writeUp(row) {
        if (this.s.voiceBusy[row.id]) return;
        this.s.voiceBusy[row.id] = true;
        try {
            const result = await this.act("write_up", {message_id:row.id});
            if (result) {
                this.replaceVoiceRow(result);
                this.readLater(result);
            }
        } finally {
            delete this.s.voiceBusy[row.id];
        }
    }
    voiceExpired(m) {
        return m.voice_state === "expired" || Boolean(m.expires_at &&
            new Date(m.expires_at.replace(" ", "T") + "Z").getTime() <= this.s.voiceNow);
    }
    original(m) {
        return this.s.showOriginal[m.id] ?? (m.kind === "voice" && this.s.me.voice_lang === "spoken");
    }
    offersEnglish(m) {
        if (!m.can_translate || !this.s.room.ai_on || m.body_en || m.removed) return false;
        if (m.lang_code) return m.lang_code.split("-")[0] !== "en";
        return [...m.body].some(c => /\p{L}/u.test(c) && !/\p{Script=Latin}/u.test(c));
    }
    translateSelected() {
        const selected = this.s.selected;
        this.close();
        this.toggleLanguage(selected);
    }
    async toggleLanguage(m) {
        if (m.kind === "text" && !m.body_en) {
            const result = await this.act("translate", {message_id:m.id});
            if (!result) return;
            if (!result.body_en) {
                this.s.error = _t("Couldn’t show this in English. Try again.");
                return;
            }
            this.replaceVoiceRow(result);
            this.s.showOriginal[m.id] = false;
        } else {
            this.s.showOriginal[m.id] = !this.original(m);
        }
    }
}
