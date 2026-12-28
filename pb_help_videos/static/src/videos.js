import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

function searchable(text) {
    return text.toLocaleLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
}

const preferenceKey = "pb.helpVideos.";

function preference(name) {
    try {
        return localStorage.getItem(preferenceKey + name);
    } catch {
        return null;
    }
}

function choose(select, languages, preferred, screen) {
    const available = new Set(languages);
    for (const option of select.options) {
        option.disabled = !available.has(option.value);
    }
    select.value = [preferred, screen, "en", ...languages].find((lang) => available.has(lang));
}

export class HelpVideos extends Interaction {
    static selector = ".pbhv";

    start() {
        this.dialog = this.el.querySelector("dialog");
        this.video = this.dialog.querySelector("video");
        this.track = this.video.querySelector("track");
        this.voice = this.dialog.querySelector(".pbhv-voice");
        this.captions = this.dialog.querySelector(".pbhv-captions");
        this.preferences = { voice: preference("voice"), captions: preference("captions") };
        this.addListener(this.voice, "change", () => {
            this.remember("voice", this.voice.value);
            this.setVoice(true);
        });
        this.addListener(this.captions, "change", () => {
            this.remember("captions", this.captions.value);
            this.setCaptions();
        });
        this.addListener(this.video, "loadedmetadata", () => {
            if (this.resumeAt != null && this.video.readyState) {
                this.video.currentTime = Math.min(this.resumeAt, this.video.duration);
                this.resumeAt = null;
            }
        });
        this.error = this.dialog.querySelector(".pbhv-error");
        this.closeButton = this.dialog.querySelector(".pbhv-close");
        this.addListener(this.closeButton, "click", () => this.dialog.close());
        // Native modal dialogs contain focus and handle Escape, including on phones.
        this.addListener(this.dialog, "close", () => {
            this.stop();
            this.opener?.focus({ preventScroll: true });
        });
        this.addListener(this.video, "error", () => {
            if (this.dialog.open && this.video.error) this.error.hidden = false;
        });
        this.registerCleanup(() => this.stop());
        for (const row of this.el.querySelectorAll(".pbhv-row")) {
            this.addListener(row, "click", () => this.open(row));
        }
        const search = this.el.querySelector("input");
        if (search) {
            this.addListener(search, "input", () => this.filter(search.value));
            this.filter(search.value);
        }
    }

    remember(name, value) {
        this.preferences[name] = value;
        try {
            localStorage.setItem(preferenceKey + name, value);
        } catch {
            // Private browsing may allow only in-memory choices.
        }
    }

    filter(value) {
        const words = searchable(value.trim()).split(/\s+/);
        let found = false;
        for (const group of this.el.querySelectorAll(".pbhv-group")) {
            for (const row of group.querySelectorAll(".pbhv-row")) {
                const text = searchable(row.dataset.title + " " + row.dataset.phrases);
                row.hidden = !words.every((word) => text.includes(word));
            }
            group.hidden = !group.querySelector(".pbhv-row:not([hidden])");
            found ||= !group.hidden;
        }
        this.el.querySelector(".pbhv-empty").hidden = found;
    }

    open(row) {
        const { src, title, lang, pageLang, voices, captions } = row.dataset;
        this.screen = lang;
        this.source = src;
        choose(this.voice, voices.split(","), this.preferences.voice || pageLang, lang);
        choose(this.captions, [...(captions ? captions.split(",") : []), "off"],
            this.preferences.captions || pageLang, lang);
        this.error.hidden = true;
        this.dialog.querySelector("h2").textContent = title;
        for (const other of this.dialog.querySelectorAll(".pbhv-row")) {
            other.hidden = other.dataset.src === src;
        }
        if (!this.dialog.open) {
            this.opener = row;
            this.dialog.showModal();
        }
        this.closeButton.focus({ preventScroll: true });
        const related = this.dialog.querySelector(".pbhv-related");
        if (related) related.scrollTop = 0;
        this.setVoice(false);
        this.setCaptions();
    }

    setVoice(switching) {
        const voice = this.voice.value;
        for (const hint of this.dialog.querySelectorAll("[data-screen]")) {
            hint.hidden = voice === this.screen || hint.dataset.screen !== this.screen;
        }
        this.error.hidden = true;
        const play = !switching || (!this.video.paused && !this.video.ended);
        // During a rapid second switch the new file may still be at zero.
        this.resumeAt = switching ? (this.resumeAt ?? this.video.currentTime) : null;
        this.video.src = this.source + "." + voice + ".mp4";
        // Request playback during the user's gesture. Seeking waits for metadata.
        if (play) this.video.play().catch(() => {});
    }

    setCaptions() {
        const lang = this.captions.value;
        this.track.remove();
        this.track.removeAttribute("src");
        if (lang === "off") return;
        this.track.srclang = lang;
        this.track.label = this.captions.selectedOptions[0].textContent;
        this.track.src = this.source + "." + lang + ".vtt?exact=1";
        this.video.append(this.track);
        this.track.track.mode = "showing";
    }

    stop() {
        this.resumeAt = null;
        this.video.pause();
        this.video.removeAttribute("src");
        this.track.removeAttribute("src");
        this.video.load();
    }
}

registry.category("public.interactions").add("pb_help_videos.player", HelpVideos);
